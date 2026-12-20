"""Institute-managed, inclusive appointment dates evaluated in IST."""
from .timestamps import utcnow
from datetime import date, datetime, timedelta
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .auth import ADMIN, CONVENOR, MEMBER, Actor, DB, require, today_ist
from .deps import log_admin
from .deps import add, rows
from .models import Committee, CommitteeTerm, User

router = APIRouter()


def appointments(db, user):
    if user.role != ADMIN:
        return None
    people = [u for u in rows(db, User, institute_id=user.institute_id)
              if u.role in (CONVENOR, MEMBER)]
    ids = {u.id for u in people}
    groups = {g.id for g in rows(db, Committee, institute_id=user.institute_id)}
    return dict(today=today_ist(), people=[dict(id=u.id, email=u.email, role=u.role,
                active=u.active) for u in people],
                terms=[t for t in rows(db, CommitteeTerm) if t.user_id in ids and t.committee_id in groups])


class Appointment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: int
    committee_id: int
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    starts: date
    ends: date
    designation: str = Field(default="", max_length=100)
    replace: bool = False


def close_term(term, boundary, admin):
    if term.starts and term.starts >= boundary:
        term.superseded = True
    else:
        term.ends = (date.fromisoformat(boundary) - timedelta(days=1)).isoformat()
    term.changed_at = utcnow()
    term.changed_by = admin.id


@router.post("/appointments")
def appoint(data: Appointment, db: DB, user: Actor):
    term = assign_term(data, db, user)
    log_admin(db,user,"appointment created",term.id)
    db.commit()
    return {"id": term.id}


def assign_term(data, db, user):
    require(user.role == ADMIN)
    person = db.get(User, data.user_id)
    group = db.get(Committee, data.committee_id)
    require(person and group and group.active and person.role in (MEMBER, CONVENOR)
            and person.institute_id == group.institute_id == user.institute_id)
    first, last = map(int, data.academic_year.split("-"))
    require(last == first + 1 and data.starts.year in (first, last) and data.ends.year <= last
            and 0 <= (data.ends - data.starts).days <= 365 and data.ends.isoformat() >= today_ist(),
            "Check the academic year and inclusive appointment dates (maximum 366 days).", 422)
    start, end = data.starts.isoformat(), data.ends.isoformat()
    for previous in rows(db, CommitteeTerm, superseded=False):
        same_seat = (person.role == previous.role == CONVENOR and previous.committee_id == group.id)
        if previous.user_id != person.id and not same_seat:
            continue
        if (previous.starts and previous.starts > end) or (previous.ends and previous.ends < start):
            continue
        require(data.replace, "Overlapping appointment. Review the affected terms and confirm replacement.", 409)
        require(not previous.ends or previous.ends >= today_ist(), "Historical terms are locked", 409)
        close_term(previous, start, user)
    term = add(db, CommitteeTerm, user_id=person.id, committee_id=group.id, role=person.role,
               academic_year=data.academic_year, starts=start, ends=end, appointed_by=user.id,
               designation=data.designation.strip() or None)
    return term


@router.post("/appointments/{tid}/end")
def end_term(tid: int, db: DB, user: Actor):
    require(user.role == ADMIN)
    term = db.get(CommitteeTerm, tid)
    require(term and db.get(Committee, term.committee_id).institute_id == user.institute_id)
    require(not term.superseded and (not term.ends or term.ends >= today_ist()), "Term already closed", 409)
    close_term(term, today_ist(), user)
    log_admin(db,user,"appointment ended",tid)
    db.commit()
    return {"ok": True}
