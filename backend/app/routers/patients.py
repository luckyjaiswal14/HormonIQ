from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..models import (ClinicalMeasurement, ClinicalNote, ClinicianProfile, DigitalTwinState, HormonalAssay, LifestyleRecord, PatientClinicianRelationship,
                      PatientProfile, ProfileHistory, PsychologicalAssessment, RiskAssessment, SimulationScenario, UltrasoundScan, User, AuditLog, utcnow)
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import insights as ins
from ..services import records
from ..services.identity import new_pseudonym
from ..services.serialize import CLINICAL_PROFILE_FIELDS, profile_completeness, profile_out

router = APIRouter(prefix="/patients", tags=["patients"])


def _latest_risk(db: Session, pid: str) -> RiskAssessment | None:
    return db.scalar(select(RiskAssessment).where(RiskAssessment.patient_id == pid).order_by(RiskAssessment.created_at.desc()).limit(1))


def risk_out(r: RiskAssessment) -> dict:
    return {"id": r.id, "patient_id": r.patient_id, "created_at": r.created_at.isoformat(), "score": r.score, "score_low": r.score_low, "score_high": r.score_high,
            "risk_class": r.risk_class, "completeness": r.completeness, "output_kind": r.output_kind, "features_used": r.features_used, "missing": r.missing,
            "contributions": r.contributions, "limitations": r.limitations, "is_synthetic": r.is_synthetic, "model_version_id": r.model_version_id}


@router.get("")
def list_patients(q: str | None = None, sort: str = "name", order: str = "asc", risk: str | None = None, diagnosis: str | None = None,
                  synthetic: bool | None = None, page: int = 1, page_size: int = 25, user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(PatientProfile)
    if user.role == "patient":
        stmt = stmt.where(PatientProfile.user_id == user.id)
    elif user.role == "clinician":
        stmt = stmt.join(PatientClinicianRelationship, PatientClinicianRelationship.patient_id == PatientProfile.id).where(
            PatientClinicianRelationship.clinician_user_id == user.id, PatientClinicianRelationship.active.is_(True))
    if user.role == "research_admin":  # never mix synthetic demo data with real records
        stmt = stmt.where(PatientProfile.is_synthetic.is_(user.is_demo))
    if synthetic is not None:
        stmt = stmt.where(PatientProfile.is_synthetic.is_(synthetic))
    if diagnosis:
        stmt = stmt.where(PatientProfile.diagnosis_status == diagnosis)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(PatientProfile.pseudonym).like(like), *([] if user.role == "research_admin" else [func.lower(PatientProfile.full_name).like(like)])))
    rows = db.scalars(stmt).all()
    items = []
    for p in rows:
        r = _latest_risk(db, p.id)
        snap = records.latest_snapshot(db, p.id)
        d = profile_out(p, user)
        d.update(latest_risk=({"score": r.score, "risk_class": r.risk_class, "output_kind": r.output_kind, "created_at": r.created_at.isoformat()} if r else None),
                 completeness=records.completeness(snap)["overall"])
        items.append(d)
    if risk:
        items = [i for i in items if i["latest_risk"] and i["latest_risk"]["risk_class"] == risk or (risk == "none" and not i["latest_risk"])]
    keyf = {"name": lambda i: (i.get("full_name") or "").lower(), "risk": lambda i: i["latest_risk"]["score"] if i["latest_risk"] else -1,
            "completeness": lambda i: i["completeness"], "updated": lambda i: i["updated_at"] or ""}.get(sort, lambda i: (i.get("full_name") or "").lower())
    items.sort(key=keyf, reverse=(order == "desc"))
    total = len(items)
    page = max(page, 1); page_size = max(1, min(page_size, 100))
    return {"total": total, "page": page, "page_size": page_size, "items": items[(page - 1) * page_size: page * page_size]}


@router.post("", status_code=201)
def create_patient(body: schemas.PatientIn, request: Request, user: User = Depends(require_roles("clinician", "patient")), db: Session = Depends(get_db)):
    if user.role == "patient":
        raise HTTPException(409, "Your patient profile already exists; edit it instead")
    p = PatientProfile(pseudonym=new_pseudonym(db), **body.model_dump(exclude_none=False))
    db.add(p); db.flush()
    db.add(PatientClinicianRelationship(patient_id=p.id, clinician_user_id=user.id, granted_by="clinician_created"))
    db.commit()
    audit(db, user, "patient.create", request, resource_type="patient", resource_id=p.id, patient_id=p.id)
    return profile_out(p, user)


@router.get("/{pid}")
def get_patient(pid: str, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, pid)
    audit(db, user, "patient.view", request, resource_type="patient", resource_id=pid, patient_id=pid)
    d = profile_out(p, user); d["profile_completeness"] = profile_completeness(p)
    return d


@router.put("/{pid}")
def update_patient(pid: str, body: schemas.PatientUpdate, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, pid, write=True)
    if user.role == "research_admin":
        raise HTTPException(403, "Research administrators have read-only, de-identified access")
    changes = {}
    for k, v in body.model_dump(exclude_unset=True).items():
        old = getattr(p, k)
        if k == "date_of_birth":
            old = old.isoformat() if old else None; nv = v.isoformat() if v else None
        else:
            nv = v
        if old != nv:
            changes[k] = [old, nv]
        setattr(p, k, v)
    if p.height_cm and p.weight_kg and "bmi" not in body.model_dump(exclude_unset=True):
        new_bmi = round(p.weight_kg / (p.height_cm / 100) ** 2, 1)
        if p.bmi != new_bmi:
            changes["bmi"] = [p.bmi, new_bmi]; p.bmi = new_bmi
    if changes:
        db.add(ProfileHistory(patient_id=pid, changed_by=user.id, changes=changes))
        clin = {k: getattr(p, k) for k in CLINICAL_PROFILE_FIELDS if k in changes}
        if clin:  # keep the longitudinal clinical record in step with profile edits
            db.add(ClinicalMeasurement(patient_id=pid, measured_on=date.today(), entered_by=user.id, source="profile_edit", is_synthetic=p.is_synthetic, **clin))
    db.commit()
    audit(db, user, "patient.update", request, resource_type="patient", resource_id=pid, patient_id=pid, detail={"fields": list(changes)})
    return profile_out(p, user)


@router.get("/{pid}/history")
def profile_history(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid)
    if user.role == "research_admin":
        raise HTTPException(403, "Not available for de-identified access")
    rows = db.scalars(select(ProfileHistory).where(ProfileHistory.patient_id == pid).order_by(ProfileHistory.created_at.desc())).all()
    return [{"id": r.id, "at": r.created_at.isoformat(), "changes": r.changes} for r in rows]


@router.get("/{pid}/summary")
def summary(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, pid)
    snap = records.latest_snapshot(db, pid)
    comp = records.completeness(snap)
    r = _latest_risk(db, pid)
    twin = db.scalar(select(DigitalTwinState).where(DigitalTwinState.patient_id == pid).order_by(DigitalTwinState.created_at.desc()).limit(1))
    n_scen = db.scalar(select(func.count()).select_from(SimulationScenario).where(SimulationScenario.patient_id == pid))
    risks = db.scalars(select(RiskAssessment).where(RiskAssessment.patient_id == pid).order_by(RiskAssessment.created_at)).all()
    acts = db.scalars(select(AuditLog).where(AuditLog.patient_id == pid).order_by(AuditLog.created_at.desc()).limit(8)).all()
    return {"profile": profile_out(p, user), "profile_completeness": profile_completeness(p), "snapshot": snap, "completeness": comp,
            "latest_risk": risk_out(r) if r else None, "risk_trend": [{"at": x.created_at.isoformat(), "score": x.score, "kind": x.output_kind} for x in risks],
            "twin": {"initialized": bool(twin), "state": twin.state if twin else None, "created_at": twin.created_at.isoformat() if twin else None, "engine": twin.engine if twin else None},
            "scenario_count": n_scen, "upcoming": ins.upcoming(snap),
            "insights": ins.insights(snap, comp, risk_out(r) if r else None, bool(twin)),
            "activity": [{"at": a.created_at.isoformat(), "action": a.action, "role": a.role} for a in acts]}


@router.get("/{pid}/timeline")
def timeline(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid)
    ev = []
    for m in db.scalars(select(ClinicalMeasurement).where(ClinicalMeasurement.patient_id == pid)):
        ev.append({"date": m.measured_on.isoformat(), "type": "clinical", "title": "Clinical measurements", "id": m.id, "synthetic": m.is_synthetic})
    seen = set()
    for a in db.scalars(select(HormonalAssay).where(HormonalAssay.patient_id == pid)):
        if a.test_date not in seen and not a.derived:
            seen.add(a.test_date); ev.append({"date": a.test_date.isoformat(), "type": "hormonal", "title": "Hormonal / biochemical assays", "id": a.id, "synthetic": a.is_synthetic})
    for m in db.scalars(select(LifestyleRecord).where(LifestyleRecord.patient_id == pid)):
        ev.append({"date": m.recorded_on.isoformat(), "type": "lifestyle", "title": "Lifestyle record", "id": m.id, "synthetic": m.is_synthetic})
    for m in db.scalars(select(PsychologicalAssessment).where(PsychologicalAssessment.patient_id == pid)):
        ev.append({"date": m.assessed_on.isoformat(), "type": "psychological", "title": f"{m.instrument.upper()} score {m.total_score} ({m.band})", "id": m.id, "synthetic": m.is_synthetic})
    for s in db.scalars(select(UltrasoundScan).where(UltrasoundScan.patient_id == pid)):
        ev.append({"date": s.scan_date.isoformat(), "type": "ultrasound", "title": "Ultrasound scan uploaded", "id": s.id, "synthetic": s.is_synthetic})
    for r in db.scalars(select(RiskAssessment).where(RiskAssessment.patient_id == pid)):
        ev.append({"date": r.created_at.date().isoformat(), "type": "risk", "title": f"Risk assessment ({r.output_kind.replace('_', ' ')}): {r.score:.2f}", "id": r.id, "synthetic": r.is_synthetic})
    for t in db.scalars(select(DigitalTwinState).where(DigitalTwinState.patient_id == pid)):
        ev.append({"date": t.created_at.date().isoformat(), "type": "twin", "title": "Digital Twin initialised", "id": t.id, "synthetic": t.is_synthetic})
    for s in db.scalars(select(SimulationScenario).where(SimulationScenario.patient_id == pid)):
        ev.append({"date": s.created_at.date().isoformat(), "type": "simulation", "title": f"Simulation: {s.name}", "id": s.id, "synthetic": False})
    if user.role == "clinician":
        for n in db.scalars(select(ClinicalNote).where(ClinicalNote.patient_id == pid)):
            ev.append({"date": n.created_at.date().isoformat(), "type": "note", "title": f"Clinician note by {n.author_name}", "id": n.id, "synthetic": False})
    ev.sort(key=lambda e: e["date"], reverse=True)
    return ev


# ───────── notes (clinician-entered observations) ─────────
@router.get("/{pid}/notes")
def list_notes(pid: str, user: User = Depends(require_roles("clinician", "patient")), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid)
    rows = db.scalars(select(ClinicalNote).where(ClinicalNote.patient_id == pid).order_by(ClinicalNote.created_at.desc())).all()
    return [{"id": n.id, "author": n.author_name, "body": n.body, "created_at": n.created_at.isoformat(), "linked_assessment_id": n.linked_assessment_id} for n in rows]


@router.post("/{pid}/notes", status_code=201)
def add_note(pid: str, body: schemas.NoteIn, request: Request, user: User = Depends(require_roles("clinician")), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid, write=True)
    n = ClinicalNote(patient_id=pid, author_id=user.id, author_name=user.full_name, body=body.body.strip(), linked_assessment_id=body.linked_assessment_id)
    db.add(n); db.commit()
    audit(db, user, "note.create", request, resource_type="note", resource_id=n.id, patient_id=pid)
    return {"id": n.id, "author": n.author_name, "body": n.body, "created_at": n.created_at.isoformat(), "linked_assessment_id": n.linked_assessment_id}


# ───────── consent & clinician access ─────────
@router.post("/{pid}/consent")
def set_consent(pid: str, body: schemas.ConsentIn, request: Request, user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, pid, write=True)
    p.consent_research = body.consent_research; p.consent_recorded_at = utcnow(); db.commit()
    audit(db, user, "consent.update", request, patient_id=pid, detail={"research": body.consent_research})
    return {"consent_research": p.consent_research, "recorded_at": p.consent_recorded_at.isoformat()}


@router.get("/{pid}/clinicians")
def list_access(pid: str, user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid)
    rows = db.execute(select(PatientClinicianRelationship, User).join(User, User.id == PatientClinicianRelationship.clinician_user_id)
                      .where(PatientClinicianRelationship.patient_id == pid, PatientClinicianRelationship.active.is_(True))).all()
    return [{"relationship_id": r.id, "name": u.full_name, "email": u.email, "granted_by": r.granted_by, "since": r.created_at.isoformat()} for r, u in rows]


@router.post("/{pid}/clinicians", status_code=201)
def grant_access(pid: str, body: schemas.GrantIn, request: Request, user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid, write=True)
    c = db.scalar(select(User).where(User.email == body.clinician_email.lower(), User.role == "clinician"))
    if not c:
        raise HTTPException(404, "No clinician account found with that e-mail")
    rel = db.scalar(select(PatientClinicianRelationship).where(PatientClinicianRelationship.patient_id == pid, PatientClinicianRelationship.clinician_user_id == c.id))
    if rel:
        rel.active = True
    else:
        db.add(PatientClinicianRelationship(patient_id=pid, clinician_user_id=c.id, granted_by="patient"))
    db.commit()
    audit(db, user, "access.grant", request, patient_id=pid, detail={"clinician": c.id})
    return {"ok": True, "name": c.full_name}


@router.delete("/{pid}/clinicians/{rid}")
def revoke_access(pid: str, rid: str, request: Request, user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    authorize_patient(db, user, pid, write=True)
    rel = db.get(PatientClinicianRelationship, rid)
    if not rel or rel.patient_id != pid:
        raise HTTPException(404, "Not found")
    rel.active = False; db.commit()
    audit(db, user, "access.revoke", request, patient_id=pid, detail={"clinician": rel.clinician_user_id})
    return {"ok": True}
