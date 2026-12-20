import tempfile
import time
import unittest
import secrets
from importlib.util import find_spec
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, create_engine
from fastapi.testclient import TestClient
from backend import database
from backend.main import app
from backend.auth import hash_password
from backend.models import Committee, User, VenueReservation, CommitteeTerm
from backend.deps import add


def accounts(engine):
    password = secrets.token_urlsafe(20)
    hashed = hash_password(password)
    with Session(engine) as db:
        for code in ["arts", "sports"]:
            add(db, Committee, code=code, institute_id="north")
        for email, role, group in [
            ("member", "committee_member", 1),
            ("chair", "committee_convenor", 1),
            ("admin", "institute_admin", None),
            ("a", "student", None),
            ("b", "student", None),
            ("other", "committee_convenor", 2),
            ("external", "institute_admin", None),
        ]:
            account = add(
                db,
                User,
                email=email + "@test.edu",
                password_hash=hashed,
                role=role,
                institute_id="south" if email == "external" else "north",
                committee_id=group,
                skills="",
                preference="",
                available_from=0,
                available_to=0,
            )
            if group:
                add(db,CommitteeTerm,user_id=account.id,committee_id=group,role=role)
        db.commit()
    return password


class Workflow(unittest.TestCase):
    def test_default_database_is_separate_from_legacy_file(self):
        self.assertEqual(database.DEFAULT_DB_URL, "sqlite:///./eventify-v4.db")
        self.assertNotEqual(database.DEFAULT_DB_URL, "sqlite:///./eventify-v2.db")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = create_engine(
            "sqlite:///" + str(Path(tmp.name) / "test.db"),
            connect_args={"check_same_thread": False},
        )
        event.listen(engine, "connect", database.configure)
        self.addCleanup(engine.dispose)
        replacement = patch.object(database, "engine", engine)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.password = accounts(engine)
        self.headers = {}
        self.room = dict(name="Hall", capacity=5, location="North", accessible=True)
        self.call("admin", "/venues", self.room)
        now = int(time.time())
        self.plan = dict(
            title="Music",
            outcomes=["PO1", "PO11"],
            description="Workshop",
            event_type="music",
            start_at=now + 600,
            end_at=now + 3600,
            setup_start_at=now - 120,
            teardown_end_at=now + 3700,
            venue_id=1,
            capacity=1,
            expected_attendance=1,
            complexity=1,
            budget_limit=500,
            accessible=True,
        )

    def login(self, who):
        if who not in self.headers:
            response = self.client.post(
                "/login", json={"email": who + "@test.edu", "password": self.password}
            )
            self.headers[who] = {"Authorization": "Bearer " + response.json()["token"]}
        return self.headers[who]

    def call(self, who, path, data=None, status=200):
        path = path if path.startswith("/") else "/events/1/" + path
        resp = self.client.request(
            "GET" if path == "/dashboard" else "POST",
            path,
            json=data,
            headers=self.login(who),
        )
        self.assertEqual(resp.status_code, status, resp.text)
        return resp.json()

    def state(self, who, state, version, status=200, eid=1):
        return self.call(
            who, f"/events/{eid}/state", dict(state=state, version=version), status
        )

    def propose(self):
        eid = self.call("member", "/events", self.plan)["id"]
        self.state("member", "submitted", 1, eid=eid)
        self.state("chair", "recommended", 2, eid=eid)
        return eid

    def test_lifecycle(self):
        self.propose()
        self.assertEqual(self.call("a", "/dashboard")["events"], [])
        self.state("admin", "approved", 3)
        self.assertEqual(
            self.call("a", "/dashboard")["events"][0]["status"], "published"
        )
        self.call("a", "register")
        self.assertEqual(self.call("b", "register")["status"], "waitlisted")
        self.call("b", "ticket", status=409)
        self.call("a", "cancel")
        ticket = self.call("b", "ticket")
        self.call(
            "member",
            "documents",
            dict(filename="bad.jpg", kind="receipt", content="YWJj"),
            422,
        )
        self.call(
            "member",
            "documents",
            dict(filename="receipt.png", kind="receipt", content=ticket["png"]),
        )
        self.call("admin", "review/document/2", dict(decision="approved"))
        self.call(
            "member",
            "expenses",
            dict(amount=150, vendor="North", category="food", receipt_id=2),
        )
        pending=self.call("admin","/dashboard")["events"][0]["metrics"]
        self.assertEqual((pending["pending"],pending["spent"]),(150,0))
        self.call("admin", "review/expense/1", dict(decision="approved"))
        for who in ("admin","chair","member"):
            current=self.call(who,"/dashboard")
            metrics=current["events"][0]["metrics"]
            self.assertEqual((metrics["approved"],metrics["pending"],metrics["spent"]),(500,0,150))
            self.assertEqual(current["committees"][0]["metrics"]["spent"],150)
        self.call("member","form",dict(question="Draft question",published=False))
        self.assertIsNone(self.call("b","/dashboard")["events"][0]["feedback"])
        self.assertEqual(self.call("chair","/dashboard")["events"][0]["feedback_draft"]["question"],"Draft question")
        self.call("chair", "form", dict(question="Rate the event"))
        for removed in ("/availability/member","assign","workforce","release/1"):
            self.call("chair",removed,{},404)
        score = self.call("member", "integrity")
        self.assertEqual(len(score["result"]["factors"]), 6)
        self.state("chair", "ongoing", 5)
        self.call("member", "scan", dict(code=ticket["code"]))
        self.call("chair", "scan", dict(code=ticket["code"]), 409)
        self.call("b", "feedback", dict(rating=4, comment="Nice", consent=True))
        self.call("b", "complaints", dict(message="Noise"))
        self.call("chair", "complaints/1", dict(message="Resolved"))
        self.state("chair", "completed", 6)
        report = self.call("chair", "report")
        for key, value in dict(
            attendance=1, spent=150, average_rating=4, unresolved=0
        ).items():
            self.assertEqual(report["result"][key], value)
        self.call("admin", "review/run/" + str(report["id"]), dict(decision="approved"))
        self.assertEqual(
            self.call("admin", "/dashboard")["events"][0]["runs"][-1]["decision"],
            "approved",
        )

    def test_permissions(self):
        self.assertEqual(self.client.get("/dashboard").status_code, 401)
        self.propose()
        for who in ["other", "external", "a", "member", "chair"]:
            self.state(who, "approved", 3, 403)
        self.state("admin", "approved", 2, 409)
        self.call("other", "report", status=403)
        self.call("member", "report", status=409)
        self.call("chair", "/logout")
        self.call("chair", "/dashboard", status=401)

    def test_conflict(self):
        self.propose()
        self.propose()
        self.state("admin", "approved", 3)
        self.state("admin", "approved", 3, 409, 2)
        for capacity in [9, 4, 6, 3]:
            self.call("admin", "/venues", dict(self.room, capacity=capacity))
        other = dict(
            self.plan,
            setup_start_at=self.plan["end_at"],
            start_at=self.plan["teardown_end_at"],
            end_at=self.plan["end_at"] + 600,
            teardown_end_at=self.plan["end_at"] + 700,
        )
        result = self.call("member", "/availability", other)
        self.assertTrue(result["issues"])
        self.assertEqual([x["id"] for x in result["alternatives"]], [5, 3, 4])
        with Session(database.engine) as db, self.assertRaises(IntegrityError):
            add(
                db,
                VenueReservation,
                event_id=2,
                venue_id=1,
                start_at=other["setup_start_at"],
                end_at=other["end_at"],
                created_by=3,
                status="confirmed",
            )

    def test_capacity_race(self):
        self.propose()
        self.state("admin", "approved", 3)
        for who in ["a", "b"]:
            self.login(who)
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(lambda who: self.call(who, "register")["status"], ["a", "b"])
            )
        self.assertCountEqual(results, ["confirmed", "waitlisted"])

    def test_team_consent(self):
        self.plan["capacity"] = 2
        self.propose()
        self.state("admin", "approved", 3)
        self.call("a", "register")
        self.call("b", "register")
        self.call("a", "teams", dict(name="Jazz"))
        self.call("b", "teams/1/join", status=403)
        self.call("a", "teams/1/invite", dict(email="b@test.edu"))
        self.call("b", "teams/1/join")
        self.assertEqual(
            self.call("b", "/dashboard")["events"][0]["team"]["name"], "Jazz"
        )
        self.call("a", "cancel")
        info = self.call("b", "/dashboard")["events"][0]
        self.assertIsNone(info["team"])
        self.assertEqual(info["registration"], "confirmed")

    def test_draft_revision_and_cancellation(self):
        self.call("member", "/events", self.plan)
        updated = dict(self.plan, version=1, title="Revised")
        self.call("chair", "revise", updated, 403)
        self.call("member", "revise", updated)
        self.call("member", "revise", updated, 409)
        self.state("member", "submitted", 2)
        self.state("chair", "recommended", 3)
        self.state("admin", "approved", 4)
        self.call("a", "register")
        self.call("chair", "state", dict(state="cancelled", version=6, note="Weather"))
        self.call("a", "ticket", status=409)
        self.assertEqual(self.call("member", "/availability", self.plan)["issues"], [])

    def test_onboarding(self):
        data = dict(email="new@test.edu", role="committee_member", committee="arts")
        self.call("member", "/invite", data, 403)
        code = self.call("admin", "/invite", data)["code"]
        credentials = dict(email=data["email"], password=self.password)
        self.assertEqual(self.client.post("/login", json=credentials).status_code, 401)
        self.assertEqual(
            self.client.post(
                "/activate", json=dict(credentials, code=code)
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/activate", json=dict(credentials, code=code)
            ).status_code,
            403,
        )
        self.call("admin", "/invite", data, 409)
        self.assertEqual(self.call("new", "/events", self.plan)["committee_id"], 1)

    def test_return_revise_priority_and_files(self):
        import base64
        import io
        from docx import Document
        from pypdf import PdfWriter

        pdf = PdfWriter()
        pdf.add_blank_page(width=100, height=100)
        stream = io.BytesIO()
        pdf.write(stream)
        attachment = dict(
            filename="brief.pdf", content=base64.b64encode(stream.getvalue()).decode()
        )
        self.call("member", "/events", dict(self.plan, outcomes=["PO13"]), 422)
        self.call(
            "member",
            "/events",
            dict(self.plan, attachment=dict(filename="bad.pdf", content="YWJj")),
            422,
        )
        self.call("member", "/events", dict(self.plan, attachment=attachment))
        self.call(
            "member", "state", dict(state="submitted", version=1, urgent=True), 403
        )
        self.state("member", "submitted", 1)
        self.state("chair", "changes_requested", 2, 422)
        self.call(
            "chair",
            "state",
            dict(state="changes_requested", version=2, note="Revise the title"),
        )
        info = self.call("member", "/dashboard")["events"][0]
        self.assertEqual(info["history"][-1]["note"], "Revise the title")
        self.call("member", "revise", dict(self.plan, version=3, title="Music night"))
        self.state("member", "submitted", 4)
        self.call("other", "revise", dict(self.plan, version=5), 403)
        self.call(
            "chair", "revise", dict(self.plan, version=5, title="New music night")
        )
        self.state("chair", "recommended", 5, 409)
        self.call("chair", "state", dict(version=6, state="recommended", urgent=True))
        e = self.call("admin", "/dashboard")["events"][0]
        self.assertTrue(e["urgent"])
        self.assertEqual(e["outcomes"], ["PO1", "PO11"])
        self.assertEqual(self.call("a", "/dashboard")["events"], [])
        path = "/events/1/documents/"
        word = path + str(e["proposal_id"])
        content = self.client.get(word, headers=self.login("admin")).content
        doc = Document(io.BytesIO(content))
        text = " ".join(p.text for p in doc.paragraphs)
        self.assertIn("New music night", text)
        self.assertIn("Project Management & Finance", text)
        self.assertEqual(
            self.client.get(
                path + str(e["attachment_id"]), headers=self.login("chair")
            ).content,
            stream.getvalue(),
        )
        self.assertEqual(
            self.client.get(word, headers=self.login("other")).status_code, 403
        )
        self.state("admin", "approved", 7)
        self.assertEqual(
            self.client.get(word, headers=self.login("a")).status_code, 403
        )
        self.assertEqual(self.call("a", "register")["status"], "confirmed")

    def test_browser_session(self):
        for path in ["/", "/login", "/activate"]:
            self.assertEqual(self.client.get(path).status_code, 200)
        res = self.client.post(
            "/session", json={"email": "member@test.edu", "password": self.password}
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("HttpOnly", res.headers["set-cookie"])
        self.assertNotIn("token", res.json())
        target = res.json()["destination"]
        headers = {"X-Eventify-Session": target.split("/")[-1]}
        self.assertEqual(self.client.get(target).status_code, 200)
        self.assertEqual(
            self.client.get("/dashboard", headers=headers).json()["account"]["role"],
            "committee_member",
        )
        self.assertEqual(self.client.get("/dashboard").status_code, 401)
        self.assertEqual(
            self.client.post("/logout", headers=headers, json={}).status_code, 200
        )
        self.assertEqual(
            self.client.get(target, follow_redirects=False).status_code, 303
        )
        self.assertEqual(
            self.client.get("/dashboard", headers=headers).status_code, 401
        )


    @unittest.skipUnless(find_spec("zxingcpp"), "Native zxing-cpp QR decoder not installed")
    def test_photo_scan(self):
        self.propose()
        self.state("admin","approved",3)
        self.call("a","register")
        t=self.call("a","ticket")
        self.state("chair","ongoing",5)
        self.call("chair","scan-photo",{"content":t["png"]})
        self.assertEqual(self.call("a","/dashboard")["events"][0]["registration"],"checked_in")

    def test_admin_return_and_publication_preferences(self):
        self.call("a","/student/preferences",dict(display_name="Student A",interests="Music",event_notifications=True))
        self.call("b","/student/preferences",dict(interests="sports",event_notifications=True))
        self.call("member","/student/preferences",{},403)
        self.call("member","/events",self.plan)
        self.assertEqual(self.call("admin","/dashboard")["events"],[])
        self.state("member","submitted",1)
        self.state("chair","recommended",2)
        self.call("admin","state",dict(state="admin_changes_requested",version=3,note="Change the event title"))
        self.assertEqual(self.call("a","/dashboard")["events"],[])
        self.call("chair","revise",dict(self.plan,version=4,title="Music revised"))
        self.assertEqual(self.call("admin","/dashboard")["events"],[])
        self.state("chair","recommended",5)
        self.state("admin","approved",6)
        self.assertTrue(any("New music event" in n["message"] for n in self.call("a","/dashboard")["notifications"]))
        self.assertFalse(self.call("b","/dashboard")["notifications"])
        other=self.call("other","/dashboard")
        self.assertEqual(other["events"],[])
        self.assertEqual(other["calendar"][0]["title"],"Music revised")
        self.assertEqual(self.call("external","/dashboard")["calendar"],[])
        self.assertEqual(self.client.get("/events/1/documents/1",headers=self.login("other")).status_code,403)

    def test_team_certificate_feedback_and_analytics(self):
        from io import BytesIO
        from pypdf import PdfReader
        self.plan.update(capacity=2,expected_attendance=2,registration_mode="team",team_max_size=2)
        self.propose()
        self.state("admin","approved",3)
        self.call("a","/student/preferences",dict(display_name="Student A"))
        self.call("a","register")
        self.call("b","register")
        self.call("a","ticket",status=409)
        self.call("a","teams",dict(name="Music team"))
        self.call("a","teams/1/invite",dict(email="b@test.edu"))
        self.call("b","teams/1/join")
        t=self.call("a","ticket")
        self.call("chair","form",dict(question="How was the event?"))
        self.call("member","certificates",{},409)
        self.state("chair","ongoing",5)
        self.call("chair","scan",dict(code=t["code"]))
        self.state("chair","completed",6)
        self.call("member","certificates",{})
        self.call("b","feedback",dict(rating=4,comment="Great",consent=True),403)
        route="/events/1/certificate"
        self.assertEqual(self.client.get(route,headers=self.login("a")).status_code,403)
        self.call("a","feedback",dict(rating=5,comment="Great content and venue",consent=True))
        self.call("a","feedback",dict(rating=4,comment="Another",consent=True),409)
        self.assertEqual(self.client.get(route,headers=self.login("b")).status_code,403)
        self.assertEqual(self.client.get(route,headers=self.login("other")).status_code,403)
        pdf=self.client.get(route,headers=self.login("a"))
        self.assertEqual(pdf.status_code,200)
        self.assertIn("Student A",PdfReader(BytesIO(pdf.content)).pages[0].extract_text())
        info=self.call("a","/dashboard")["events"][0]
        self.assertTrue(info["certificate_code"])
        result=self.call("chair","feedback-analysis")["result"]
        self.assertEqual(result["average_rating"],5)
        self.assertEqual(result["mentioned_topics"]["venue"],1)
        metrics=self.call("admin","/dashboard")["committees"][0]["metrics"]
        self.assertEqual(metrics["attended"],1)
        self.assertEqual(metrics["approved"],500)
        self.assertEqual(metrics["average_rating"],5)
        self.call("admin","/committees/1",dict(code="arts",name="Art",category="Culture",
                  academic_year="2026-2027",active=False))
        self.assertEqual(self.client.get(route,headers=self.login("a")).status_code,200)
        self.assertEqual(self.call("admin","/dashboard")["events"][0]["status"],"completed")
        self.call("chair","/dashboard",status=403)

    def test_schedule_warning_and_individual_event(self):
        self.plan["registration_mode"]="individual"
        self.propose()
        self.state("admin","approved",3)
        self.call("admin","/venues",dict(self.room,name="Second Hall"))
        self.plan.update(title="Another",venue_id=2)
        self.propose()
        self.state("admin","approved",3,409,eid=2)
        self.call("admin","/events/2/state",dict(state="approved",version=3,acknowledge_overlap=True))
        self.call("a","register")
        self.call("a","teams",dict(name="Invalid"),409)
        quick=self.call("chair","/venues/check",dict(event_type="music",venue_id=1,capacity=2,start_at=self.plan["start_at"],end_at=self.plan["end_at"]))
        self.assertTrue(quick["issues"])

    def test_model_refuses_to_invent_prediction(self):
        self.propose()
        run=self.call("member","success-prediction")
        self.assertEqual(run["result_source"],"insufficient_data")
        self.assertEqual(run["result"]["eligible_events"],0)
        self.call("other","success-prediction",status=403)

    def test_v2_migration_preserves_event(self):
        self.call("member","/events",self.plan)
        with database.engine.begin() as conn:
            for table in ("certificateaward","certificaterelease","studentsettings"):
                conn.exec_driver_sql("DROP TABLE "+table)
            conn.exec_driver_sql("ALTER TABLE event DROP COLUMN team_max_size")
            conn.exec_driver_sql("ALTER TABLE event DROP COLUMN registration_mode")
            conn.exec_driver_sql("PRAGMA user_version=2")
        database.migrate()
        with database.engine.connect() as conn:
            self.assertEqual(conn.exec_driver_sql("PRAGMA user_version").scalar(),9)
        e=self.call("member","/dashboard")["events"][0]
        self.assertEqual(e["title"],self.plan["title"])
        self.assertEqual(e["registration_mode"],"open")

    def test_trained_model_uses_historical_outcomes(self):
        from backend.models import Event, FeedbackForm, FeedbackResponse, Registration, Budget
        with Session(database.engine) as db:
            extra=add(db,User,email="c@test.edu",password_hash=hash_password(self.password),role="student",
                      institute_id="north",committee_id=None,skills="",preference="",available_from=0,available_to=0)
            for i in range(10):
                successful=i<5
                e=add(db,Event,title="Historical "+str(i),description="Synthetic fixture",event_type="music",
                      committee_id=1,created_by=1,start_at=self.plan["start_at"]-100000-i*10000,
                      end_at=self.plan["end_at"]-100000-i*10000,setup_start_at=self.plan["setup_start_at"]-100000-i*10000,
                      teardown_end_at=self.plan["teardown_end_at"]-100000-i*10000,venue_id=1,capacity=5,
                      expected_attendance=3 if successful else 5,budget_limit=500,complexity=1 if successful else 5,
                      accessible=True,visibility="institute",status="completed",version=1)
                add(db,Budget,event_id=e.id,planned=500)
                form=add(db,FeedbackForm,event_id=e.id,question="Rating")
                for uid in (4,5,extra.id):
                    add(db,Registration,event_id=e.id,user_id=uid,status="checked_in")
                    add(db,FeedbackResponse,form_id=form.id,user_id=uid,rating=5 if successful else 2,comment="Synthetic")
            db.commit()
        e=self.call("member","/events",self.plan)
        run=self.call("member",f"/events/{e['id']}/success-prediction")
        self.assertEqual(run["result_source"],"trained_knn")
        self.assertEqual(run["result"]["training_events"],10)
        self.assertIn("neighbor_support_pct",run["result"])
        prediction=self.call("member","/member/success",self.success_inputs())
        self.assertIn("Classification",prediction["Prediction"])

    def test_supporting_document_authorization(self):
        from pypdf import PdfWriter
        from io import BytesIO
        import base64
        self.propose()
        out=BytesIO()
        writer=PdfWriter()
        writer.add_blank_page(width=100,height=100)
        writer.write(out)
        content=out.getvalue()
        self.call("member","files",dict(filename="agenda.pdf",content=base64.b64encode(content).decode()))
        e=self.call("chair","/dashboard")["events"][0]
        file=next(d for d in e["documents"] if d["filename"]=="agenda.pdf")
        route="/events/1/documents/"+str(file["id"])
        preview = route + "/preview"
        self.assertEqual(self.client.get(preview, headers=self.login("chair")).json(), {"text": ""})
        for actor in ("other", "external", "a"):
            self.assertEqual(self.client.get(preview, headers=self.login(actor)).status_code, 403)
        self.assertEqual(self.client.get(route,headers=self.login("chair")).content,content)
        self.assertEqual(self.client.get(route,headers=self.login("other")).status_code,403)
        self.assertEqual(self.client.get(route,headers=self.login("a")).status_code,403)

    def success_inputs(self):
        return dict(event_type="music", expected_attendance=5, complexity=2, duration=1.5,
                    registration_mode="individual", capacity=5, budget_limit=500,
                    publicity="Low", days=3, experience="No", organizers=1, collaboration="No")

    def test_day_booking_and_finder(self):
        from datetime import datetime, timedelta, timezone
        day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(days=3)
        self.plan = {k:v for k,v in self.plan.items() if not k.endswith("_at")}
        self.plan.update(event_date=str(day),registration_mode="individual")
        self.call("member","/events",dict(self.plan,start_at=123),422)
        self.call("member","/events",dict(self.plan,registration_mode="team"),422)
        self.call("member","/events",dict(self.plan,outcomes=["PO1","PSO1"]),422)
        self.call("member","/events",dict(self.plan,event_date="2027-02-30"),422)
        self.propose()
        self.state("admin","approved",3)
        e = self.call("member","/dashboard")["events"][0]
        self.assertEqual(e["start_at"] % 86400, 66600)
        self.assertEqual(e["end_at"] - e["start_at"], 86400)
        preview = self.client.get("/events/1/documents/1/preview",headers=self.login("member")).json()["text"]
        self.assertIn(str(day),preview)
        self.assertNotIn("PSO",preview)
        self.call("member","/events",self.plan,409)
        query=dict(event_date=str(day),event_type="music",expected_attendance=3,preferred=1,accessible=True)
        result=self.call("member","/member/venues",query)
        self.assertIn("conflict",next(iter(result.values()))["Booking"])
        self.call("member","/events",dict(self.plan,event_date=str(day+timedelta(days=1))))

    def test_member_directory_and_independent_tools(self):
        profile=dict(full_name="Example Member",department="Arts",designation="Secretary",contact="+91 1234567890")
        self.call("a","/member/profile",profile,403)
        self.call("member","/member/profile",profile)
        self.assertEqual(self.call("member","/dashboard")["committees"][0]["members"][0]["contact"],profile["contact"])
        self.assertNotIn(profile["contact"],str(self.call("other","/dashboard")))
        self.assertNotIn(profile["contact"],str(self.call("admin","/dashboard")))
        result=self.call("member","/member/success",self.success_inputs())
        self.assertIn("Insufficient data",result["Prediction"])
        data=dict(source="CSV upload",csv_text="rating,comment\n5,content\n2,late\n3,venue")
        report=self.call("member","/member/feedback",data)
        self.assertEqual(report["Feedback"]["Responses"],3)
        self.assertEqual(report["Potential complaints · low ratings"],{"timing":1})
        self.call("member","/member/feedback",dict(data,csv_text="rating,comment\n6,no"),422)
        self.call("a","/member/feedback",data,403)
        workload=dict(event_type="music",expected_attendance=22,complexity=2,duration=2,venues=1,
                      activities=2,registration_mode="team",responsibilities="photography")
        result=self.call("member","/member/workforce",workload)
        self.assertEqual(result["Task requirements"]["photography"],1)
        self.propose()
        self.assertEqual(result,self.call("chair","/member/workforce",workload))
        self.assertNotIn("assignments",self.call("member","/dashboard")["events"][0])

    def test_annual_appointments_and_isolation(self):
        from datetime import date, timedelta
        from backend.auth import today_ist
        today = date.fromisoformat(today_ist())
        tomorrow = today + timedelta(days=1)
        self.call("member","/events",self.plan)
        self.state("member","submitted",1)
        self.call("other","/events",dict(self.plan,title="Sports day"))
        self.assertEqual([e["title"] for e in self.call("other","/dashboard")["events"]],["Sports day"])
        self.call("other","state",dict(state="recommended",version=2),403)
        self.login("chair")
        term=dict(user_id=6,committee_id=1,academic_year=f"{today.year}-{today.year+1}",
                  starts=str(tomorrow),ends=str(today+timedelta(days=365)))
        self.call("member","/appointments",term,403)
        self.call("external","/appointments",term,403)
        self.call("admin","/appointments",term,409)
        self.call("admin","/appointments",dict(term,replace=True))
        self.assertEqual(self.call("chair","/dashboard")["events"][0]["title"],"Music")
        with patch("backend.auth.today_ist",return_value=str(tomorrow)):
            self.call("chair","/dashboard",status=401)
            self.call("chair","state",dict(state="recommended",version=2),401)
            self.call("other","/events/2/revise",dict(self.plan,version=1),403)
            self.assertEqual([e["title"] for e in self.call("other","/dashboard")["events"]],["Music"])
            self.state("other","recommended",2)
            self.state("admin","approved",3)
        with patch("backend.auth.today_ist",return_value=str(today+timedelta(days=366))):
            self.call("other","/dashboard",status=401)
        self.assertTrue(any(t["ends"]==str(today) for t in self.call("admin","/dashboard")["appointments"]["terms"]))

    def test_faculty_invitation_replacement_and_history(self):
        from datetime import date, timedelta
        from backend.auth import today_ist
        today=date.fromisoformat(today_ist())
        self.propose()
        self.login("chair")
        email="incoming@test.edu"
        code=self.call("admin","/invite",dict(email=email,committee="arts",role="committee_convenor"))["code"]
        credentials=dict(email=email,password=self.password)
        self.assertEqual(self.client.post("/activate",json=dict(credentials,code=code)).status_code,200)
        self.assertEqual(self.client.post("/login",json=credentials).status_code,403)
        records=self.call("admin","/dashboard")["appointments"]
        uid=next(p["id"] for p in records["people"] if p["email"]==email)
        term=dict(user_id=uid,committee_id=1,academic_year=f"{today.year}-{today.year+1}",
                  starts=str(today),ends=str(today+timedelta(days=200)),replace=True)
        self.call("admin","/appointments",dict(term,user_id=4),403)
        self.call("admin","/appointments",dict(term,academic_year="2020-2021"),422)
        result=self.call("admin","/appointments",term)
        self.call("chair","/dashboard",status=401)
        dashboard=self.call("incoming","/dashboard")
        self.assertEqual(dashboard["events"][0]["reviewers"]["2"],"chair@test.edu")
        self.assertNotIn("chair@test.edu",[m["email"] for m in dashboard["committees"][0]["members"]])
        self.call("admin","state",dict(version=3,state="admin_changes_requested",note="More detail"))
        self.assertTrue(any("More detail" in n["message"] for n in self.call("incoming","/dashboard")["notifications"]))
        self.call("incoming","revise",dict(self.plan,version=4))
        self.state("incoming","recommended",5)
        self.state("admin","approved",6)
        self.call("a","register")
        other=self.call("other","/dashboard")
        self.assertFalse(other["events"])
        self.assertEqual(other["calendar"][0]["title"],self.plan["title"])
        self.assertNotIn("attendance",other["calendar"][0])
        self.call("other","scan",dict(code="unrelated"),403)
        self.call("admin",f"/appointments/{result['id']}/end",{})
        self.call("incoming","/dashboard",status=401)

    def test_member_term_limits_and_post(self):
        from datetime import date, timedelta
        from backend.auth import today_ist
        day = date.fromisoformat(today_ist())
        self.propose()
        self.call("other","/events",dict(self.plan,title="Other proposal"))
        self.login("member")
        self.call("member","/member/profile",dict(full_name="Member",department="Arts",
                  designation="Chair",contact="123456789",committee_id=2),422)
        data=dict(user_id=1,committee_id=2,academic_year=f"{day.year}-{day.year+1}",
                  starts=str(day),ends=str(day+timedelta(days=90)),designation="Secretary",replace=True)
        self.call("admin","/appointments",data)
        member=self.call("member","/dashboard")
        self.assertEqual([e["title"] for e in member["events"]],["Other proposal"])
        self.assertFalse(member["notifications"])
        self.assertEqual(member["committees"][0]["members"][0]["designation"],"Secretary")
        self.assertEqual(member["committees"],self.call("other","/dashboard")["committees"])
        self.assertEqual(self.client.get("/events/1/documents/1",headers=self.login("member")).status_code,403)
        self.call("member","/events/2/state",dict(state="cancelled",note="Wrong role",version=1),403)
        with patch("backend.auth.today_ist",return_value=str(day+timedelta(days=91))):
            self.call("member","/dashboard",status=401)

    def test_admin_directory_and_venues(self):
        from backend.auth import today_ist
        from datetime import date, timedelta
        day=date.fromisoformat(today_ist())
        info=dict(code="arts2",name="Visual Arts",category="Arts",description="Workshops",
                  academic_year=f"{day.year}-{day.year+1}",active=True)
        self.call("member","/committees",info,403)
        group=self.call("admin","/committees",info)
        self.call("admin","/committees",info,409)
        url=f"/committees/{group['id']}"
        self.call("external",url,info,404)
        self.call("admin",url,dict(info,active=False))
        self.call("admin",url,dict(info,faculty_id=2,starts=str(day),ends=str(day+timedelta(days=180)),replace=True))
        self.assertEqual(self.call("chair","/dashboard")["committees"][0]["name"],info["name"])
        path="/committees/1/members"
        self.assertEqual(self.client.get(path,headers=self.login("external")).status_code,404)
        people=self.client.get(path,headers=self.login("admin")).json()
        self.call("admin",path+"/"+str(people[0]["id"]),dict(designation="Treasurer"))
        self.assertEqual(self.call("member","/dashboard")["committees"][0]["members"][0]["designation"],"Treasurer")
        self.call("external","/venues/1",dict(self.room,active=True),404)
        self.call("admin","/venues/1",dict(self.room,active=False))
        self.assertFalse(self.call("member","/dashboard")["venues"])
        self.call("admin","/venues/1",dict(self.room,active=True,capacity=40))
        self.assertEqual(self.call("member","/dashboard")["venues"][0]["capacity"],40)

    def test_overnight_buffer_and_operating_hours(self):
        from backend.committee import day_bounds
        from backend.auth import today_ist
        midnight = day_bounds(today_ist())[0] + 3*86400
        self.plan.update(start_at=midnight-1800, end_at=midnight+1800,
                         setup_start_at=midnight-3600, teardown_end_at=midnight+2700)
        data = dict(start_at=midnight+2699, end_at=midnight+3600, reason="Maintenance")
        self.call("admin", "/venues/1/blocks", data)
        with patch("backend.committee.SLOT_HOURS", {"north": [8, 18]}):
            check = self.call("member", "/availability", self.plan)
        self.assertEqual(check["conflicts"][0]["code"], "maintenance")
        self.assertEqual(check["slots"][0]["setup_start_at"], midnight+8*3600)
        quick = {k:self.plan[k] for k in ("venue_id", "event_type", "start_at", "end_at", "capacity",
                                          "setup_start_at", "teardown_end_at")}
        self.assertEqual(self.call("chair", "/venues/check", quick)["issues"], check["issues"])
        quick.pop("venue_id")
        quick["expected_attendance"] = quick.pop("capacity")
        result = self.call("chair", "/member/venues", dict(quick, accessible=True))
        self.assertIn("Unavailable", next(iter(result.values()))["Booking"])

    def test_facilities_and_slots(self):
        self.call("admin", "/venues", dict(self.room, name="Lab", facilities="WiFi, PA", allowed_types="music"))
        self.plan["required_facilities"] = [" WIFI ", "wifi", "PA"]
        result = self.call("member", "/availability", self.plan)
        self.assertIn("Facilities unconfirmed", result["issues"][0])
        self.assertEqual([r["id"] for r in result["alternatives"]], [2])
        self.assertTrue(result["slots"])
        for slot in result["slots"]:
            self.assertEqual(slot["id"], 2)
            for key in ("start_at", "end_at", "setup_start_at", "teardown_end_at"):
                self.assertEqual(slot[key]-self.plan[key], slot["shift"])
        self.plan["venue_id"] = 2
        self.propose()
        self.state("admin", "approved", 3)
        self.call("admin", "/venues/2", dict(self.room, active=True, facilities="WiFi"), 409)
        self.assertEqual(self.call("member", "/dashboard")["events"][0]["required_facilities"], ["pa", "wifi"])
        self.call("member", "/availability", dict(self.plan, required_facilities=["  "]), 422)
        self.call("member", "/availability", dict(self.plan, teardown_end_at=self.plan["start_at"]+15*86400), 422)

    def test_maintenance_scope_and_release(self):
        self.propose()
        path = "/venues/1/blocks"
        data = dict(start_at=self.plan["teardown_end_at"]-1, end_at=self.plan["teardown_end_at"]+1000,
                    reason="Private equipment details")
        self.call("external", path, data, 404)
        self.call("member", path, data, 403)
        block = self.call("admin", path, data)
        self.call("admin", path, data, 409)
        self.state("admin", "approved", 3, 409)
        for actor in ("chair", "a", "external"):
            self.assertNotIn(data["reason"], str(self.call(actor, "/dashboard")))
        release = f"{path}/{block['id']}/release"
        self.call("external", release, {}, 404)
        self.call("admin", release, {})
        self.state("admin", "approved", 3)
        self.call("admin", path, data, 409)
        self.call("admin", path, dict(data, start_at=self.plan["teardown_end_at"]))

    def test_timed_suggestion_and_pending_privacy(self):
        self.propose()
        check = self.call("other", "/availability", self.plan)
        self.assertTrue(check["pending"])
        self.assertFalse(check["issues"])
        self.assertNotIn(self.plan["title"], str(check))
        slot = check["slots"][0]
        timing = {key: slot[key] for key in ("start_at", "end_at", "setup_start_at", "teardown_end_at")}
        request = dict(state="admin_changes_requested", version=3, note="Please consider a later time",
                       suggestion=dict(timing, venue_id=1))
        self.call("chair", "state", request, 403)
        self.call("admin", "state", request)
        self.call("admin", "state", request, 409)
        e = self.call("chair", "/dashboard")["events"][0]
        self.assertEqual(e["suggestions"][0]["event_version"], 3)
        self.assertEqual(e["start_at"], self.plan["start_at"])
        self.assertFalse(self.call("admin", "/dashboard")["reservations"])
        self.call("chair", "revise", dict(self.plan, **timing, version=4))
        e = self.call("chair", "/dashboard")["events"][0]
        self.assertEqual(e["suggestions"][0]["status"], "accepted")
        self.assertEqual([h["start_at"] for h in e["schedule_history"]], [self.plan["start_at"], timing["start_at"]])
        self.state("chair", "recommended", 5)
        self.state("admin", "approved", 6)
        self.assertEqual(self.call("admin", "/dashboard")["reservations"][0]["start_at"], timing["setup_start_at"])

    def test_analytics_scope_and_cohorts(self):
        def metrics(who,path="/analytics/committee/1"):
            return self.client.get(path,headers=self.login(who))
        for who in ("a","other","external"):
            self.assertIn(metrics(who).status_code,(403,404))
        self.assertEqual(metrics("member","/analytics/institute").status_code,403)
        self.assertIsNone(metrics("admin").json()["completion_percent"])
        self.propose()
        self.state("admin","approved",3)
        self.call("a","register")
        ticket=self.call("a","ticket")
        self.state("chair","ongoing",5)
        self.call("member","scan",dict(code=ticket["code"]))
        self.state("chair","completed",6)
        report=metrics("admin","/analytics/institute?status=completed").json()
        self.assertEqual(report["unique_people"],1)
        self.assertEqual(report["completion_percent"],100)
        self.assertEqual(report["attendance_percent"],100)
        self.assertIsNone(report["feedback_mean"])
        self.assertIsNone(report["venues"][0]["utilization"])
        self.assertEqual(report["turnaround"]["submitted_to_approved"]["count"],1)
        self.assertEqual(metrics("chair","/analytics/committee/1?academic_year=1990-1991").json()["total"],0)
        self.assertEqual(metrics("admin","/analytics/institute?end=2020-01-01").json()["total"],0)
        self.assertEqual(metrics("admin","/analytics/institute?venue=999").status_code,404)

    def test_handover_scope_and_template(self):
        self.propose()
        self.state("admin","approved",3)
        self.state("chair","ongoing",5)
        self.state("chair","completed",6)
        path="/committees/1/handover"
        draft=dict(summary="Annual review",risks="Rain",lessons="Use indoor venues",template_event_id=1)
        self.call("other",path,draft,403)
        record=self.call("member",path,draft)
        def get(who):
            return self.client.get(path,headers=self.login(who))
        self.assertFalse(get("admin").json()["records"])
        self.assertEqual(get("external").status_code,404)
        self.assertEqual(get("a").status_code,403)
        self.assertNotIn("start_at",record["template"])
        decision=dict(version=1,decision="published")
        self.call("member","/handover/1/review",decision,403)
        self.call("chair","/handover/1/review",decision)
        self.call("chair","/handover/1/review",decision,409)
        self.assertEqual(get("admin").json()["records"][0]["reviewer"],2)
        self.assertEqual(self.call("member",path,draft)["version"],2)

    def test_integrity_snapshot_review(self):
        self.plan["budget_limit"]=0
        self.propose()
        self.state("admin","approved",3)
        self.state("chair","ongoing",5)
        self.call("member","integrity-audit",dict(version=6),409)
        self.state("chair","completed",6)
        for who in ("a","admin","other","external"):
            self.call(who,"integrity-audit",dict(version=7),403)
        audit=self.call("member","integrity-audit",dict(version=7))
        self.assertIsNone(audit["metrics"]["response_percent"])
        self.assertEqual(audit["metrics"]["remaining"],0)
        route="/events/1/integrity-audit/"+str(audit["id"])
        def inspect():
            return self.client.get(route,headers=self.login("admin")).json()
        self.assertFalse(inspect()["stale"])
        decision=dict(version=7,decision="approved",fingerprint=audit["fingerprint"])
        self.call("admin",route+"/review",decision)
        self.call("admin",route+"/review",decision,409)
        self.assertEqual(inspect()["decision"],"approved")
        with database.engine.begin() as conn:
            with self.assertRaises(IntegrityError):
                conn.exec_driver_sql("UPDATE modelrun SET result='{}' WHERE model_name='integrity_audit'")
            conn.exec_driver_sql("UPDATE eventdocument SET content=X'0102' WHERE id=1")
        self.assertTrue(inspect()["stale"])
        self.assertEqual(inspect()["result"]["fingerprint"],audit["fingerprint"])
        updated=self.call("chair","integrity-audit",dict(version=7))
        self.assertTrue(updated["blockers"])

    def test_readiness_scope_and_version(self):
        preview = self.call("member","/readiness/preview",self.plan)
        self.assertFalse(preview["blockers"])
        self.call("member","/events",self.plan)
        def get(actor):
            return self.client.get("/events/1/readiness",headers=self.login(actor))
        for who in ("other","admin","a","external"):
            self.assertEqual(get(who).status_code,403)
        draft = get("chair").json()
        self.assertEqual(len(draft["history"]),1)
        self.assertFalse(draft["history"][0]["stale"])
        self.call("member","readiness",dict(version=0),422)
        self.call("member","readiness",dict(version=2),409)
        self.call("member","readiness",dict(version=1))
        self.state("member","submitted",1)
        self.state("chair","recommended",2)
        result = get("admin").json()
        self.assertTrue(result["history"][0]["stale"])
        self.assertFalse(result["blockers"])
        self.state("admin","approved",3)
        self.assertEqual(get("member").json()["stage"],"execution")

    def test_origin_rate_limit_and_health(self):
        self.assertEqual(self.client.get("/ready").status_code,200)
        data=dict(email="nobody@test.edu",password="invalid")
        response=self.client.post("/activate",json=dict(data,code="private-code"))
        self.assertEqual(response.status_code,422)
        self.assertNotIn("private-code",response.text)
        self.assertEqual(self.client.post("/login",json=data,headers={"Origin":"https://external.invalid"}).status_code,403)
        with patch("backend.services.throttle.failures",{}):
            for _ in range(8):
                self.assertEqual(self.client.post("/login",json=data).status_code,401)
            self.assertEqual(self.client.post("/session",json=data).status_code,429)
            self.assertTrue(self.login("member"))
        with database.engine.begin() as conn:
            with self.assertRaises(IntegrityError):
                conn.exec_driver_sql("DELETE FROM administrationlog")
            conn.exec_driver_sql("DROP TRIGGER prevent_overlap_INSERT")
        self.assertEqual(self.client.get("/ready").status_code,503)

    def test_activation_limit_and_session_revocation(self):
        data=dict(email="new@test.edu",password="a-long-test-password",code="x"*43)
        with patch("backend.services.throttle.failures",{}):
            for _ in range(8):
                self.assertEqual(self.client.post("/activate",json=data).status_code,403)
            self.assertEqual(self.client.post("/activate",json=data).status_code,429)
        headers=self.login("member")
        with database.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE user SET active=0 WHERE id=1")
        self.assertEqual(self.client.get("/dashboard",headers=headers).status_code,401)

    def test_unapproved_audit_goes_stale(self):
        self.propose()
        self.state("admin","approved",3)
        self.state("chair","ongoing",5)
        self.state("chair","completed",6)
        run=self.call("chair","integrity-audit",dict(version=7))
        with database.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE budget SET approved=300 WHERE event_id=1")
        self.call("admin","integrity-audit/"+str(run["id"])+"/review",
                  dict(version=7,decision="approved",fingerprint=run["fingerprint"]),409)
        self.assertEqual(self.client.get("/events/1/integrity-audit",headers=self.login("a")).status_code,403)
        self.call("admin","review/run/"+str(run["id"]),dict(decision="approved"),409)

    def test_schedule_upgrade(self):
        self.call("member", "/events", self.plan)
        self.call("member", "/events", dict(self.plan, title="Second"))
        fields = "id, public_id, version, created_at, start_at, end_at, setup_start_at, teardown_end_at"
        with database.engine.begin() as conn:
            sql = conn.exec_driver_sql
            sql("UPDATE event SET event_date='2026-10-01' WHERE id=2")
            before = sql(f"SELECT {fields} FROM event ORDER BY id").all()
        for version in range(1, 9):
            with self.subTest(version=version):
                with database.engine.begin() as conn:
                    sql = conn.exec_driver_sql
                    sql("DROP TRIGGER prevent_overlap_INSERT")
                    sql("ALTER TABLE event DROP COLUMN schedule_mode")
                    sql("ALTER TABLE event DROP COLUMN required_facilities")
                    sql(f"PRAGMA user_version={version}")
                database.migrate()
                database.migrate()
                with database.engine.connect() as conn:
                    sql = conn.exec_driver_sql
                    self.assertEqual(sql("PRAGMA user_version").scalar(), 9)
                    self.assertEqual(sql(f"SELECT {fields} FROM event ORDER BY id").all(), before)
                    self.assertEqual(sql("SELECT schedule_mode FROM event ORDER BY id").scalars().all(),
                                     ["timed", "whole_day_legacy"])
                    self.assertEqual(sql("SELECT count(*) FROM sqlite_master WHERE type='trigger' "
                                         "AND name LIKE 'prevent_%'").scalar(), 4)

    def test_block_boundaries(self):
        self.call("member", "/events", self.plan)
        start = self.plan["setup_start_at"]
        block = """INSERT INTO venueblock
            (created_at, updated_at, venue_id, reason, start_at, end_at, created_by, active)
            VALUES (CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,1,'private repairs',?,?,3,1)"""
        reserve = """INSERT INTO venuereservation
            (created_at,event_id,venue_id,start_at,end_at,status,created_by)
            VALUES (CURRENT_TIMESTAMP,1,1,?,?,'confirmed',3)"""
        with database.engine.begin() as conn:
            sql = conn.exec_driver_sql
            sql(block, (start, start+60))
            with self.assertRaises(IntegrityError):
                sql(reserve, (start-60, start+1))
            sql(reserve, (start-60, start))
            with self.assertRaises(IntegrityError):
                sql(block, (start-1, start))
            with self.assertRaises(IntegrityError):
                sql("UPDATE venueblock SET start_at=start_at-1")
            with self.assertRaises(IntegrityError):
                sql("UPDATE venuereservation SET end_at=end_at+1")
            sql("UPDATE venuereservation SET end_at=end_at")
            sql("UPDATE venueblock SET active=0")
            sql("UPDATE venuereservation SET end_at=end_at+1")
            with self.assertRaises(IntegrityError):
                sql("UPDATE venueblock SET active=1")
            sql("UPDATE venuereservation SET status='cancelled'")
            sql("UPDATE venueblock SET active=1")
        result = self.call("member", "/availability", self.plan)
        self.assertIn("Venue unavailable during maintenance", result["issues"])
        self.assertNotIn("private repairs", str(result))

    def test_overlap_rolls_back_upgrade(self):
        self.call("member", "/events", self.plan)
        with database.engine.begin() as conn:
            sql = conn.exec_driver_sql
            sql("PRAGMA user_version=6")
            sql("ALTER TABLE event DROP COLUMN schedule_mode")
            sql("DROP TRIGGER prevent_overlap_INSERT")
            for _ in range(2):
                sql("""INSERT INTO venuereservation
                    (created_at,event_id,venue_id,start_at,end_at,status,created_by)
                    VALUES (CURRENT_TIMESTAMP,1,1,10,20,'confirmed',3)""")
        with self.assertRaisesRegex(RuntimeError, "Resolve overlap"):
            database.migrate()
        with database.engine.connect() as conn:
            sql = conn.exec_driver_sql
            self.assertEqual(sql("PRAGMA user_version").scalar(), 6)
            self.assertEqual(sql("SELECT count(*) FROM venuereservation").scalar(), 2)
            self.assertNotIn("schedule_mode", [row[1] for row in sql("PRAGMA table_info(event)")])

    def test_simultaneous_competing_approvals(self):
        from datetime import date, timedelta
        from backend.auth import today_ist
        from threading import Barrier
        day=date.fromisoformat(today_ist())+timedelta(days=5)
        self.plan={k:v for k,v in self.plan.items() if not k.endswith("_at")}
        self.plan.update(event_date=str(day))
        self.call("admin","/venues",dict(self.room,name="Alternatives"))
        self.propose()
        self.call("other","/events",dict(self.plan,title="Sports"))
        self.state("other","submitted",1,eid=2)
        self.state("other","recommended",2,eid=2)
        dashboard=self.call("admin","/dashboard")
        self.assertFalse(dashboard["reservations"])
        self.assertEqual(dashboard["events"][0]["competing"],[2])
        self.assertEqual(dashboard["events"][0]["alternatives"][0]["id"],2)
        with database.engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA user_version=6")
            conn.exec_driver_sql("DROP TRIGGER prevent_overlap_INSERT")
        database.migrate()
        gate=Barrier(2)
        def approve(eid):
            gate.wait(timeout=10)
            return self.client.post(f"/events/{eid}/state",headers=self.login("admin"),
                                    json=dict(state="approved",version=3,acknowledge_overlap=True))
        with ThreadPoolExecutor(2) as pool:
            responses=list(pool.map(approve,[1,2]))
        self.assertCountEqual([r.status_code for r in responses],[200,409])
        dashboard=self.call("admin","/dashboard")
        self.assertEqual(len(dashboard["reservations"]),1)
        winner=dashboard["reservations"][0]["event_id"]
        loser=3-winner
        remaining=dashboard["events"][loser-1]
        self.assertEqual(remaining["blocked_by"],[winner])
        self.assertEqual(remaining["status"],"recommended")
        self.assertIsNone(remaining["budget"]["approved"])
        request=dict(state="admin_changes_requested",version=3,note="Move event",suggested_venue=2,
                     suggested_date=str(day+timedelta(days=1)))
        self.call("admin",f"/events/{loser}/state",request)
        notifications=self.call("chair" if loser==1 else "other","/dashboard")["notifications"]
        self.assertTrue(any("Alternatives" in n["message"] and request["suggested_date"] in n["message"] for n in notifications))
        self.call("admin",f"/events/{winner}/state",dict(state="cancelled",version=5,note="Closure"))
        self.assertEqual(self.call("admin","/dashboard")["reservations"][0]["status"],"cancelled")
        self.assertFalse(self.call("member","/availability",self.plan)["issues"])

    def test_precise_reservation_keeps_buffered_interval(self):
        from datetime import date,timedelta
        from backend.auth import today_ist
        from backend.committee import day_bounds
        day=str(date.fromisoformat(today_ist())+timedelta(days=3))
        start,_=day_bounds(day)
        self.plan.update(setup_start_at=start+300,start_at=start+600,
                         end_at=start+3600,teardown_end_at=start+3900)
        self.propose()
        self.state("admin","approved",3)
        same_day={k:v for k,v in self.plan.items() if not k.endswith("_at")}
        self.call("other","/events",dict(same_day,event_date=day),409)
        self.plan.update(setup_start_at=start+3900,start_at=start+4500,
                         end_at=start+6000,teardown_end_at=start+6200)
        self.propose()
        self.state("admin","approved",3,eid=2)
        reservations=self.call("admin","/dashboard")["reservations"]
        self.assertEqual([(r["start_at"],r["end_at"]) for r in reservations],
                         [(start+300,start+3900),(start+3900,start+6200)])

    def test_four_role_multi_user_handoff(self):
        """One institute admin, two committees, three members, two conveners and two students."""
        for name,group in [("peer","arts"),("sportsmember","sports")]:
            email=name+"@test.edu"
            code=self.call("admin","/invite",dict(email=email,role="committee_member",committee=group))["code"]
            self.client.post("/activate",json=dict(email=email,password=self.password,code=code)).raise_for_status()
        self.plan.update(capacity=2,expected_attendance=2,registration_mode="team",team_max_size=2)
        self.call("member","/events",self.plan)
        self.call("sportsmember","/events",dict(self.plan,title="Sports"))
        self.assertEqual(len(self.call("peer","/dashboard")["committees"][0]["members"]),3)
        self.assertEqual(self.call("other","/dashboard")["events"][0]["title"],"Sports")
        self.assertFalse(self.call("admin","/dashboard")["events"])
        self.call("peer","revise",dict(self.plan,version=1),403)
        self.state("peer","submitted",1,403)
        self.state("member","submitted",1)
        self.state("other","recommended",2,403)
        self.state("chair","recommended",2)
        self.state("admin","approved",3)
        sports=self.call("sportsmember","/dashboard")
        self.assertEqual([e["title"] for e in sports["calendar"]],["Music"])
        self.assertEqual([e["title"] for e in sports["events"]],["Sports"])
        for student in ("a","b"):
            self.call(student,"register")
        self.call("a","teams",dict(name="Duo"))
        self.call("a","teams/1/invite",dict(email="b@test.edu"))
        self.call("b","teams/1/join")
        tickets=[self.call(who,"ticket")["code"] for who in ("a","b")]
        self.call("peer","form",dict(question="What worked well?"))
        self.state("chair","ongoing",5)
        self.call("sportsmember","scan",dict(code=tickets[0]),403)
        self.call("peer","scan",dict(code=tickets[0]))
        self.call("member","scan",dict(code=tickets[0]),409)
        self.call("member","scan",dict(code=tickets[1]))
        self.state("chair","completed",6)
        self.call("a","feedback",dict(rating=4,comment="Good content",consent=True))
        self.call("peer","certificates",{})
        certificate="/events/1/certificate"
        self.assertEqual(self.client.get(certificate,headers=self.login("b")).status_code,403)
        self.call("b","feedback",dict(rating=5,comment="Great venue",consent=True))
        for student in ("a","b"):
            self.assertEqual(self.client.get(certificate,headers=self.login(student)).status_code,200)
        for who in ("admin","chair","member","peer"):
            event=self.call(who,"/dashboard")["events"][0]
            self.assertEqual(event["metrics"]["attended"],2)
            self.assertEqual(event["metrics"]["average_rating"],4.5)
            self.assertEqual(event["certificates_issued"],2)
