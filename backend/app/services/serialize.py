from __future__ import annotations

from ..models import PatientProfile, User
from ..security import deidentify

PROFILE_FIELDS = ["age", "height_cm", "weight_kg", "bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "cycle_regularity", "mfg_score",
                  "medical_history", "symptoms", "diagnosis_status"]
CLINICAL_PROFILE_FIELDS = ["age", "bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "cycle_regularity", "mfg_score", "weight_kg"]


def profile_out(p: PatientProfile, viewer: User) -> dict:
    d = {"id": p.id, "pseudonym": p.pseudonym, "is_synthetic": p.is_synthetic, "diagnosis_status": p.diagnosis_status,
         "consent_research": p.consent_research, "updated_at": p.updated_at.isoformat() if p.updated_at else None,
         "created_at": p.created_at.isoformat()}
    if viewer.role == "research_admin":  # de-identified view: no name, DOB, free text
        d.update(deidentify(p))
        for k in ["age", "bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "cycle_regularity", "mfg_score"]:
            d[k] = getattr(p, k)
        d["deidentified"] = True
        return d
    d.update(full_name=p.full_name, date_of_birth=p.date_of_birth.isoformat() if p.date_of_birth else None, deidentified=False)
    for k in PROFILE_FIELDS:
        d[k] = getattr(p, k)
    return d


def profile_completeness(p: PatientProfile) -> dict:
    req = ["age", "height_cm", "weight_kg", "bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "cycle_regularity", "mfg_score",
           "medical_history", "symptoms"]
    missing = [k for k in req if getattr(p, k) in (None, "", [])]
    return {"fraction": round(1 - len(missing) / len(req), 3), "missing": missing}
