from .timestamps import utcnow
from datetime import datetime
from uuid import uuid4
from sqlmodel import SQLModel, Field, UniqueConstraint
from sqlalchemy import JSON, Column
from sqlalchemy.dialects.postgresql import JSONB

JSON_DATA = JSON().with_variant(JSONB(), "postgresql")


class Record(SQLModel):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow)


class Committee(Record, table=True):
    code: str = Field(unique=True)
    name: str | None = None
    description: str | None = None
    category: str | None = None
    academic_year: str | None = None
    institute_id: str
    active: bool = True


class User(Record, table=True):
    email: str = Field(unique=True)
    password_hash: str
    role: str
    institute_id: str
    committee_id: int | None = Field(default=None, foreign_key="committee.id")
    active: bool = True
    full_name: str | None = None
    designation: str | None = None
    contact: str | None = None
    department: str | None = None
    skills: str
    preference: str
    available_from: int
    available_to: int
    updated_at: datetime = Field(default_factory=utcnow)
    verified_at: datetime | None = None
    reset_hash: str | None = None


class Login(Record, table=True):
    user_id: int = Field(foreign_key="user.id")
    digest: str = Field(unique=True)
    expires: int


class Venue(Record, table=True):
    name: str
    capacity: int
    location: str
    facilities: str
    accessible: bool = True
    allowed_types: str
    institute_id: str
    active: bool = True


class Event(Record, table=True):
    public_id: str = Field(default_factory=lambda: str(uuid4()), unique=True)
    title: str
    description: str
    event_type: str
    committee_id: int = Field(foreign_key="committee.id")
    created_by: int = Field(foreign_key="user.id")
    event_date: str | None = None
    schedule_mode: str = "timed"
    required_facilities: list[str] = Field(default_factory=list, sa_column=Column(JSON_DATA, nullable=False))
    academic_year: str | None = None
    start_at: int
    end_at: int
    setup_start_at: int
    teardown_end_at: int
    venue_id: int = Field(foreign_key="venue.id")
    capacity: int
    expected_attendance: int
    budget_limit: int
    accessible: bool = True
    complexity: int
    visibility: str
    registration_mode: str = "open"  # legacy events permitted either mode
    team_max_size: int = 4
    status: str
    version: int
    updated_at: datetime = Field(default_factory=utcnow)
    published_at: datetime | None = None
    completed_at: datetime | None = None


class EventStatusHistory(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    old_status: str
    new_status: str
    changed_by: int = Field(foreign_key="user.id")
    note: str


class VenueBlock(Record, table=True):
    venue_id: int = Field(foreign_key="venue.id")
    reason: str
    start_at: int
    end_at: int
    created_by: int = Field(foreign_key="user.id")
    active: bool = True
    updated_at: datetime = Field(default_factory=utcnow)


class ScheduleSuggestion(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    event_version: int
    venue_id: int = Field(foreign_key="venue.id")
    setup_start_at: int
    start_at: int
    end_at: int
    teardown_end_at: int
    note: str
    proposed_by: int = Field(foreign_key="user.id")
    status: str = "pending"


class VenueReservation(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    venue_id: int = Field(foreign_key="venue.id")
    start_at: int
    end_at: int
    status: str
    created_by: int = Field(foreign_key="user.id")


class Team(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    name: str
    captain_id: int = Field(foreign_key="user.id")


class TeamMember(Record, table=True):
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)
    team_id: int = Field(foreign_key="team.id")
    user_id: int = Field(foreign_key="user.id")
    status: str


class Registration(Record, table=True):
    __table_args__ = (UniqueConstraint("event_id", "user_id"),)
    public_id: str = Field(default_factory=lambda: str(uuid4()), unique=True)
    event_id: int = Field(foreign_key="event.id")
    user_id: int = Field(foreign_key="user.id")
    team_id: int | None = Field(default=None, foreign_key="team.id")
    status: str
    qr_hash: str | None = None
    cancelled_at: datetime | None = None


class CheckIn(Record, table=True):
    registration_id: int = Field(foreign_key="registration.id")
    scanned_by: int = Field(foreign_key="user.id")
    duplicate: bool = False
    device: str
    kind: str


class Budget(Record, table=True):
    __table_args__ = (UniqueConstraint("event_id"),)
    event_id: int = Field(foreign_key="event.id")
    planned: int
    approved: int | None = None
    approver: int | None = Field(default=None, foreign_key="user.id")


class Expense(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    vendor: str
    category: str
    amount: int
    receipt_id: int = Field(foreign_key="eventdocument.id")
    status: str
    approver: int | None = Field(default=None, foreign_key="user.id")


class EventDocument(Record, table=True):
    category: str | None = None
    __table_args__ = (UniqueConstraint("event_id", "kind", "version"),)
    event_id: int = Field(foreign_key="event.id")
    kind: str
    filename: str
    version: int
    digest: str
    uploaded_by: int = Field(foreign_key="user.id")
    status: str
    content: bytes


class WorkforceAssignment(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    user_id: int = Field(foreign_key="user.id")
    task: str
    start_at: int
    end_at: int
    status: str
    approved_by: int = Field(foreign_key="user.id")


class FeedbackForm(Record, table=True):
    __table_args__ = (UniqueConstraint("event_id"),)
    event_id: int = Field(foreign_key="event.id")
    question: str
    published: bool = True


class FeedbackResponse(Record, table=True):
    __table_args__ = (UniqueConstraint("form_id", "user_id"),)
    form_id: int = Field(foreign_key="feedbackform.id")
    user_id: int = Field(foreign_key="user.id")
    rating: int
    comment: str


class Complaint(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    user_id: int = Field(foreign_key="user.id")
    message: str
    status: str
    reviewer: int | None = Field(default=None, foreign_key="user.id")
    response: str | None = None
    resolved_at: datetime | None = None


class Notification(Record, table=True):
    user_id: int = Field(foreign_key="user.id")
    event_id: int = Field(foreign_key="event.id")
    message: str


class ModelRun(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    created_by: int = Field(foreign_key="user.id")
    model_name: str
    model_version: str
    result_source: str
    inputs: dict = Field(sa_column=Column(JSON_DATA, nullable=False))
    result: dict = Field(sa_column=Column(JSON_DATA, nullable=False))
    decision: str | None = None
    reviewer: int | None = Field(default=None, foreign_key="user.id")


class AuditLog(Record, table=True):
    event_id: int = Field(foreign_key="event.id")
    actor_id: int = Field(foreign_key="user.id")
    request_id: str
    action: str
    result: str
    details: dict = Field(sa_column=Column(JSON_DATA, nullable=False))


class ProposalRevision(Record, table=True):
    event_id: int = Field(foreign_key="event.id", index=True)
    document_id: int = Field(foreign_key="eventdocument.id", unique=True)
    attachment_id: int | None = Field(default=None, foreign_key="eventdocument.id")
    outcomes: str
    urgent: bool = False

class StudentSettings(Record, table=True):
    user_id: int = Field(foreign_key="user.id", unique=True)
    display_name: str = ""
    interests: str = ""  # comma separated, empty means all categories
    event_notifications: bool = True


class CertificateRelease(Record, table=True):
    event_id: int = Field(foreign_key="event.id", unique=True)
    released_by: int = Field(foreign_key="user.id")
    template: bytes | None = None
    name_y: int = 52


class CertificateAward(Record, table=True):
    registration_id: int = Field(foreign_key="registration.id", unique=True)
    release_id: int = Field(foreign_key="certificaterelease.id")
    code: str = Field(default_factory=lambda: str(uuid4()), unique=True)
    recipient_name: str

class CommitteeTerm(Record, table=True):
    user_id: int = Field(foreign_key="user.id", index=True)
    committee_id: int = Field(foreign_key="committee.id", index=True)
    role: str
    academic_year: str | None = None
    starts: str | None = None
    ends: str | None = None
    designation: str | None = None
    appointed_by: int | None = Field(default=None, foreign_key="user.id")
    superseded: bool = False
    changed_by: int | None = Field(default=None, foreign_key="user.id")
    changed_at: datetime | None = None


class Handover(Record, table=True):
    __table_args__ = (UniqueConstraint("committee_id","academic_year","version"),)
    committee_id: int = Field(foreign_key="committee.id")
    academic_year: str
    author_id: int = Field(foreign_key="user.id")
    term_id: int = Field(foreign_key="committeeterm.id")
    version: int
    summary: str
    risks: str
    lessons: str
    finance: dict = Field(sa_column=Column(JSON_DATA,nullable=False))
    report_ids: list[int] = Field(sa_column=Column(JSON_DATA,nullable=False))
    template_event_id: int | None = Field(default=None, foreign_key="event.id")
    template: dict = Field(sa_column=Column(JSON_DATA,nullable=False))
    status: str = "draft"
    reviewer: int | None = Field(default=None, foreign_key="user.id")
    reviewed_at: datetime | None = None


class AdministrationLog(Record, table=True):
    institute_id: str = Field(index=True)
    actor_id: int = Field(foreign_key="user.id")
    action: str
    target_id: int
