"""Provision a real account from the server console."""

import argparse
from getpass import getpass
from sqlmodel import Session, select
from .database import engine, migrate
from .auth import hash_password, ROLES, MEMBER, CONVENOR
from .models import Committee, User, CommitteeTerm
from .deps import log_admin


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("institute")
    parser.add_argument("--committee")
    args = parser.parse_args()
    if bool(args.committee) != (args.role in (MEMBER, CONVENOR)):
        parser.error("Provide --committee only for members and convenors")
    password = getpass("Password (12+ characters): ")
    if not 12 <= len(password) <= 256 or password != getpass("Repeat password: "):
        parser.error("Password length or confirmation failed")
    migrate()
    with Session(engine) as db:
        email = args.email.strip().lower()
        if "@" not in email or db.exec(select(User).where(User.email == email)).first():
            parser.error("Invalid or existing email")
        group = None
        if args.committee:
            group = db.exec(
                select(Committee).where(Committee.code == args.committee)
            ).first()
            if not group:
                group = Committee(code=args.committee, institute_id=args.institute)
                db.add(group)
                db.flush()
            if group.institute_id != args.institute:
                parser.error("Code belongs to another institute")
        db.add(
            User(
                email=email,
                password_hash=hash_password(password),
                role=args.role,
                committee_id=group.id if group else None,
                institute_id=args.institute,
                skills="",
                preference="",
                available_from=0,
                available_to=0,
            )
        )
        if group:
            db.flush()
            account = db.exec(select(User).where(User.email == email)).one()
            db.add(CommitteeTerm(user_id=account.id, committee_id=group.id, role=args.role))
        db.flush()
        created=db.exec(select(User).where(User.email==email)).one()
        log_admin(db,created,"console provision",created.id)
        db.commit()


if __name__ == "__main__":
    main()
