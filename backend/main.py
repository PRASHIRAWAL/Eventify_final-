import secrets
import os
from .services.throttle import attempt, throttle
from .deps import log_admin
import time
from .timestamps import utcnow
from datetime import datetime, timedelta
from typing import Literal
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Response, Request, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from .database import migrate
from .models import User, Login, Committee, CommitteeTerm
from .appointments import router as appointments
from .institute import router as institute_router
from .auth import MEMBER, CONVENOR, current_term
from .deps import one, add, rows
from .auth import (
    Actor,
    DB,
    hash_password,
    require,
    digest,
    ADMIN,
    STUDENT,
    authenticate,
)
from .committee import router
from .member import router as member_router
from .student_routes import students
from .product import router as product_router


@asynccontextmanager
async def lifespan(app):
    migrate()
    yield


app = FastAPI(lifespan=lifespan)
from .services.assessments import router as assessments
from .services.integrity import router as integrity_router
from .services.analytics import router as analytics_router
from .services.continuity import router as continuity_router
app.include_router(analytics_router)
app.include_router(continuity_router)
app.include_router(integrity_router)
app.include_router(assessments)
app.include_router(router)
app.include_router(appointments)
app.include_router(institute_router)
app.include_router(member_router)
app.include_router(students)
app.include_router(product_router)
root = Path(__file__).resolve().parents[1] / "Frontend"
app.mount("/fonts", StaticFiles(directory=root / "fonts"), name="fonts")


@app.get("/logo.png")
def logo():
    if (root / "logo.png").is_file():
        return FileResponse(root / "logo.png")
    return Response('<svg xmlns="http://www.w3.org/2000/svg" width="162" height="54">'
                    '<text x="3" y="37" fill="#403783" font-size="28" font-weight="bold" '
                    'font-family="sans-serif">Eventify++</text></svg>',media_type="image/svg+xml")


@app.middleware("http")
async def secure(request, call_next):
    if request.method == "POST":
        origin=request.headers.get("origin")
        allowed_origins = {str(request.base_url).rstrip("/")}
        allowed_origins.update(
            item.strip().rstrip("/")
            for item in os.getenv("EVENTIFY_ALLOWED_ORIGINS", "").split(",")
            if item.strip()
        )
        if (origin and origin.rstrip("/") not in allowed_origins) or request.headers.get("sec-fetch-site") == "cross-site":
            return Response(status_code=403)
        if (
            request.headers.get("content-type", "").split(";")[0] != "application/json"
            and (request.cookies or request.headers.get("content-length","0")!="0")
        ):
            return Response(status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 6000000:
                return Response(status_code=413)
        request._body = bytes(body)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"]="camera=(self), microphone=(), geolocation=()"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request,exc):
    # Never echo credentials, file bytes or submitted free text from validation inputs.
    return JSONResponse(status_code=422,content={"detail":[
        {"loc":list(error["loc"]),"msg":error["msg"],"type":error["type"]}
        for error in exc.errors()[:30]]})


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    import logging
    logging.getLogger("eventify").warning("Write conflict on %s",getattr(request.scope.get("route"),"path","unknown"))
    return Response(
        '{"detail":"Conflicting or duplicate record"}',
        409,
        media_type="application/json",
    )


@app.get("/")
def home():
    return FileResponse(root / "index.html")


@app.get("/login")
def login_page():
    return FileResponse(root / "login.html")


@app.get("/activate")
def activation_page():
    return FileResponse(root / "activate.html")


@app.get("/dashboard/{session_key}")
def dashboard_page(session_key: str, request: Request, db: DB):
    try:
        authenticate(db, request, "")
    except HTTPException:
        return RedirectResponse("/login?expired=1", 303)
    return FileResponse(root / "dashboard.html")


@app.get("/{name}.js")
def script(name: Literal["governance", "institute", "charts", "management", "member", "dashboard", "common", "landing", "account"]):
    return FileResponse(root / (name + ".js"), media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(root / "style.css")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/ready")
def ready(db: DB):
    connection = db.connection()
    if connection.dialect.name == "sqlite":
        sql=connection.exec_driver_sql
        version=sql("PRAGMA user_version").scalar()
        triggers=sql("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND name IN "
                     "('prevent_overlap_INSERT','prevent_overlap_UPDATE','prevent_block_INSERT','prevent_block_UPDATE')").scalar()
        require(version==9 and sql("PRAGMA foreign_keys").scalar()==1 and triggers==4,
                "Database requires migration or repair",503)
    else:
        from .migrations.postgresql import validate_postgresql
        try:
            validate_postgresql(connection)
        except Exception:
            require(False, "Database requires migration or repair", 503)
    db.exec(select(User.id).limit(1))
    return {"ready":True}


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class Invite(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    role: Literal["student", "committee_member", "committee_convenor"]
    committee: str = Field(default="", max_length=100)


@app.post("/invite")
def invite(data: Invite, db: DB, user: Actor):
    require(user.role == ADMIN)
    code = data.committee.strip()
    require(
        bool(code) == (data.role != STUDENT),
        "Only committee roles need a committee code",
        422,
    )
    group = None
    if code:
        group = one(db, Committee, code=code)
        if group:
            require(group.active and group.institute_id == user.institute_id)
        else:
            group = add(db, Committee, code=code, institute_id=user.institute_id)
    email = data.email.lower()
    uid = group.id if group else None
    invited = one(db, User, email=email)
    if invited:
        require(
            invited.institute_id == user.institute_id
            and invited.committee_id == uid
            and invited.role == data.role
            and not invited.active
            and invited.password_hash == "pending",
            "Account already exists",
            409,
        )
    else:
        invited = add(
            db,
            User,
            email=email,
            role=data.role,
            committee_id=uid,
            institute_id=user.institute_id,
            password_hash="pending",
            active=False,
            skills="",
            preference="",
            available_from=0,
            available_to=0,
        )
        if data.role == MEMBER:
            add(db, CommitteeTerm, user_id=invited.id, committee_id=uid, role=MEMBER)
    token = secrets.token_urlsafe(32)
    invited.reset_hash = digest(token)
    invited.updated_at = utcnow()
    log_admin(db,user,"invitation issued",invited.id)
    db.commit()
    return {"code": token}


class Activation(Credentials):
    code: str = Field(min_length=43, max_length=43)
    password: str = Field(min_length=12, max_length=256)


@app.post("/activate")
def activate(data: Activation, db: DB, request: Request):
    keys=attempt(request,data.email,"activation")
    throttle(keys)
    account = one(
        db, User, email=data.email.strip().lower(), reset_hash=digest(data.code)
    )
    valid = bool(account and not account.active and account.updated_at > utcnow() - timedelta(hours=24))
    throttle(keys,"success" if valid else "failed")
    require(
        valid,
        "Invalid or expired code",
        403,
    )
    account.password_hash = hash_password(data.password)
    account.active = True
    account.reset_hash = None
    account.updated_at = utcnow()
    for login in rows(db, Login, user_id=account.id):
        db.delete(login)
    db.commit()
    return {"ok": True}


@app.post("/login")
def login(data: Credentials, db: DB, request: Request):
    keys=attempt(request,data.email,"login")
    throttle(keys)
    user = db.exec(select(User).where(User.email == data.email.lower().strip())).first()
    stored = user.password_hash if user else "missing.invalid"
    valid = secrets.compare_digest(
        hash_password(data.password, stored.split(".")[0]), stored
    )
    throttle(keys,"success" if user and valid and user.active else "failed")
    require(user and valid and user.active and user.role in (MEMBER,CONVENOR,ADMIN,STUDENT), "Invalid credentials", 401)
    if user.role in (MEMBER, CONVENOR):
        term = current_term(db, user)
        committee = db.get(Committee, term.committee_id) if term else None
        require(committee and committee.active and committee.institute_id == user.institute_id,
                "No current committee appointment", 403)
    for old in db.exec(select(Login).where(Login.user_id==user.id,Login.expires<=int(time.time()))):
        db.delete(old)
    token = secrets.token_urlsafe(32)
    db.add(
        Login(user_id=user.id, digest=digest(token), expires=int(time.time()) + 28800)
    )
    db.commit()
    return {"token": token, "id": user.id, "role": user.role, "email": user.email}


@app.post("/session")
def browser_login(data: Credentials, request: Request, response: Response, db: DB):
    result = login(data, db, request)
    token = result["token"]
    key = digest(token)[:20]
    response.set_cookie(
        "eventify_" + key,
        token,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https" or os.getenv("EVENTIFY_SECURE_COOKIES")=="1",
        max_age=28800,
    )
    return {"destination": "/dashboard/" + key}


@app.post("/logout")
def logout(db: DB, user: Actor, response: Response):
    response.delete_cookie(
        "eventify_" + db.info["login"].digest[:20], httponly=True, samesite="strict"
    )
    db.delete(db.info["login"])
    db.commit()
    return {"ok": True}
