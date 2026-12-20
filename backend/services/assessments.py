from datetime import datetime, timezone
from hashlib import sha256
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from ..auth import Actor, DB, ADMIN, MEMBER, CONVENOR, require, roster
from ..committee import Proposal, options
from ..deps import access, add, rows, one, save
from ..engines.assessment import fingerprint, readiness
from ..models import (Budget, Committee, EventDocument, EventStatusHistory, ModelRun,
                      Venue, VenueReservation)
from ..proposal_generator import latest, OUTCOMES

router = APIRouter()
STAFF = (MEMBER, CONVENOR, ADMIN)


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(gt=0)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def evaluate(db, actor, event, stage=None):
    import time
    preview = stage == "preview"
    eid = None if preview else event.id
    stage = stage or ("execution" if event.status in ("published","ongoing","completed") else event.status)
    cid = actor.committee_id if preview else event.committee_id
    group = db.get(Committee, cid)
    revision = None if preview else latest(db, event)
    codes = event.outcomes if preview else revision.outcomes.split(",") if revision else []
    documents = []
    if revision:
        for did in (revision.document_id, revision.attachment_id):
            if did is not None:
                doc = db.get(EventDocument, did)
                if not doc or doc.event_id != eid:
                    documents.append({"id":did,"valid":False})
                else:
                    digest = sha256(doc.content).hexdigest()
                    documents.append(dict(id=did, digest=digest, version=doc.version,
                                          valid=digest==doc.digest and doc.status!="rejected"))
    budget = None if preview else one(db, Budget, event_id=eid)
    reservation = None if preview else one(db, VenueReservation, event_id=eid, status="confirmed")
    history = [] if preview else rows(db, EventStatusHistory, event_id=eid)
    states = [h.new_status for h in history]
    feasibility = options(db, actor, event)
    venue = db.get(Venue, event.venue_id)
    execution = stage=="execution"
    required = {"submitted":"submitted", "recommended":"recommended", "execution":"approved"}.get(stage)
    current = [p.id for p in roster(db,group) if p.role in (MEMBER,CONVENOR)]
    source = dict(stage=stage, event_id=eid, version=0 if preview else event.version,
                  revision_id=revision.id if revision else None, committee_id=cid,
                  proposal=bool(revision and documents and all(d["valid"] for d in documents)),
                  documents=documents, codes=codes, outcomes=bool(any(k.startswith("PO") for k in codes)
                                                               and set(codes)<=set(OUTCOMES)),
                  complete=bool(event.title.strip() and event.description.strip() and event.event_type.strip()),
                  objectives=len(event.description.strip())>=20,
                  capacity=0 < event.expected_attendance <= event.capacity and
                           event.registration_mode in ("team","individual","open"),
                  active=bool(group.active and current), appointments=current,
                  authorized_stage=not required or required in states, states=states,
                  interval=(execution or event.start_at>time.time()) and
                           event.setup_start_at <= event.start_at < event.end_at <= event.teardown_end_at,
                  requested=feasibility["requested"], issues=feasibility["issues"], pending=feasibility["pending"],
                  venue_sha=fingerprint(venue.model_dump(mode="json")) if venue and venue.institute_id==actor.institute_id else None,
                  plan_sha=fingerprint({k:getattr(event,k) for k in ("title","description","capacity","expected_attendance",
                              "registration_mode","team_max_size","accessible","event_type","required_facilities","budget_limit")}),
                  reserved=bool(reservation and reservation.venue_id==event.venue_id and
                                reservation.start_at==event.setup_start_at and reservation.end_at==event.teardown_end_at),
                  planned=event.budget_limit>=0 and (preview or bool(budget and budget.planned==event.budget_limit)),
                  approved=bool(budget and budget.approver and budget.approved is not None and budget.approved>=0),
                  budget=budget.model_dump(mode="json") if budget else None)
    return source, readiness(source)


def snapshot(db, actor, event, name, source, result):
    result.update(fingerprint=fingerprint(source), ruleset=name+"-1", evaluated_at=stamp(),
                  stage=source["stage"], version=source["version"], revision_id=source["revision_id"])
    return add(db, ModelRun, event_id=event.id, created_by=actor.id, model_name=name, model_version="1",
               result_source="rules", inputs=source, result=result)


def capture(db, actor, event, gate=False):
    source, result = evaluate(db, actor, event)
    if gate:
        require(not result["blockers"], result["recommendation"], 409)
    return snapshot(db, actor, event, "readiness", source, result)


def history(db, eid, name, source):
    key = fingerprint(source)
    return [dict(id=r.id, created_by=r.created_by, decision=r.decision, reviewer=r.reviewer,
                 stale=r.result["fingerprint"]!=key or r.model_version!="1", **r.result)
            for r in rows(db, ModelRun, event_id=eid, model_name=name)]


@router.post("/readiness/preview")
def preview(data: Proposal, db: DB, user: Actor):
    require(user.role in (MEMBER,CONVENOR))
    options(db,user,data,search=True)
    source, result = evaluate(db,user,data,"preview")
    return dict(result, stage="preview", ruleset="readiness-1", fingerprint=fingerprint(source))


@router.get("/events/{eid}/readiness")
def current(eid: int, db: DB, user: Actor):
    event = access(db,user,eid,*STAFF)
    source, result = evaluate(db,user,event)
    return dict(result, event_id=eid, stage=source["stage"], version=event.version, ruleset="readiness-1",
                revision_id=source["revision_id"], evaluated_at=stamp(), fingerprint=fingerprint(source),
                history=history(db,eid,"readiness",source))


@router.post("/events/{eid}/readiness")
def record_readiness(eid: int, data: Version, db: DB, user: Actor):
    event = access(db,user,eid,*STAFF)
    require(data.version==event.version,"Refresh this event",409)
    run = capture(db,user,event)
    save(db,user,event,"readiness",run_id=run.id)
    return dict(id=run.id, **run.result)
