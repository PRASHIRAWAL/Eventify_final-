from uuid import uuid4
from sqlmodel import select
from .auth import require, STUDENT, ADMIN, ZONAL, MAIN
from .models import Committee, Event, Notification, AuditLog, Registration, EventStatusHistory


def rows(db, model, **filters):
    return db.exec(select(model).filter_by(**filters).order_by(model.id)).all()


def one(db, model, **filters):
    return db.exec(select(model).filter_by(**filters)).first()


def lock_record(db, model, record_id):
    """Serialize related PostgreSQL writes; SQLite requests already hold BEGIN IMMEDIATE."""
    if db.get_bind().dialect.name != "postgresql":
        return db.get(model, record_id)
    return db.exec(select(model).where(model.id == record_id).with_for_update()).first()


def add(db, model, **fields):
    record = model(**fields)
    db.add(record)
    db.flush()
    return record


def notify(db, event, uid, message):
    add(db, Notification, user_id=uid, event_id=event.id, message=message)


def can_read(db, user, event):
    group = db.get(Committee, event.committee_id)
    if group.institute_id != user.institute_id:
        return False
    if user.role == STUDENT:
        return (group.active and event.status in ("published", "ongoing")) or bool(
            one(db, Registration, event_id=event.id, user_id=user.id)
        )
    if user.role == ADMIN:
        # The institute receives only proposals formally forwarded by the convener.
        return event.status in ("recommended","admin_changes_requested","published","ongoing","completed","rejected") or (
            event.status == "cancelled" and bool(one(db,EventStatusHistory,event_id=event.id,new_status="recommended"))
        )
    return group.active and (user.role in (MAIN, ZONAL) or user.committee_id == group.id)


def access(db, user, eid, *roles):
    event = db.get(Event, eid)
    require(event and user.role in roles and can_read(db, user, event))
    return event


def save(db, user, event, action, **details):
    add(
        db,
        AuditLog,
        event_id=event.id,
        actor_id=user.id,
        request_id=str(uuid4()),
        action=action,
        result="success",
        details=details,
    )
    db.commit()
    return {"ok": True}


def count_seats(db, event):
    return len(rows(db, Registration, event_id=event.id, status="confirmed")) + len(
        rows(db, Registration, event_id=event.id, status="checked_in")
    )


def log_admin(db,user,action,target):
    from .models import AdministrationLog
    add(db,AdministrationLog,institute_id=user.institute_id,actor_id=user.id,
        action=action,target_id=target)
