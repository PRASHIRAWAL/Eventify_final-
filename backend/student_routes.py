import base64
from .timestamps import utcnow
from datetime import datetime
import io
import secrets
import time

import qrcode
from fastapi import APIRouter
from pydantic import Field
from .committee import Input, Text
from .product import award_if_eligible
from .auth import DB, Actor, require, digest, STUDENT, MEMBER, CONVENOR, ADMIN
from .deps import add, access, save, notify, one, rows, count_seats, lock_record
from .models import (
    Team,
    TeamMember,
    User,
    Registration,
    CheckIn,
    Complaint,
    FeedbackForm,
    FeedbackResponse,
)

students = APIRouter(prefix="/events/{eid}")


@students.post("/register")
def register(eid: int, db: DB, user: Actor):
    e = access(db, user, eid, STUDENT)
    e = lock_record(db, type(e), eid)
    require(
        e.status == "published" and time.time() < e.start_at, "Registration closed", 409
    )
    r = one(db, Registration, event_id=e.id, user_id=user.id)
    require(not r or r.status == "cancelled", "Already registered", 409)
    state = "confirmed" if count_seats(db, e) < e.capacity else "waitlisted"
    if r:
        r.created_at, r.status, r.cancelled_at = utcnow(), state, None
    else:
        r = add(db, Registration, event_id=e.id, user_id=user.id, status=state)
    notify(db, e, user.id, f"{e.title} · {state}")
    save(db, user, e, "register", status=state)
    return {"status": state}


@students.post("/cancel")
def cancel(eid: int, db: DB, user: Actor):
    e = access(db, user, eid, STUDENT)
    e = lock_record(db, type(e), eid)
    r = one(db, Registration, event_id=e.id, user_id=user.id)
    require(
        e.status == "published" and time.time() < e.start_at and r and r.status in ("confirmed", "waitlisted"),
        "Cannot cancel",
        409,
    )
    if r.status == "confirmed":
        queue = rows(db, Registration, event_id=e.id, status="waitlisted")
        if queue:
            first = min(queue, key=lambda item: (item.created_at, item.id))
            first.status = "confirmed"
            notify(db, e, first.user_id, f"Seat confirmed for {e.title}")
    if r.team_id:
        team = db.get(Team, r.team_id)
        if team.captain_id == user.id:
            for membership in rows(db, TeamMember, team_id=team.id):
                membership.status = "disbanded"
                notify(db, e, membership.user_id, f"{team.name} disbanded")
            for member in rows(db, Registration, team_id=team.id):
                member.team_id = None
        else:
            one(db, TeamMember, user_id=user.id, team_id=team.id).status = "left"
            r.team_id = None
    for membership in rows(db,TeamMember,user_id=user.id,status="invited"):
        if db.get(Team,membership.team_id).event_id==eid:
            membership.status="declined"
    r.status, r.qr_hash, r.cancelled_at = "cancelled", None, utcnow()
    return save(db, user, e, "cancel registration")


@students.post("/ticket")
def ticket(eid: int, db: DB, user: Actor):
    e = access(db, user, eid, STUDENT)
    r = one(db, Registration, event_id=e.id, user_id=user.id, status="confirmed")
    require(r and e.status in ("published", "ongoing"), "No active ticket", 409)
    if e.registration_mode == "team":
        require(r.team_id and len(rows(db,TeamMember,team_id=r.team_id,status="accepted")) >= 2,
                "Join a team of at least two to issue a ticket",409)
    token = secrets.token_urlsafe(32)
    r.qr_hash = digest(token)
    out = io.BytesIO()
    qrcode.make(token).save(out, format="PNG")
    save(db, user, e, "issue QR")
    return {"code": token, "png": base64.b64encode(out.getvalue()).decode()}


class Scan(Input):
    code: Text
    device: Text = "browser"


@students.post("/scan")
def scan(eid: int, data: Scan, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR)
    require(e.status == "ongoing", "Start the event before scanning", 409)
    r = one(db, Registration, event_id=e.id, qr_hash=digest(data.code))
    require(r and r.status in ("confirmed", "checked_in"), "Invalid ticket", 404)
    duplicate = r.status == "checked_in"
    if e.registration_mode=="team" and not duplicate:
        require(r.team_id and len(rows(db,TeamMember,team_id=r.team_id,status="accepted"))>=2,
                "Ticket holder is not on a complete team",409)
    add(
        db,
        CheckIn,
        registration_id=r.id,
        scanned_by=user.id,
        device=data.device,
        kind="entry",
        duplicate=duplicate,
    )
    r.status = "checked_in"
    save(db, user, e, "scan", duplicate=duplicate, registration_id=r.id)
    require(not duplicate, "Already checked in", 409)
    return {"status": "checked_in"}


class Question(Input):
    question: Text
    published: bool = True


@students.post("/form")
def publish(eid: int, data: Question, db: DB, user: Actor):
    e = access(db, user, eid, MEMBER, CONVENOR)
    require(e.status in ("published","ongoing","completed"), "Publish the event before publishing feedback",409)
    form = one(db, FeedbackForm, event_id=e.id)
    require(not form or not form.published, "Feedback form already published", 409)
    if form:
        form.question = data.question
        form.published = data.published
    else:
        add(db, FeedbackForm, event_id=e.id, question=data.question, published=data.published)
    return save(db, user, e, "publish feedback" if data.published else "save feedback draft")


class Feedback(Input):
    rating: int = Field(ge=1, le=5)
    comment: Text
    consent: bool


@students.post("/feedback")
def respond(eid: int, data: Feedback, db: DB, user: Actor):
    e = access(db, user, eid, STUDENT)
    form = one(db, FeedbackForm, event_id=e.id, published=True)
    require(
        form
        and data.consent
        and one(db, Registration, user_id=user.id, event_id=e.id, status="checked_in")
    )
    require(not one(db,FeedbackResponse,form_id=form.id,user_id=user.id),"Feedback already submitted",409)
    add(
        db,
        FeedbackResponse,
        form_id=form.id,
        user_id=user.id,
        rating=data.rating,
        comment=data.comment,
    )
    award_if_eligible(db,e,user.id)
    return save(db, user, e, "feedback")


class Message(Input):
    message: Text


@students.post("/complaints")
def complain(eid: int, data: Message, db: DB, user: Actor):
    e = access(db, user, eid, STUDENT)
    add(
        db,
        Complaint,
        user_id=user.id,
        event_id=e.id,
        message=data.message,
        status="open",
    )
    return save(db, user, e, "complaint")


@students.post("/complaints/{cid}")
def resolve(eid: int, cid: int, data: Message, db: DB, user: Actor):
    e = access(db, user, eid, CONVENOR, ADMIN)
    c = one(db, Complaint, id=cid, event_id=e.id, status="open")
    require(c, "Open complaint missing", 404)
    c.reviewer, c.status, c.response, c.resolved_at = (
        user.id,
        "resolved",
        data.message,
        utcnow(),
    )
    return save(db, user, e, "resolve", complaint=cid)


class ScanPhoto(Input):
    content: str = Field(max_length=5500000)


@students.post("/scan-photo")
def scan_photo(eid: int, data: ScanPhoto, db: DB, user: Actor):
    from PIL import Image
    from fastapi import HTTPException
    try:
        import zxingcpp
    except ImportError:
        raise HTTPException(503,"Photo decoder unavailable. Enter the ticket code manually.")

    access(db, user, eid, MEMBER, CONVENOR)
    try:
        with Image.open(
            io.BytesIO(base64.b64decode(data.content, validate=True)),
            formats=["PNG", "JPEG"],
        ) as img:
            require(img.width * img.height <= 16000000, "Photo too large", 422)
            result = zxingcpp.read_barcode(
                img.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode
            )
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(422, "Invalid photo")
    require(result and len(result.text) == 43, "No valid ticket QR detected", 422)
    return scan(eid, Scan(code=result.text, device="photo"), db, user)


class TeamName(Input):
    name: Text


def team_registration(db, user, eid):
    e = access(db, user, eid, STUDENT)
    e = lock_record(db, type(e), eid)
    r = one(db, Registration, event_id=eid, user_id=user.id, status="confirmed")
    require(e.status == "published" and time.time()<e.start_at and r, "A confirmed seat is required before registration closes", 409)
    require(e.registration_mode != "individual","This is an individual event",409)
    return e, r


@students.post("/teams")
def create_team(eid: int, data: TeamName, db: DB, user: Actor):
    e, r = team_registration(db, user, eid)
    require(not r.team_id, "Already on a team", 409)
    team = add(db, Team, event_id=eid, name=data.name, captain_id=user.id)
    r.team_id = team.id
    add(db, TeamMember, team_id=team.id, user_id=user.id, status="accepted")
    save(db, user, e, "create team", team_id=team.id)
    return team


class Invitation(Input):
    email: Text


@students.post("/teams/{tid}/invite")
def invite(eid: int, tid: int, data: Invitation, db: DB, user: Actor):
    e, r = team_registration(db, user, eid)
    team = one(db, Team, id=tid, event_id=eid, captain_id=user.id)
    require(team and r.team_id == tid)
    require(len([m for m in rows(db,TeamMember,team_id=tid) if m.status in ("accepted","invited")])<e.team_max_size,
            "Team is full",409)
    peer = one(
        db,
        User,
        email=data.email.lower(),
        institute_id=user.institute_id,
        role=STUDENT,
        active=True,
    )
    require(
        peer
        and one(
            db,
            Registration,
            event_id=eid,
            user_id=peer.id,
            status="confirmed",
            team_id=None,
        ),
        "No eligible participant",
        409,
    )
    membership = one(db, TeamMember, team_id=tid, user_id=peer.id)
    if membership:
        require(membership.status in ("left","declined"), "Already invited", 409)
        membership.status = "invited"
    else:
        add(db, TeamMember, team_id=tid, user_id=peer.id, status="invited")
    notify(db, e, peer.id, f"Invitation to {team.name} for {e.title}")
    return save(db, user, e, "invite", team_id=tid)


@students.post("/teams/{tid}/join")
def join(eid: int, tid: int, db: DB, user: Actor):
    e, r = team_registration(db, user, eid)
    team = one(db, Team, id=tid, event_id=eid)
    membership = one(db, TeamMember, team_id=tid, user_id=user.id, status="invited")
    require(team and membership and not r.team_id)
    require(len(rows(db,TeamMember,team_id=tid,status="accepted"))<e.team_max_size,"Team is full",409)
    membership.status = "accepted"
    for other in rows(db,TeamMember,user_id=user.id,status="invited"):
        if db.get(Team,other.team_id).event_id==eid:
            other.status="declined"
    r.team_id = tid
    notify(db, e, team.captain_id, f"Student #{user.id} joined {team.name}")
    return save(db, user, e, "join", team_id=tid)
