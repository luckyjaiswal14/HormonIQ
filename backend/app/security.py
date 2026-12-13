"""Password hashing, JWT handling, role/ownership dependencies and audit helper."""
from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AuditLog, PatientClinicianRelationship, PatientProfile, RevokedToken, User

bearer = HTTPBearer(auto_error=False)
ALGO = "HS256"
ROLES = ("patient", "clinician", "research_admin")


def validate_password(pw: str) -> list[str]:
    problems = []
    if len(pw) < 10:
        problems.append("at least 10 characters")
    if not re.search(r"[a-z]", pw):
        problems.append("a lowercase letter")
    if not re.search(r"[A-Z]", pw):
        problems.append("an uppercase letter")
    if not re.search(r"\d", pw):
        problems.append("a digit")
    if len(pw.encode()) > 72:
        problems.append("at most 72 bytes (bcrypt limit)")
    return problems


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> tuple[str, datetime]:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.access_token_minutes)
    payload = {"sub": user.id, "role": user.role, "jti": uuid.uuid4().hex, "exp": exp}
    return jwt.encode(payload, s.secret_key, algorithm=ALGO), exp


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().secret_key, algorithms=[ALGO])


def hash_reset_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def new_reset_token() -> str:
    return secrets.token_urlsafe(32)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    if db.get(RevokedToken, payload["jti"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session was logged out")
    user = db.get(User, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account unavailable")
    return user


def require_roles(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not permit this action")
        return user
    return dep


def authorize_patient(db: Session, user: User, patient_id: str, write: bool = False) -> PatientProfile:
    """Ownership / relationship check used by EVERY patient-scoped route.

    patient        -> only their own profile
    clinician      -> only patients with an active relationship (patient-granted or clinician-created)
    research_admin -> read-only (data is returned de-identified by the routers)
    """
    p = db.get(PatientProfile, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    if user.role == "patient":
        ok = p.user_id == user.id
    elif user.role == "clinician":
        ok = db.scalar(select(PatientClinicianRelationship.id).where(
            PatientClinicianRelationship.patient_id == patient_id,
            PatientClinicianRelationship.clinician_user_id == user.id,
            PatientClinicianRelationship.active.is_(True))) is not None
    else:
        ok = (not write) and (p.is_synthetic == user.is_demo)  # demo admin sees only synthetic data; real admin never sees it
    if not ok:
        # 404 rather than 403 so other accounts' record IDs are not confirmed to exist
        raise HTTPException(404, "Patient not found")
    return p


def deidentify(p: PatientProfile) -> dict:
    return {"id": p.id, "pseudonym": p.pseudonym, "full_name": f"Participant {p.pseudonym}", "is_synthetic": p.is_synthetic}


def audit(db: Session, user: User | None, action: str, request: Request | None = None, *, resource_type: str | None = None,
          resource_id: str | None = None, patient_id: str | None = None, detail: dict | None = None) -> None:
    db.add(AuditLog(user_id=user.id if user else None, role=user.role if user else None, action=action,
                    resource_type=resource_type, resource_id=resource_id, patient_id=patient_id, detail=detail,
                    ip=request.client.host if request and request.client else None))
    db.commit()
