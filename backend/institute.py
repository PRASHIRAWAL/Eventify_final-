"""Institute-scoped directory and venue maintenance."""
from .timestamps import utcnow
from datetime import date, datetime
import time
from .allocation import requirements, overlaps, DAY
from typing import Annotated
from fastapi import APIRouter
from pydantic import Field, StringConstraints, model_validator

from .appointments import Appointment, assign_term
from .auth import Actor, ADMIN, CONVENOR, DB, MEMBER, require, current_term
from .committee import Input, Room, Stamp
from .deps import log_admin
from .deps import add, rows, lock_record
from .models import Committee, CommitteeTerm, Event, User, Venue, VenueBlock, VenueReservation

router = APIRouter()
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def scoped(db, user, model, key):
    require(user.role == ADMIN)
    item = db.get(model, key)
    require(item and item.institute_id == user.institute_id, "Record unavailable", 404)
    return item


class CommitteeInfo(Input):
    name: Label
    code: Label
    description: str = Field(default="", max_length=2000)
    category: Label
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    active: bool
    faculty_id: int | None = None
    starts: date | None = None
    ends: date | None = None
    replace: bool = False

    @model_validator(mode="after")
    def check_term(self):
        a, b = map(int, self.academic_year.split("-"))
        if b != a + 1:
            raise ValueError("Select consecutive academic years")
        if self.faculty_id and not (self.active and self.starts and self.ends):
            raise ValueError("Select an active committee and both appointment dates")
        return self


def store_committee(db, user, data, group=None):
    require(user.role == ADMIN)
    require(not any(c.code.casefold() == data.code.casefold() and (not group or c.id != group.id)
                    for c in rows(db, Committee)), "Committee code already in use", 409)
    fields = data.model_dump(include={"code","name","description","category","academic_year","active"})
    if not group:
        group = add(db, Committee, institute_id=user.institute_id, **fields)
    else:
        if not data.active:
            require(not any(e.status in ("published", "ongoing") for e in rows(db, Event, committee_id=group.id)),
                    "Complete or cancel published events before deactivating this committee.", 409)
        for key, value in fields.items():
            setattr(group, key, value)
        db.flush()
    if data.faculty_id:
        faculty = scoped(db, user, User, data.faculty_id)
        require(faculty.role == CONVENOR, "Select a faculty convener", 422)
        assign_term(Appointment(user_id=faculty.id, committee_id=group.id, academic_year=data.academic_year,
                                starts=data.starts, ends=data.ends, replace=data.replace), db, user)
    log_admin(db,user,"committee saved",group.id)
    db.commit()
    return group


@router.post("/committees")
def create(data: CommitteeInfo, db: DB, user: Actor):
    return store_committee(db, user, data)


@router.post("/committees/{cid}")
def update(cid: int, data: CommitteeInfo, db: DB, user: Actor):
    return store_committee(db, user, data, scoped(db, user, Committee, cid))


@router.get("/committees/{cid}/members")
def members(cid: int, db: DB, user: Actor):
    group = scoped(db, user, Committee, cid)
    result = []
    for term in rows(db, CommitteeTerm, committee_id=cid, role=MEMBER):
        person = scoped(db, user, User, term.user_id)
        active = group.active and person.active and term == current_term(db, person)
        result.append(dict(id=term.id, email=person.email, name=person.full_name, contact=person.contact,
                           department=person.department, designation=term.designation or person.designation,
                           active=active, invited=not person.active))
    return result


class Post(Input):
    designation: Label


@router.post("/committees/{cid}/members/{tid}")
def change_post(cid: int, tid: int, data: Post, db: DB, user: Actor):
    scoped(db, user, Committee, cid)
    term = db.get(CommitteeTerm, tid)
    require(term and term.committee_id == cid and term.role == MEMBER)
    person = scoped(db, user, User, term.user_id)
    require(term == current_term(db, person), "Only current posts may be edited", 409)
    term.designation = data.designation
    log_admin(db,user,"designation updated",tid)
    db.commit()
    return {"ok": True}


class VenueUpdate(Room):
    active: bool


@router.post("/venues/{vid}")
def update_venue(vid: int, data: VenueUpdate, db: DB, user: Actor):
    venue = scoped(db, user, Venue, vid)
    for booking in rows(db, VenueReservation, venue_id=vid, status="confirmed"):
        event = db.get(Event, booking.event_id)
        if event.status in ("published", "ongoing"):
            # Deactivation only closes new bookings. Existing reservations remain in force.
            require(not requirements(data.model_copy(update={"active": True}), event),
                    "These changes would invalidate a published event's requirements.", 409)
    for key, value in data.model_dump().items():
        setattr(venue, key, value)
    log_admin(db,user,"venue updated",vid)
    db.commit()
    return venue

class BlockRequest(Input):
    start_at: Stamp
    end_at: Stamp
    reason: Label


@router.post("/venues/{vid}/blocks")
def block_venue(vid: int, data: BlockRequest, db: DB, user: Actor):
    scoped(db, user, Venue, vid)
    lock_record(db, Venue, vid)
    start, end = data.start_at, data.end_at
    require(start < end and time.time() < end <= time.time()+730*DAY,
            "Choose an ordered interval ending within the next two years", 422)
    for booking in rows(db, VenueReservation, venue_id=vid, status="confirmed"):
        if overlaps(booking, start, end):
            event = db.get(Event, booking.event_id)
            require(False, f"Conflicts with confirmed booking #{event.id} {event.title}", 409)
    require(not any(overlaps(b, start, end) for b in rows(db, VenueBlock, venue_id=vid, active=True)),
            "Maintenance already scheduled in this interval", 409)
    block = add(db, VenueBlock, venue_id=vid, created_by=user.id, **data.model_dump())
    log_admin(db,user,"maintenance blocked",block.id)
    db.commit()
    return block


@router.post("/venues/{vid}/blocks/{bid}/release")
def release_block(vid: int, bid: int, db: DB, user: Actor):
    scoped(db, user, Venue, vid)
    block = db.get(VenueBlock, bid)
    require(block and block.venue_id == vid, "Block unavailable", 404)
    require(block.active, "Already released", 409)
    block.active = False
    block.updated_at = utcnow()
    log_admin(db,user,"maintenance released",bid)
    db.commit()
    return {"ok": True}
