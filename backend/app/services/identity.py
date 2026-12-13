from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PatientProfile


def new_pseudonym(db: Session) -> str:
    while True:
        p = "P-" + secrets.token_hex(3).upper()
        if not db.scalar(select(PatientProfile.id).where(PatientProfile.pseudonym == p)):
            return p
