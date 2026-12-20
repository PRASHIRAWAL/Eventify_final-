"""Idempotently provision the private, persistent V4 demonstration database.

All committee, venue, proposal, approval, registration, ticket, team and
post-event operations use the application's authenticated HTTP endpoints.
Only the initial demonstration administrator is created as a bootstrap user.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import sys
from contextlib import nullcontext
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HOSTED_MODE = os.getenv("EVENTIFY_DEMO_MODE") == "hosted"
if HOSTED_MODE:
    DB_URL = os.getenv("EVENTIFY_DEMO_DATABASE_URL", "")
    if not DB_URL.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        raise SystemExit("Hosted demo mode requires an explicit PostgreSQL EVENTIFY_DEMO_DATABASE_URL")
    if os.getenv("EVENTIFY_DEMO_CONFIRM") != "I_UNDERSTAND_THIS_WRITES_DEMO_DATA":
        raise SystemExit("Set EVENTIFY_DEMO_CONFIRM to the exact confirmation phrase before hosted provisioning")
    if os.getenv("EVENTIFY_ENV", "").casefold() == "production":
        raise SystemExit("Run this one-off provisioning command outside the Render web process")
    CREDS_PATH = Path(os.getenv("EVENTIFY_DEMO_CREDENTIALS_PATH", ROOT / ".local-backup" / "v4" / "hosted-demo-credentials.json"))
    parsed_demo_url = urlsplit(DB_URL)
    database_name = parsed_demo_url.path.rsplit("/", 1)[-1].split("?", 1)[0]
    if "demo" not in database_name.casefold():
        raise SystemExit("Hosted demo provisioning requires a dedicated PostgreSQL database whose name contains 'demo'")
    DATABASE_LABEL = f"postgresql://{parsed_demo_url.hostname}/{database_name}"
else:
    DB_PATH = ROOT / ".local-backup" / "v4" / "eventify-demo-v4.db"
    CREDS_PATH = ROOT / ".local-backup" / "v4" / "demo-credentials.json"
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_URL = "sqlite:///" + DB_PATH.as_posix()
    DATABASE_LABEL = str(DB_PATH)
os.environ["EVENTIFY_DB_URL"] = DB_URL
CREDS_PATH.parent.mkdir(parents=True, exist_ok=True)

from fastapi.testclient import TestClient
from sqlmodel import Session, select
from backend.main import app
from backend.database import engine
from backend.auth import hash_password
from backend.models import User, Committee, Venue, Event, Registration, Team, TeamMember

IST = timezone(timedelta(hours=5, minutes=30))
INSTITUTE = "eventify-demo-institute"
YEAR = "2026-2027"
ADMIN_EMAIL = "admin@eventify.test"

COMMITTEES = [
    ("CESA", "Computer Engineering Students' Association", "Student-led engineering association supporting technical skills, peer learning and project showcases.", "Technical Society", "Aarav Mehta", "Student Coordinator", "Computer Engineering", "committee_member"),
    ("GDG", "Google Developer Groups", "A campus developer community running practical workshops, study groups and developer technology events.", "Developer Community", "Mira Nair", "Student Organizer", "Information Technology", "committee_member"),
    ("CSI", "Computer Society of India", "Student chapter promoting computing education, cybersecurity awareness and professional development.", "Professional Society", "Rohan Iyer", "Student Chapter Secretary", "Computer Science", "committee_member"),
    ("COUNCIL", "Student Council", "Representative student body coordinating campus culture, student engagement and college-wide activities.", "Student Governance", "Ananya Rao", "Cultural Secretary", "Electronics and Communication", "committee_member"),
]
CONVENORS = {
    "CESA": ("cesa.convenor@eventify.test", "Dr. Kavita Deshmukh", "Faculty Convenor", "Computer Engineering"),
    "GDG": ("gdg.convenor@eventify.test", "Prof. Neel Shah", "Faculty Convenor", "Information Technology"),
    "CSI": ("csi.convenor@eventify.test", "Dr. Farah Khan", "Faculty Advisor", "Computer Science"),
    "COUNCIL": ("council.convenor@eventify.test", "Prof. Devika Menon", "Faculty Advisor", "Student Affairs"),
}
STUDENTS = [
    ("student1@eventify.test", "Ishita Kulkarni", "Computer Engineering", "Hackathons,Workshop", True),
    ("student2@eventify.test", "Kabir Joshi", "Information Technology", "Cultural,Hackathons", True),
    ("student3@eventify.test", "Sana Thomas", "Computer Science", "Workshop,Cybersecurity", False),
    ("student4@eventify.test", "Vihaan Patel", "Electronics and Communication", "Cultural,Technology", True),
    ("student5@eventify.test", "Meera Krishnan", "Computer Engineering", "Cybersecurity,Workshop", True),
]

def load_credentials():
    emails = [ADMIN_EMAIL]
    emails += [code.lower()+".member@eventify.test" if code != "COUNCIL" else "council.member@eventify.test"
               for code, *_ in COMMITTEES]
    emails += [item[0] for item in CONVENORS.values()]
    emails += [item[0] for item in STUDENTS]
    if CREDS_PATH.exists():
        saved = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
        if saved.get("database") != DATABASE_LABEL:
            raise RuntimeError("Credential file belongs to a different demonstration database; choose a separate credentials path")
        credentials = saved.get("credentials", saved)
        if not all(isinstance(credentials.get(email), str) and len(credentials[email]) >= 12 for email in emails):
            raise RuntimeError(f"Credential file is incomplete: {CREDS_PATH}")
        return {email: credentials[email] for email in emails}
    credentials = {email: secrets.token_urlsafe(24) for email in emails}
    CREDS_PATH.write_text(json.dumps({"database": DATABASE_LABEL, "institute_admin": ADMIN_EMAIL,
                                     "credentials": credentials}, indent=2), encoding="utf-8")
    try:
        CREDS_PATH.chmod(0o600)
    except OSError:
        pass
    return credentials


PASSWORDS = load_credentials()
ADMIN_PASSWORD = PASSWORDS[ADMIN_EMAIL]


def stamp(day, hour, minute=0):
    return int(datetime.combine(date.fromisoformat(day), time(hour, minute), IST).timestamp())


def get_user(email):
    with Session(engine) as db:
        return db.exec(select(User).where(User.email == email)).first()


def get_group(code):
    with Session(engine) as db:
        return db.exec(select(Committee).where(Committee.code == code)).first()


def login(client, email):
    r = client.post("/login", json={"email": email, "password": PASSWORDS[email]})
    assert r.status_code == 200, f"Login {email}: {r.status_code} {r.text}"
    return {"Authorization": "Bearer " + r.json()["token"]}


def call(client, method, path, headers, payload=None, ok=(200, 201)):
    r = getattr(client, method)(path, headers=headers, json=payload)
    assert r.status_code in ok, f"{method.upper()} {path}: {r.status_code} {r.text}"
    return r.json() if r.content else {}


def ensure_user(client, admin_headers, email, role, committee, name, designation, department, student=False):
    existing = get_user(email)
    if not existing:
        invite = call(client, "post", "/invite", admin_headers,
                      {"email": email, "role": role, "committee": committee or ""})
        call(client, "post", "/activate", {}, {"email": email, "code": invite["code"], "password": PASSWORDS[email]})
    elif not existing.active:
        invite = call(client, "post", "/invite", admin_headers,
                      {"email": email, "role": role, "committee": committee or ""})
        call(client, "post", "/activate", {}, {"email": email, "code": invite["code"], "password": PASSWORDS[email]})
    with Session(engine) as db:
        user = db.exec(select(User).where(User.email == email)).first()
        user.full_name, user.designation, user.department = name, designation, department
        user.contact = "+91 90000 100" + str(user.id % 100)
        db.add(user)
        db.commit()
    if student:
        sh = login(client, email)
        pref = {"display_name": name, "interests": student[0], "event_notifications": student[1]}
        call(client, "post", "/student/preferences", sh, pref)
    return get_user(email)


def transition(client, eid, headers, state, note=""):
    with Session(engine) as db:
        event = db.get(Event, eid)
        version = event.version
        current = event.status
    if current == state or (state == "approved" and current == "published"):
        return
    call(client, "post", f"/events/{eid}/state", headers,
         {"state": state, "version": version, "note": note})


def ensure_event(client, member_headers, conv_headers, admin_headers, spec, frozen=None):
    with Session(engine) as db:
        group = db.exec(select(Committee).where(Committee.code == spec["committee"])).first()
        event = db.exec(select(Event).where(Event.committee_id == group.id, Event.title == spec["title"])).first()
    if not event:
        body = dict(title=spec["title"], description=spec["description"], event_type=spec["category"],
                    outcomes=spec["outcomes"], start_at=stamp(spec["date"], *spec["start"]),
                    end_at=stamp(spec["date"], *spec["end"]), setup_start_at=stamp(spec["date"], *spec["setup"]),
                    teardown_end_at=stamp(spec["date"], *spec["teardown"]), venue_id=spec["venue_id"],
                    capacity=spec["capacity"], expected_attendance=spec["expected"], budget_limit=spec["budget"],
                    complexity=spec["complexity"], accessible=True, registration_mode=spec["mode"],
                    team_max_size=4, required_facilities=spec["facilities"])
        if frozen:
            with patch("time.time", return_value=stamp(frozen, 0)):
                event = call(client, "post", "/events", member_headers, body)
        else:
            event = call(client, "post", "/events", member_headers, body)
        eid = event["id"]
        # A second authentic revision gives the proposal a visible revision history.
        revision = dict(body, version=event["version"], description=body["description"] + " Delivery includes an accessible, documented participant experience.")
        if frozen:
            with patch("time.time", return_value=stamp(frozen, 0)):
                event = call(client, "post", f"/events/{eid}/revise", member_headers, revision)
        else:
            event = call(client, "post", f"/events/{eid}/revise", member_headers, revision)
    else:
        eid = event.id
    with Session(engine) as db:
        e = db.get(Event, eid)
        status = e.status
    if status == "draft":
        if frozen:
            with patch("time.time", return_value=stamp(frozen,0)):
                transition(client, eid, member_headers, "submitted", "Proposal submitted for committee review")
        else:
            transition(client, eid, member_headers, "submitted", "Proposal submitted for committee review")
        status = "submitted"
    if status in ("submitted", "admin_changes_requested"):
        if frozen:
            with patch("time.time", return_value=stamp(frozen,0)):
                transition(client, eid, conv_headers, "recommended", "Convenor reviewed proposal, budget and schedule")
        else:
            transition(client, eid, conv_headers, "recommended", "Convenor reviewed proposal, budget and schedule")
        status = "recommended"
    return eid


def main():
    with TestClient(app) as client:
        # Bootstrap one independent administrator if needed, never touch the original DB.
        if not get_user(ADMIN_EMAIL):
            with Session(engine) as db:
                db.add(User(email=ADMIN_EMAIL, role="institute_admin", institute_id=INSTITUTE,
                            password_hash=hash_password(ADMIN_PASSWORD), active=True, full_name="Demo Institute Administrator",
                            designation="Institute Administrator", department="Student Affairs", contact="+91 90000 10000",
                            skills="", preference="", available_from=0, available_to=0))
                db.commit()
        admin = login(client, ADMIN_EMAIL)

        # Save committees via the Institute Admin endpoint. Accounts are invited and activated through the public flow.
        for code, name, desc, category, member_name, member_post, dept, _ in COMMITTEES:
            group = get_group(code)
            payload = {"name": name, "code": code, "description": desc, "category": category,
                       "academic_year": YEAR, "active": True}
            if not group:
                call(client, "post", "/committees", admin, payload)
            else:
                call(client, "post", f"/committees/{group.id}", admin, payload)
            group = get_group(code)
            member_email = code.lower() + ".member@eventify.test" if code != "COUNCIL" else "council.member@eventify.test"
            cemail, cname, cpost, cdept = CONVENORS[code]
            ensure_user(client, admin, member_email, "committee_member", code, member_name, member_post, dept)
            convenor = ensure_user(client, admin, cemail, "committee_convenor", code, cname, cpost, cdept)
            with Session(engine) as db:
                from backend.models import CommitteeTerm
                terms = db.exec(select(CommitteeTerm)).all()
                valid = [t for t in terms if t.user_id == convenor.id and t.committee_id == group.id and t.academic_year == YEAR and not t.superseded]
            if not valid:
                call(client, "post", "/appointments", admin,
                     {"user_id": convenor.id, "committee_id": group.id, "academic_year": YEAR,
                      "starts": "2026-07-01", "ends": "2027-06-30", "designation": cpost})
            # Update the auto-created member term with current academic-year and role details.
            with Session(engine) as db:
                from backend.models import CommitteeTerm
                term = db.exec(select(CommitteeTerm).where(CommitteeTerm.user_id == get_user(member_email).id,
                                                           CommitteeTerm.committee_id == group.id)).first()
                if term and not term.academic_year:
                    term.academic_year, term.starts, term.ends, term.appointed_by, term.designation = YEAR, "2026-07-01", "2027-06-30", get_user(ADMIN_EMAIL).id, member_post
                    db.add(term); db.commit()

        # Venues are created through the admin portal API and then looked up idempotently.
        venue_defs = [
            ("Main Auditorium", 300, "Central Block · Ground Floor", "projector,stage,sound system,microphone,seating", "Hackathon,Workshop,Cultural,Seminar,Bootcamp", True),
            ("Seminar Hall A", 120, "Academic Block · Level 2", "projector,microphone,air conditioning,wifi", "Workshop,Seminar,Cybersecurity,Talk", True),
            ("Computer Lab 1", 60, "Technology Block · Lab Wing", "computers,wifi,projector", "Hackathon,Workshop,Technology,Bootcamp", True),
            ("Computer Lab 2", 40, "Technology Block · Lab Wing", "computers,wifi", "Workshop,Technology,Bootcamp", True),
            ("College Multipurpose Hall", 200, "Student Activities Centre", "stage,seating,sound system", "Cultural,Seminar,Community", True),
        ]
        for name, capacity, location, facilities, categories, accessible in venue_defs:
            with Session(engine) as db:
                venue = db.exec(select(Venue).where(Venue.institute_id == INSTITUTE, Venue.name == name)).first()
            if not venue:
                call(client, "post", "/venues", admin, {"name": name, "capacity": capacity, "location": location,
                     "facilities": facilities, "allowed_types": categories, "accessible": accessible, "active": True})

        # Invite five independent students through the same invitation and activation workflow.
        for index, (email, name, dept, interests, notify_on) in enumerate(STUDENTS, 1):
            ensure_user(client, admin, email, "student", None, name, "Undergraduate Student", dept,
                        student=(interests, notify_on))

        def venue_id(name):
            with Session(engine) as db:
                return db.exec(select(Venue.id).where(Venue.name == name, Venue.institute_id == INSTITUTE)).first()

        specs = [
            {"title":"CodeSprint Hackathon", "committee":"CESA", "category":"Hackathon", "date":"2027-01-20", "start":(10,0), "end":(16,0), "setup":(9,30), "teardown":(16,30), "venue_id":venue_id("Computer Lab 1"), "capacity":50,"expected":45,"budget":15000,"mode":"team","complexity":3,"facilities":["computers","wifi","projector"],"outcomes":["PO1","PO2","PO5","PO9","PO11"],"description":"A one-day team programming challenge where student teams design, build and present a working solution to a practical campus or community problem. Includes a briefing, supported build period and judged demo showcase."},
            {"title":"Build with Google AI", "committee":"GDG", "category":"Workshop", "date":"2027-01-20", "start":(12,0), "end":(15,0), "setup":(11,30), "teardown":(15,30), "venue_id":venue_id("Computer Lab 1"), "capacity":35,"expected":30,"budget":8000,"mode":"individual","complexity":2,"facilities":["computers","wifi","projector"],"outcomes":["PO1","PO5","PO10"],"description":"A guided developer workshop introducing responsible generative AI patterns, prompt evaluation and a small hands-on prototype. Participants leave with a tested example and links to continue learning."},
            {"title":"Cybersecurity Workshop", "committee":"CSI", "category":"Cybersecurity", "date":"2027-01-21", "start":(10,0), "end":(13,0), "setup":(9,30), "teardown":(13,30), "venue_id":venue_id("Seminar Hall A"), "capacity":100,"expected":80,"budget":6000,"mode":"individual","complexity":2,"facilities":["projector","microphone","wifi"],"outcomes":["PO2","PO6","PO8"],"description":"An applied awareness workshop on threat modelling, account security and safe incident reporting, with short demonstrations and a practical checklist for student projects."},
            {"title":"Cultural Fest", "committee":"COUNCIL", "category":"Cultural", "date":"2027-01-22", "start":(14,0), "end":(18,0), "setup":(13,0), "teardown":(18,30), "venue_id":venue_id("Main Auditorium"), "capacity":250,"expected":200,"budget":30000,"mode":"open","complexity":3,"facilities":["stage","seating","sound system"],"outcomes":["PO6","PO9","PO10","PO11"],"description":"A student-led afternoon of music, dance and cultural showcases with accessible audience seating, coordinated stage transitions and clear participant check-in."},
            {"title":"Web Development Bootcamp", "committee":"GDG", "category":"Bootcamp", "date":"2026-11-15", "start":(10,0), "end":(13,0), "setup":(9,30), "teardown":(13,30), "venue_id":venue_id("Computer Lab 2"), "capacity":35,"expected":30,"budget":5000,"mode":"individual","complexity":2,"facilities":["computers","wifi"],"outcomes":["PO1","PO3","PO5"],"description":"A completed hands-on bootcamp covering semantic HTML, responsive CSS and a small accessible web application, with guided practice and a participant showcase."},
        ]
        actors = {}
        for code, *_ in COMMITTEES:
            actors[code] = (login(client, code.lower()+".member@eventify.test" if code != "COUNCIL" else "council.member@eventify.test"),
                            login(client, CONVENORS[code][0]))
        event_ids = {}
        for spec in specs:
            mh, ch = actors[spec["committee"]]
            event_ids[spec["title"]] = ensure_event(client,mh,ch,admin,spec,"2026-11-01" if spec["date"] < "2026-12-20" else None)

        # Forward both colliding proposals before the first reservation is confirmed.
        for spec in specs:
            eid = event_ids[spec["title"]]
            with Session(engine) as db: status = db.get(Event,eid).status
            if status == "recommended" and spec["title"] != "Build with Google AI":
                continue
            if status not in ("recommended","published"):
                continue
        # Publish the three non-conflicting upcoming proposals and the historical one while its schedule is future.
        for spec in (specs[0], specs[2], specs[3], specs[4]):
            eid=event_ids[spec["title"]]
            with Session(engine) as db: status=db.get(Event,eid).status
            if status == "recommended":
                frozen = stamp("2026-11-01",0) if spec is specs[4] else None
                with (patch("time.time",return_value=frozen) if frozen else nullcontext()):
                    transition(client,eid,admin,"approved","Budget and venue approved; proposal published")
        # Event 2 deliberately remains recommended. Once Event 1 reserves the same interval, its approval is blocked.
        conflict_id=event_ids["Build with Google AI"]
        with Session(engine) as db: status=db.get(Event,conflict_id).status
        if status == "recommended":
            with patch("time.time",return_value=stamp("2027-01-01",0)):
                conflict_admin=login(client,ADMIN_EMAIL)
                with Session(engine) as db:
                    version=db.get(Event,conflict_id).version
                r=client.post(f"/events/{conflict_id}/state",headers=conflict_admin,json={"state":"approved","version":version,"note":"Attempt final approval to verify conflict gate"})
                assert r.status_code==409 and "Reservation overlaps setup or event time" in r.text, f"Expected genuine conflict gate, got {r.status_code}: {r.text}"

        # All upcoming published events have real student registrations. Never register for the unresolved request.
        students=[login(client,email) for email,*_ in STUDENTS]
        def registrations(title, indices, frozen=None):
            eid=event_ids[title]
            for i in indices:
                with Session(engine) as db:
                    existing=db.exec(select(Registration).where(Registration.event_id==eid,Registration.user_id==get_user(STUDENTS[i-1][0]).id)).first()
                if not existing:
                    if frozen:
                        with patch("time.time",return_value=stamp(frozen,0)):
                            call(client,"post",f"/events/{eid}/register",students[i-1],{})
                    else:
                        call(client,"post",f"/events/{eid}/register",students[i-1],{})
        registrations("CodeSprint Hackathon",[1,2,3,4,5])
        registrations("Cybersecurity Workshop",[1,3,5])
        registrations("Cultural Fest",[2,4])
        # Team creation, invitations and each student's own acceptance are authentic participant actions.
        hack=event_ids["CodeSprint Hackathon"]
        with Session(engine) as db: t1=db.exec(select(Team).where(Team.event_id==hack,Team.name=="ByteForce")).first()
        if not t1: t1=call(client,"post",f"/events/{hack}/teams",students[0],{"name":"ByteForce"})
        with Session(engine) as db: t2=db.exec(select(Team).where(Team.event_id==hack,Team.name=="LogicLabs")).first()
        if not t2: t2=call(client,"post",f"/events/{hack}/teams",students[3],{"name":"LogicLabs"})
        for tid,captain,peers in ((t1["id"] if isinstance(t1,dict) else t1.id,students[0],[2,3]),(t2["id"] if isinstance(t2,dict) else t2.id,students[3],[5])):
            for index in peers:
                email=STUDENTS[index-1][0]
                with Session(engine) as db:
                    existing=db.exec(select(TeamMember).where(TeamMember.team_id==tid,TeamMember.user_id==get_user(email).id,TeamMember.status=="accepted")).first()
                if not existing:
                    with Session(engine) as db: invited=db.exec(select(TeamMember).where(TeamMember.team_id==tid,TeamMember.user_id==get_user(email).id,TeamMember.status=="invited")).first()
                    if not invited: call(client,"post",f"/events/{hack}/teams/{tid}/invite",captain,{"email":email})
                    call(client,"post",f"/events/{hack}/teams/{tid}/join",students[index-1],{})
        for i in range(5):
            with Session(engine) as db:
                reg=db.exec(select(Registration).where(Registration.event_id==hack,
                    Registration.user_id==get_user(STUDENTS[i][0]).id)).first()
            if not reg.qr_hash:
                call(client,"post",f"/events/{hack}/ticket",students[i],{})

        # Completed historical event: authenticated registrations, tickets, time-controlled check-in and follow-up.
        boot=event_ids["Web Development Bootcamp"]
        registrations("Web Development Bootcamp",[1,2,3,4,5],"2026-11-01")
        boot_conv=actors["GDG"][1]
        member_gdg=actors["GDG"][0]
        from backend.models import CheckIn, FeedbackForm, FeedbackResponse, CertificateRelease, ModelRun
        with Session(engine) as db: boot_status=db.get(Event,boot).status
        if boot_status != "completed":
            for i in range(5):
                with Session(engine) as db:
                    reg=db.exec(select(Registration).where(Registration.event_id==boot,Registration.user_id==get_user(STUDENTS[i][0]).id)).first()
                if reg and not reg.qr_hash:
                    with patch("time.time",return_value=stamp("2026-11-01",0)):
                        call(client,"post",f"/events/{boot}/ticket",students[i],{})
            with patch("time.time",return_value=stamp("2026-11-15",9,30)):
                if boot_status=="published":
                    transition(client,boot,boot_conv,"ongoing","Setup opened; bootcamp check-in started")
            # Issue fresh tickets only for participants without a persisted check-in, then scan those tickets.
            codes=[]
            for i in range(5):
                with Session(engine) as db:
                    reg=db.exec(select(Registration).where(Registration.event_id==boot,Registration.user_id==get_user(STUDENTS[i][0]).id)).first()
                    checked=bool(reg and db.exec(select(CheckIn).where(CheckIn.registration_id==reg.id,CheckIn.duplicate==False)).first())
                if not checked:
                    with patch("time.time",return_value=stamp("2026-11-01",0)):
                        codes.append(call(client,"post",f"/events/{boot}/ticket",students[i],{})["code"])
            with patch("time.time",return_value=stamp("2026-11-15",10,0)):
                for code in codes: call(client,"post",f"/events/{boot}/scan",boot_conv,{"code":code,"device":"demo check-in desk"})
        with Session(engine) as db: existing_form=db.exec(select(FeedbackForm).where(FeedbackForm.event_id==boot)).first()
        if not existing_form:
            call(client,"post",f"/events/{boot}/form",member_gdg,{"question":"How useful was the bootcamp, and what should the next session cover?","published":True})
        for i in range(5):
            with Session(engine) as db:
                form=db.exec(select(FeedbackForm).where(FeedbackForm.event_id==boot,FeedbackForm.published==True)).first()
                answered=bool(form and db.exec(select(FeedbackResponse).where(FeedbackResponse.form_id==form.id,FeedbackResponse.user_id==get_user(STUDENTS[i][0]).id)).first())
            if not answered:
                call(client,"post",f"/events/{boot}/feedback",students[i],{"rating":[5,4,5,4,5][i],"comment":"Clear guided practice and helpful examples; more time for the final project would be useful.","consent":True})
        # A valid small PNG receipt goes through the ordinary upload and dual review process.
        from PIL import Image, ImageDraw
        import io
        image=Image.new("RGB",(640,400),"white"); draw=ImageDraw.Draw(image)
        draw.text((30,30),"DEMO RECEIPT · Web Development Bootcamp · INR 1,200",fill="black")
        stream=io.BytesIO(); image.save(stream,format="PNG")
        admin=login(client,ADMIN_EMAIL)
        with Session(engine) as db:
            from backend.models import EventDocument
            receipt_row=db.exec(select(EventDocument).where(EventDocument.event_id==boot,EventDocument.filename=="demo-bootcamp-lab-materials.png")).first()
        receipt={"id":receipt_row.id} if receipt_row else call(client,"post",f"/events/{boot}/documents",member_gdg,{"kind":"receipt","category":"financial","filename":"demo-bootcamp-lab-materials.png","content":base64.b64encode(stream.getvalue()).decode()})
        with Session(engine) as db: receipt_status=db.get(EventDocument,receipt["id"]).status
        if receipt_status=="pending": call(client,"post",f"/events/{boot}/review/document/{receipt['id']}",admin,{"decision":"approved"})
        with Session(engine) as db:
            from backend.models import Expense
            expense=db.exec(select(Expense).where(Expense.event_id==boot,Expense.receipt_id==receipt["id"])).first()
        if not expense:
            call(client,"post",f"/events/{boot}/expenses",member_gdg,{"amount":1200,"category":"Workshop materials","vendor":"Campus Learning Supplies (demo)","receipt_id":receipt["id"]})
            with Session(engine) as db: expense=db.exec(select(Expense).where(Expense.event_id==boot,Expense.receipt_id==receipt["id"])).first()
        if expense.status=="pending": call(client,"post",f"/events/{boot}/review/expense/{expense.id}",admin,{"decision":"approved"})
        with patch("time.time",return_value=stamp("2026-11-15",13,45)):
            with Session(engine) as db: status=db.get(Event,boot).status
            if status=="ongoing": transition(client,boot,boot_conv,"completed","Bootcamp closed; attendance and feedback reconciled")
        with Session(engine) as db: released=db.exec(select(CertificateRelease).where(CertificateRelease.event_id==boot)).first()
        if not released: call(client,"post",f"/events/{boot}/certificates",member_gdg,{})
        with Session(engine) as db: has_report=db.exec(select(ModelRun).where(ModelRun.event_id==boot,ModelRun.model_name=="report")).first()
        if not has_report: call(client,"post",f"/events/{boot}/report",member_gdg,{})
        with Session(engine) as db:
            version=db.get(Event,boot).version
        with Session(engine) as db: audits=db.exec(select(ModelRun).where(ModelRun.event_id==boot,ModelRun.model_name=="integrity_audit").order_by(ModelRun.id.desc())).all()
        audit=({"id":audits[0].id,"fingerprint":audits[0].result["fingerprint"]} if audits else
               call(client,"post",f"/events/{boot}/integrity-audit",member_gdg,{"version":version}))
        with Session(engine) as db: version=db.get(Event,boot).version
        with Session(engine) as db: audit_row=db.get(ModelRun,audit["id"])
        if not audit_row.decision:
            call(client,"post",f"/events/{boot}/integrity-audit/{audit['id']}/review",admin,
                 {"version":version,"decision":"approved","fingerprint":audit["fingerprint"]})

        # Assert the conflict is still pending against a real confirmed reservation.
        with Session(engine) as db:
            from backend.models import VenueReservation
            e1=db.exec(select(Event).where(Event.title=="CodeSprint Hackathon")).first()
            e2=db.exec(select(Event).where(Event.title=="Build with Google AI")).first()
            reservation=db.exec(select(VenueReservation).where(VenueReservation.event_id==e1.id,VenueReservation.status=="confirmed")).first()
            assert e1.status=="published" and e2.status=="recommended" and reservation and reservation.venue_id==e2.venue_id
            assert reservation.start_at < e2.teardown_end_at and e2.setup_start_at < reservation.end_at
            assert db.exec(select(Event).where(Event.title=="Web Development Bootcamp")).first().status=="completed"
        CREDS_PATH.write_text(json.dumps({"database":DATABASE_LABEL,"institute_admin":ADMIN_EMAIL,"credentials":PASSWORDS},indent=2),encoding="utf-8")
        try:
            CREDS_PATH.chmod(0o600)
        except OSError:
            pass
        print(json.dumps({"database":DATABASE_LABEL,"credentials_file":str(CREDS_PATH),"events":event_ids,"conflict":"Build with Google AI remains recommended and blocked by CodeSprint Hackathon"},indent=2))


if __name__ == "__main__":
    main()
