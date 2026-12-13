from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..config import get_settings
from ..db import get_db
from ..models import ClinicianProfile, PasswordResetToken, PatientProfile, RevokedToken, User, utcnow
from ..security import (audit, bearer, create_token, current_user, decode_token, hash_password, hash_reset_token, new_reset_token,
                        verify_password)
from ..services.demo import DEMO_ACCOUNTS
from ..services.identity import new_pseudonym

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(u: User, db: Session) -> dict:
    d = {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "is_demo": u.is_demo, "patient_id": None}
    if u.role == "patient":
        pid = db.scalar(select(PatientProfile.id).where(PatientProfile.user_id == u.id))
        d["patient_id"] = pid
    return d


def _session(u: User, db: Session) -> dict:
    token, exp = create_token(u)
    u.last_login_at = utcnow(); db.commit()
    return {"access_token": token, "token_type": "bearer", "expires_at": exp.isoformat(), "user": user_out(u, db)}


@router.post("/register", status_code=201)
def register(body: schemas.RegisterIn, request: Request, db: Session = Depends(get_db)):
    if not body.consent_privacy:
        raise HTTPException(422, "You must accept the privacy notice to create an account")
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    u = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name.strip(), role=body.role)
    db.add(u); db.flush()
    if body.role == "patient":
        db.add(PatientProfile(user_id=u.id, pseudonym=new_pseudonym(db), full_name=u.full_name,
                              consent_recorded_at=utcnow()))
    else:
        db.add(ClinicianProfile(user_id=u.id))
    db.commit()
    audit(db, u, "auth.register", request)
    return _session(u, db)


@router.post("/login")
def login(body: schemas.LoginIn, request: Request, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u or not u.is_active or not verify_password(body.password, u.password_hash):
        audit(db, None, "auth.login_failed", request, detail={"email_hash": hash_reset_token(body.email.lower())[:12]})
        raise HTTPException(401, "Incorrect email or password")
    audit(db, u, "auth.login", request)
    return _session(u, db)


@router.post("/demo-login")
def demo_login(body: schemas.DemoLoginIn, request: Request, db: Session = Depends(get_db)):
    if not get_settings().demo_mode:
        raise HTTPException(403, "Demo mode is disabled on this deployment")
    email = DEMO_ACCOUNTS[body.role]["email"]
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        raise HTTPException(503, "Demo data has not been seeded yet")
    audit(db, u, "auth.demo_login", request)
    return _session(u, db)


@router.post("/logout")
def logout(request: Request, creds: HTTPAuthorizationCredentials = Depends(bearer), user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = decode_token(creds.credentials)
    db.merge(RevokedToken(jti=p["jti"], expires_at=datetime.fromtimestamp(p["exp"], tz=timezone.utc)))
    db.commit()
    audit(db, user, "auth.logout", request)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(user, db)


@router.post("/forgot-password")
def forgot(body: schemas.ForgotIn, request: Request, db: Session = Depends(get_db)):
    """Always answers identically (no account enumeration). No e-mail service is bundled: in development the reset token is
    returned in the response (DEV_RETURN_RESET_TOKEN=true); in production wire `send_reset_email` to your mail provider."""
    s = get_settings()
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    out = {"ok": True, "message": "If an account exists for that address, a reset link has been issued."}
    if u and not u.is_demo:
        raw = new_reset_token()
        db.add(PasswordResetToken(user_id=u.id, token_hash=hash_reset_token(raw), expires_at=utcnow() + timedelta(minutes=s.reset_token_minutes)))
        db.commit()
        audit(db, u, "auth.password_reset_requested", request)
        if s.dev_return_reset_token:
            out["dev_reset_token"] = raw
            out["dev_note"] = "Development mode: token returned directly because no e-mail service is configured."
    return out


@router.post("/reset-password")
def reset(body: schemas.ResetIn, request: Request, db: Session = Depends(get_db)):
    t = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(body.token)))
    now = datetime.now(timezone.utc)
    exp = t.expires_at.replace(tzinfo=timezone.utc) if t and t.expires_at.tzinfo is None else (t.expires_at if t else None)
    if not t or t.used or exp < now:
        raise HTTPException(400, "This reset link is invalid or has expired")
    u = db.get(User, t.user_id)
    u.password_hash = hash_password(body.password); t.used = True; db.commit()
    audit(db, u, "auth.password_reset", request)
    return {"ok": True}
