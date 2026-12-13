from __future__ import annotations

import hashlib
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..ml import image_preprocessing as ip
from ..ml.risk_model import get_active_model
from ..models import UltrasoundAnalysis, UltrasoundScan, User
from ..security import audit, authorize_patient, current_user, require_roles
from ..services import records
from ..services.storage import get_storage, new_key

router = APIRouter(prefix="/ultrasound", tags=["ultrasound"])


def scan_out(s: UltrasoundScan, a: UltrasoundAnalysis | None) -> dict:
    return {"id": s.id, "patient_id": s.patient_id, "scan_date": s.scan_date.isoformat(), "uploaded_at": s.created_at.isoformat(), "file_format": s.file_format,
            "width": s.width, "height": s.height, "size_bytes": s.size_bytes, "sha256": s.sha256, "dicom_meta": s.dicom_meta, "is_synthetic": s.is_synthetic,
            "afc_left": s.afc_left, "afc_right": s.afc_right, "volume_left_ml": s.volume_left_ml, "volume_right_ml": s.volume_right_ml, "notes": s.notes,
            "analysis": analysis_out(a) if a else None,
            "measurement_note": "AFC / volume are manual measurements entered by a person; they are not derived from the image by this application."}


def analysis_out(a: UltrasoundAnalysis) -> dict:
    return {"id": a.id, "created_at": a.created_at.isoformat(), "preprocessing": a.preprocessing, "quality": a.quality, "candidate_regions": a.candidate_regions,
            "model_status": a.model_status, "model_output": a.model_output, "stages": [k for k in a.artifacts]}


def _latest_analysis(db: Session, scan_id: str) -> UltrasoundAnalysis | None:
    return db.scalar(select(UltrasoundAnalysis).where(UltrasoundAnalysis.scan_id == scan_id).order_by(UltrasoundAnalysis.created_at.desc()).limit(1))


def _scan_for(db: Session, user: User, scan_id: str, write: bool = False) -> UltrasoundScan:
    s = db.get(UltrasoundScan, scan_id)
    if not s:
        raise HTTPException(404, "Scan not found")
    authorize_patient(db, user, s.patient_id, write=write)
    return s


@router.post("/upload", status_code=201)
async def upload(request: Request, patient_id: str = Form(...), scan_date: date = Form(...), file: UploadFile = File(...),
                 afc_left: float | None = Form(None), afc_right: float | None = Form(None), volume_left_ml: float | None = Form(None),
                 volume_right_ml: float | None = Form(None), notes: str | None = Form(None), synthetic_phantom: bool = Form(False),
                 user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    p = authorize_patient(db, user, patient_id, write=True)
    if scan_date > date.today():
        raise HTTPException(422, "Scan date cannot be in the future")
    for name, v, hi in (("afc_left", afc_left, 100), ("afc_right", afc_right, 100), ("volume_left_ml", volume_left_ml, 200), ("volume_right_ml", volume_right_ml, 200)):
        if v is not None and not 0 <= v <= hi:
            raise HTTPException(422, f"{name} must be between 0 and {hi}")
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in ip.ALLOWED_FORMATS:
        raise HTTPException(415, "Only PNG, JPG/JPEG and DICOM (.dcm) files are accepted")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File exceeds the {get_settings().max_upload_mb} MB limit")
    if not data:
        raise HTTPException(422, "Empty file")
    try:
        gray, info = ip.load_grayscale(data)  # content sniffing: extension alone is never trusted
    except ip.ImageError as e:
        raise HTTPException(422, str(e))
    if gray.shape[0] < 32 or gray.shape[1] < 32:
        raise HTTPException(422, "Image is too small to analyse")
    # Store a metadata-free grayscale PNG re-encode: strips EXIF/DICOM tags (possible PHI) from what is kept on disk.
    key = new_key("scans", "png")
    get_storage().put(key, ip.encode_png(gray))
    s = UltrasoundScan(patient_id=p.id, scan_date=scan_date, storage_key=key, original_filename_hash=hashlib.sha256((file.filename or "").encode()).hexdigest(),
                       file_format=info["format"], width=int(gray.shape[1]), height=int(gray.shape[0]), size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       dicom_meta=info.get("dicom"), afc_left=afc_left, afc_right=afc_right, volume_left_ml=volume_left_ml, volume_right_ml=volume_right_ml,
                       notes=notes, entered_by=user.id, source="synthetic_phantom" if synthetic_phantom else "upload", is_synthetic=p.is_synthetic or synthetic_phantom)
    db.add(s); db.commit()
    audit(db, user, "ultrasound.upload", request, resource_type="scan", resource_id=s.id, patient_id=p.id)
    return scan_out(s, None)


@router.get("")
def list_scans(patient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    authorize_patient(db, user, patient_id)
    scans = db.scalars(select(UltrasoundScan).where(UltrasoundScan.patient_id == patient_id).order_by(UltrasoundScan.scan_date.desc(), UltrasoundScan.created_at.desc())).all()
    return [scan_out(s, _latest_analysis(db, s.id)) for s in scans]


@router.get("/{scan_id}")
def get_scan(scan_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _scan_for(db, user, scan_id)
    return scan_out(s, _latest_analysis(db, s.id))


@router.get("/{scan_id}/image")
def image(scan_id: str, kind: str = "original", user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _scan_for(db, user, scan_id)
    if kind == "original":
        key = s.storage_key
    else:
        a = _latest_analysis(db, scan_id)
        if not a or kind not in a.artifacts:
            raise HTTPException(404, "That image stage does not exist yet; run the analysis first")
        key = a.artifacts[kind]
    try:
        data = get_storage().get(key)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Stored image is unavailable")
    return Response(data, media_type="image/png", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{scan_id}/analyze")
def analyze(scan_id: str, request: Request, user: User = Depends(require_roles("patient", "clinician")), db: Session = Depends(get_db)):
    s = _scan_for(db, user, scan_id, write=True)
    st = get_storage()
    gray, _ = ip.load_grayscale(st.get(s.storage_key))
    stages = ip.preprocess(gray)
    q = ip.quality_check(gray)
    cand = ip.candidate_regions(stages["clahe"])
    keys = {}
    for name, arr in (("resized", stages["resized"]), ("bilateral", stages["bilateral"]), ("clahe", stages["clahe"]), ("overlay", cand["overlay"])):
        k = new_key("scans", "png"); st.put(k, ip.encode_png(arr)); keys[name] = k
    model = get_active_model()
    if q.status == "fail":
        status, out = "skipped_quality", {"message": "Model inference was skipped because the image failed the technical-quality check."}
    elif model.info.kind == "trained" and hasattr(model, "net"):
        # Trained multimodal checkpoint present: image-only embedding inference is not exposed here; images enter through /prediction/pcos-risk.
        status, out = "trained_available", {"message": "A trained multimodal checkpoint is registered; the image is used when you run a risk assessment."}
    else:
        status, out = "unavailable", {"message": "No trained ultrasound model is registered, so no image-based prediction was made. The preprocessing, quality check and exploratory overlay above are real image processing; they are not a diagnosis.",
                                      "how_to_enable": "See docs/MODEL_INTEGRATION.md"}
    a = UltrasoundAnalysis(scan_id=s.id, preprocessing={"size": ip.IMG_SIZE, "bilateral": {"d": 5, "sigma_color": 75, "sigma_space": 75},
                                                       "clahe": {"clip_limit": 2.0, "tile_grid": [8, 8]}, "normalisation": "ImageNet mean/std on 3-channel replicate",
                                                       "training_augmentation_applied": False},
                           quality={"status": q.status, "metrics": q.metrics, "reasons": q.reasons},
                           candidate_regions={k: v for k, v in cand.items() if k != "overlay"}, model_status=status, model_output=out, artifacts=keys)
    db.add(a); db.commit()
    audit(db, user, "ultrasound.analyze", request, resource_type="scan", resource_id=s.id, patient_id=s.patient_id)
    return scan_out(s, a)
