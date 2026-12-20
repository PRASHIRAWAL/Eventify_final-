"""Eventify product workflows. No demo values or bundled pickles are executed."""
import base64
import io
import math
import re
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Annotated
from fastapi import APIRouter, Response
from pydantic import BaseModel, Field, StringConstraints
from PIL import Image
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from .auth import roster, current_term
from .auth import Actor, DB, require, MEMBER, CONVENOR, ADMIN, STUDENT, MAIN, ZONAL
from .deps import access, add, one, rows, notify, save
from .models import (
    User, Committee, Event, Venue, Registration, FeedbackForm, FeedbackResponse,
    StudentSettings, CertificateRelease, CertificateAward, Budget, Expense,
    ModelRun,
)

router = APIRouter()
PUBLIC = ("published", "ongoing", "completed")
STAFF = (MEMBER, CONVENOR, ADMIN)
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


def college_events(db, user):
    ids = {c.id: c.code for c in rows(db, Committee, institute_id=user.institute_id, active=True)}
    return [
        dict(id=e.id, title=e.title, event_type=e.event_type, start_at=e.start_at, event_date=e.event_date,
             end_at=e.end_at, venue_id=e.venue_id, status=e.status, committee_code=ids[e.committee_id])
        for e in rows(db, Event) if e.committee_id in ids and e.status in PUBLIC
    ]


def schedule_conflicts(db, user, e):
    return [
        other for other in college_events(db, user)
        if other["id"] != e.id and other["status"] in ("published", "ongoing")
        and other["start_at"] < e.end_at and other["end_at"] > e.start_at
    ]


def settings(db, user):
    s = one(db, StudentSettings, user_id=user.id)
    return dict(display_name=s.display_name if s else "",
                interests=s.interests if s else "",
                event_notifications=s.event_notifications if s else True)


class Preferences(BaseModel):
    display_name: Text = ""
    interests: str = Field(default="", max_length=1000)
    event_notifications: bool = True


@router.post("/student/preferences")
def set_preferences(data: Preferences, db: DB, user: Actor):
    require(user.role == STUDENT)
    categories = sorted({x.strip().casefold() for x in data.interests.split(",") if x.strip()})
    require(len(categories) <= 30 and all(len(x) <= 100 for x in categories),
            "Choose up to 30 event categories", 422)
    s = one(db, StudentSettings, user_id=user.id)
    if not s:
        s = add(db, StudentSettings, user_id=user.id)
    s.display_name, s.interests = data.display_name, ",".join(categories)
    s.event_notifications = data.event_notifications
    db.commit()
    return settings(db, user)


def notify_publication(db, e, institute_id):
    for student in rows(db, User, institute_id=institute_id, role=STUDENT, active=True):
        s = settings(db, student)
        interests = {value.strip().casefold() for value in s["interests"].split(",") if value.strip()}
        if s["event_notifications"] and (not interests or e.event_type.strip().casefold() in interests):
            notify(db, e, student.id, f"New {e.event_type} event · {e.title}")


def feedback_records(db, e):
    form = one(db, FeedbackForm, event_id=e.id, published=True)
    return rows(db, FeedbackResponse, form_id=form.id) if form else []


def stats(db, e):
    regs = rows(db, Registration, event_id=e.id)
    attended = sum(r.status == "checked_in" for r in regs)
    accepted = sum(r.status in ("confirmed", "checked_in") for r in regs)
    feedback = feedback_records(db, e)
    budget = one(db, Budget, event_id=e.id)
    expenses = rows(db, Expense, event_id=e.id)
    return dict(registered=accepted, attended=attended,
                waitlisted=sum(r.status=="waitlisted" for r in regs),
                feedback_count=len(feedback),
                average_rating=round(sum(f.rating for f in feedback)/len(feedback), 2) if feedback else None,
                planned=budget.planned if budget else e.budget_limit,
                approved=(budget.approved or 0) if budget else 0,
                spent=sum(x.amount for x in expenses if x.status=="approved"),
                pending=sum(x.amount for x in expenses if x.status=="pending"))


def committee_directory(db, user):
    if user.role == STUDENT:
        return []
    groups = rows(db, Committee, institute_id=user.institute_id, **({} if user.role == ADMIN else {"active": True}))
    if user.role in (MEMBER, CONVENOR):
        groups = [c for c in groups if c.id == user.committee_id]
    result = []
    for c in groups:
        members = list(roster(db,c))
        events = rows(db, Event, committee_id=c.id)
        ms = [stats(db,e) for e in events if e.status in PUBLIC or e.published_at]
        feedback = [f for e in events if e.status == "completed" for f in feedback_records(db,e)]
        completed = [e for e in events if e.status=="completed"]
        target = sum(e.expected_attendance for e in completed)
        attended = sum(stats(db,e)["attended"] for e in completed)
        totals = {key:sum(x[key] for x in ms) for key in ("planned","approved","spent","pending","registered","attended")}
        totals.update(event_count=sum(e.status in PUBLIC for e in events), completed=len(completed),
                      cancelled=sum(e.status=="cancelled" and bool(e.published_at) for e in events),
                      average_rating=round(sum(r.rating for r in feedback)/len(feedback),2) if feedback else None,
                      attendance_target_pct=round(attended/target*100,1) if target else None)
        result.append(dict(id=c.id, code=c.code, name=c.name, description=c.description, category=c.category,
                           academic_year=c.academic_year, active=c.active, metrics=totals,
                           members=[dict(id=m.id,email=m.email,role=m.role,full_name=m.full_name,
                                         designation=current_term(db,m).designation or m.designation,
                                         contact=m.contact if user.role in (MEMBER,CONVENOR) else None,department=m.department) for m in members]))
    return result


class CertificateInput(BaseModel):
    content: str | None = Field(default=None,max_length=5500000)
    name_y: int = Field(default=52,ge=20,le=80)


def award_if_eligible(db, e, user_id):
    release = one(db, CertificateRelease, event_id=e.id)
    reg = one(db, Registration, event_id=e.id, user_id=user_id, status="checked_in")
    form = one(db, FeedbackForm, event_id=e.id, published=True)
    if not (release and reg and form and one(db, FeedbackResponse, form_id=form.id,user_id=user_id)):
        return None
    award = one(db, CertificateAward, registration_id=reg.id)
    if award:
        return award
    user = db.get(User,user_id)
    name = settings(db,user)["display_name"] or user.email
    award = add(db, CertificateAward, registration_id=reg.id, release_id=release.id, recipient_name=name)
    notify(db,e,user_id,f"Certificate available · {e.title}")
    return award


def student_certificate(db,e,user):
    form = one(db, FeedbackForm,event_id=e.id,published=True)
    feedback = bool(form and one(db,FeedbackResponse,form_id=form.id,user_id=user.id))
    reg = one(db, Registration,event_id=e.id,user_id=user.id)
    award = one(db,CertificateAward,registration_id=reg.id) if reg else None
    return dict(feedback_submitted=feedback, certificate_released=bool(one(db,CertificateRelease,event_id=e.id)),
                certificate_code=award.code if award else None)


@router.post("/events/{eid}/certificates")
def release_certificates(eid:int,data:CertificateInput,db:DB,user:Actor):
    e=access(db,user,eid,MEMBER,CONVENOR)
    require(e.status=="completed","Complete the event before issuing certificates",409)
    require(one(db,FeedbackForm,event_id=e.id,published=True),"Publish a feedback form first",409)
    require(not one(db,CertificateRelease,event_id=e.id),"Certificates already released",409)
    raw=certificate_template(data)
    release=add(db,CertificateRelease,event_id=e.id,released_by=user.id,template=raw,name_y=data.name_y)
    for reg in rows(db,Registration,event_id=e.id,status="checked_in"):
        if not award_if_eligible(db,e,reg.user_id):
            notify(db,e,reg.user_id,f"Submit your feedback to unlock the certificate for {e.title}")
    return save(db,user,e,"release certificates",release=release.id)


def certificate_template(data):
    raw=None
    if data.content is not None:
        try:
            blob=base64.b64decode(data.content,validate=True)
            require(0<len(blob)<=4000000,"Template must be up to 4 MB",422)
            with Image.open(io.BytesIO(blob),formats=["PNG","JPEG"]) as img:
                require(img.width*img.height<=12000000 and img.width>img.height,"Use a landscape PNG or JPEG",422)
                out=io.BytesIO()
                img.convert("RGB").save(out,format="JPEG",quality=90)
                raw=out.getvalue()
        except (ValueError,OSError,Image.DecompressionBombError,SyntaxError):
            require(False,"Invalid certificate template",422)
    return raw


@router.post("/events/{eid}/certificate-preview")
def certificate_preview(eid:int,data:CertificateInput,db:DB,user:Actor):
    from types import SimpleNamespace
    e=access(db,user,eid,MEMBER,CONVENOR,ADMIN)
    require(e.status=="completed","Complete the event first",409)
    release=one(db,CertificateRelease,event_id=e.id) or SimpleNamespace(
        template=certificate_template(data), name_y=data.name_y)
    sample=SimpleNamespace(recipient_name="Recipient name",code="PREVIEW")
    return Response(make_certificate(e,db.get(Committee,e.committee_id),release,sample),media_type="application/pdf")


def make_certificate(e, group, release, award):
    buffer=io.BytesIO()
    w,h=landscape(A4)
    pdf=canvas.Canvas(buffer,pagesize=(w,h))
    pdf.setTitle("Eventify participation certificate")
    def centered(text,y,size,font="Helvetica",color="#251B43"):
        from reportlab.lib.colors import HexColor
        pdf.setFillColor(HexColor(color))
        pdf.setFont(font,size)
        while pdf.stringWidth(text,font,size)>w-100 and size>8:
            size-=1
            pdf.setFont(font,size)
        pdf.drawCentredString(w/2,y,text)
    if release.template:
        pdf.drawImage(ImageReader(io.BytesIO(release.template)),0,0,width=w,height=h,preserveAspectRatio=True,anchor="c")
        centered(award.recipient_name,h*(1-release.name_y/100),34,"Helvetica-Bold")
    else:
        from reportlab.lib.colors import HexColor
        pdf.setFillColor(HexColor("#F8F5FF")); pdf.rect(0,0,w,h,fill=1,stroke=0)
        pdf.setStrokeColor(HexColor("#7956B2"));pdf.setLineWidth(3);pdf.rect(22,22,w-44,h-44,fill=0,stroke=1)
        centered("EVENTIFY  |  "+group.code.upper(),h-100,17,"Helvetica-Bold")
        centered("Certificate of Participation",h-160,34,"Helvetica-Bold")
        centered("This certifies that",h-215,17)
        centered(award.recipient_name,h-280,36,"Helvetica-Bold")
        centered("participated in "+e.title,h-345,22)
        day=datetime.fromtimestamp(e.start_at,timezone(timedelta(hours=5,minutes=30))).strftime("%d %B %Y")
        centered(day+"  |  Verified attendance and feedback",h-390,14)
    centered("Certificate ID: "+award.code,35,9)
    pdf.showPage();pdf.save()
    return buffer.getvalue()


@router.get("/events/{eid}/certificate")
def download_certificate(eid:int,db:DB,user:Actor):
    e=access(db,user,eid,STUDENT)
    reg=one(db,Registration,event_id=e.id,user_id=user.id,status="checked_in")
    award=one(db,CertificateAward,registration_id=reg.id) if reg else None
    require(e.status=="completed" and award,"Certificate is locked. Verified attendance, feedback and release are required.",403)
    release=db.get(CertificateRelease,award.release_id)
    return Response(make_certificate(e,db.get(Committee,e.committee_id),release,award),
                    media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="eventify-{award.code}.pdf"'})


def record_analysis(db,user,e,name,source,inputs,result):
    r=add(db,ModelRun,event_id=e.id,created_by=user.id,model_name=name,model_version="2.0",
          result_source=source,inputs=inputs,result=result)
    save(db,user,e,name,run_id=r.id)
    return r


@router.post("/events/{eid}/feedback-analysis")
def feedback_analysis(eid:int,db:DB,user:Actor):
    e=access(db,user,eid,*STAFF)
    feedback=feedback_records(db,e)
    require(feedback,"No feedback collected yet",409)
    topics={"timing":("late","delay","timing","rushed"),"venue":("crowded","venue","seating","room"),
            "organization":("organization","management","coordination"),"content":("content","speaker","presentation","topic"),
            "technical":("audio","microphone","wifi","technical"),"communication":("instructions","communication","notice")}
    sentiment=Counter(); themes=Counter(); ratings=Counter()
    for f in feedback:
        ratings[str(f.rating)]+=1
        sentiment["positive" if f.rating>=4 else "negative" if f.rating<=2 else "neutral"]+=1
        words=set(re.findall(r"[a-z]+",f.comment.casefold()))
        for topic,terms in topics.items():
            if words.intersection(terms): themes[topic]+=1
    return record_analysis(db,user,e,"feedback_analysis","rating_and_keyword_rules",
        {"response_count":len(feedback)},dict(responses=len(feedback),average_rating=round(sum(f.rating for f in feedback)/len(feedback),2),
        rating_distribution={str(i):ratings[str(i)] for i in range(1,6)},rating_sentiment=dict(sentiment),
        mentioned_topics=dict(themes),method="Sentiment from rating; topic counts are keyword mentions, not verified complaints."))


def features(e):
    # A whole-day reservation cannot tell us the actual duration.
    return (math.log1p(e.expected_attendance), e.complexity,
            math.log1p(e.budget_limit / e.expected_attendance))


def training_samples(db,user,target=None):
    groups={c.id for c in rows(db,Committee,institute_id=user.institute_id,active=True)}
    samples=[]
    for past in rows(db,Event,status="completed"):
        if past.committee_id not in groups or past.expected_attendance<=0 or past.budget_limit<0:
            continue
        if target and (past.id==target.id or past.end_at>target.start_at):
            continue
        ratings=feedback_records(db,past)
        if len(ratings)>=3:
            hit=stats(db,past)["attended"]>=0.8*past.expected_attendance and sum(f.rating for f in ratings)>=4*len(ratings)
            samples.append((features(past),int(hit)))
    return samples


@router.post("/events/{eid}/success-prediction")
def predict(eid:int,db:DB,user:Actor):
    """Train a small transparent nearest-neighbor classifier on institute history."""
    e=access(db,user,eid,MEMBER,CONVENOR,ADMIN)
    require(e.status not in ("completed","cancelled","rejected"),"Prediction is for planned events",409)
    samples=training_samples(db,user,e)
    positives=sum(y for _,y in samples)
    inputs=dict(features=list(features(e)), feature_names=["log1p_attendance","complexity","log1p_budget_per_attendee"], history_size=len(samples),
                target="At least 80% of expected attendance and average feedback >=4/5; minimum 3 ratings per training event")
    if len(samples)<10 or min(positives,len(samples)-positives)<3:
        return record_analysis(db,user,e,"success_prediction","insufficient_data",inputs,
            dict(status="Not enough historical outcomes to produce a trained prediction",eligible_events=len(samples),
                 required="At least 10 eligible events, with at least 3 successes and 3 misses. Use integrity score for planning in the meantime."))
    support,cv=neighbor_scores(features(e),samples)
    return record_analysis(db,user,e,"success_prediction","trained_knn",inputs,dict(
        predicted_class="Likely meets target" if support>=.5 else "At risk of missing target",
        neighbor_support_pct=round(support*100),training_events=len(samples),leave_one_out_accuracy_pct=round(cv*100,1),
        limitation="Five nearest historical events; neighbor support is not a calibrated probability or guarantee."))


def neighbor_scores(query, samples):
    def vote(query,train):
        xs=[x for x,_ in train]
        spans=[max(x[i] for x in xs)-min(x[i] for x in xs) or 1 for i in range(len(query))]
        neighbors=sorted(train,key=lambda t:sum(((p-q)/s)**2 for p,q,s in zip(query,t[0],spans)))[:5]
        return sum(y for _,y in neighbors)/len(neighbors)
    support=vote(query,samples)
    cv=sum((vote(x,samples[:i]+samples[i+1:])>=.5)==bool(y) for i,(x,y) in enumerate(samples))/len(samples)
    return support, cv
