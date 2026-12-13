from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import health_spec as hs
from .. import schemas
from ..db import get_db
from ..models import (ClinicalMeasurement, HormonalAssay, LifestyleRecord, PatientProfile, ProfileHistory, PsychologicalAssessment, User)
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import records

router = APIRouter(prefix="/health", tags=["health data"])
WRITERS = require_roles("patient", "clinician")


@router.get("/spec")
def spec(user: User = Depends(current_user)):
    """Field metadata that drives the multi-step data-entry wizard (units, plausibility ranges, explanations)."""
    return {
        "clinical": {"fields": hs.CLINICAL_FIELDS, "cycle_options": hs.CYCLE_OPTIONS},
        "hormonal": {"analytes": {k: {kk: vv for kk, vv in v.items() if kk != "units"} | {"units": list(v["units"])} for k, v in hs.HORMONAL_ANALYTES.items()},
                     "core": hs.CORE_ANALYTES, "lipids": hs.LIPID_ANALYTES, "sources": hs.SOURCE_OPTIONS,
                     "note": "Ranges are input plausibility limits only. Attach your laboratory's own reference range for clinical interpretation."},
        "lifestyle": {"fields": hs.LIFESTYLE_FIELDS},
        "psychological": {"instruments": hs.INSTRUMENTS,
                          "note": "Screening scores only. Bands describe score ranges and are not diagnoses. If you are struggling, please contact a healthcare professional or a local support line."},
    }


@router.post("/clinical", status_code=201)
def add_clinical(body: schemas.ClinicalIn, request: Request, user: User = Depends(WRITERS), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    m = ClinicalMeasurement(**body.model_dump(), entered_by=user.id, is_synthetic=p.is_synthetic)
    db.add(m)
    before = {k: getattr(p, k) for k in hs.CLINICAL_KEYS + ["weight_kg"]}
    records.sync_profile_from_clinical(p, m)
    after = {k: getattr(p, k) for k in before}
    ch = {k: [before[k], after[k]] for k in before if before[k] != after[k]}
    if ch:
        db.add(ProfileHistory(patient_id=p.id, changed_by=user.id, changes=ch))
    db.commit()
    audit(db, user, "health.clinical.add", request, resource_type="clinical", resource_id=m.id, patient_id=p.id)
    return {"id": m.id, "saved": True}


@router.post("/hormonal", status_code=201)
def add_hormonal(body: schemas.HormonalIn, request: Request, user: User = Depends(WRITERS), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    ids = []
    for e in body.entries:
        # one value per analyte/date: replace an earlier entry rather than duplicating
        old = db.scalar(select(HormonalAssay).where(HormonalAssay.patient_id == p.id, HormonalAssay.analyte == e.analyte, HormonalAssay.test_date == body.test_date))
        if old:
            db.delete(old)
        a = HormonalAssay(patient_id=p.id, analyte=e.analyte, value=e.value, unit=e.unit, test_date=body.test_date, ref_low=e.ref_low, ref_high=e.ref_high,
                          lab_name=body.lab_name, source=body.source, entered_by=user.id, is_synthetic=p.is_synthetic, derived=False)
        db.add(a); ids.append(a.id)
    db.flush()
    derived = records.add_derived_assays(db, p.id, body.test_date, user.id, p.is_synthetic)
    db.commit()
    audit(db, user, "health.hormonal.add", request, resource_type="hormonal", patient_id=p.id, detail={"n": len(ids)})
    return {"saved": len(ids), "derived": [{"analyte": d.analyte, "value": d.value} for d in derived]}


@router.post("/lifestyle", status_code=201)
def add_lifestyle(body: schemas.LifestyleIn, request: Request, user: User = Depends(WRITERS), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    m = LifestyleRecord(**body.model_dump(), entered_by=user.id, is_synthetic=p.is_synthetic)
    db.add(m); db.commit()
    audit(db, user, "health.lifestyle.add", request, resource_type="lifestyle", resource_id=m.id, patient_id=p.id)
    return {"id": m.id, "saved": True}


@router.post("/psychological", status_code=201)
def add_psych(body: schemas.PsychIn, request: Request, user: User = Depends(WRITERS), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    try:
        total, band = hs.score_psych(body.instrument, body.responses, body.total)
    except ValueError as e:
        raise HTTPException(422, str(e))
    m = PsychologicalAssessment(patient_id=p.id, assessed_on=body.assessed_on, instrument=body.instrument, item_responses=body.responses,
                                total_score=total, band=band, entered_by=user.id, is_synthetic=p.is_synthetic)
    db.add(m); db.commit()
    audit(db, user, "health.psych.add", request, resource_type="psych", resource_id=m.id, patient_id=p.id)
    return {"id": m.id, "total": total, "band": band,
            "message": "Thank you for completing this. This score is a screening summary, not a diagnosis. If anything here worries you, a healthcare professional can help."}


@router.get("/history/{patient_id}")
def history(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, patient_id)
    def rows(model, order):
        return db.scalars(select(model).where(model.patient_id == p.id).order_by(order)).all()
    clin = rows(ClinicalMeasurement, ClinicalMeasurement.measured_on)
    hor = rows(HormonalAssay, HormonalAssay.test_date)
    life = rows(LifestyleRecord, LifestyleRecord.recorded_on)
    psy = rows(PsychologicalAssessment, PsychologicalAssessment.assessed_on)
    snap = records.latest_snapshot(db, p.id)
    return {
        "patient_id": p.id, "synthetic": p.is_synthetic,
        "clinical": [{"id": r.id, "date": r.measured_on.isoformat(), "source": r.source, "synthetic": r.is_synthetic, **{k: getattr(r, k) for k in hs.CLINICAL_KEYS + ["weight_kg"]}} for r in clin],
        "hormonal": [{"id": r.id, "date": r.test_date.isoformat(), "analyte": r.analyte, "value": r.value, "unit": r.unit, "ref_low": r.ref_low, "ref_high": r.ref_high,
                      "source": r.source, "lab_name": r.lab_name, "derived": r.derived, "synthetic": r.is_synthetic} for r in hor],
        "lifestyle": [{"id": r.id, "date": r.recorded_on.isoformat(), "synthetic": r.is_synthetic, **{k: getattr(r, k) for k in hs.LIFESTYLE_KEYS}} for r in life],
        "psychological": [{"id": r.id, "date": r.assessed_on.isoformat(), "instrument": r.instrument, "total": r.total_score, "band": r.band, "synthetic": r.is_synthetic} for r in psy],
        "completeness": records.completeness(snap),
    }
