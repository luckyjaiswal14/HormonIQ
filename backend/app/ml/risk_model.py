"""Swappable risk-model interface.

* `DemoRiskModel`   – transparent, rule-style *demonstration* scorer (NOT trained, NOT validated, NOT calibrated).
* `TorchCheckpointModel` – loads a trained `MultimodalPCOSNet` checkpoint from MODEL_DIR when one is provided.

`get_active_model()` returns the trained model if (and only if) a checkpoint exists; otherwise the demo model. All outputs carry
`output_kind` so the UI can never present a demo estimate as a trained-model prediction.
"""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd

from ..config import get_settings

# name -> (label, unit, reference_mean, reference_sd, weight)
# Reference means/SDs are ILLUSTRATIVE scaling constants for a synthetic reference population used only by the demo
# predictor. Weights encode only the *direction and rough relative emphasis* of well-known PCOS associations. They are not
# fitted to data, are not diagnostic thresholds, and must not be read as medical evidence.
DEMO_FEATURES: dict[str, tuple[str, str, float, float, float]] = {
    "cycle_irregular": ("Menstrual irregularity", "0/1", 0.4, 0.5, 0.55),
    "mfg_score": ("mFG hirsutism score", "pts", 5.0, 4.0, 0.45),
    "bmi": ("BMI", "kg/m²", 25.0, 5.0, 0.25),
    "waist_hip_ratio": ("Waist-to-hip ratio", "ratio", 0.82, 0.07, 0.20),
    "amh": ("AMH", "ng/mL", 4.0, 2.5, 0.60),
    "lh_fsh_ratio": ("LH/FSH ratio", "ratio", 1.3, 0.8, 0.55),
    "free_testosterone": ("Free testosterone", "pg/mL", 1.5, 1.0, 0.50),
    "fasting_insulin": ("Fasting insulin", "µIU/mL", 10.0, 6.0, 0.30),
    "homa_ir": ("HOMA-IR", "index", 2.2, 1.5, 0.35),
    "shbg": ("SHBG", "nmol/L", 50.0, 25.0, -0.30),
    "afc_mean": ("Antral follicle count (per ovary, clinician-reported)", "count", 10.0, 5.0, 0.70),
    "ovarian_volume_ml": ("Ovarian volume (clinician-reported)", "mL", 8.0, 3.5, 0.30),
    "glycemic_load": ("Daily glycemic load", "GL", 110.0, 40.0, 0.10),
    "activity_met_min": ("Physical activity", "MET-min/wk", 1800.0, 1200.0, -0.15),
    "sleep_hours": ("Sleep duration", "h", 7.2, 1.0, -0.10),
    "gad7": ("GAD-7 score", "pts", 5.0, 4.5, 0.05),
    "phq8": ("PHQ-8 score", "pts", 5.0, 4.5, 0.05),
    "pss10": ("PSS-10 score", "pts", 16.0, 7.0, 0.05),
}
DEMO_BIAS = -0.5
DEMO_SCALE = 0.35
DEMO_BINS = (0.35, 0.65)  # display bins for the demo index only; not clinical thresholds

MODALITY_OF = {
    "cycle_irregular": "clinical", "mfg_score": "clinical", "bmi": "clinical", "waist_hip_ratio": "clinical",
    "amh": "hormonal", "lh_fsh_ratio": "hormonal", "free_testosterone": "hormonal", "fasting_insulin": "hormonal",
    "homa_ir": "hormonal", "shbg": "hormonal", "afc_mean": "ultrasound", "ovarian_volume_ml": "ultrasound",
    "glycemic_load": "lifestyle", "activity_met_min": "lifestyle", "sleep_hours": "lifestyle",
    "gad7": "psychological", "phq8": "psychological", "pss10": "psychological",
}


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


@dataclass
class RiskOutput:
    score: float
    score_low: float
    score_high: float
    risk_class: str
    confidence: str
    completeness: float
    features_used: dict
    missing: list
    contributions: list
    limitations: list
    output_kind: str  # demo_estimate | trained_model
    modalities_used: list
    modalities_missing: list
    model_name: str
    model_version: str
    latency_ms: float = 0.0

    def dict(self) -> dict:
        return asdict(self)


@dataclass
class ModelInfo:
    name: str
    version: str
    kind: str  # demo | trained
    clinically_validated: bool
    description: str
    feature_names: list
    meta: dict = field(default_factory=dict)


class RiskModel(Protocol):
    info: ModelInfo
    feature_names: list[str]

    def predict(self, features: dict[str, float], image: np.ndarray | None = None) -> RiskOutput: ...
    def predict_matrix(self, X: np.ndarray) -> np.ndarray: ...
    def reference_sample(self, n: int, seed: int = 0) -> np.ndarray: ...


COMMON_LIMITATIONS = [
    "This is a research prototype and not a medical device. It does not diagnose PCOS and does not replace a clinician.",
    "Ultrasound pixel content is only used by a trained vision model; none is currently registered.",
]


class DemoRiskModel:
    """logit = bias + scale · Σ_i w_i · z_i over the features that are PRESENT; missing features contribute nothing."""

    feature_names = list(DEMO_FEATURES)
    info = ModelInfo(
        name="hormoniq-demo-scorer", version="1.0", kind="demo", clinically_validated=False,
        description="Transparent demonstration scorer with fixed illustrative weights. Not trained on patient data, not calibrated, "
                    "not clinically validated. Exists so the full application workflow (data → assessment → XAI → twin → report) can be "
                    "demonstrated before a trained multimodal model is plugged in.",
        feature_names=list(DEMO_FEATURES),
        meta={"bias": DEMO_BIAS, "scale": DEMO_SCALE, "bins": list(DEMO_BINS),
              "weights": {k: v[4] for k, v in DEMO_FEATURES.items()}},
    )

    def _z(self, k: str, v: float) -> float:
        _, _, mu, sd, _ = DEMO_FEATURES[k]
        return (v - mu) / sd

    def logit(self, features: dict[str, float]) -> float:
        return DEMO_BIAS + DEMO_SCALE * sum(DEMO_FEATURES[k][4] * self._z(k, v) for k, v in features.items() if k in DEMO_FEATURES)

    def predict(self, features: dict[str, float], image: np.ndarray | None = None) -> RiskOutput:
        t0 = time.perf_counter()
        feats = {k: float(v) for k, v in features.items() if k in DEMO_FEATURES and v is not None and math.isfinite(float(v))}
        missing = [k for k in DEMO_FEATURES if k not in feats]
        wsum = sum(abs(v[4]) for v in DEMO_FEATURES.values())
        completeness = sum(abs(DEMO_FEATURES[k][4]) for k in feats) / wsum
        lg = self.logit(feats)
        delta = 0.35 + 1.0 * (1 - completeness)  # heuristic sensitivity band on the logit scale; NOT a statistical CI
        score, lo, hi = float(_sigmoid(lg)), float(_sigmoid(lg - delta)), float(_sigmoid(lg + delta))
        cls = "lower_association" if score < DEMO_BINS[0] else "higher_association" if score >= DEMO_BINS[1] else "intermediate"
        contribs = []
        for k, v in feats.items():
            c = DEMO_SCALE * DEMO_FEATURES[k][4] * self._z(k, v)
            contribs.append({"feature": k, "label": DEMO_FEATURES[k][0], "unit": DEMO_FEATURES[k][1], "value": v,
                             "contribution": round(c, 4), "direction": "increases" if c > 0 else "decreases" if c < 0 else "neutral",
                             "modality": MODALITY_OF[k]})
        contribs.sort(key=lambda d: -abs(d["contribution"]))
        used_mods = sorted({MODALITY_OF[k] for k in feats})
        miss_mods = sorted({"clinical", "hormonal", "lifestyle", "psychological", "ultrasound"} - set(used_mods))
        limits = COMMON_LIMITATIONS + [
            "DEMONSTRATION ESTIMATE: produced by a fixed-weight scorer, not a trained or validated model. The 0–1 value is an index, "
            "not a calibrated probability, and the low/intermediate/higher bins are display bins, not clinical thresholds.",
            "The uncertainty band is a heuristic sensitivity band that widens with missing data; it is not a statistical confidence interval.",
        ]
        if missing:
            limits.append(f"{len(missing)} of {len(DEMO_FEATURES)} model inputs are missing; they contribute nothing to the estimate (they are not imputed).")
        return RiskOutput(score=round(score, 4), score_low=round(lo, 4), score_high=round(hi, 4), risk_class=cls,
                          confidence="moderate" if completeness >= 0.75 else "low" if completeness >= 0.4 else "very low",
                          completeness=round(completeness, 3), features_used=feats, missing=missing, contributions=contribs,
                          limitations=limits, output_kind="demo_estimate", modalities_used=used_mods, modalities_missing=miss_mods,
                          model_name=self.info.name, model_version=self.info.version, latency_ms=round((time.perf_counter() - t0) * 1000, 2))

    def predict_matrix(self, X: np.ndarray) -> np.ndarray:
        """Vectorised score for XAI. Rows are in `feature_names` order; NaN = missing (contributes nothing)."""
        mu = np.array([DEMO_FEATURES[k][2] for k in self.feature_names]); sd = np.array([DEMO_FEATURES[k][3] for k in self.feature_names])
        w = np.array([DEMO_FEATURES[k][4] for k in self.feature_names])
        Z = np.nan_to_num((np.asarray(X, float) - mu) / sd, nan=0.0)
        return _sigmoid(DEMO_BIAS + DEMO_SCALE * Z @ w)

    def reference_sample(self, n: int = 200, seed: int = 0) -> np.ndarray:
        """SYNTHETIC reference population drawn from the documented reference means/SDs (clipped at 0). For SHAP background / LIME only."""
        rng = np.random.default_rng(seed)
        cols = []
        for k in self.feature_names:
            _, _, mu, sd, _ = DEMO_FEATURES[k]
            if k == "cycle_irregular":
                cols.append((rng.random(n) < mu).astype(float))
            else:
                cols.append(np.clip(rng.normal(mu, sd, n), 0, None))
        return np.column_stack(cols)


class TorchCheckpointModel:
    """Wraps a trained MultimodalPCOSNet checkpoint. Expected file: MODEL_DIR/multimodal_pcos.pt (see docs/MODEL_INTEGRATION.md)."""

    def __init__(self, path: Path):
        import joblib
        import torch
        from .networks import MultimodalPCOSNet

        self._torch = torch
        ck = torch.load(path, map_location="cpu", weights_only=False)
        cfg = ck["config"]
        self.feature_names = list(ck["feature_names"])
        self.net = MultimodalPCOSNet(len(self.feature_names), cfg.get("embed_dim", 128), cfg.get("backbone", "resnet50"),
                                     cfg.get("n_heads", 4), attend_over=cfg.get("attend_over", "gap"))
        self.net.load_state_dict(ck["state_dict"])
        self.net.eval()
        self.pre = joblib.load(path.with_name(ck["preprocessor_file"])) if ck.get("preprocessor_file") else ck.get("preprocessor")
        meta = ck.get("meta", {})
        self.info = ModelInfo(name=meta.get("name", "multimodal-pcos"), version=str(meta.get("version", "0")), kind="trained",
                              clinically_validated=bool(meta.get("clinically_validated", False)),
                              description=meta.get("description", "User-supplied trained multimodal checkpoint."),
                              feature_names=self.feature_names, meta=meta)
        self._ref = ck.get("reference_sample")

    def _prob(self, X: np.ndarray, image: np.ndarray | None = None) -> np.ndarray:
        df = pd.DataFrame(X, columns=self.feature_names)
        Xp = self.pre.transform(df) if self.pre is not None else np.nan_to_num(X)
        t = self._torch
        with t.no_grad():
            img = t.from_numpy(image).unsqueeze(0).float().repeat(len(Xp), 1, 1, 1) if image is not None else None
            p, _ = self.net(t.from_numpy(np.asarray(Xp, dtype=np.float32)), img)
        return p.numpy()

    def predict_matrix(self, X: np.ndarray) -> np.ndarray:
        return self._prob(np.asarray(X, float))

    def reference_sample(self, n: int = 200, seed: int = 0) -> np.ndarray:
        if self._ref is None:
            raise RuntimeError("Checkpoint has no 'reference_sample'; SHAP/LIME need a training-data background sample.")
        rng = np.random.default_rng(seed)
        return np.asarray(self._ref)[rng.choice(len(self._ref), min(n, len(self._ref)), replace=False)]

    def predict(self, features: dict[str, float], image: np.ndarray | None = None) -> RiskOutput:
        t0 = time.perf_counter()
        row = np.array([[features.get(k, np.nan) for k in self.feature_names]], dtype=float)
        missing = [k for k, v in zip(self.feature_names, row[0]) if not np.isfinite(v)]
        p = float(self._prob(row, image)[0])
        completeness = 1 - len(missing) / len(self.feature_names)
        used = {k: float(v) for k, v in zip(self.feature_names, row[0]) if np.isfinite(v)}
        delta = 0.35 + (1 - completeness)
        lg = math.log(max(p, 1e-6) / max(1 - p, 1e-6))
        limits = COMMON_LIMITATIONS[:1] + [
            f"Output of user-supplied checkpoint '{self.info.name} v{self.info.version}'. "
            + ("Marked clinically validated by its provider." if self.info.clinically_validated else "Not marked as clinically validated."),
            f"{len(missing)} missing input(s) were imputed by the checkpoint's own preprocessing (KNN, k=5) — treat with caution.",
        ]
        return RiskOutput(score=round(p, 4), score_low=round(float(_sigmoid(lg - delta)), 4), score_high=round(float(_sigmoid(lg + delta)), 4),
                          risk_class="lower_association" if p < 0.35 else "higher_association" if p >= 0.65 else "intermediate",
                          confidence="moderate" if completeness >= 0.75 else "low", completeness=round(completeness, 3),
                          features_used=used, missing=missing, contributions=[], limitations=limits, output_kind="trained_model",
                          modalities_used=sorted({MODALITY_OF.get(k, "clinical") for k in used}),
                          modalities_missing=sorted(set(MODALITY_OF.values()) - {MODALITY_OF.get(k, "clinical") for k in used}),
                          model_name=self.info.name, model_version=self.info.version, latency_ms=round((time.perf_counter() - t0) * 1000, 2))


CHECKPOINT_NAME = "multimodal_pcos.pt"


@lru_cache
def _demo() -> DemoRiskModel:
    return DemoRiskModel()


def get_active_model() -> RiskModel:
    p = Path(get_settings().model_dir) / CHECKPOINT_NAME
    if p.exists():
        try:
            return _load_trained(str(p), p.stat().st_mtime)
        except Exception as e:  # noqa: BLE001 - fall back loudly rather than crash
            import logging
            logging.getLogger("hormoniq").error("Trained checkpoint %s could not be loaded (%s); falling back to the demo model", p, e)
    return _demo()


@lru_cache(maxsize=2)
def _load_trained(path: str, mtime: float) -> TorchCheckpointModel:
    return TorchCheckpointModel(Path(path))
