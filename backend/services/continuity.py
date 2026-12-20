from ..timestamps import utcnow
from datetime import datetime
from typing import Literal
from fastapi import APIRouter
from pydantic import Field
from sqlmodel import select

from ..auth import Actor, DB, ADMIN, MEMBER, CONVENOR, current_term, require
from ..committee import Input, Text
from ..deps import log_admin
from ..deps import add, rows
from ..models import User, Committee, Event, ModelRun, Handover, Expense, Budget
from ..proposal_generator import latest

router=APIRouter()


def scoped(db,user,cid):
    require(user.role==ADMIN or (user.role in (MEMBER,CONVENOR) and user.committee_id==cid))
    group=db.get(Committee,cid)
    require(group and group.institute_id==user.institute_id,"Committee unavailable",404)
    return group


class Draft(Input):
    summary: Text
    risks: Text
    lessons: Text
    template_event_id: int | None = Field(default=None,gt=0)
    report_ids: list[int] = Field(default_factory=list,max_length=30)


class Publish(Input):
    version: int = Field(gt=0)
    decision: Literal["published","returned"]


def year_for(db,user,group):
    term=current_term(db,user)
    require(term and term.committee_id==group.id)
    return term,term.academic_year or group.academic_year or "Unspecified"


def reviewable(db,record,year):
    # Undated legacy appointments may coexist with a dated convener appointment.
    # A successor must never take over an expired author's private draft.
    author=db.get(User,record.author_id)
    term=current_term(db,author) if author and author.active else None
    return bool(term and term.id==record.term_id and term.committee_id==record.committee_id and
                (record.academic_year==year or "Unspecified" in (year,record.academic_year)))


@router.get("/committees/{cid}/handover")
def archive(cid:int,db:DB,user:Actor):
    group=scoped(db,user,cid)
    year=None if user.role==ADMIN else year_for(db,user,group)[1]
    records=rows(db,Handover,committee_id=cid)
    return dict(year=year,records=[h for h in reversed(records) if h.status=="published" or
        (user.role!=ADMIN and (user.role==CONVENOR or h.author_id==user.id) and reviewable(db,h,year))])


@router.post("/committees/{cid}/handover")
def draft(cid:int,data:Draft,db:DB,user:Actor):
    require(user.role in (MEMBER,CONVENOR))
    group=scoped(db,user,cid)
    term,year=year_for(db,user,group)
    events={e.id:e for e in rows(db,Event,committee_id=cid,status="completed")
            if (e.academic_year or "Unspecified")==year}
    template={}
    if data.template_event_id:
        e=events.get(data.template_event_id)
        require(e,"Select a completed event from this term",422)
        revision=latest(db,e)
        template={key:getattr(e,key) for key in ("title","event_type","description","required_facilities",
                  "expected_attendance","capacity","complexity","budget_limit","accessible","registration_mode","team_max_size")}
        template["outcomes"]=revision.outcomes.split(",") if revision else []
    for rid in data.report_ids:
        report=db.get(ModelRun,rid)
        require(report and report.event_id in events and report.model_name=="report" and
                report.decision=="approved","Choose approved reports from this term",422)
    budgets=db.exec(select(Budget).where(Budget.event_id.in_(list(events)))).all()
    expenses=db.exec(select(Expense).where(Expense.event_id.in_(list(events)),Expense.status=="approved")).all()
    approved=[b.approved for b in budgets if b.approved is not None]
    finance=dict(completed=len(events),approved=sum(approved) if approved else None,spent=sum(x.amount for x in expenses))
    revisions=rows(db,Handover,committee_id=cid,academic_year=year)
    record=add(db,Handover,committee_id=cid,academic_year=year,author_id=user.id,term_id=term.id,
               version=max((h.version for h in revisions),default=0)+1,template=template,finance=finance,**data.model_dump())
    log_admin(db,user,"handover drafted",record.id)
    db.commit()
    return record


@router.post("/handover/{hid}/review")
def review(hid:int,data:Publish,db:DB,user:Actor):
    require(user.role==CONVENOR)
    record=db.get(Handover,hid)
    require(record and record.committee_id==user.committee_id,"Handover unavailable",404)
    group=scoped(db,user,record.committee_id)
    require(record.author_id!=user.id,"Independent review required",409)
    require(reviewable(db,record,year_for(db,user,group)[1]) and record.status=="draft" and
            record.version==data.version,"Refresh the current handover",409)
    record.status=data.decision
    record.reviewer=user.id
    record.reviewed_at=utcnow()
    log_admin(db,user,"handover reviewed",hid)
    db.commit()
    return record
