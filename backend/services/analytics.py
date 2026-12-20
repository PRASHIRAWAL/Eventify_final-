"""Scoped, evidence-based summaries. Range endpoints are IST midnights."""
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from statistics import mean, median

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlmodel import select

from ..auth import DB, Actor, ADMIN, MEMBER, CONVENOR, require
from ..committee import day_bounds, SLOT_HOURS
from ..deps import can_read, rows
from ..member import TOPICS
from ..models import (Committee, Event, Venue, Registration, CheckIn, Expense, Budget, FeedbackForm,
                      FeedbackResponse, VenueReservation, VenueBlock, EventStatusHistory, ProposalRevision)

router = APIRouter()
IST = timezone(timedelta(hours=5,minutes=30))


def filters(academic_year:str=Query("",max_length=24), start:str="", end:str="",
            category:str=Query("",max_length=100), status:str="", venue:int|None=None,
            offset:int=Query(0,ge=0), limit:int=Query(25,ge=1,le=100)):
    try:
        left = day_bounds(start)[0] if start else None
        right = day_bounds(end)[0] if end else None
    except ValueError:
        raise HTTPException(422,"Use an IST date in YYYY-MM-DD format")
    require(not (left and right) or left<right, "End date must follow start",422)
    require(status in ("","draft","submitted","recommended","admin_changes_requested","changes_requested",
                       "published","ongoing","cancelled","rejected","completed"),"Invalid status",422)
    return dict(year=academic_year, start=left, end=right, category=category, status=status,
                venue=venue, offset=offset, limit=limit)


def percent(n,d):
    return round(100*n/d,2) if d else None


def operating_seconds(start,end,hours):
    if end<=start:
        return 0
    def cumulative(t):
        days, rem = divmod(t+19800,86400)
        width = (hours[1]-hours[0])*3600
        return days*width+min(width,max(0,rem-hours[0]*3600))
    return cumulative(end)-cumulative(start)


def group_records(db, model, ids):
    groups=defaultdict(list)
    for r in db.exec(select(model).where(model.event_id.in_(ids)).order_by(model.id)):
        groups[r.event_id].append(r)
    return groups


def summarize(db,user,cid,q):
    groups={g.id:g for g in rows(db,Committee,institute_id=user.institute_id)}
    venues={v.id:v for v in rows(db,Venue,institute_id=user.institute_id)}
    require(cid is None or cid in groups,"Committee unavailable",404)
    require(q["venue"] is None or q["venue"] in venues,"Venue unavailable",404)
    query=select(Event).where(Event.committee_id.in_([cid] if cid else list(groups)))
    for field,key in ((Event.academic_year,"year"),(Event.venue_id,"venue"),(Event.status,"status"),(Event.event_type,"category")):
        if q[key]:
            query=query.where(field==(None if key=="year" and q[key]=="Unspecified" else q[key]))
    left,right=q["start"],q["end"]
    cohort_query=query
    if left:
        query=query.where(Event.start_at>=left)
    if right:
        query=query.where(Event.start_at<right)
    events=[e for e in db.exec(query.order_by(Event.start_at.desc(),Event.id.desc())) if can_read(db,user,e)]
    ids=[e.id for e in events]
    regs,claims,budgets,histories,proposals,forms=[group_records(db,m,ids) for m in
        (Registration,Expense,Budget,EventStatusHistory,ProposalRevision,FeedbackForm)]
    scans=set(db.exec(select(CheckIn.registration_id).join(Registration).where(
        Registration.event_id.in_(ids),CheckIn.duplicate==False,CheckIn.kind=="entry")))
    replies=defaultdict(list)
    for f in db.exec(select(FeedbackResponse).join(FeedbackForm).where(FeedbackForm.event_id.in_(ids))):
        replies[f.form_id].append(f)
    counts=Counter(e.status for e in events)
    statuses=Counter()
    people=set()
    totals=Counter()
    ratings,topics,mappings=Counter(),Counter(),Counter()
    series={key:defaultdict(Counter) for key in ("years","months","categories","committees")}
    durations=defaultdict(list)
    detail=[]
    for e in events:
        metrics=Counter(events=1,completed=int(e.status=="completed"),expected=e.expected_attendance)
        statuses.update(r.status for r in regs[e.id])
        checked={r.user_id for r in regs[e.id] if r.status=="checked_in" and r.id in scans}
        people.update(checked)
        metrics["verified"]=len(checked)
        metrics["registered"]=sum(r.status in ("confirmed","checked_in") for r in regs[e.id])
        if budgets[e.id] and budgets[e.id][0].approved is not None:
            metrics["approved"]=budgets[e.id][0].approved
            metrics["spent"]=sum(x.amount for x in claims[e.id] if x.status=="approved")
        metrics["pending"]=sum(x.amount for x in claims[e.id] if x.status=="pending")
        for form in forms[e.id]:
            for response in replies[form.id]:
                if response.user_id not in checked:
                    continue
                ratings[response.rating]+=1
                metrics["responses"]+=1
                words=set(re.findall(r"[a-z]+",response.comment.lower()))
                topics.update(k for k,(terms,_) in TOPICS.items() if words.intersection(terms.split()))
        if proposals[e.id]:
            mappings.update(proposals[e.id][-1].outcomes.split(","))
        times={}
        for h in histories[e.id]:
            if h.new_status in ("changes_requested","admin_changes_requested"):
                metrics["returns"]+=1
            if h.new_status=="submitted":
                times={}
            times[h.new_status]=h.created_at
        if "approved" in times:
            for a,b in (("submitted","recommended"),("recommended","approved"),("submitted","approved")):
                if a in times and b in times and times[b]>=times[a]:
                    durations[a+"_to_"+b].append((times[b]-times[a]).total_seconds()/3600)
        year=e.academic_year or "Unspecified"
        month=datetime.fromtimestamp(e.start_at,IST).strftime("%Y-%m")
        for group,key in zip(series,(year,month,e.event_type,groups[e.committee_id].code)):
            series[group][key].update(metrics)
        totals.update(metrics)
        detail.append(dict(id=e.id,title=e.title,year=year,status=e.status,**metrics))
    visits=totals["verified"]
    responses=sum(ratings.values())
    hours=SLOT_HOURS.get(user.institute_id)
    occupancy=list(events)
    if left:
        occupancy.extend(e for e in db.exec(cohort_query.where(Event.start_at<left,Event.teardown_end_at>left))
                         if can_read(db,user,e))
    if right:
        occupancy.extend(e for e in db.exec(cohort_query.where(Event.start_at>=right,Event.setup_start_at<right))
                         if can_read(db,user,e))
    venue_metrics=[]
    upcoming=0
    for vid,v in venues.items():
        if q["venue"] and q["venue"]!=vid:
            continue
        booked=operating=blocked=legacy=0
        bookings=rows(db,VenueReservation,venue_id=vid,status="confirmed")
        blocks=rows(db,VenueBlock,venue_id=vid,active=True)
        selected={e.id:e for e in occupancy if e.venue_id==vid}
        for r in bookings:
            if r.event_id not in selected:
                continue
            lo,hi=max(r.start_at,left or r.start_at),min(r.end_at,right or r.end_at)
            booked+=max(0,hi-lo)
            legacy+=int(bool(selected[r.event_id].event_date))
            if hours:
                operating+=operating_seconds(lo,hi,hours)
        available=None
        if left and right and hours:
            blocked=sum(operating_seconds(max(left,b.start_at),min(right,b.end_at),hours) for b in blocks)
            available=operating_seconds(left,right,hours)-blocked
        for e in selected.values():
            if e.status=="recommended" and e.start_at>time.time() and any(
                r.start_at<e.teardown_end_at and r.end_at>e.setup_start_at for r in bookings+blocks):
                upcoming+=1
        if selected or q["venue"]:
            venue_metrics.append(dict(id=vid,name=v.name,booked_hours=round(booked/3600,2),whole_day=legacy,
                                      available_hours=round(available/3600,2) if available is not None else None,
                                      utilization=percent(operating,available)))
    return dict(total=len(events), by_status=counts, registrations=statuses, unique_people=len(people),
                attendance_percent=percent(visits,totals["registered"]),variance=visits-totals["expected"],
                completion_percent=percent(counts["completed"],counts["completed"]+counts["cancelled"]),
                budget_percent=percent(totals["spent"],totals["approved"]), totals=totals, trends=series,
                feedback_mean=round(sum(k*v for k,v in ratings.items())/responses,2) if responses else None,
                feedback_percent=percent(responses,visits), ratings=ratings, topics=topics, mapped_outcomes=mappings,
                venues=venue_metrics,upcoming_conflicts=upcoming,
                turnaround={k:dict(mean_hours=round(mean(v),2),median_hours=round(median(v),2),count=len(v))
                            for k,v in durations.items()}, events=detail[q["offset"]:q["offset"]+q["limit"]])


@router.get("/analytics/institute")
def institute(db:DB,user:Actor,committee:int|None=None,q:dict=Depends(filters)):
    require(user.role==ADMIN)
    return summarize(db,user,committee,q)


@router.get("/analytics/committee/{cid}")
def committee(cid:int,db:DB,user:Actor,q:dict=Depends(filters)):
    require(user.role==ADMIN or (user.role in (MEMBER,CONVENOR) and user.committee_id==cid))
    return summarize(db,user,cid,q)
