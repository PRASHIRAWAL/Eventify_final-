import os
import json
from collections import defaultdict
from sqlmodel import select
from .allocation import allocate, DAY, TIMES, tags
import base64
import hashlib
import io
import math
import time
from .timestamps import utcnow
from datetime import datetime, timezone, timedelta
from typing import Literal, Annotated
from fastapi import APIRouter, Response, HTTPException, Query
from PIL import Image
from pydantic import BaseModel, Field, StringConstraints, ConfigDict, field_validator, model_validator
from .proposal_generator import generate, latest, OUTCOMES, MEDIA, validate_file, store_file
from .appointments import appointments
from .auth import roster, current_term
from .auth import Actor, DB, require, MEMBER, CONVENOR, ADMIN, ZONAL, MAIN, STUDENT
from .models import (
    Committee,
    Team,
    TeamMember,
    Event,
    EventStatusHistory,
    Venue,
    VenueBlock,
    ScheduleSuggestion,
    VenueReservation,
    Budget,
    User,
    Registration,
    Notification,
    ModelRun,
    AuditLog,
    Expense,
    EventDocument,
    Complaint,
    FeedbackForm,
    FeedbackResponse,
    CheckIn,
)
from .deps import log_admin
from .deps import access, add, save, notify, rows, one, can_read, count_seats, lock_record
from .product import (college_events, schedule_conflicts, settings, notify_publication,
                      stats, feedback_records, committee_directory, student_certificate)
from .models import CertificateRelease, CertificateAward

router = APIRouter()


def slot_hours():
    config = json.loads(os.getenv("EVENTIFY_SLOT_HOURS", "{}"))
    if not isinstance(config, dict) or any(
        not isinstance(pair, list) or len(pair) != 2 or not all(type(h) is int for h in pair)
        or not 0 <= pair[0] < pair[1] <= 24 for pair in config.values()
    ):
        raise ValueError("EVENTIFY_SLOT_HOURS must map institute IDs to [openingHour, closingHour] in IST")
    return config


SLOT_HOURS = slot_hours()
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
Money = Annotated[int, Field(ge=0, le=10**12)]
Size = Annotated[int, Field(gt=0, le=1000000)]
Stamp = Annotated[int, Field(gt=0, le=32503680000)]
STAFF = (MEMBER, CONVENOR, ADMIN)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Room(Input):
    name: Text
    location: Text
    capacity: Size
    accessible: bool
    facilities: str = ""
    allowed_types: str = ""
    active: bool = True


@router.post("/venues")
def create_venue(data: Room, db: DB, user: Actor):
    require(user.role == ADMIN)
    room = add(db, Venue, **data.model_dump(), institute_id=user.institute_id)
    log_admin(db,user,"venue created",room.id)
    db.commit()
    return room


@router.get("/dashboard")
def dashboard(db: DB, user: Actor, event_limit:int|None=Query(None,ge=1,le=100),
              event_offset:int=Query(0,ge=0)):
    events = []
    query=select(Event).join(Committee).where(Committee.institute_id==user.institute_id)
    if user.role in (MEMBER,CONVENOR):
        query=query.where(Event.committee_id==user.committee_id)
    scoped_events=[e for e in db.exec(query.order_by(Event.id)) if can_read(db,user,e)]
    end=event_offset+event_limit if event_limit else None
    for e in scoped_events[event_offset:end]:
        item = e.model_dump()
        item["seats_taken"] = count_seats(db, e)
        if user.role == STUDENT:
            reg = one(db, Registration, event_id=e.id, user_id=user.id)
            item = {
                k: item[k]
                for k in (
                    "id",
                    "title",
                    "event_date",
                    "schedule_mode",
                    "description",
                    "event_type",
                    "registration_mode",
                    "team_max_size",
                    "start_at",
                    "end_at",
                    "venue_id",
                    "capacity",
                    "seats_taken",
                    "status",
                )
            }
            item["registration"] = reg.status if reg else None
            item.update(student_certificate(db,e,user))
            item["committee_code"] = db.get(Committee,e.committee_id).code
            item["team"] = db.get(Team, reg.team_id) if reg and reg.team_id else None
            item["team_members"] = [
                {"email":db.get(User,m.user_id).email,"status":m.status}
                for m in rows(db,TeamMember,team_id=reg.team_id)
                if m.status in ("invited","accepted")
            ] if reg and reg.team_id else []
            item["invites"] = [
                team
                for team in rows(db, Team, event_id=e.id)
                if one(
                    db, TeamMember, team_id=team.id, user_id=user.id, status="invited"
                )
            ]
            item["feedback"] = one(db, FeedbackForm, event_id=e.id, published=True)
        else:
            item["feedback"] = one(db, FeedbackForm, event_id=e.id, published=True)
            if user.role in (MEMBER, CONVENOR):
                item["feedback_draft"] = one(db, FeedbackForm, event_id=e.id, published=False)
            item["metrics"] = stats(db,e)
            release = one(db, CertificateRelease, event_id=e.id)
            item["certificate_released"] = bool(release)
            item["certificates_issued"] = len(rows(db, CertificateAward, release_id=release.id)) if release else 0
            item["schedule_conflicts"] = schedule_conflicts(db,user,e) if e.status == "recommended" else []
            item["suggestions"] = rows(db, ScheduleSuggestion, event_id=e.id)
            item["schedule_history"] = [a.details["schedule"] for a in rows(db, AuditLog, event_id=e.id)
                                        if "schedule" in a.details]
            if e.status in ("draft", "submitted", "recommended", "admin_changes_requested", "changes_requested"):
                search = (user.role == ADMIN and e.status == "recommended" and e.start_at > time.time()+1
                          and e.teardown_end_at <= time.time()+730*DAY
                          and e.teardown_end_at-e.setup_start_at <= 14*DAY)
                check = options(db, user, e, limit=None, search=search)
                item["slots"] = check["slots"]
                item["pending_conflict"] = check["pending"]
                item["venue_issues"] = check["issues"]
                item["alternatives"] = check["alternatives"]
            item["attendance"] = [
                dict(email=db.get(User,r.user_id).email, status=r.status, team_id=r.team_id,
                     team=db.get(Team,r.team_id).name if r.team_id else None)
                for r in rows(db,Registration,event_id=e.id)
            ]
            item["history"] = rows(db, EventStatusHistory, event_id=e.id)
            feedback = feedback_records(db,e)
            item["ratings"] = {str(i): sum(f.rating == i for f in feedback) for i in range(1,6)}
            item["reviewers"] = {str(h.changed_by): db.get(User,h.changed_by).email for h in item["history"]}
            item["documents"] = [
                d.model_dump(exclude={"content"})
                for d in rows(db, EventDocument, event_id=e.id)
            ]
            if e.status=="completed":
                item["pending_audits"] = len(rows(db,ModelRun,event_id=e.id,model_name="integrity_audit",decision=None))
            item["expenses"] = rows(db, Expense, event_id=e.id)
            item["budget"] = one(db, Budget, event_id=e.id)
            item["runs"] = [dict(r.model_dump(), result={k:v for k,v in r.result.items()
                              if k not in ("assigned_staff","recommended_staff")})
                            for r in rows(db, ModelRun, event_id=e.id)
                            if r.model_name not in ("workforce","readiness","integrity_audit") and "assigned" not in r.inputs]
            item["audit"] = [a for a in rows(db, AuditLog, event_id=e.id)
                             if a.action not in ("assign","release","workforce","availability")]
            revision = latest(db, e)
            item.update(
                outcomes=revision.outcomes.split(",") if revision else [],
                urgent=bool(revision and revision.urgent and e.status == "recommended"),
                proposal_id=revision.document_id if revision else None,
                attachment_id=revision.attachment_id if revision else None,
                committee_code=db.get(Committee, e.committee_id).code,
                creator=db.get(User, e.created_by).email,
            )
        item["complaints"] = [
            c
            for c in rows(db, Complaint, event_id=e.id)
            if c.user_id == user.id or user.role in (CONVENOR, ADMIN)
        ]
        events.append(item)
    venues = rows(db, Venue, institute_id=user.institute_id)
    bookings = []
    if user.role == ADMIN:
        venue_ids = {v.id for v in venues}
        bookings = [r for r in rows(db, VenueReservation) if r.venue_id in venue_ids]
        for item in events:
            if item["status"] != "recommended":
                continue
            def overlaps(vid, start, end):
                return (vid == item["venue_id"] and start < item["teardown_end_at"]
                        and item["setup_start_at"] < end)
            item["competing"] = [p.id for p in scoped_events if p.status=="recommended"
                                 and p.id!=item["id"] and overlaps(p.venue_id,p.setup_start_at,p.teardown_end_at)]
            item["blocked_by"] = [r.event_id for r in bookings if r.status == "confirmed"
                                  and overlaps(r.venue_id, r.start_at, r.end_at)]
    return dict(
        venue_blocks=[b for b in rows(db, VenueBlock, active=True)
                      if b.venue_id in venue_ids] if user.role == ADMIN else [],
        event_total=len(scoped_events),
        reservations=bookings,
        account=dict(id=user.id,email=user.email,role=user.role),
        outcomes=OUTCOMES,
        calendar=college_events(db,user),
        committees=committee_directory(db,user),
        preferences=settings(db,user) if user.role == STUDENT else None,
        events=events,
        appointments=appointments(db,user),
        notifications=[n for n in rows(db, Notification, user_id=user.id)
                       if (user.role not in (MEMBER, CONVENOR) or
                           db.get(Event,n.event_id).committee_id == user.committee_id)
                       and not any(t in n.message.lower() for t in
                                   ("shift released", "shift cancelled", "assigned to "))],
        venues=[v for v in venues if v.active or user.role == ADMIN],
    )


class Attachment(Input):
    filename: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00-\x1f]+$")
    content: str = Field(max_length=5500000)


def day_bounds(value):
    day = datetime.strptime(value, "%Y-%m-%d").replace(
        tzinfo=timezone(timedelta(hours=5, minutes=30))
    )
    if not 1971 <= day.year <= 2999:
        raise ValueError("Date outside supported range")
    start = int(day.timestamp())
    return start, start + 86400


Day = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class Facilities(Input):
    required_facilities: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                         max_length=80, pattern=r"^[^,]+$")]] = Field(default_factory=list, max_length=30)

    @field_validator("required_facilities")
    @classmethod
    def normalize(cls, values):
        return sorted({v.lower() for v in values})


class Proposal(Facilities):
    event_date: Day | None = None

    @model_validator(mode="after")
    def schedule(self):
        times = (self.start_at, self.end_at, self.setup_start_at, self.teardown_end_at)
        if self.event_date:
            if self.registration_mode == "team" and "team_max_size" not in self.model_fields_set:
                raise ValueError("Specify maximum team size for team registration")
            if any(t is not None for t in times):
                raise ValueError("Choose a date or a timed schedule")
            if any(code.startswith("PSO") for code in self.outcomes):
                raise ValueError("Use Programme Outcomes PO1 to PO12")
            self.start_at, self.end_at = day_bounds(self.event_date)
            self.setup_start_at, self.teardown_end_at = self.start_at, self.end_at
        elif None in times:
            raise ValueError("Choose an event date or provide the complete schedule")
        return self

    outcomes: list[str] = Field(min_length=1, max_length=len(OUTCOMES))
    attachment: Attachment | None = None
    remove_attachment: bool = False

    @field_validator("outcomes")
    @classmethod
    def valid_outcomes(cls, value):
        if not any(code.startswith("PO") for code in value) or len(set(value)) != len(value) or not set(value) <= OUTCOMES.keys():
            raise ValueError("Select distinct outcomes including at least one PO1 to PO12")
        return value

    def event_fields(self):
        fields = self.model_dump(
            exclude={"version", "outcomes", "attachment", "remove_attachment"}
        )
        fields["schedule_mode"] = "whole_day_legacy" if self.event_date else "timed"
        return fields

    title: Text
    description: Text
    event_type: Text
    start_at: Stamp | None = None
    end_at: Stamp | None = None
    setup_start_at: Stamp | None = None
    teardown_end_at: Stamp | None = None
    venue_id: Size
    capacity: Size
    expected_attendance: Size
    budget_limit: Money
    complexity: int = Field(ge=1, le=5)
    accessible: bool
    registration_mode: Literal["individual", "team", "open"] = "open"
    team_max_size: int = Field(default=4,ge=2,le=20)


def options(db, user, p, limit=3, search=False):
    require(p.setup_start_at <= p.start_at < p.end_at <= p.teardown_end_at,
            "Check setup, start, end and teardown times", 422)
    require(p.expected_attendance <= p.capacity, "Expected attendance exceeds capacity", 422)
    now = time.time()
    if search:
        require(p.start_at > now, "Start must be in the future", 422)
        require(p.teardown_end_at <= now + 730 * DAY and p.teardown_end_at-p.setup_start_at <= 14 * DAY,
                "Schedule within two years and limit total occupancy to 14 days", 422)
    rooms = rows(db, Venue, institute_id=user.institute_id, active=True)
    ids = [v.id for v in rooms]
    until = p.teardown_end_at + (7 * DAY if search else 0)

    def intervals(model, condition):
        result = defaultdict(list)
        query = select(model).where(model.venue_id.in_(ids), condition,
                                    model.start_at < until, model.end_at > p.setup_start_at)
        for row in db.exec(query):
            if model is VenueReservation and row.event_id == getattr(p, "id", None):
                continue
            result[row.venue_id].append(row)
        return result

    hours = tuple(SLOT_HOURS.get(user.institute_id, [0, 24]))
    result = allocate(p, rooms, intervals(VenueReservation, VenueReservation.status == "confirmed"),
                      intervals(VenueBlock, VenueBlock.active == True), now, limit, search, hours)
    result["pending"] = bool(db.exec(select(Event.id).where(
        Event.venue_id.in_(ids), Event.venue_id == p.venue_id, Event.status == "recommended",
        Event.id != getattr(p, "id", None), Event.setup_start_at < p.teardown_end_at,
        Event.teardown_end_at > p.setup_start_at)).first())
    result["warnings"] = ([{"code": "pending", "reason": "Competing proposal awaiting approval"}]
                          if result["pending"] else [])
    return result


@router.post("/availability")
def availability(data: Proposal, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR))
    return options(db, user, data, search=True)


class VenueCheck(Facilities):
    setup_start_at: Stamp | None = None
    teardown_end_at: Stamp | None = None
    event_type: Text
    venue_id: Size
    capacity: Size
    start_at: Stamp
    end_at: Stamp
    accessible: bool = False


@router.post("/venues/check")
def quick_check(data: VenueCheck, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR, ADMIN))
    from types import SimpleNamespace
    p = SimpleNamespace(**data.model_dump(), expected_attendance=data.capacity)
    p.setup_start_at = data.setup_start_at or data.start_at
    p.teardown_end_at = data.teardown_end_at or data.end_at
    return options(db,user,p,limit=None,search=True)


def transition(db, e, user, state, note):
    add(
        db,
        EventStatusHistory,
        event_id=e.id,
        old_status=e.status,
        new_status=state,
        changed_by=user.id,
        note=note,
    )
    e.status = state
    e.updated_at = utcnow()
    e.version += 1
    notify(db, e, e.created_by, f"{e.title} · {state} {note}")


@router.post("/events")
def create(data: Proposal, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR))
    check = options(db, user, data, search=True)
    require(not check["issues"], check, 409)
    require(data.start_at > time.time(), "Start must be in the future", 422)
    e = add(
        db,
        Event,
        **data.event_fields(),
        committee_id=user.committee_id,
        academic_year=current_term(db, user).academic_year or db.get(Committee, user.committee_id).academic_year,
        created_by=user.id,
        visibility="institute",
        status="",
        version=0,
    )
    add(db, Budget, event_id=e.id, planned=e.budget_limit)
    transition(db, e, user, "draft", "")
    generate(db, e, user, data)
    from .services.assessments import capture
    capture(db,user,e)
    snapshot = {k: getattr(e, k) for k in (*TIMES, "venue_id", "event_date", "version", "required_facilities")}
    save(db, user, e, "create", availability=check, schedule=snapshot)
    return e


class Revision(Proposal):
    version: int


@router.post("/events/{eid}/revise")
def revise(eid: int, data: Revision, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR)
    if data.event_date and e.event_date == data.event_date:
        for key in TIMES:
            setattr(data, key, getattr(e, key))
    if data.event_date and e.schedule_mode == "timed":
        raise HTTPException(422, "Keep the precise schedule when revising a timed proposal")
    if "required_facilities" not in data.model_fields_set:
        data.required_facilities = e.required_facilities
    reviewing = user.role == CONVENOR and e.status in ("submitted", "admin_changes_requested")
    require(e.created_by == user.id or reviewing)
    require(
        e.version == data.version
        and (reviewing or e.status in ("draft", "rejected", "changes_requested")),
        "Refresh before editing",
        409,
    )
    check = options(db, user, data, search=True)
    require(not check["issues"], check, 409)
    require(data.start_at > time.time(), "Start must be in the future", 422)
    for suggestion in rows(db, ScheduleSuggestion, event_id=e.id, status="pending"):
        matched = all(getattr(suggestion, k) == getattr(data, k) for k in (*TIMES, "venue_id"))
        suggestion.status = "accepted" if matched else "superseded"
    for field, value in data.event_fields().items():
        setattr(e, field, value)
    one(db, Budget, event_id=e.id).planned = e.budget_limit
    transition(
        db,
        e,
        user,
        "submitted" if reviewing else "draft",
        "Edited by convenor" if reviewing else "Proposal revised",
    )
    generate(db, e, user, data)
    from .services.assessments import capture
    capture(db,user,e)
    snapshot = {k: getattr(e, k) for k in (*TIMES, "venue_id", "event_date", "version", "required_facilities")}
    save(db, user, e, "revise", version=e.version, availability=check, schedule=snapshot)
    return e


class Suggestion(Input):
    venue_id: Size
    setup_start_at: Stamp
    start_at: Stamp
    end_at: Stamp
    teardown_end_at: Stamp


class Action(Input):
    suggestion: Suggestion | None = None
    urgent: bool = False
    state: Literal[
        "changes_requested",
        "admin_changes_requested",
        "submitted",
        "recommended",
        "approved",
        "rejected",
        "cancelled",
        "ongoing",
        "completed",
    ]
    version: int
    note: str = Field(default="", max_length=1000)
    acknowledge_overlap: bool = False
    suggested_date: Day | None = None
    suggested_venue: Size | None = None


@router.post("/events/{eid}/state")
def change(eid: int, data: Action, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR, ADMIN)
    e = lock_record(db, Event, eid)
    require(e, "Event unavailable", 404)
    require(e.version == data.version, "Refresh this event", 409)
    target = data.state
    allowed = {
        "changes_requested": (("submitted", "admin_changes_requested"), (CONVENOR,)),
        "admin_changes_requested": (("recommended",), (ADMIN,)),
        "submitted": (("draft",), (MEMBER, CONVENOR)),
        "recommended": (("submitted",), (CONVENOR,)),
        "approved": (("recommended",), (ADMIN,)),
        "rejected": (("recommended",), (ADMIN,)),
        "cancelled": (
            ("draft", "submitted", "changes_requested", "admin_changes_requested", "recommended", "published"),
            (CONVENOR, ADMIN),
        ),
        "ongoing": (("published",), (CONVENOR,)),
        "completed": (("ongoing",), (CONVENOR,)),
    }
    states, roles = allowed[target]
    require(user.role in roles)
    require(e.status in states, "Invalid transition", 409)
    require(
        not data.urgent or target == "recommended",
        "Only convenors can request priority review",
        403,
    )
    revision = latest(db, e)
    if target in ("submitted", "recommended"):
        require(revision, "Save a revised proposal with mapped outcomes first", 409)
        group = db.get(Committee, e.committee_id)
        recipients = (
            roster(db, group, CONVENOR)
            if target == "submitted"
            else rows(
                db, User, role=ADMIN, institute_id=group.institute_id, active=True
            )
        )
        revision.urgent = data.urgent
        for recipient in recipients:
            notify(
                db,
                e,
                recipient.id,
                (
                    "Priority review requested · "
                    if data.urgent
                    else "Review requested · "
                )
                + e.title,
            )
    if target in ("approved", "rejected") and revision:
        for doc_id in (revision.document_id, revision.attachment_id):
            if doc_id:
                db.get(EventDocument, doc_id).status = target
    if target == "submitted":
        require(e.created_by == user.id)
    if target in ("cancelled", "rejected", "changes_requested", "admin_changes_requested"):
        require(data.note.strip(), "Give a reason", 422)
    if data.suggestion:
        require(target == "admin_changes_requested" and not data.suggested_date and not data.suggested_venue,
                "Use one suggestion on a revision request", 422)
        values = data.suggestion.model_dump()
        candidate = e.model_copy(update=dict(values, event_date=None))
        check = options(db, user, candidate, search=True)
        require(not check["issues"], " · ".join(check["issues"]), 409)
        add(db, ScheduleSuggestion, event_id=e.id, event_version=e.version,
            proposed_by=user.id, note=data.note, **values)
    if data.suggested_date or data.suggested_venue:
        require(target == "admin_changes_requested", "Suggestions require a revision request", 422)
        if data.suggested_date:
            try:
                start, end = day_bounds(data.suggested_date)
            except ValueError:
                raise HTTPException(422, "Invalid suggested date")
            require(start > time.time(), "Select a future date", 422)
            data.note += f"\nSuggested date (IST): {data.suggested_date}"
        else:
            start, end = e.setup_start_at, e.teardown_end_at
        if data.suggested_venue:
            venue = db.get(Venue, data.suggested_venue)
            require(venue and venue.institute_id == user.institute_id and venue.active)
            candidate = e.model_copy(update=dict(venue_id=venue.id, setup_start_at=start,
                                             start_at=start, end_at=end, teardown_end_at=end))
            require(not options(db,user,candidate)["issues"], "Suggested venue does not meet requirements or is already reserved",409)
            data.note += f"\nSuggested venue: {venue.name} · {venue.location}"
    if target in ("cancelled", "rejected", "recommended"):
        for suggestion in rows(db, ScheduleSuggestion, event_id=e.id, status="pending"):
            suggestion.status = "superseded"
    if target == "rejected":
        for convener in roster(db, db.get(Committee, e.committee_id), CONVENOR):
            if convener.id != e.created_by:
                notify(db,e,convener.id,f"Institute rejected {e.title} · {data.note}")
    if target == "admin_changes_requested":
        if revision:
            revision.urgent = False
        for convener in roster(db, db.get(Committee, e.committee_id), CONVENOR):
            notify(db,e,convener.id,f"Institute requested revisions · {e.title}: {data.note}")
    if target == "approved":
        lock_record(db, Venue, e.venue_id)
        from .services.assessments import capture
        capture(db,user,e,gate=True)
        require(db.get(Committee,e.committee_id).active, "Reactivate the committee before publishing",409)
        require(e.teardown_end_at <= time.time()+730*DAY and e.teardown_end_at-e.setup_start_at <= 14*DAY,
                "Request a schedule within two years and 14 days total occupancy", 409)
        check = options(db, user, e)
        require(not check["issues"], "Cannot publish. " + ". ".join(check["issues"]), 409)
        require(time.time() < e.start_at, "Event start has passed", 409)
        overlaps = schedule_conflicts(db,user,e)
        require(not overlaps or data.acknowledge_overlap,
                {"message":"Other events overlap; review the institute calendar and acknowledge.",
                 "conflicts":overlaps},409)
        add(
            db,
            VenueReservation,
            event_id=e.id,
            venue_id=e.venue_id,
            start_at=e.setup_start_at,
            end_at=e.teardown_end_at,
            status="confirmed",
            created_by=user.id,
        )
        budget = one(db, Budget, event_id=e.id)
        budget.approved, budget.approver = budget.planned, user.id
        transition(db, e, user, "approved", data.note)
        e.published_at = utcnow()
        target = "published"
    if target == "cancelled":
        reservation = one(db, VenueReservation, event_id=e.id)
        if reservation:
            reservation.status = "cancelled"
        for r in rows(db, Registration, event_id=e.id):
            r.status, r.cancelled_at, r.qr_hash = "cancelled", utcnow(), None
            notify(db, e, r.user_id, f"{e.title} cancelled")
    if target == "ongoing":
        require(time.time() >= e.setup_start_at, "Setup has not started", 409)
    if target == "completed":
        e.completed_at = utcnow()
        for r in rows(db, Registration, event_id=e.id, status="waitlisted"):
            r.status = "expired"
    from .services.assessments import capture
    if target == "ongoing":
        capture(db,user,e,gate=True)
    transition(db, e, user, target, data.note)
    if target in ("submitted","recommended","published"):
        capture(db,user,e,gate=True)
    if target == "published":
        notify_publication(db,e,user.institute_id)
    save(db, user, e, target, urgent=data.urgent, acknowledged_overlap=data.acknowledge_overlap)
    return e


def record(db, user, e, name, inputs, result):
    run = add(
        db,
        ModelRun,
        event_id=e.id,
        created_by=user.id,
        model_name=name,
        model_version="2.0",
        result_source="rule_based",
        inputs=inputs,
        result=result,
    )
    save(db, user, e, name, run_id=run.id)
    return run


Category = Literal["supporting", "approval", "report", "certificate", "financial", "proposal"]


class RepositoryFile(Attachment):
    category: Category = "supporting"


class Upload(Input):
    category: Category | None = None
    kind: Literal["proposal", "receipt", "photo", "approval", "report"]
    filename: Text
    content: str = Field(max_length=5500000)


@router.post("/events/{eid}/documents")
def upload(eid: int, data: Upload, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR, ADMIN)
    try:
        raw = base64.b64decode(data.content, validate=True)
        require(0 < len(raw) <= 4000000, "Use a nonempty image up to 4 MB", 422)
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]) as image:
            require(image.width * image.height <= 12000000, "Image too large", 422)
            image.load()
            buf = io.BytesIO()
            image.convert("RGB").save(buf, format="JPEG", quality=92)
            raw = buf.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422, "Use a valid JPEG or PNG image")
    previous = rows(db, EventDocument, event_id=e.id, kind=data.kind)
    doc = add(
        db,
        EventDocument,
        event_id=e.id,
        kind=data.kind,
        category=data.category,
        filename=data.filename,
        version=len(previous) + 1,
        digest=hashlib.sha256(raw).hexdigest(),
        uploaded_by=user.id,
        status="pending",
        content=raw,
    )
    save(db, user, e, "upload", document=doc.id, digest=doc.digest)
    return {"id": doc.id, "version": doc.version}


@router.post("/events/{eid}/files")
def upload_file(eid: int, data: RepositoryFile, db: DB, user: Actor):
    e = access(db,user,eid,MEMBER,CONVENOR,ADMIN)
    ext,raw = validate_file(data)
    filename=data.filename.replace("\\","/").rsplit("/",1)[-1]
    doc=store_file(db,e,user,"file_"+ext,filename,raw)
    doc.category = data.category
    return save(db,user,e,"upload file",document=doc.id)


@router.get("/events/{eid}/documents/{did}")
def download(eid: int, did: int, db: DB, user: Actor):
    access(db, user, eid, *STAFF)
    doc = one(db, EventDocument, event_id=eid, id=did)
    require(doc, "Document unavailable", 404)
    require(hashlib.sha256(doc.content).hexdigest()==doc.digest,"Document integrity check failed",409)
    media = MEDIA.get(doc.kind) or MEDIA.get(doc.kind.removeprefix("file_"))
    if media:
        return Response(
            doc.content,
            media_type=media,
            headers={"Content-Disposition": "attachment"},
        )
    return Response(doc.content, media_type="image/jpeg")


@router.get("/events/{eid}/documents/{did}/preview")
def preview(eid: int, did: int, db: DB, user: Actor):
    from io import BytesIO
    from docx import Document
    from pypdf import PdfReader

    access(db, user, eid, *STAFF)
    doc = one(db, EventDocument, event_id=eid, id=did)
    require(doc, "Document unavailable", 404)
    require(hashlib.sha256(doc.content).hexdigest()==doc.digest,"Document integrity check failed",409)
    kind = doc.kind.removeprefix("file_")
    require(kind in MEDIA, "Use the image preview", 422)
    stream = BytesIO(doc.content)
    try:
        if kind == "pdf":
            pdf = PdfReader(stream)
            lines = [page.extract_text() for page in pdf.pages[:5]]
        else:
            word = Document(stream)
            lines = [p.text for p in word.paragraphs]
            lines.extend(" | ".join(cell.text for cell in row.cells)
                         for table in word.tables for row in table.rows)
        return {"text": "\n".join(lines).strip()[:20000]}
    except Exception:
        raise HTTPException(422, "Preview unavailable. Download the original.")


class Cost(Input):
    amount: int = Field(gt=0, le=10**12)
    category: Text
    vendor: Text
    receipt_id: Size


@router.post("/events/{eid}/expenses")
def expense(eid: int, data: Cost, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR)
    require(
        one(db, EventDocument, event_id=eid, id=data.receipt_id, kind="receipt"),
        "Receipt required",
        422,
    )
    require(
        not one(db, Expense, receipt_id=data.receipt_id), "Receipt already used", 409
    )
    require(
        one(db, Budget, event_id=eid).approved is not None and e.status != "cancelled",
        "No approved budget",
        409,
    )
    cost = add(db, Expense, event_id=eid, **data.model_dump(), status="pending")
    return save(db, user, e, "expense", expense=cost.id)


class Review(Input):
    decision: Literal["approved", "rejected"]


@router.post("/events/{eid}/review/{kind}/{rid}")
def review(
    eid: int,
    kind: Literal["document", "expense", "run"],
    rid: int,
    data: Review,
    db: DB,
    user: Actor,
):
    e = access(db, user, eid, ADMIN)
    cls = {"document": EventDocument, "expense": Expense, "run": ModelRun}[kind]
    item = one(db, cls, event_id=e.id, id=rid)
    require(item, "Record missing", 404)
    if kind == "document":
        require(item.kind not in MEDIA, "Review the complete proposal instead", 409)
    if kind == "run":
        require(
            not item.decision and item.created_by != user.id,
            "Independent review required",
            409,
        )
        require(item.model_name not in ("readiness","integrity_audit"), "Use the assessment workflow", 409)
        item.reviewer, item.decision = user.id, data.decision
    else:
        require(item.status == "pending", "Already reviewed", 409)
        if kind == "expense":
            if data.decision == "approved":
                total = sum(
                    x.amount for x in rows(db, Expense, event_id=eid, status="approved")
                )
                require(
                    total + item.amount <= one(db, Budget, event_id=eid).approved,
                    "Over budget",
                    409,
                )
                require(
                    one(db,EventDocument,id=item.receipt_id,event_id=eid,kind="receipt",status="approved")
                    and len(rows(db,Expense,receipt_id=item.receipt_id))==1,
                    "Approve receipt first",
                    409,
                )
            item.approver = user.id
        item.status = data.decision
    return save(db, user, e, "review", kind=kind, id=rid, decision=data.decision)


def entries(db, e):
    ids = {r.id for r in rows(db, Registration, event_id=e.id)}
    return [
        s.id for s in rows(db, CheckIn, duplicate=False) if s.registration_id in ids
    ]


@router.post("/events/{eid}/integrity")
def integrity(eid: int, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR, ADMIN)
    require(
        e.status not in ("completed", "cancelled", "rejected"), "Planning closed", 409
    )
    check = options(db, user, e)
    budget = one(db, Budget, event_id=e.id)
    spent = sum(
        x.amount for x in rows(db, Expense, event_id=e.id) if x.status != "rejected"
    )
    revision = latest(db, e)
    docs = (
        [db.get(EventDocument, revision.document_id)]
        if revision
        else rows(db, EventDocument, event_id=e.id, kind="proposal", status="approved")
    )
    prior = [
        p
        for p in rows(db, Event, committee_id=e.committee_id, status="completed")
        if p.id != eid
    ]
    history = {str(p.id): len(entries(db, p)) / p.expected_attendance for p in prior}
    seats = count_seats(db, e)
    waiting = len(rows(db, Registration, event_id=e.id, status="waitlisted"))
    room = db.get(Venue, e.venue_id)
    inputs = dict(
        availability=check,
        reserved=bool(one(db, VenueReservation, event_id=e.id, status="confirmed")),
        capacity=e.capacity,
        room_capacity=room.capacity,
        expected=e.expected_attendance,
        approved=budget.approved,
        planned=budget.planned,
        committed=spent,
        proposals=[d.id for d in docs],
        registered=seats,
        waiting=waiting,
        history=history,
    )
    factors = {}

    def factor(name, weight, ratio, fix):
        score = round(weight * min(1, ratio), 2)
        factors[name] = dict(
            points=score, maximum=weight, fix=fix if score < weight else ""
        )

    factor(
        "venue",
        30,
        0 if check["issues"] else 1 if inputs["reserved"] else 0.5,
        "Resolve conflicts and secure a reservation through approval",
    )
    factor(
        "capacity",
        15,
        min(room.capacity, e.capacity) / max(e.expected_attendance, seats + waiting),
        "Arrange a larger venue or another session",
    )
    factor(
        "budget",
        25,
        budget.approved is not None and spent <= budget.approved,
        "Obtain approval and reconcile costs",
    )
    factor("documents", 10, bool(docs), "Upload a proposal for review")
    factor(
        "demand", 10, seats / e.expected_attendance, "Publish and invite participants"
    )
    factor(
        "history",
        10,
        sum(history.values()) / len(history) if history else 0.5,
        "Review past attendance"
        if history
        else "No previous events · neutral starting value",
    )
    result = dict(
        score=round(sum(f["points"] for f in factors.values()), 2), factors=factors
    )
    return record(db, user, e, "integrity", inputs, result)


@router.post("/events/{eid}/report")
def report(eid: int, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR)
    require(e.status == "completed", "Complete the event first", 409)
    regs = rows(db, Registration, event_id=e.id)
    checks = entries(db, e)
    budget = one(db, Budget, event_id=e.id)
    costs = rows(db, Expense, event_id=e.id)
    complaints = rows(db, Complaint, event_id=e.id)
    docs = rows(db, EventDocument, event_id=e.id)
    form = one(db, FeedbackForm, event_id=e.id)
    ratings = rows(db, FeedbackResponse, form_id=form.id) if form else []
    runs = [r for r in rows(db, ModelRun, event_id=e.id)
            if r.model_name not in ("report", "workforce") and "assigned" not in r.inputs]
    sources = dict(
        registrations=[r.id for r in regs],
        checkins=checks,
        budget=budget.id,
        expenses=[c.id for c in costs],
        complaints=[c.id for c in complaints],
        documents=[
            dict(
                id=d.id,
                sha256=d.digest,
                version=d.version,
                kind=d.kind,
                status=d.status,
            )
            for d in docs
        ],
        feedback=[f.id for f in ratings],
        predictions=[r.id for r in runs],
    )
    result = dict(
        event=e.public_id,
        title=e.title,
        calculated_utc=utcnow().isoformat() + "Z",
        registrations=count_seats(db, e),
        cancelled=sum(r.status == "cancelled" for r in regs),
        attendance=len(checks),
        expected=e.expected_attendance,
        variance=len(checks) - e.expected_attendance,
        approved_budget=budget.approved,
        spent=sum(c.amount for c in costs if c.status == "approved"),
        pending=sum(c.amount for c in costs if c.status == "pending"),
        complaints=len(complaints),
        unresolved=sum(c.status == "open" for c in complaints),
        responses=len(ratings),
        average_rating=round(sum(f.rating for f in ratings) / len(ratings), 2)
        if ratings
        else None,
        last_integrity=next(
            (r.result["score"] for r in reversed(runs) if r.model_name == "integrity"),
            None,
        ),
    )
    from .services.integrity import evidence, integrity, fingerprint
    source = evidence(db,e)
    result["reconciliation"] = integrity(source)
    for name in ("readiness", "integrity_audit"):
        run = next((r for r in reversed(runs) if r.model_name==name),None)
        if run:
            result[name] = dict(id=run.id, ruleset=run.result["ruleset"], coverage=run.result["coverage"],
                                decision=run.decision, version=run.inputs["version"])
            if name=="integrity_audit":
                result[name]["stale"] = run.result["fingerprint"]!=fingerprint(source)
    return record(db, user, e, "report", sources, result)
