from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import health_spec as hs
from .. import schemas
from ..db import get_db
from ..ml import twin as tw
from ..ml.risk_model import get_active_model
from ..models import (DigitalTwinForecast, DigitalTwinState, HormonalAssay, PatientProfile, SimulationResult, SimulationScenario, User)
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import records

router = APIRouter(prefix="/digital-twin", tags=["digital twin"])
LABEL = "RESEARCH-MODEL PROJECTION – not a prediction of an individual's biological response and not medical advice."

REQUIRED = {"amh": ("hormonal", "amh"), "lh": ("hormonal", "lh"), "fsh": ("hormonal", "fsh"), "testosterone": ("hormonal", "total_testosterone"),
            "glucose": ("hormonal", "fasting_glucose"), "insulin": ("hormonal", "fasting_insulin"), "bmi": ("clinical", "bmi")}


def build_state(snap: dict) -> tuple[dict, dict, list[str]]:
    state, sources, missing = {}, {}, []
    for k, (dom, key) in REQUIRED.items():
        rec = snap[dom].get(key)
        if rec is None:
            missing.append(hs.HORMONAL_ANALYTES[key]["label"] if dom == "hormonal" else "BMI"); continue
        state[k] = round(hs.to_canonical(key, rec["value"], rec["unit"]), 4) if dom == "hormonal" else float(rec["value"])
        sources[k] = {"domain": dom, "date": rec["date"], "original": f"{rec['value']} {rec.get('unit', '')}".strip()}
    if not missing:
        state["homa_ir"] = round(state["glucose"] * state["insulin"] / 405.0, 3)
        sources["homa_ir"] = {"domain": "derived", "date": None, "original": "glucose × insulin / 405"}
    return state, sources, missing


def build_control(snap: dict) -> dict:
    l = snap["lifestyle"]; g = lambda k: l[k]["value"] if k in l else None  # noqa: E731
    c = {"caloric_intake": g("caloric_intake"), "glycemic_load": g("glycemic_load"), "activity_met_min": g("activity_met_min"),
         "sleep_hours": g("sleep_hours"), "sleep_efficiency": g("sleep_efficiency"), "medication_adherence": g("medication_adherence")}
    c["sleep_index"] = tw.sleep_index(c["sleep_hours"], c["sleep_efficiency"])
    return c


def _risk_projection(traj: dict, snap: dict) -> dict:
    model = get_active_model()
    base = records.model_features(snap)
    s = traj["series"]
    out = []
    t0 = s["testosterone"]["mean"][0]
    for i in range(len(traj["months"])):
        f = dict(base)
        f["bmi"] = s["bmi"]["mean"][i]; f["amh"] = s["amh"]["mean"][i]; f["fasting_insulin"] = s["insulin"]["mean"][i]; f["homa_ir"] = s["homa_ir"]["mean"][i]
        f["lh_fsh_ratio"] = s["lh"]["mean"][i] / s["fsh"]["mean"][i]
        if "free_testosterone" in base and t0:
            f["free_testosterone"] = base["free_testosterone"] * s["testosterone"]["mean"][i] / t0
        out.append(round(model.predict(f).score, 4))
    return {"values": out, "model": model.info.name, "kind": "demo_estimate" if model.info.kind == "demo" else "trained_model",
            "note": "Re-scoring of the simulated biomarker values with the active risk model; inherits all limitations of that model (demo scorer: not calibrated)."}


def _scenario_out(s: SimulationScenario) -> dict:
    r = s.result
    return {"id": s.id, "name": s.name, "kind": s.kind, "parameters": s.parameters, "horizon_months": s.horizon_months, "created_at": s.created_at.isoformat(),
            "trajectory": r.trajectory if r else None, "summary": r.summary if r else None, "engine": r.engine if r else None, "label": LABEL}


def _latest_state(db: Session, pid: str) -> DigitalTwinState | None:
    return db.scalar(select(DigitalTwinState).where(DigitalTwinState.patient_id == pid).order_by(DigitalTwinState.created_at.desc()).limit(1))


def _run(db: Session, user: User, p: PatientProfile, st: DigitalTwinState, params: tw.ScenarioParams, kind: str) -> SimulationScenario:
    engine = tw.get_twin_engine()
    snap = records.latest_snapshot(db, p.id)
    traj = engine.forecast(st.state, st.control, params, p.height_cm / 100 if p.height_cm else None)
    traj["risk_projection"] = _risk_projection(traj, snap)
    base = db.scalar(select(SimulationScenario).where(SimulationScenario.twin_state_id == st.id, SimulationScenario.kind == "baseline").order_by(SimulationScenario.created_at).limit(1))
    base_traj = None
    if base and base.result and kind != "baseline":  # compare on the months both trajectories cover (baseline is stored at 6 months)
        n = len(traj["months"])
        base_traj = {"series": {k: {"mean": v["mean"][:n]} for k, v in base.result.trajectory["series"].items()}}
    summ = tw.summarize(traj, base_traj)
    sc = SimulationScenario(patient_id=p.id, twin_state_id=st.id, name=params.name, kind=kind, parameters=asdict(params), horizon_months=params.horizon_months, created_by=user.id)
    sc.result = SimulationResult(trajectory=traj, summary=summ, engine=engine.name)
    db.add(sc); db.commit()
    return sc


@router.post("/initialize", status_code=201)
def initialize(body: schemas.TwinInitIn, request: Request, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    snap = records.latest_snapshot(db, p.id)
    state, sources, missing = build_state(snap)
    if missing:
        raise HTTPException(422, {"message": "The Digital Twin needs these saved values before it can be initialised: " + ", ".join(missing) + ". Nothing is estimated or filled in on your behalf.", "missing": missing})
    engine = tw.get_twin_engine()
    st = DigitalTwinState(patient_id=p.id, state=state, state_sources=sources, control=build_control(snap), engine=engine.name, is_synthetic=p.is_synthetic,
                          assumptions=engine.assumptions(build_control(snap), tw.ScenarioParams(), p.height_cm and p.height_cm / 100) if hasattr(engine, "assumptions") else [])
    db.add(st); db.flush()
    traj_params = tw.ScenarioParams(name="Baseline (current habits)", horizon_months=6)
    db.commit()
    sc = _run(db, user, p, st, traj_params, "baseline")
    db.add(DigitalTwinForecast(twin_state_id=st.id, patient_id=p.id, horizon_months=6, trajectory=sc.result.trajectory, engine=engine.name)); db.commit()
    audit(db, user, "twin.initialize", request, resource_type="twin", resource_id=st.id, patient_id=p.id)
    return get_twin_payload(db, p, st)


def get_twin_payload(db: Session, p: PatientProfile, st: DigitalTwinState) -> dict:
    # historical biomarker series from real saved assays
    hist = {k: [] for k in tw.STATE_KEYS}
    amap = {"amh": "amh", "lh": "lh", "fsh": "fsh", "total_testosterone": "testosterone", "fasting_glucose": "glucose", "fasting_insulin": "insulin", "homa_ir": "homa_ir"}
    for a in db.scalars(select(HormonalAssay).where(HormonalAssay.patient_id == p.id).order_by(HormonalAssay.test_date)):
        if a.analyte in amap:
            hist[amap[a.analyte]].append({"date": a.test_date.isoformat(), "value": round(hs.to_canonical(a.analyte, a.value, a.unit), 3)})
    from ..models import ClinicalMeasurement
    for c in db.scalars(select(ClinicalMeasurement).where(ClinicalMeasurement.patient_id == p.id, ClinicalMeasurement.bmi.is_not(None)).order_by(ClinicalMeasurement.measured_on)):
        hist["bmi"].append({"date": c.measured_on.isoformat(), "value": c.bmi})
    scen = db.scalars(select(SimulationScenario).where(SimulationScenario.patient_id == p.id).order_by(SimulationScenario.created_at.desc())).all()
    return {"state_id": st.id, "created_at": st.created_at.isoformat(), "engine": st.engine, "state": st.state, "state_sources": st.state_sources, "control": st.control,
            "assumptions": st.assumptions, "state_labels": tw.STATE_LABELS, "state_units": tw.STATE_UNITS, "history": hist, "is_synthetic": st.is_synthetic, "label": LABEL,
            "height_on_file": bool(p.height_cm), "scenarios": [_scenario_out(s) for s in scen if s.twin_state_id == st.id],
            "stale_scenarios": sum(1 for s in scen if s.twin_state_id != st.id)}


@router.get("/forecast/{patient_id}")
def forecast(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, patient_id)
    f = db.scalar(select(DigitalTwinForecast).where(DigitalTwinForecast.patient_id == patient_id).order_by(DigitalTwinForecast.created_at.desc()).limit(1))
    if not f:
        raise HTTPException(404, "No forecast yet – initialise the Digital Twin first")
    return {"id": f.id, "created_at": f.created_at.isoformat(), "engine": f.engine, "horizon_months": f.horizon_months, "trajectory": f.trajectory, "label": LABEL}


@router.get("/{patient_id}")
def get_twin(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, patient_id)
    st = _latest_state(db, patient_id)
    if not st:
        snap = records.latest_snapshot(db, patient_id)
        _, _, missing = build_state(snap)
        return {"initialized": False, "missing": missing, "can_initialize": not missing}
    d = get_twin_payload(db, p, st); d["initialized"] = True
    return d


@router.post("/simulate", status_code=201)
def simulate(body: schemas.SimulateIn, request: Request, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id, write=True)
    st = _latest_state(db, p.id)
    if not st:
        raise HTTPException(409, "Initialise the Digital Twin before running simulations")
    params = tw.ScenarioParams(name=body.name, caloric_shift_kcal=body.caloric_shift_kcal, glycemic_load_change_pct=body.glycemic_load_change_pct,
                               activity_delta_met_min=body.activity_delta_met_min, sleep_hours=body.sleep_hours, sleep_efficiency=body.sleep_efficiency,
                               medication_adherence_pct=body.medication_adherence_pct, horizon_months=body.horizon_months)
    sc = _run(db, user, p, st, params, "baseline" if params.is_baseline() else "intervention")
    audit(db, user, "twin.simulate", request, resource_type="scenario", resource_id=sc.id, patient_id=p.id, detail={"name": body.name})
    return _scenario_out(sc)


@router.get("/scenarios/{patient_id}")
def scenarios(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, patient_id)
    return [_scenario_out(s) for s in db.scalars(select(SimulationScenario).where(SimulationScenario.patient_id == patient_id).order_by(SimulationScenario.created_at.desc()))]


@router.delete("/scenarios/{scenario_id}")
def delete_scenario(scenario_id: str, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    s = db.get(SimulationScenario, scenario_id)
    if not s:
        raise HTTPException(404, "Scenario not found")
    authorize_patient(db, user, s.patient_id, write=True)
    if s.kind == "baseline":
        raise HTTPException(409, "The baseline scenario is part of the twin and cannot be deleted")
    db.delete(s); db.commit()
    return {"ok": True}
