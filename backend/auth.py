import hashlib
import secrets
import time
from typing import Annotated
from fastapi import Depends, HTTPException, Header, Request
from sqlmodel import Session, select
from .database import transaction
from .models import User, Login, Committee, CommitteeTerm
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm.attributes import set_committed_value

DB = Annotated[Session, Depends(transaction)]
STUDENT, MEMBER, CONVENOR, ADMIN, ZONAL, MAIN = (
    "student",
    "committee_member",
    "committee_convenor",
    "institute_admin",
    "zonal_admin",
    "main_admin",
)


ROLES = (STUDENT, MEMBER, CONVENOR, ADMIN)


def require(condition, message="Permission denied", code=403):
    if not condition:
        raise HTTPException(code, message)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000)
    return salt + "." + key.hex()


def today_ist():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()


def current_term(db, user):
    day = today_ist()
    terms = db.exec(select(CommitteeTerm).filter_by(user_id=user.id, role=user.role, superseded=False)).all()
    active = [t for t in terms if (not t.starts or t.starts <= day) and (not t.ends or t.ends >= day)]
    return active[0] if len(active) == 1 else None


def roster(db, group, role=None):
    people = db.exec(select(User).filter_by(institute_id=group.institute_id, active=True).order_by(User.id)).all()
    for person in people:
        if person.role not in (MEMBER, CONVENOR) or (role and person.role != role):
            continue
        term = current_term(db, person)
        if term and term.committee_id == group.id:
            yield person


def authenticate(db: DB, request: Request, authorization: str = Header("")):
    if authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ")
    else:
        key = request.path_params.get("session_key") or request.headers.get(
            "X-Eventify-Session", ""
        )
        token = request.cookies.get("eventify_" + key, "")
        require(token and digest(token)[:20] == key, "Sign in again", 401)
    login = db.exec(
        select(Login).where(Login.digest == digest(token), Login.expires > time.time())
    ).first()
    require(login, "Sign in again", 401)
    user = db.get(User, login.user_id)
    require(user.active and user.role in ROLES, "Sign in again", 401)
    if user.role in (MEMBER, CONVENOR):
        term = current_term(db, user)
        require(term, "No current committee appointment", 401)
        # Scope existing policy checks to this request without overwriting the original affiliation.
        set_committed_value(user, "committee_id", term.committee_id)
        committee = db.get(Committee, term.committee_id)
        require(
            committee
            and committee.active
            and committee.institute_id == user.institute_id
        )
    db.info["login"] = login
    return user


Actor = Annotated[User, Depends(authenticate)]
