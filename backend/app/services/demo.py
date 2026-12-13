"""Synthetic demonstration environment.

Everything created here is flagged is_synthetic=True, labelled "SYNTHETIC DEMONSTRATION DATA" in the UI and in reports, and is only reachable
through the demo accounts' relationships. Values are hand-designed illustrative patterns plus small seeded variation — they are not
derived from, and say nothing about, any real person.
"""
from __future__ import annotations

import secrets
from datetime import date, timedelta

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import (ClinicalMeasurement, ClinicalNote, ClinicianProfile, HormonalAssay, LifestyleRecord, PatientClinicianRelationship, PatientProfile,
                      PsychologicalAssessment, RiskAssessment, ModelInference, UltrasoundScan, User, utcnow)
from .identity import new_pseudonym

DEMO_ACCOUNTS = {
    "patient": {"email": "demo.patient@hormoniq.demo", "name": "Asha (synthetic demo patient)"},
    "clinician": {"email": "demo.clinician@hormoniq.demo", "name": "Dr. Demo Clinician (synthetic)"},
    "research_admin": {"email": "demo.admin@hormoniq.demo", "name": "Demo Research Administrator"},
}

# pattern -> values at "now"; earlier points drift toward `start` offsets to give a visible, clearly synthetic, trend
PATIENTS = [
    dict(key="A", name="Asha S. (synthetic)", age=26, height=161, bmi=31.2, bmi0=32.4, whr=0.89, bp=(128, 82), cycle="irregular", mfg=14, hist="SYNTHETIC: irregular cycles since adolescence; family history of type 2 diabetes.",
         symptoms=["acne", "hirsutism", "fatigue"], dx="suspected",
         hor=dict(amh=8.2, lh=14.0, fsh=5.5, total_testosterone=74, free_testosterone=3.1, fasting_glucose=101, fasting_insulin=19.5, shbg=18, dheas=340,
                  total_cholesterol=205, ldl=128, hdl=42, triglycerides=165), ins0=22.5,
         life=dict(caloric_intake=2350, glycemic_load=165, dietary_fiber=14, activity_met_min=600, sleep_hours=5.9, sleep_efficiency=78, exercise_days=1, hydration_l=1.4, medication_adherence=None),
         psych=dict(gad7=12, phq8=9, pss10=24), us=dict(afc=(16, 15), vol=(11.2, 10.4)), twin=True),
    dict(key="B", name="Bina R. (synthetic)", age=31, height=165, bmi=25.8, bmi0=26.0, whr=0.83, bp=(118, 76), cycle="irregular", mfg=8, hist="SYNTHETIC: cycle length varies 35–50 days.",
         symptoms=["acne"], dx="not_documented",
         hor=dict(amh=5.0, lh=7.5, fsh=5.8, total_testosterone=48, free_testosterone=1.6, fasting_glucose=92, fasting_insulin=11, shbg=38, dheas=250), ins0=11.8,
         life=dict(caloric_intake=2050, glycemic_load=120, dietary_fiber=22, activity_met_min=1500, sleep_hours=7.0, sleep_efficiency=86, exercise_days=3, hydration_l=2.0, medication_adherence=None),
         psych=dict(gad7=6, phq8=5), us=dict(afc=(11, 10), vol=(8.1, 7.6)), twin=True),
    dict(key="C", name="Chitra M. (synthetic)", age=24, height=158, bmi=22.1, bmi0=22.1, whr=0.76, bp=(110, 70), cycle="regular", mfg=3, hist="SYNTHETIC: no relevant history.",
         symptoms=[], dx="no_diagnosis",
         hor=dict(amh=2.8, lh=5.0, fsh=6.0, total_testosterone=30, free_testosterone=0.8, fasting_glucose=86, fasting_insulin=6, shbg=65, dheas=190,
                  total_cholesterol=170, ldl=95, hdl=62, triglycerides=80), ins0=6.2,
         life=dict(caloric_intake=1950, glycemic_load=90, dietary_fiber=28, activity_met_min=3000, sleep_hours=7.8, sleep_efficiency=92, exercise_days=5, hydration_l=2.4, medication_adherence=None),
         psych=dict(gad7=2, phq8=2, pss10=10), us=None, twin=False),
]


def _months_ago(n: int) -> date:
    return date.today() - timedelta(days=30 * n)


def reset_demo(db: Session) -> None:
    db.execute(delete(PatientProfile).where(PatientProfile.is_synthetic.is_(True)))
    db.commit()


def ensure_demo_users(db: Session) -> dict[str, User]:
    users = {}
    for role, info in DEMO_ACCOUNTS.items():
        u = db.scalar(select(User).where(User.email == info["email"]))
        if not u:
            from ..security import hash_password
            # random, never-disclosed password: demo accounts are entered via /auth/demo-login only
            u = User(email=info["email"], full_name=info["name"], role=role, is_demo=True, password_hash=hash_password(secrets.token_urlsafe(24) + "Aa1"))
            db.add(u); db.flush()
            if role == "clinician":
                db.add(ClinicianProfile(user_id=u.id, specialty="Synthetic demo", institution="Demonstration only"))
        users[role] = u
    db.commit()
    return users


def seed_demo(db: Session, force: bool = False) -> bool:
    """Create the three synthetic patients and their demo history. Idempotent unless force=True."""
    from ..ml.risk_model import get_active_model
    from ..routers import twin as twr
    from ..ml import twin as tw
    from ..routers import ultrasound as usr
    from ..ml import image_preprocessing as ip
    from .model_registry import ensure_model_version
    from . import records
    from .storage import get_storage, new_key
    import hashlib

    if db.scalar(select(PatientProfile.id).where(PatientProfile.is_synthetic.is_(True)).limit(1)) and not force:
        ensure_demo_users(db)
        return False
    if force:
        reset_demo(db)
    users = ensure_demo_users(db)
    rng = np.random.default_rng(2026)
    model = get_active_model()
    mv = ensure_model_version(db, model.info)
    clinician = users["clinician"]
    made: dict[str, PatientProfile] = {}

    for spec in PATIENTS:
        p = PatientProfile(pseudonym=new_pseudonym(db), full_name=spec["name"], age=spec["age"], height_cm=spec["height"], weight_kg=round(spec["bmi"] * (spec["height"] / 100) ** 2, 1),
                           bmi=spec["bmi"], waist_hip_ratio=spec["whr"], bp_systolic=spec["bp"][0], bp_diastolic=spec["bp"][1], cycle_regularity=spec["cycle"], mfg_score=spec["mfg"],
                           medical_history=spec["hist"], symptoms=spec["symptoms"], diagnosis_status=spec["dx"], is_synthetic=True, consent_research=True, consent_recorded_at=utcnow(),
                           user_id=users["patient"].id if spec["key"] == "A" else None)
        db.add(p); db.flush(); made[spec["key"]] = p
        db.add(PatientClinicianRelationship(patient_id=p.id, clinician_user_id=clinician.id, granted_by="demo"))
        common = dict(patient_id=p.id, is_synthetic=True, source="synthetic_demo")
        # monthly clinical + lifestyle (6 points, drifting towards current values)
        for i in range(5, -1, -1):
            frac = i / 5
            bmi = round(spec["bmi"] + (spec["bmi0"] - spec["bmi"]) * frac + rng.normal(0, 0.1), 1)
            db.add(ClinicalMeasurement(measured_on=_months_ago(i), age=spec["age"], bmi=bmi, waist_hip_ratio=spec["whr"], cycle_regularity=spec["cycle"], bp_systolic=spec["bp"][0] + int(rng.integers(-3, 4)),
                                       bp_diastolic=spec["bp"][1] + int(rng.integers(-2, 3)), mfg_score=spec["mfg"], **common))
            lf = dict(spec["life"])
            for k in ("caloric_intake", "glycemic_load", "activity_met_min"):
                lf[k] = round(lf[k] * (1 + 0.08 * frac + rng.normal(0, 0.03)), 0) if k != "activity_met_min" else round(lf[k] * (1 - 0.1 * frac + rng.normal(0, 0.04)), 0)
            db.add(LifestyleRecord(recorded_on=_months_ago(i), **lf, **common))
        # hormonal assays at -5, -2 and now (insulin drifts)
        for i in (5, 2, 0):
            frac = i / 5
            for an, v in spec["hor"].items():
                val = v
                if an == "fasting_insulin":
                    val = round(spec["ins0"] + (v - spec["ins0"]) * (1 - frac), 1)
                elif an in ("amh", "lh", "total_testosterone", "free_testosterone"):
                    val = round(v * (1 + 0.04 * frac + rng.normal(0, 0.015)), 2)
                unit = {"amh": "ng/mL", "lh": "mIU/mL", "fsh": "mIU/mL", "total_testosterone": "ng/dL", "free_testosterone": "pg/mL", "fasting_glucose": "mg/dL", "fasting_insulin": "µIU/mL",
                        "shbg": "nmol/L", "dheas": "µg/dL"}.get(an, "mg/dL")
                ref = {"amh": (1.0, 4.0), "fasting_insulin": (2.0, 12.0), "total_testosterone": (15, 70), "fasting_glucose": (70, 99)}.get(an)
                db.add(HormonalAssay(analyte=an, value=val, unit=unit, test_date=_months_ago(i), ref_low=ref[0] if ref else None, ref_high=ref[1] if ref else None,
                                     lab_name="Synthetic Demo Lab", entered_by=clinician.id, **common, derived=False))
            db.flush()
            records.add_derived_assays(db, p.id, _months_ago(i), clinician.id, True)
        for inst, total in spec["psych"].items():
            from .. import health_spec as hs
            if inst == "pss10":
                t, band = hs.score_psych("pss10", None, total)
                db.add(PsychologicalAssessment(assessed_on=_months_ago(0), instrument="pss10", total_score=t, band=band, **common))
            else:
                n = len(hs.INSTRUMENTS[inst]["items"]); base = total // n; extra = total - base * n
                resp = [min(3, base + (1 if j < extra else 0)) for j in range(n)]
                t, band = hs.score_psych(inst, resp, None)
                db.add(PsychologicalAssessment(assessed_on=_months_ago(0), instrument=inst, item_responses=resp, total_score=t, band=band, **common))
        if spec["us"]:
            img = ip.synthetic_phantom(seed=ord(spec["key"]), n_follicles=int(sum(spec["us"]["afc"]) / 2))
            data = ip.encode_png(img); key = new_key("scans", "png"); get_storage().put(key, data)
            db.add(UltrasoundScan(scan_date=_months_ago(0), storage_key=key, file_format="png", width=img.shape[1], height=img.shape[0], size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                                  afc_left=spec["us"]["afc"][0], afc_right=spec["us"]["afc"][1], volume_left_ml=spec["us"]["vol"][0], volume_right_ml=spec["us"]["vol"][1],
                                  notes="SYNTHETIC PHANTOM image (procedurally generated, not a real scan). AFC/volume are invented demo values.", entered_by=clinician.id, **{**common, "source": "synthetic_phantom"}))
        db.commit()

    # assessments: one backdated (3 months ago, using data as of then) + one current
    for key, p in made.items():
        for back in (3, 0):
            as_of = _months_ago(back)
            snap = records.latest_snapshot(db, p.id, as_of)
            feats = records.model_features(snap)
            if len(feats) < 4:
                continue
            out = model.predict(feats)
            r = RiskAssessment(patient_id=p.id, model_version_id=mv.id, requested_by=clinician.id, score=out.score, score_low=out.score_low, score_high=out.score_high, risk_class=out.risk_class,
                               completeness=out.completeness, output_kind=out.output_kind, features_used=out.features_used, missing=out.missing, contributions=out.contributions,
                               limitations=out.limitations, is_synthetic=True)
            r.created_at = utcnow() - timedelta(days=30 * back)
            db.add(r); db.flush()
            db.add(ModelInference(assessment_id=r.id, model_version_id=mv.id, modalities_used=out.modalities_used, modalities_missing=out.modalities_missing, latency_ms=out.latency_ms, raw_output={"score": out.score}))
        db.commit()

    # analyse the demo scans, initialise twins and save scenarios for A and B
    for key, p in made.items():
        for s in db.scalars(select(UltrasoundScan).where(UltrasoundScan.patient_id == p.id)):
            usr.analyze(s.id, None, clinician, db)
    for spec in PATIENTS:
        if not spec["twin"]:
            continue
        p = made[spec["key"]]
        snap = records.latest_snapshot(db, p.id)
        state, sources, _ = twr.build_state(snap)
        engine = tw.get_twin_engine()
        from ..models import DigitalTwinForecast, DigitalTwinState
        control = twr.build_control(snap)
        st = DigitalTwinState(patient_id=p.id, state=state, state_sources=sources, control=control, engine=engine.name, is_synthetic=True,
                              assumptions=engine.assumptions(control, tw.ScenarioParams(), p.height_cm / 100))
        db.add(st); db.commit()
        base = twr._run(db, clinician, p, st, tw.ScenarioParams(name="Baseline (current habits)"), "baseline")
        db.add(DigitalTwinForecast(twin_state_id=st.id, patient_id=p.id, horizon_months=6, trajectory=base.result.trajectory, engine=engine.name)); db.commit()
        if spec["key"] == "A":
            twr._run(db, clinician, p, st, tw.ScenarioParams(name="30% lower glycemic load + more activity", glycemic_load_change_pct=-30, activity_delta_met_min=1000), "intervention")
            twr._run(db, clinician, p, st, tw.ScenarioParams(name="Sleep improvement only", sleep_hours=7.5, sleep_efficiency=88), "intervention")
    db.add(ClinicalNote(patient_id=made["A"].id, author_id=clinician.id, author_name=clinician.full_name,
                        body="SYNTHETIC NOTE: Synthetic demo patient with a higher-association demo estimate. Suggest clinician review of lab trend and discussion of lifestyle options. (Demonstration text.)"))
    db.commit()
    return True
