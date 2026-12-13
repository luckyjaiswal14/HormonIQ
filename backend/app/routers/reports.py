from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..models import ClinicalNote, DigitalTwinState, HealthReport, RiskAssessment, SimulationScenario, UltrasoundScan, User
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import records
from ..services.report_pdf import build_pdf
from ..services.storage import get_storage, new_key
from . import patients as pr
from . import twin as twr
from . import ultrasound as usr
from . import xai as xr

router = APIRouter(prefix="/reports", tags=["reports"])


def _out(r: HealthReport) -> dict:
    return {"id": r.id, "patient_id": r.patient_id, "title": r.title, "created_at": r.created_at.isoformat(), "size_bytes": r.size_bytes, "assessment_id": r.assessment_id, "is_synthetic": r.is_synthetic}


@router.post("/generate", status_code=201)
def generate(body: schemas.ReportIn, request: Request, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, body.patient_id)
    snap = records.latest_snapshot(db, p.id); comp = records.completeness(snap)
    ra = db.get(RiskAssessment, body.assessment_id) if body.assessment_id else db.scalar(select(RiskAssessment).where(RiskAssessment.patient_id == p.id).order_by(RiskAssessment.created_at.desc()).limit(1))
    if ra and ra.patient_id != p.id:
        raise HTTPException(404, "Assessment not found")
    assessment = pr.risk_out(ra) if ra else None
    shap = xr._compute(db, ra, "shap") if ra else None
    st = db.scalar(select(DigitalTwinState).where(DigitalTwinState.patient_id == p.id).order_by(DigitalTwinState.created_at.desc()).limit(1))
    twin = twr.get_twin_payload(db, p, st) if st else None
    scen = []
    if st:
        allsc = db.scalars(select(SimulationScenario).where(SimulationScenario.twin_state_id == st.id).order_by(SimulationScenario.created_at)).all()
        chosen = [s for s in allsc if s.id in body.scenario_ids] if body.scenario_ids else ([s for s in allsc if s.kind == "baseline"][:1] + [s for s in allsc if s.kind != "baseline"][-2:])
        scen = [twr._scenario_out(s) for s in chosen if s.result]
    notes = []
    if user.role == "clinician":
        notes = [{"created_at": n.created_at.isoformat(), "author": n.author_name, "body": n.body} for n in db.scalars(select(ClinicalNote).where(ClinicalNote.patient_id == p.id).order_by(ClinicalNote.created_at.desc()).limit(10))]
    sc = db.scalar(select(UltrasoundScan).where(UltrasoundScan.patient_id == p.id).order_by(UltrasoundScan.scan_date.desc(), UltrasoundScan.created_at.desc()).limit(1))
    scan = usr.scan_out(sc, usr._latest_analysis(db, sc.id)) if sc else None
    pdf = build_pdf(patient={"pseudonym": p.pseudonym}, snap=snap, comp=comp, assessment=assessment, shap=shap, twin=twin, scenarios=scen, notes=notes, scan=scan,
                    generated_by=user.role.replace("_", " "), synthetic=p.is_synthetic)
    key = new_key("reports", "pdf"); get_storage().put(key, pdf)
    r = HealthReport(patient_id=p.id, generated_by=user.id, assessment_id=ra.id if ra else None, storage_key=key, size_bytes=len(pdf), title=f"Health report – {p.pseudonym}", is_synthetic=p.is_synthetic)
    db.add(r); db.commit()
    audit(db, user, "report.generate", request, resource_type="report", resource_id=r.id, patient_id=p.id)
    return _out(r)


@router.get("")
def list_reports(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, patient_id)
    if user.role == "research_admin":
        raise HTTPException(403, "Reports contain individual-level information and are not available for de-identified access")
    return [_out(r) for r in db.scalars(select(HealthReport).where(HealthReport.patient_id == patient_id).order_by(HealthReport.created_at.desc()))]


@router.get("/{report_id}/download")
def download(report_id: str, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(HealthReport, report_id)
    if not r:
        raise HTTPException(404, "Report not found")
    authorize_patient(db, user, r.patient_id)
    if user.role == "research_admin":
        raise HTTPException(403, "Not available for de-identified access")
    audit(db, user, "report.download", request, resource_type="report", resource_id=r.id, patient_id=r.patient_id)
    return Response(get_storage().get(r.storage_key), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="hormoniq-report-{r.id[:8]}.pdf"', "Cache-Control": "private, no-store"})
