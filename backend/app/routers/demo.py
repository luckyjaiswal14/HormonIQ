from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..ml import image_preprocessing as ip
from ..models import AuditLog, User
from ..security import current_user, require_roles
from ..services.demo import DEMO_ACCOUNTS, seed_demo

router = APIRouter(tags=["demo & admin"])


@router.get("/demo/info")
def info():
    s = get_settings()
    return {"demo_mode": s.demo_mode, "accounts": {r: a["name"] for r, a in DEMO_ACCOUNTS.items()} if s.demo_mode else {},
            "banner": "SYNTHETIC DEMONSTRATION DATA", "note": "Demo accounts contain only synthetic, clearly labelled records and need no external services."}


@router.post("/demo/reset")
def reset(user: User = Depends(require_roles("clinician", "research_admin")), db: Session = Depends(get_db)):
    if not (get_settings().demo_mode and user.is_demo):
        raise HTTPException(403, "Only demo accounts can reset the synthetic demonstration data")
    seed_demo(db, force=True)
    return {"ok": True}


@router.get("/demo/phantom")
def phantom(seed: int = 1, follicles: int = 12, user: User = Depends(current_user)):
    """Procedurally generated ultrasound-LIKE phantom for trying the upload pipeline without a real scan. It is labelled in-image."""
    if not 0 <= follicles <= 40:
        raise HTTPException(422, "follicles must be 0-40")
    return Response(ip.encode_png(ip.synthetic_phantom(seed % 10_000, follicles)), media_type="image/png", headers={"Content-Disposition": 'attachment; filename="synthetic-phantom.png"'})


@router.get("/admin/audit")
def audit_log(limit: int = 100, action: str | None = None, user: User = Depends(require_roles("research_admin")), db: Session = Depends(get_db)):
    q = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(max(1, min(limit, 500)))
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    return [{"id": a.id, "at": a.created_at.isoformat(), "role": a.role, "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id,
             "patient": a.patient_id[:6] + "…" if a.patient_id else None, "detail": a.detail} for a in db.scalars(q)]


ILLUSTRATIVE_STATE = dict(amh=6.8, lh=11.5, fsh=5.2, testosterone=62.0, glucose=98.0, insulin=17.0, homa_ir=98 * 17 / 405, bmi=28.5)


@router.get("/public/twin-preview")
def twin_preview(glycemic_load_change_pct: float = -30, activity_delta_met_min: float = 1000, caloric_shift_kcal: float = 0):
    """Public, unauthenticated landing-page preview. Runs the REAL deterministic twin engine on a fixed, ILLUSTRATIVE synthetic state
    (not a person). Inputs are clamped."""
    from ..ml import twin as tw
    p = tw.ScenarioParams(name="Preview", glycemic_load_change_pct=max(-60, min(60, glycemic_load_change_pct)), activity_delta_met_min=max(0, min(4000, activity_delta_met_min)),
                          caloric_shift_kcal=max(-800, min(300, caloric_shift_kcal)), horizon_months=6)
    e = tw.BaselineTwinEngine()
    base = e.forecast(ILLUSTRATIVE_STATE, {}, tw.ScenarioParams(), 1.62)
    sc = e.forecast(ILLUSTRATIVE_STATE, {}, p, 1.62)
    return {"label": "ILLUSTRATIVE SYNTHETIC STATE – not a real person, not a prediction", "state": ILLUSTRATIVE_STATE, "baseline": base, "scenario": sc, "engine": e.name}
