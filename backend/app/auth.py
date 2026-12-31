import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Admin, AdminSession, LoginAttempt

router = APIRouter(prefix="/api/auth")
password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash("placeholder-not-a-user-password")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def session_csrf(token: str) -> str:
    return hmac.new(token.encode(), b"deepagenix:session-csrf:v1", hashlib.sha256).hexdigest()


def database():
    with SessionLocal() as db:
        yield db


def check_origin(request: Request):
    if request.headers.get("origin") != get_settings().app_origin:
        raise HTTPException(status_code=403)


def current_session(request: Request, db: Session = Depends(database)) -> AdminSession:
    token = request.cookies.get("deepagenix_session")
    session = db.get(AdminSession, digest(token)) if token else None
    if not session or session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401)
    return session


def require_write(request: Request, session: AdminSession = Depends(current_session)) -> AdminSession:
    check_origin(request)
    supplied = digest(request.headers.get("x-csrf-token", ""))
    token = request.cookies.get("deepagenix_session", "")
    current_valid = hmac.compare_digest(supplied, digest(session_csrf(token)))
    legacy_valid = hmac.compare_digest(supplied, session.csrf_hash)
    if not (current_valid or legacy_valid):
        raise HTTPException(status_code=403)
    return session


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(database)):
    check_origin(request)
    now = datetime.now(timezone.utc)
    client = (request.client.host if request.client else "unknown")[:64]
    expired = LoginAttempt.window_start < now - timedelta(minutes=5)
    stmt = insert(LoginAttempt).values(client=client, window_start=now, attempts=1)
    stmt = stmt.on_conflict_do_update(index_elements=[LoginAttempt.client], set_={"window_start": case((expired, now), else_=LoginAttempt.window_start), "attempts": case((expired, 1), else_=LoginAttempt.attempts + 1)}).returning(LoginAttempt.attempts)
    attempts = db.scalar(stmt)
    db.commit()
    if attempts > 10:
        raise HTTPException(status_code=429, headers={"Retry-After": "300"})
    admin = db.scalar(select(Admin).where(Admin.username == body.username))
    valid = password_hash.verify(body.password, admin.password_hash if admin else dummy_hash)
    if not admin or not valid:
        raise HTTPException(status_code=401)
    token = secrets.token_urlsafe(32)
    csrf = session_csrf(token)
    db.add(AdminSession(token_hash=digest(token), csrf_hash=digest(csrf), admin_id=admin.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=12)))
    db.commit()
    response.set_cookie("deepagenix_session", token, max_age=43200, httponly=True, secure=get_settings().cookie_secure, samesite="strict", path="/")
    return {"username": admin.username, "csrf_token": csrf}


@router.get("/me")
def me(request: Request, session: AdminSession = Depends(current_session), db: Session = Depends(database)):
    return {"username": db.get(Admin, session.admin_id).username, "csrf_token": session_csrf(request.cookies["deepagenix_session"])}


@router.post("/logout")
def logout(response: Response, session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    db.delete(session)
    db.commit()
    response.delete_cookie("deepagenix_session", path="/", secure=get_settings().cookie_secure, httponly=True, samesite="strict")
    return {"ok": True}
