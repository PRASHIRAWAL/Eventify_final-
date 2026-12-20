"""PostgreSQL integration checks. Set EVENTIFY_PG_TEST_URL to a disposable database."""

import os
import unittest
import secrets
import time
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from backend import database
from backend.auth import hash_password
from backend.database import create_database_engine, migrate
from backend.main import app
from backend.models import (
    AuditLog, Committee, CommitteeTerm, Event, EventDocument, ModelRun,
    Registration, Team, TeamMember, User, Venue, VenueBlock, VenueReservation,
)
from backend.deps import add


URL = os.getenv("EVENTIFY_PG_TEST_URL", "")


@unittest.skipUnless(URL, "EVENTIFY_PG_TEST_URL is not configured")
class PostgreSQLIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database_name = urlsplit(URL).path.rsplit("/", 1)[-1]
        if "test" not in database_name.casefold():
            raise RuntimeError("EVENTIFY_PG_TEST_URL must target a dedicated disposable database with 'test' in its name")
        cls.engine = create_database_engine(URL)
        cls.patch_engine = patch.object(database, "engine", cls.engine)
        cls.patch_engine.start()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: migrate(cls.engine), range(4)))

    @classmethod
    def tearDownClass(cls):
        cls.patch_engine.stop()
        cls.engine.dispose()

    def test_migration_integrity_concurrency_and_persistence(self):
        with self.engine.connect() as conn:
            self.assertEqual(conn.execute(text("SELECT max(version) FROM eventify_schema_version")).scalar(), 3)
            self.assertEqual(conn.execute(text("SELECT count(*) FROM pg_constraint WHERE conname='venue_occupancy_no_overlap'")).scalar(), 1)

        password = secrets.token_urlsafe(24)
        hashed = hash_password(password)
        with Session(self.engine) as db:
            group = add(db, Committee, code="pg-test", institute_id="pg-institute", active=True)
            admin = add(db, User, email="admin-pg@test.invalid", password_hash=hashed,
                        role="institute_admin", institute_id="pg-institute", skills="",
                        preference="", available_from=0, available_to=0)
            group2 = add(db, Committee, code="pg-test-2", institute_id="pg-institute", active=True)
            member = add(db, User, email="member-pg@test.invalid", password_hash=hashed,
                         role="committee_member", institute_id="pg-institute", committee_id=group.id,
                         skills="", preference="", available_from=0, available_to=0)
            add(db, CommitteeTerm, user_id=member.id, committee_id=group.id,
                role="committee_member", academic_year="2026-2027", starts="2026-01-01", ends="2027-12-31")
            students = [add(db, User, email=f"pg-student-{i}@test.invalid", password_hash=hashed,
                            role="student", institute_id="pg-institute", skills="", preference="",
                            available_from=0, available_to=0) for i in range(4)]
            venue = add(db, Venue, name="PG Hall", capacity=20, location="Campus", facilities="WiFi",
                        accessible=True, allowed_types="Workshop,Hackathon", institute_id="pg-institute")
            now = int(time.time())

            def make_event(title, mode="individual", capacity=20):
                return add(db, Event, title=title, description="PostgreSQL integration fixture",
                           event_type="Workshop", committee_id=group.id, created_by=admin.id,
                           start_at=now+1800, end_at=now+5400, setup_start_at=now+1500,
                           teardown_end_at=now+5700, venue_id=venue.id, capacity=capacity,
                           expected_attendance=4, budget_limit=5000, accessible=True, complexity=1,
                           visibility="institute", registration_mode=mode, team_max_size=2,
                           status="published", version=1)

            first = make_event("Reservation A")
            second = make_event("Reservation B")
            capacity_event = make_event("Capacity race", capacity=1)
            team_event = make_event("Team race", mode="team")
            team = add(db, Team, event_id=team_event.id, name="Locked team", captain_id=students[0].id)
            for index, student in enumerate(students[:3]):
                add(db, Registration, event_id=team_event.id, user_id=student.id, status="confirmed",
                    team_id=team.id if index == 0 else None)
                add(db, TeamMember, team_id=team.id, user_id=student.id,
                    status="accepted" if index == 0 else "invited")
            db.commit()
            ids = dict(group=group.id, group2=group2.id, member=member.id, admin=admin.id, venue=venue.id,
                       students=[s.id for s in students], first=first.id, second=second.id,
                       capacity=capacity_event.id, team_event=team_event.id, team=team.id)

        # Competing writes from separate connections must be resolved by the
        # PostgreSQL GiST exclusion constraint, not only a Python availability check.
        barrier = Barrier(2)

        def reserve(event_id):
            try:
                with Session(self.engine) as db:
                    barrier.wait(timeout=5)
                    db.add(VenueReservation(event_id=event_id, venue_id=ids["venue"],
                                            start_at=now+1500, end_at=now+5700,
                                            status="confirmed", created_by=ids["admin"]))
                    db.commit()
                return "reserved"
            except IntegrityError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve, (ids["first"], ids["second"])))
        self.assertCountEqual(outcomes, ["reserved", "conflict"])
        with Session(self.engine) as db:
            reservations = db.exec(select(VenueReservation).where(VenueReservation.status == "confirmed")).all()
            self.assertEqual(len(reservations), 1)
            reservation = reservations[0]
            try:
                db.add(VenueBlock(venue_id=ids["venue"], reason="maintenance race",
                                  start_at=now+2000, end_at=now+3000,
                                  created_by=ids["admin"], active=True))
                db.commit()
                self.fail("overlapping maintenance block was accepted")
            except IntegrityError:
                db.rollback()
            reservation.status = "cancelled"
            db.commit()

        with Session(self.engine) as db:
            try:
                add(db, CommitteeTerm, user_id=ids["member"], committee_id=ids["group2"],
                    role="committee_member", academic_year="2026-2027", starts="2026-06-01", ends="2027-06-30")
                db.commit()
                self.fail("database accepted overlapping committee appointments")
            except IntegrityError:
                db.rollback()
            block = add(db, VenueBlock, venue_id=ids["venue"], reason="released reservation interval",
                        start_at=now+2000, end_at=now+3000, created_by=ids["admin"], active=True)
            db.commit()
            db.delete(block)
            db.commit()

        # API registrations lock the event row so two requests cannot both
        # observe the final seat as available.
        with Session(self.engine) as db:
            event = db.get(Event, ids["capacity"])
            event_id = event.id
        with TestClient(app) as client:
            tokens = {}
            for index, student_id in enumerate(ids["students"][:2]):
                with Session(self.engine) as db:
                    student = db.get(User, student_id)
                    student.email = f"capacity-{index}@test.invalid"
                    db.commit()
                    email = student.email
                response = client.post("/login", json={"email": email, "password": password})
                self.assertEqual(response.status_code, 200, response.text)
                tokens[student_id] = {"Authorization": "Bearer " + response.json()["token"]}
            barrier = Barrier(2)

            def register(student_id):
                barrier.wait(timeout=5)
                response = client.post(f"/events/{event_id}/register", headers=tokens[student_id])
                return response.status_code, response.json()

            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(register, ids["students"][:2]))
            self.assertTrue(all(status == 200 for status, _ in outcomes), outcomes)
            self.assertCountEqual([body["status"] for _, body in outcomes], ["confirmed", "waitlisted"])

            tokens = {}
            for student_id in ids["students"][1:3]:
                with Session(self.engine) as db:
                    student = db.get(User, student_id)
                    email = student.email
                response = client.post("/login", json={"email": email, "password": password})
                self.assertEqual(response.status_code, 200, response.text)
                tokens[student_id] = {"Authorization": "Bearer " + response.json()["token"]}
            barrier = Barrier(2)

            def join_team(student_id):
                barrier.wait(timeout=5)
                response = client.post(
                    f"/events/{ids['team_event']}/teams/{ids['team']}/join",
                    headers=tokens[student_id],
                )
                return response.status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                team_outcomes = list(pool.map(join_team, ids["students"][1:3]))
            self.assertCountEqual(team_outcomes, [200, 409])
            with Session(self.engine) as db:
                accepted = db.exec(select(TeamMember).where(
                    TeamMember.team_id == ids["team"], TeamMember.status == "accepted"
                )).all()
                self.assertEqual(len(accepted), 2)

        # BLOB document content and JSONB assessment inputs survive round trips;
        # evidence and audit snapshots cannot be silently altered or deleted.
        with Session(self.engine) as db:
            doc = add(db, EventDocument, event_id=ids["capacity"], kind="proposal", filename="fixture.docx",
                      version=1, digest="a"*64, uploaded_by=ids["admin"], status="approved",
                      content=b"postgres document bytes")
            assessment = add(db, ModelRun, event_id=ids["capacity"], created_by=ids["admin"],
                             model_name="readiness", model_version="v4", result_source="rules",
                             inputs={"stage": "recommended"}, result={"score": 86}, decision=None)
            db.commit()
            doc_id, assessment_id = doc.id, assessment.id
            self.assertEqual(db.get(EventDocument, doc_id).content, b"postgres document bytes")
            assessment.result = {"score": 1}
            with self.assertRaises(IntegrityError):
                db.commit()
            db.rollback()
            log = add(db, AuditLog, event_id=ids["capacity"], actor_id=ids["admin"],
                      request_id="pg-audit-test", action="test", result="success", details={"ok": True})
            db.commit()
            log_id = log.id
            log.result = "tampered"
            with self.assertRaises(IntegrityError):
                db.commit()

        with TestClient(app) as client:
            self.assertEqual(client.get("/ready").status_code, 200)


if __name__ == "__main__":
    unittest.main()
