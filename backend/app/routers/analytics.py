from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import health_spec as hs
from ..db import get_db
from ..models import ClinicalMeasurement, HormonalAssay, LifestyleRecord, PsychologicalAssessment, RiskAssessment, User
from ..security import authorize_patient, current_user
from ..services import records

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/{patient_id}")
def analytics(patient_id: str, start: date | None = None, end: date | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Time series for charts — assembled only from this patient's SAVED records (nothing fabricated)."""
    p = authorize_patient(db, user, patient_id)
    inr = lambda d: (start is None or d >= start) and (end is None or d <= end)  # noqa: E731
    bio: dict[str, list] = {}
    for a in db.scalars(select(HormonalAssay).where(HormonalAssay.patient_id == p.id).order_by(HormonalAssay.test_date)):
        if inr(a.test_date):
            bio.setdefault(a.analyte, []).append({"date": a.test_date.isoformat(), "value": round(hs.to_canonical(a.analyte, a.value, a.unit), 3), "unit": hs.HORMONAL_ANALYTES[a.analyte]["canonical"],
                                                  "ref_low": a.ref_low, "ref_high": a.ref_high})
    clin: dict[str, list] = {}
    for c in db.scalars(select(ClinicalMeasurement).where(ClinicalMeasurement.patient_id == p.id).order_by(ClinicalMeasurement.measured_on)):
        if inr(c.measured_on):
            for k in ("bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "mfg_score"):
                if getattr(c, k) is not None:
                    clin.setdefault(k, []).append({"date": c.measured_on.isoformat(), "value": getattr(c, k)})
    life: dict[str, list] = {}
    for l in db.scalars(select(LifestyleRecord).where(LifestyleRecord.patient_id == p.id).order_by(LifestyleRecord.recorded_on)):
        if inr(l.recorded_on):
            for k in hs.LIFESTYLE_KEYS:
                if getattr(l, k) is not None:
                    life.setdefault(k, []).append({"date": l.recorded_on.isoformat(), "value": getattr(l, k)})
    psy: dict[str, list] = {}
    for m in db.scalars(select(PsychologicalAssessment).where(PsychologicalAssessment.patient_id == p.id).order_by(PsychologicalAssessment.assessed_on)):
        if inr(m.assessed_on):
            psy.setdefault(m.instrument, []).append({"date": m.assessed_on.isoformat(), "value": m.total_score, "band": m.band})
    risk = [{"date": r.created_at.date().isoformat(), "score": r.score, "low": r.score_low, "high": r.score_high, "kind": r.output_kind}
            for r in db.scalars(select(RiskAssessment).where(RiskAssessment.patient_id == p.id).order_by(RiskAssessment.created_at)) if inr(r.created_at.date())]
    comp = records.completeness(records.latest_snapshot(db, p.id))
    return {"synthetic": p.is_synthetic, "biomarkers": bio, "clinical": clin, "lifestyle": life, "psychological": psy, "risk": risk, "completeness": comp}
