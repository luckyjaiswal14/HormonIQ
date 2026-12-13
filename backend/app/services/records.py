"""Aggregation of a patient's saved records: latest values, completeness, model feature extraction, history."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import health_spec as hs
from ..models import (ClinicalMeasurement, HormonalAssay, LifestyleRecord, PatientProfile, PsychologicalAssessment,
                      UltrasoundScan)


def _latest_by_field(rows, fields: list[str], date_attr: str) -> dict[str, dict]:
    """rows sorted ascending by date -> latest non-null value per field."""
    out: dict[str, dict] = {}
    for r in rows:
        for f in fields:
            v = getattr(r, f)
            if v is not None:
                out[f] = {"value": v, "date": getattr(r, date_attr).isoformat(), "record_id": r.id, "synthetic": r.is_synthetic}
    return out


def latest_snapshot(db: Session, patient_id: str, as_of: date | None = None) -> dict[str, Any]:
    q_clin = select(ClinicalMeasurement).where(ClinicalMeasurement.patient_id == patient_id).order_by(ClinicalMeasurement.measured_on, ClinicalMeasurement.created_at)
    q_life = select(LifestyleRecord).where(LifestyleRecord.patient_id == patient_id).order_by(LifestyleRecord.recorded_on, LifestyleRecord.created_at)
    q_hor = select(HormonalAssay).where(HormonalAssay.patient_id == patient_id).order_by(HormonalAssay.test_date, HormonalAssay.created_at)
    q_psy = select(PsychologicalAssessment).where(PsychologicalAssessment.patient_id == patient_id).order_by(PsychologicalAssessment.assessed_on, PsychologicalAssessment.created_at)
    q_us = select(UltrasoundScan).where(UltrasoundScan.patient_id == patient_id).order_by(UltrasoundScan.scan_date, UltrasoundScan.created_at)
    if as_of:
        q_clin = q_clin.where(ClinicalMeasurement.measured_on <= as_of)
        q_life = q_life.where(LifestyleRecord.recorded_on <= as_of)
        q_hor = q_hor.where(HormonalAssay.test_date <= as_of)
        q_psy = q_psy.where(PsychologicalAssessment.assessed_on <= as_of)
        q_us = q_us.where(UltrasoundScan.scan_date <= as_of)

    clinical = _latest_by_field(db.scalars(q_clin).all(), hs.CLINICAL_KEYS + ["weight_kg"], "measured_on")
    lifestyle = _latest_by_field(db.scalars(q_life).all(), hs.LIFESTYLE_KEYS, "recorded_on")

    hormonal: dict[str, dict] = {}
    for a in db.scalars(q_hor).all():
        hormonal[a.analyte] = {"value": a.value, "unit": a.unit, "date": a.test_date.isoformat(), "record_id": a.id,
                               "ref_low": a.ref_low, "ref_high": a.ref_high, "derived": a.derived, "synthetic": a.is_synthetic}

    psych: dict[str, dict] = {}
    for p in db.scalars(q_psy).all():
        psych[p.instrument] = {"value": p.total_score, "band": p.band, "date": p.assessed_on.isoformat(), "record_id": p.id, "synthetic": p.is_synthetic}

    scans = db.scalars(q_us).all()
    ultrasound = None
    if scans:
        s = scans[-1]
        afcs = [x for x in (s.afc_left, s.afc_right) if x is not None]
        vols = [x for x in (s.volume_left_ml, s.volume_right_ml) if x is not None]
        ultrasound = {"scan_id": s.id, "date": s.scan_date.isoformat(), "afc_mean": sum(afcs) / len(afcs) if afcs else None,
                      "volume_mean_ml": sum(vols) / len(vols) if vols else None, "count": len(scans), "synthetic": s.is_synthetic}
    return {"clinical": clinical, "hormonal": hormonal, "lifestyle": lifestyle, "psychological": psych, "ultrasound": ultrasound}


def completeness(snap: dict[str, Any]) -> dict[str, Any]:
    """Per-domain completeness = fraction of the expected fields that have a saved value. Overall = mean of 5 domains."""
    def clin_expected():
        return ["age", "bmi", "waist_hip_ratio", "bp_systolic", "bp_diastolic", "mfg_score", "cycle_regularity"]
    per, missing = {}, {}
    exp = clin_expected()
    have = [k for k in exp if k in snap["clinical"]]
    per["clinical"], missing["clinical"] = len(have) / len(exp), [k for k in exp if k not in have]
    exp = hs.CORE_ANALYTES + ["lipid_profile"]
    have = [k for k in hs.CORE_ANALYTES if k in snap["hormonal"]]
    if all(k in snap["hormonal"] for k in hs.LIPID_ANALYTES):
        have.append("lipid_profile")
    per["hormonal"], missing["hormonal"] = len(have) / len(exp), [k for k in exp if k not in have]
    exp = hs.LIFESTYLE_KEYS[:-1]  # medication adherence is "where applicable"
    have = [k for k in exp if k in snap["lifestyle"]]
    per["lifestyle"], missing["lifestyle"] = len(have) / len(exp), [k for k in exp if k not in have]
    exp = list(hs.INSTRUMENTS)
    have = [k for k in exp if k in snap["psychological"]]
    per["psychological"], missing["psychological"] = len(have) / len(exp), [k for k in exp if k not in have]
    per["ultrasound"] = 1.0 if snap["ultrasound"] else 0.0
    missing["ultrasound"] = [] if snap["ultrasound"] else ["ultrasound_scan"]
    overall = sum(per.values()) / len(per)
    return {"overall": round(overall, 3), "per_domain": {k: round(v, 3) for k, v in per.items()}, "missing": missing}


def model_features(snap: dict[str, Any]) -> dict[str, float]:
    """Canonical model input features from saved records. Absent features are simply absent (never imputed here)."""
    f: dict[str, float] = {}
    c, h, l, p, u = snap["clinical"], snap["hormonal"], snap["lifestyle"], snap["psychological"], snap["ultrasound"]
    for k in ("bmi", "waist_hip_ratio", "mfg_score"):
        if k in c:
            f[k] = float(c[k]["value"])
    if "cycle_regularity" in c:
        f["cycle_irregular"] = 0.0 if c["cycle_regularity"]["value"] == "regular" else 1.0
    for k in ("amh", "free_testosterone", "fasting_insulin", "shbg"):
        if k in h:
            f[k] = float(h[k]["value"])
    if "lh_fsh_ratio" in h:
        f["lh_fsh_ratio"] = float(h["lh_fsh_ratio"]["value"])
    if "homa_ir" in h:
        f["homa_ir"] = float(h["homa_ir"]["value"])
    for k in ("glycemic_load", "activity_met_min", "sleep_hours"):
        if k in l:
            f[k] = float(l[k]["value"])
    for k in ("gad7", "phq8", "pss10"):
        if k in p:
            f[k] = float(p[k]["value"])
    if u:
        if u.get("afc_mean") is not None:
            f["afc_mean"] = float(u["afc_mean"])
        if u.get("volume_mean_ml") is not None:
            f["ovarian_volume_ml"] = float(u["volume_mean_ml"])
    return f


def add_derived_assays(db: Session, patient_id: str, test_date: date, entered_by: str | None, synthetic: bool = False) -> list[HormonalAssay]:
    """Auto-compute LH/FSH and HOMA-IR for a date when the inputs exist and the derived value was not supplied directly."""
    rows = db.scalars(select(HormonalAssay).where(HormonalAssay.patient_id == patient_id, HormonalAssay.test_date == test_date)).all()
    by = {r.analyte: r for r in rows}
    new: list[HormonalAssay] = []

    def canon(r: HormonalAssay) -> float:
        return hs.to_canonical(r.analyte, r.value, r.unit)

    for derived in ("lh_fsh_ratio", "homa_ir"):
        existing = by.get(derived)
        if existing is not None and not existing.derived:
            continue  # user supplied explicitly: keep it
        if derived == "lh_fsh_ratio" and "lh" in by and "fsh" in by and canon(by["fsh"]) > 0:
            val, unit = round(canon(by["lh"]) / canon(by["fsh"]), 2), "ratio"
        elif derived == "homa_ir" and "fasting_glucose" in by and "fasting_insulin" in by:
            val, unit = hs.homa_ir(canon(by["fasting_glucose"]), canon(by["fasting_insulin"])), "index"
        else:
            continue
        if existing is not None:
            existing.value = val
        else:
            a = HormonalAssay(patient_id=patient_id, analyte=derived, value=val, unit=unit, test_date=test_date, source="derived",
                              derived=True, entered_by=entered_by, is_synthetic=synthetic)
            db.add(a)
            new.append(a)
    return new


def sync_profile_from_clinical(p: PatientProfile, m: ClinicalMeasurement) -> None:
    for k in ("age", "bmi", "waist_hip_ratio", "mfg_score", "cycle_regularity", "bp_systolic", "bp_diastolic", "weight_kg"):
        v = getattr(m, k)
        if v is not None:
            setattr(p, k, int(v) if k in ("age", "bp_systolic", "bp_diastolic") else v)


def iso(d: date | datetime | None) -> str | None:
    return d.isoformat() if d else None
