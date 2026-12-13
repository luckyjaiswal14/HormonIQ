from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..ml import image_preprocessing as ip
from ..ml.risk_model import get_active_model
from ..models import ModelInference, ModelVersion, RiskAssessment, UltrasoundScan, User
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import records
from ..services.model_registry import ensure_model_version
from ..services.storage import get_storage
from .patients import risk_out

router = APIRouter(prefix="/prediction", tags=["risk prediction"])
MIN_FEATURES = 4


@router.get("/model-info")
def model_info(user: User = Depends(current_user)):
    m = get_active_model()
    return {"name": m.info.name, "version": m.info.version, "kind": m.info.kind, "clinically_validated": m.info.clinically_validated,
            "description": m.info.description, "feature_names": m.info.feature_names, "meta": m.info.meta,
            "output_label": "Demonstration estimate (not a calibrated probability)" if m.info.kind == "demo" else "Trained-model output (see provider's validation claims)"}


@router.post("/pcos-risk", status_code=201)
def run_risk(body: schemas.RiskIn, request: Request, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    snap = records.latest_snapshot(db, p.id)
    feats = records.model_features(snap)
    if len(feats) < MIN_FEATURES:
        raise HTTPException(422, {"message": f"At least {MIN_FEATURES} model inputs are needed to run an assessment; {len(feats)} available.",
                                  "completeness": records.completeness(snap)})
    model = get_active_model()
    image = None
    if model.info.kind == "trained" and snap["ultrasound"]:
        s = db.get(UltrasoundScan, snap["ultrasound"]["scan_id"])
        gray, _ = ip.load_grayscale(get_storage().get(s.storage_key))
        image = ip.to_model_tensor(ip.preprocess(gray)["clahe"])
    out = model.predict(feats, image)
    mv = ensure_model_version(db, model.info)
    r = RiskAssessment(patient_id=p.id, model_version_id=mv.id, requested_by=user.id, score=out.score, score_low=out.score_low, score_high=out.score_high,
                       risk_class=out.risk_class, completeness=out.completeness, output_kind=out.output_kind, features_used=out.features_used,
                       missing=out.missing, contributions=out.contributions, limitations=out.limitations, is_synthetic=p.is_synthetic)
    db.add(r); db.flush()
    db.add(ModelInference(assessment_id=r.id, model_version_id=mv.id, modalities_used=out.modalities_used, modalities_missing=out.modalities_missing,
                          latency_ms=out.latency_ms, raw_output={"score": out.score, "confidence": out.confidence}))
    db.commit()
    audit(db, user, "prediction.run", request, resource_type="risk", resource_id=r.id, patient_id=p.id, detail={"kind": out.output_kind})
    d = risk_out(r)
    d.update(confidence=out.confidence, modalities_used=out.modalities_used, modalities_missing=out.modalities_missing, model={"name": model.info.name, "version": model.info.version, "kind": model.info.kind},
             data_sources={k: snap[k] for k in ("clinical", "hormonal", "lifestyle", "psychological")} | {"ultrasound": snap["ultrasound"]},
             label=("DEMONSTRATION ESTIMATE – produced by a fixed-weight demo scorer; not a trained, validated or calibrated model."
                    if out.output_kind == "demo_estimate" else "Output of a user-registered trained checkpoint."))
    return d


@router.get("/history/{patient_id}")
def history(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, patient_id)
    rows = db.scalars(select(RiskAssessment).where(RiskAssessment.patient_id == patient_id).order_by(RiskAssessment.created_at.desc())).all()
    mvs = {m.id: m for m in db.scalars(select(ModelVersion))}
    out = []
    for r in rows:
        d = risk_out(r); mv = mvs.get(r.model_version_id)
        d["model"] = {"name": mv.name, "version": mv.version, "kind": mv.kind} if mv else None
        out.append(d)
    return out


@router.get("/{assessment_id}")
def get_assessment(assessment_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(RiskAssessment, assessment_id)
    if not r:
        raise HTTPException(404, "Assessment not found")
    authorize_patient(db, user, r.patient_id)
    mv = db.get(ModelVersion, r.model_version_id)
    d = risk_out(r); d["model"] = {"name": mv.name, "version": mv.version, "kind": mv.kind}
    return d
