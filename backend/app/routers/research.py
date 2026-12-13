"""Research Results Reference Dashboard data.

EVERY number below is transcribed from the author's uploaded research paper draft (Tables II–IV, Fig. 1–2) and internship PPT.
They are REPORTED experimental results. They have NOT been reproduced or verified by this application, which ships no trained model.
"""
from __future__ import annotations

import math

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ModelVersion, PatientProfile, RiskAssessment, User
from ..security import current_user, require_roles

router = APIRouter(prefix="/research", tags=["research"])

PROVENANCE = {
    "status": "REPORTED RESULTS – NOT REPRODUCED BY THIS APPLICATION",
    "source": "Author's research paper draft (Tables II–IV) and the PCOD internship presentation (Results & Discussion slide), both uploaded by the project owner.",
    "statement": "These figures are experimental results reported by the authors. This software contains no trained model, so it has not independently achieved or verified them. "
                 "They are not clinical-validation evidence.",
}

HEADLINE = {"accuracy": 92.65, "sensitivity": 93.20, "specificity": 92.10, "f1": 92.65, "roc_auc": 0.9620, "precision": 92.10}
COHORTS = [
    {"cohort": "Training", "accuracy": 95.10, "precision": 94.85, "recall": 95.40, "specificity": 94.80, "f1": 95.12, "roc_auc": 0.9810},
    {"cohort": "Validation", "accuracy": 93.20, "precision": 92.90, "recall": 93.60, "specificity": 92.80, "f1": 93.25, "roc_auc": 0.9680},
    {"cohort": "Test (hold-out)", "accuracy": 92.65, "precision": 92.10, "recall": 93.20, "specificity": 92.10, "f1": 92.65, "roc_auc": 0.9620},
]
ABLATION = [
    {"variant": "Without hormonal & clinical assays", "accuracy": 83.20, "precision": 82.50, "recall": 83.90, "f1": 83.19, "roc_auc": 0.8840},
    {"variant": "Without ultrasound images", "accuracy": 88.50, "precision": 87.90, "recall": 89.10, "f1": 88.49, "roc_auc": 0.9210},
    {"variant": "Without wearable / lifestyle feeds", "accuracy": 89.40, "precision": 88.80, "recall": 90.00, "f1": 89.39, "roc_auc": 0.9350},
    {"variant": "Without Digital Twin module", "accuracy": 91.10, "precision": 90.50, "recall": 91.80, "f1": 91.14, "roc_auc": 0.9480},
    {"variant": "Full framework", "accuracy": 92.65, "precision": 92.10, "recall": 93.20, "f1": 92.65, "roc_auc": 0.9620},
]
COMPARISON = [
    {"model": "VGG16 baseline [1]", "modality": "Single-modality US images", "accuracy": 83.20, "sensitivity": 82.10, "specificity": 84.30, "f1": 82.64},
    {"model": "Inception-V3 baseline [1]", "modality": "Single-modality US images", "accuracy": 85.40, "sensitivity": 84.90, "specificity": 85.90, "f1": 85.39},
    {"model": "DenseNet-121 baseline [1]", "modality": "Single-modality US images", "accuracy": 87.10, "sensitivity": 86.80, "specificity": 87.40, "f1": 87.00},
    {"model": "Saini et al. (2026) [5]", "modality": "Tabular clinical records (MLP + CatBoost)", "accuracy": 88.50, "sensitivity": 87.90, "specificity": 89.10, "f1": 88.49},
    {"model": "Mohamed et al. (2025) [6]", "modality": "Clinical data + wrapper feature selection", "accuracy": 89.40, "sensitivity": 89.10, "specificity": 89.70, "f1": 89.40},
    {"model": "Kranthi et al. (2026) [2]", "modality": "US scans (multi-CNN + RSAE)", "accuracy": 90.15, "sensitivity": 89.80, "specificity": 90.50, "f1": 90.15},
    {"model": "Lakshmi & Pushpa (2026) [1]", "modality": "US + clinical (cross-attention fusion)", "accuracy": 91.30, "sensitivity": 91.00, "specificity": 91.60, "f1": 91.30},
    {"model": "Proposed framework", "modality": "Multimodal ingestion + Digital Twin engine", "accuracy": 92.65, "sensitivity": 93.20, "specificity": 92.10, "f1": 92.65, "proposed": True},
]
REPORTED_XAI = [  # PPT: "Global Importance (KernelSHAP)" as reported for the research cohort – NOT computed by this app
    {"feature": "Antral follicle count", "value": 0.38}, {"feature": "LH/FSH ratio", "value": 0.34}, {"feature": "AMH level", "value": 0.31},
    {"feature": "Free testosterone", "value": 0.26}, {"feature": "mFG score", "value": 0.22}, {"feature": "Fasting insulin", "value": 0.19},
]


def _binormal_roc(auc: float, n: int = 41) -> list[dict]:
    """Equal-variance binormal curve whose AUC matches the reported value. ILLUSTRATIVE ONLY: the paper reports AUCs and a figure,
    not the underlying operating points, so this is not the experiment's actual ROC data."""
    from statistics import NormalDist
    nd = NormalDist()
    d = math.sqrt(2) * nd.inv_cdf(auc)
    pts = []
    for i in range(n):
        fpr = i / (n - 1)
        fpr_c = min(max(fpr, 1e-6), 1 - 1e-6)
        tpr = 1 - nd.cdf(nd.inv_cdf(1 - fpr_c) - d)
        pts.append({"fpr": round(fpr, 4), "tpr": round(tpr if 0 < fpr < 1 else float(fpr >= 1), 4)})
    return pts


@router.get("/metrics")
def metrics(user: User = Depends(current_user)):
    s, sp = HEADLINE["sensitivity"] / 100, HEADLINE["specificity"] / 100
    return {
        "title": "Research Results Reference Dashboard", "provenance": PROVENANCE, "headline": HEADLINE, "cohorts": COHORTS, "ablation": ABLATION,
        "comparison": COMPARISON, "reported_xai_importance": REPORTED_XAI,
        "reported_xai_note": "Reported KernelSHAP global importances from the research cohort (PPT, Results slide). Different from, and not computed by, the XAI module of this application.",
        "roc": {"reported_auc": {"test": 0.962, "validation": 0.968, "train": 0.981},
                "operating_point": {"fpr": round(1 - sp, 4), "tpr": s, "note": "Reported sensitivity/specificity of the test cohort"},
                "illustrative_curves": {"test": _binormal_roc(0.962), "train": _binormal_roc(0.981)},
                "illustrative_note": "Dashed curves are illustrative equal-variance binormal curves constructed to match the reported AUCs. The source documents report AUCs and a figure, not the underlying operating points; do not read values off these curves."},
        "confusion": {"rates": {"true_positive_rate": s, "false_negative_rate": round(1 - s, 4), "true_negative_rate": sp, "false_positive_rate": round(1 - sp, 4)},
                      "note": "Normalised rates derived directly from reported sensitivity (93.20%) and specificity (92.10%). Absolute test-set counts are not reported in the source documents, so no counts are shown."},
        "experiment": {
            "framework": "Multimodal cross-attention fusion of tabular (128-D) and ResNet-50/CystNet image (2048-D) embeddings + GRU Digital Hormonal Twin; joint loss BCE + 0.5·MSE + 1e-4·L2.",
            "preprocessing": "KNN imputation (k=5), Yeo-Johnson, Z-score, SMOTE (k=5, training only); images 224×224, bilateral filter (r=5, σ=75), CLAHE (clip 2.0, 8×8); training augmentation ±15° rotation, ±10 % translation, horizontal flip.",
            "validation": "5-fold cross-validation plus an independent hold-out test set (as described in the paper).",
            "xai": "KernelSHAP (global), LIME (local rules), Grad-CAM++ (spatial saliency).",
        },
        "limitations": [
            "Reported by the authors in a draft paper / internship presentation; not independently reproduced here and not evidence of clinical validation.",
            "The paper states that class-aligned SYNTHETIC multimodal pairing was used during fusion pre-training because matched ultrasound + laboratory data for the same patients were scarce.",
            "Dataset size, patient counts, split sizes, inclusion criteria and external-site validation are not described in the provided documents.",
            "Wearable/lifestyle telemetry is noisy and incomplete (stated limitation).",
            "No prospective or multi-centre evaluation is reported; the presentation phrase 'clinically validated' is not supported by the described methodology.",
        ],
        "points_to_verify": [
            "Ablation accuracies 83.20% and 88.50% are numerically identical to the VGG16 and Saini et al. baselines in the comparison table; confirm these are separate measurements.",
            "Test-cohort precision and specificity are both 92.10%, and F1 equals accuracy (92.65%); confirm these were not copied between columns.",
            "Report class balance and confidence intervals (e.g. bootstrap) for the hold-out metrics.",
        ],
    }


@router.get("/aggregate")
def aggregate(user: User = Depends(require_roles("research_admin", "clinician")), db: Session = Depends(get_db)):
    """De-identified cohort aggregates (research admin). Synthetic (demo accounts) and real records are never mixed."""
    q = select(PatientProfile).where(PatientProfile.is_synthetic.is_(user.is_demo))
    pats = db.scalars(q).all()
    ids = [p.id for p in pats]
    risks = db.scalars(select(RiskAssessment).where(RiskAssessment.patient_id.in_(ids) if ids else False)).all()
    classes: dict[str, int] = {}
    for r in risks:
        classes[r.risk_class] = classes.get(r.risk_class, 0) + 1
    consenting = sum(1 for p in pats if p.consent_research)
    return {"scope": "synthetic demonstration data" if user.is_demo else "real accounts", "patients": len(pats), "research_consent": consenting,
            "assessments": len(risks), "risk_class_counts": classes, "output_kinds": sorted({r.output_kind for r in risks}),
            "note": "Counts only; no identifiers. Clinicians see only counts across ALL accounts in this scope, never records of patients they are not authorised for."}


@router.get("/model-card")
def model_card(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mvs = db.scalars(select(ModelVersion)).all()
    return {"registered_models": [{"name": m.name, "version": m.version, "kind": m.kind, "clinically_validated": m.clinically_validated, "description": m.description} for m in mvs]}
