"""Committee directory and read-only planning tools."""
import csv
from types import SimpleNamespace
from .allocation import requirements, overlaps
import io
import math
import re
from collections import Counter
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, StringConstraints

from .auth import Actor, DB, MEMBER, CONVENOR, ADMIN, require
from .committee import Day, Input, Money, Size, Stamp, Text, day_bounds, tags
from .deps import access, rows
from .models import Committee, Event, User, Venue, VenueReservation, VenueBlock
from .product import feedback_records, features, neighbor_scores, stats, training_samples

router = APIRouter(prefix="/member")
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class DirectoryProfile(Input):
    full_name: Name
    department: Name
    designation: Name
    contact: str = Field(pattern=r"^\+?[0-9 ()-]{7,24}$")


@router.post("/profile")
def update_profile(data: DirectoryProfile, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR))
    require(7 <= sum(c.isdigit() for c in data.contact) <= 15, "Check contact number", 422)
    for field, value in data.model_dump().items():
        setattr(user, field, value)
    db.commit()
    return {"ok": True}


class VenueSearch(Input):
    start_at: Stamp | None = None
    end_at: Stamp | None = None
    setup_start_at: Stamp | None = None
    teardown_end_at: Stamp | None = None
    event_date: Day | None = None
    event_type: Name
    expected_attendance: Size
    preferred: Size | None = None
    facilities: str = Field(default="", max_length=500)
    accessible: bool


@router.post("/venues")
def venues(data: VenueSearch, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR, ADMIN))
    if data.event_date:
        try:
            start, end = day_bounds(data.event_date)
        except ValueError:
            raise HTTPException(422, "Choose a valid event date")
    if not data.event_date or any(t is not None for t in (
            data.start_at, data.end_at, data.setup_start_at, data.teardown_end_at)):
        require(data.start_at and data.end_at and (not data.event_date or start <= data.start_at < end),
                "Check the IST date and enter both times", 422)
        start, end = data.setup_start_at or data.start_at, data.teardown_end_at or data.end_at
        require(start <= data.start_at < data.end_at <= end and end-start <= 14*86400,
                "Check the IST interval", 422)
    request = SimpleNamespace(capacity=data.expected_attendance, event_type=data.event_type,
                              accessible=data.accessible, required_facilities=tags(data.facilities))
    rooms = rows(db, Venue, institute_id=user.institute_id, active=True)
    require(data.preferred is None or any(v.id == data.preferred for v in rooms),
            "Choose a registered venue", 422)
    result = {}
    for room in sorted(rooms, key=lambda v: (v.id != data.preferred, v.capacity, v.id)):
        issues = requirements(room, request)
        conflicts = [r for r in rows(db, VenueReservation, venue_id=room.id, status="confirmed")
                     if overlaps(r, start, end)]
        conflicts.extend(b for b in rows(db, VenueBlock, venue_id=room.id, active=True)
                         if overlaps(b, start, end))
        name = ("Preferred · " if room.id == data.preferred else "") + f"{room.name} #{room.id}"
        result[name] = {
            "Booking": f"Unavailable · {len(conflicts)} booking conflict(s)" if conflicts else "Available",
            "Capacity": room.capacity, "Facilities": room.facilities or "Unspecified",
            "Location": room.location, "Accessible": "Yes" if room.accessible else "Unconfirmed",
            "Suitability": issues or (["Choose another date"] if conflicts else ["Meets all requirements"]),
        }
    return result or {"Venues": "No venues registered at your institute."}


class Plan(Input):
    event_type: Name
    expected_attendance: Size
    complexity: int = Field(ge=1, le=5)
    duration: float = Field(gt=0, le=8760)
    registration_mode: Literal["individual", "team"]


class Workforce(Plan):
    venues: int = Field(ge=1, le=100)
    activities: int = Field(ge=1, le=1000)
    responsibilities: Text


@router.post("/workforce")
def workforce(data: Workforce, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR))
    tasks = tags(data.responsibilities)
    require(0 < len(tasks) <= 20, "List 1 to 20 responsibilities separated by commas", 422)
    production = data.event_type.lower() in {"festival", "sports", "concert"}
    shifts = math.ceil(data.duration / 6)
    n = data.expected_attendance
    per_shift = {
        "event coordination": data.venues + math.ceil((data.activities - 1) / 4),
        "registration": math.ceil(n / (40 if data.registration_mode == "team" else 60)),
        "hospitality": math.ceil(n / 100),
        "technical support": data.venues + int(production),
        "logistics": max(data.venues, math.ceil(n / 80)) + (data.complexity - 1) // 2,
    }
    for task in sorted(tasks):
        per_shift.setdefault(task, 1)
    distribution = {k: v * shifts for k, v in per_shift.items()}
    total = sum(distribution.values())
    leads = distribution["event coordination"]
    return {
        "Rule-based staffing plan": {"Organizers": leads, "Volunteers": total - leads,
                                    "Total": total, "Shifts of up to six hours": shifts},
        "Task requirements": distribution,
        "Planning assumptions": "Each shift covers all tasks. Additional responsibilities use one person per shift. "
        "Estimates only. No individuals are scheduled.",
    }


class Prediction(Plan):
    title: str = Field(default="", max_length=2000)
    capacity: Size
    budget_limit: Money
    publicity: Literal["None", "Low", "Moderate", "High", "Extensive"]
    channels: str = Field(default="", max_length=500)
    days: int = Field(ge=0, le=3650)
    experience: Literal["Yes", "No"]
    organizers: int = Field(ge=0, le=100000)
    collaboration: Literal["Yes", "No"]


@router.post("/success")
def success(data: Prediction, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR))
    samples = training_samples(db,user)
    hits = sum(y for _, y in samples)
    result = {
        "Institute history": {"Eligible events": len(samples), "Met target": hits,
            "Target": "80% of expected attendance and a mean rating of at least 4/5 from 3 or more responses."}
    }
    if len(samples) < 10 or min(hits, len(samples) - hits) < 3:
        result["Prediction"] = "Insufficient data. Need 10 eligible events with at least 3 successes and 3 misses."
    else:
        support, accuracy = neighbor_scores(features(data), samples)
        result["Prediction"] = {
            "Classification": "Likely meets target" if support >= .5 else "At risk of missing target",
            "Five nearest neighbors meeting target": f"{support:.0%}",
            "Leave-one-out accuracy": f"{accuracy:.1%}",
            "Model": "Nearest neighbors using log expected attendance, complexity and log budget per attendee. "
                     "Neighbor votes are not calibrated probabilities.",
        }
    positives, risks, actions = [], [], []
    for ok, benefit, risk, action in [
        (data.expected_attendance <= data.capacity, "Enough seats", "Attendance exceeds capacity", "Find a larger venue"),
        (data.publicity not in ("None", "Low") and data.days and tags(data.channels),
         "Promotion planned", "Limited outreach", "Schedule promotion through named channels"),
        (data.experience == "Yes", "Prior experience", "First similar event", "Arrange a rehearsal"),
        (data.collaboration == "Yes", "Committee collaboration", "No partner committee", "Confirm backup support"),
        (data.organizers >= math.ceil(data.expected_attendance / 50) + data.complexity - 1,
         "Basic staffing covered", "Limited staffing", "Review the workforce plan"),
        (data.duration <= 6, "Single shift feasible", "Long shifts", "Arrange relief volunteers"),
    ]:
        if ok:
            positives.append(benefit)
        else:
            risks.append(risk)
            actions.append(action)
    actions.append("Confirm team check-in procedures" if data.registration_mode == "team"
                   else "Test individual check-in before opening registration")
    result["Planning review · separate from model"] = {
        "Positive factors": positives, "Potential risks": risks, "Recommendations": actions}
    return result



class FeedbackInput(Input):
    source: Literal["Collected feedback", "CSV upload"]
    event: Size | None = None
    csv_text: str | None = Field(default=None, max_length=500000)


def csv_responses(text):
    require(text, "Choose a CSV file", 422)
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
        require({"rating", "comment"} <= set(reader.fieldnames or []),
                "CSV headers must include rating and comment", 422)
        result = []
        for row in reader:
            if (row.get("rating") or "").strip() not in "1 2 3 4 5".split() or row.get("comment") is None or None in row:
                raise HTTPException(422, f"Check row {reader.line_num}. Use ratings from 1 to 5 and a comment column.")
            result.append((int(row["rating"]), row["comment"]))
        return result
    except csv.Error:
        raise HTTPException(422, "Check CSV quoting and field lengths")


TOPICS = {
    "timing": ("late delay delays timing rushed schedule", "Allow extra time between activities"),
    "venue": ("room venue crowded seating seats", "Review seating and venue capacity"),
    "organization": ("organization management coordination volunteers", "Brief task leads before opening"),
    "content": ("content speaker speakers presentation topic", "Review the agenda with speakers"),
    "technical": ("audio microphone wifi technical sound", "Run a sound and connectivity check"),
    "communication": ("instructions communication notice updates", "Send instructions in advance"),
    "registration": ("registration queue queues checkin", "Add check-in support at peak times"),
    "hospitality": ("food water hospitality refreshments", "Review refreshment arrangements"),
}


@router.post("/feedback")
def feedback(data: FeedbackInput, db: DB, user: Actor):
    require(user.role in (MEMBER, CONVENOR, ADMIN))
    e = access(db, user, data.event, MEMBER) if data.event else None
    require(not e or e.status in ("completed", "ongoing"), "Feedback analysis opens during check-in", 422)
    if data.source == "Collected feedback":
        require(e, "Select a completed committee event", 422)
        records = [(f.rating, f.comment) for f in feedback_records(db, e)]
    else:
        records = csv_responses(data.csv_text)
    require(records, "No feedback responses to analyze", 422)
    ratings, topics, low, high = Counter(), Counter(), Counter(), Counter()
    for rating, comment in records:
        ratings[rating] += 1
        words = set(re.findall("[a-z]+", comment.lower()))
        for topic, (terms, _) in TOPICS.items():
            if words.intersection(terms.split()):
                topics[topic] += 1
                if rating <= 2:
                    low[topic] += 1
                elif rating >= 4:
                    high[topic] += 1
    return {
        "Feedback": {"Source": data.source, "Event": e.title if e else "Standalone CSV",
                     "Responses": len(records), "Average rating": round(sum(r for r, _ in records)/len(records), 2)},
        "Rating distribution": {f"{i}/5": ratings[i] for i in range(1, 6)},
        "Sentiment from ratings": {"Positive (4–5)": ratings[4]+ratings[5], "Neutral (3)": ratings[3],
                                   "Negative (1–2)": ratings[1]+ratings[2]},
        "Frequent topics": dict(topics.most_common()),
        "Potential complaints · low ratings": dict(low.most_common()),
        "Potential strengths · high ratings": dict(high.most_common()),
        "Recommendations": [TOPICS[t][1] for t in low] or ["Ask for specific suggestions in follow-up feedback"],
        "Method": "English keyword mentions per response. Ratings indicate sentiment for the whole response, "
                  "so individual topic interpretations need review.",
    }
