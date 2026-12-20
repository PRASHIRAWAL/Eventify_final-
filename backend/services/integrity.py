from hashlib import sha256
from typing import Literal
from fastapi import APIRouter
from sqlmodel import select

from ..auth import Actor, DB, ADMIN, MEMBER, CONVENOR, require
from ..deps import access, rows, one, save
from ..models import (Registration, CheckIn, EventDocument, FeedbackForm, FeedbackResponse,
                      ModelRun, Expense, Budget, Complaint, AuditLog, VenueReservation, EventStatusHistory)
from ..proposal_generator import latest, OUTCOMES
from ..engines.integrity import integrity
from ..engines.assessment import fingerprint
from .assessments import STAFF, Version, history, snapshot

router = APIRouter()
NAME = "integrity_audit"


def evidence(db, event):
    eid = event.id
    def fields(obj, names):
        return obj.model_dump(mode="json", include=set(("id created_at "+names).split()))
    def linked(cls, names):
        return [fields(row,names) for row in rows(db,cls,event_id=eid)]
    registrations = linked(Registration,"status user_id")
    scans = db.exec(select(CheckIn).join(Registration).where(Registration.event_id==eid).order_by(CheckIn.id)).all()
    docs = [dict(fields(d,"status version digest kind uploaded_by category"), actual=sha256(d.content).hexdigest())
            for d in rows(db,EventDocument,event_id=eid)]
    costs = linked(Expense,"amount receipt_id status approver category")
    for cost in costs:
        cost["uses"] = len(rows(db, Expense, receipt_id=cost["receipt_id"]))
    form = one(db,FeedbackForm,event_id=eid)
    feedback = [dict(fields(f,"user_id rating form_id"), comment_sha=fingerprint(f.comment))
                for f in rows(db,FeedbackResponse,form_id=form.id)] if form else []
    complaints = [dict(fields(c,"status reviewer resolved_at"), text_sha=fingerprint([c.message,c.response]))
                  for c in rows(db,Complaint,event_id=eid)]
    rev = latest(db,event)
    codes = rev.outcomes.split(",") if rev else []
    bookings = linked(VenueReservation,"status venue_id start_at end_at")
    matching = [b for b in bookings if b["status"]=="confirmed" and b["venue_id"]==event.venue_id
                and b["start_at"]==event.setup_start_at and b["end_at"]==event.teardown_end_at]
    budget = one(db,Budget,event_id=eid)
    actions = [fields(a,"actor_id action result") for a in rows(db,AuditLog,event_id=eid)
               if a.action in ("create","revise","submitted","recommended","published","ongoing","completed","expense","checkin")]
    return dict(stage="completed",event_id=eid,version=event.version,revision_id=rev.id if rev else None,
                proposal_id=rev.document_id if rev else None,attachment_id=rev.attachment_id if rev else None,
                codes=codes,po_valid=any(k.startswith("PO") for k in codes) and set(codes)<=set(OUTCOMES),
                registrations=registrations, scans=[fields(c,"registration_id duplicate kind scanned_by") for c in scans],
                documents=docs, expenses=costs,budget=fields(budget,"planned approved approver") if budget else {},
                form=fields(form,"published") if form else None,feedback=feedback,complaints=complaints,
                history=linked(EventStatusHistory,"old_status new_status changed_by"),actions=actions,
                bookings=bookings,booking_matches=len(matching)==1,capacity=event.capacity,
                expected=event.expected_attendance,completed_at=str(event.completed_at or ""),
                event=fields(event,"start_at end_at setup_start_at teardown_end_at venue_id status event_type version"))


def completed(db,user,eid,roles):
    event = access(db,user,eid,*roles)
    require(event.status=="completed","Complete the event first",409)
    return event


@router.post("/events/{eid}/integrity-audit")
def generate(eid:int,data:Version,db:DB,user:Actor):
    event = completed(db,user,eid,(MEMBER,CONVENOR))
    require(event.version==data.version,"Refresh this event",409)
    source = evidence(db,event)
    run = snapshot(db,user,event,NAME,source,integrity(source))
    save(db,user,event,NAME,run_id=run.id)
    return dict(id=run.id, **run.result)


@router.get("/events/{eid}/integrity-audit")
def audits(eid:int,db:DB,user:Actor):
    event = completed(db,user,eid,STAFF)
    return history(db,eid,NAME,evidence(db,event))


@router.get("/events/{eid}/integrity-audit/{rid}")
def detail(eid:int,rid:int,db:DB,user:Actor):
    event = completed(db,user,eid,STAFF)
    run = one(db,ModelRun,event_id=eid,id=rid,model_name=NAME)
    require(run,"Assessment unavailable",404)
    return dict(run.model_dump(), stale=run.result["fingerprint"]!=fingerprint(evidence(db,event)))


class Decision(Version):
    decision: Literal["approved","rejected"]
    fingerprint: str


@router.post("/events/{eid}/integrity-audit/{rid}/review")
def review(eid:int,rid:int,data:Decision,db:DB,user:Actor):
    event = completed(db,user,eid,(ADMIN,))
    run = one(db,ModelRun,event_id=eid,id=rid,model_name=NAME)
    require(run,"Assessment unavailable",404)
    require(not run.decision and run.created_by!=user.id,"Independent review required",409)
    require(event.version==data.version and run.model_version=="1" and
            data.fingerprint==run.result["fingerprint"]==fingerprint(evidence(db,event)),
            "Evidence changed. Request a new assessment.",409)
    run.reviewer,run.decision = user.id,data.decision
    return save(db,user,event,"integrity review",run_id=rid,decision=data.decision)
