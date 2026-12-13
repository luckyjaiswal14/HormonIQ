"""Explainability: KernelSHAP (global + local), LIME (local), Grad-CAM++ (visual).

Honesty rules enforced here:
  * Attributions are always computed from the ACTIVE model's actual prediction function — never hardcoded.
  * For the demo model the explanations describe the demo scorer's behaviour over a SYNTHETIC reference sample.
  * Grad-CAM++ needs a trained CNN checkpoint; without one `gradcam_unavailable()` explains why. No heatmap is ever fabricated.
"""
from __future__ import annotations

import warnings
from functools import lru_cache

import numpy as np

from .risk_model import DEMO_FEATURES, RiskModel, get_active_model

BG_N, EVAL_N = 40, 60


def _label(k: str) -> str:
    return DEMO_FEATURES[k][0] if k in DEMO_FEATURES else k


def _scope_note(model: RiskModel) -> str:
    if model.info.kind == "demo":
        return ("These attributions explain the DEMONSTRATION scorer's behaviour relative to a SYNTHETIC reference sample. They are not "
                "evidence about real-world PCOS drivers and are unrelated to the feature importances reported in the paper.")
    return f"Attributions explain the registered checkpoint '{model.info.name}' relative to its stored reference sample."


@lru_cache(maxsize=4)
def _global_cached(name: str, version: str) -> dict:
    import shap
    model = get_active_model()
    ref = model.reference_sample(200, 0)
    names = model.feature_names
    ex = shap.KernelExplainer(model.predict_matrix, ref[:BG_N], link="identity")
    ev = ref[BG_N:BG_N + EVAL_N]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sv = np.asarray(ex.shap_values(ev, nsamples=200, silent=True))
    mean_abs = np.abs(sv).mean(0)
    order = np.argsort(-mean_abs)
    mu, sd = ev.mean(0), ev.std(0) + 1e-9
    summary = []
    for j in order:
        corr = float(np.corrcoef(ev[:, j], sv[:, j])[0, 1]) if sv[:, j].std() > 0 and ev[:, j].std() > 0 else 0.0
        summary.append({"feature": names[j], "label": _label(names[j]), "mean_abs_shap": round(float(mean_abs[j]), 5),
                        "direction": "higher values increase the output" if corr > 0.2 else "higher values decrease the output" if corr < -0.2 else "mixed / weak",
                        "points": [{"z": round(float((ev[i, j] - mu[j]) / sd[j]), 3), "shap": round(float(sv[i, j]), 5)} for i in range(0, len(ev), 2)]})
    return {"method": "KernelSHAP", "ranking": summary, "n_background": BG_N, "n_explained": len(ev), "base_value": round(float(ex.expected_value), 4)}


def global_explanation() -> dict:
    m = get_active_model()
    out = dict(_global_cached(m.info.name, m.info.version))
    out.update(model=m.info.name, model_version=m.info.version, model_kind=m.info.kind, scope_note=_scope_note(m),
               reference_population="synthetic reference sample" if m.info.kind == "demo" else "training reference sample")
    return out


def _reduced_predict(model: RiskModel, present_idx: list[int], n_total: int, fixed_full: np.ndarray):
    """Predict function over present features only; absent features stay NaN (= missing, never imputed with invented values)."""
    def f(Xp: np.ndarray) -> np.ndarray:
        X = np.tile(fixed_full, (len(Xp), 1))
        X[:, present_idx] = Xp
        return model.predict_matrix(X)
    return f


def _vectorize(model: RiskModel, features: dict[str, float]):
    names = model.feature_names
    row = np.array([features.get(k, np.nan) for k in names], float)
    present = [i for i, v in enumerate(row) if np.isfinite(v)]
    return names, row, present


def local_shap(features: dict[str, float]) -> dict:
    import shap
    model = get_active_model()
    names, row, present = _vectorize(model, features)
    missing = [names[i] for i in range(len(names)) if i not in present]
    if len(present) < 2:
        return {"status": "unavailable", "reason": "At least two measured model inputs are required for a local explanation.", "missing": missing}
    ref = model.reference_sample(200, 0)[:BG_N]
    fixed = np.full(len(names), np.nan)
    f = _reduced_predict(model, present, len(names), fixed)
    ex = shap.KernelExplainer(f, ref[:, present], link="identity")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sv = np.asarray(ex.shap_values(row[present][None, :], nsamples=300, silent=True))[0]
    pred = float(f(row[present][None, :])[0])
    items = [{"feature": names[i], "label": _label(names[i]), "value": float(row[i]), "shap": round(float(s), 5),
              "direction": "increases" if s > 0 else "decreases"} for i, s in zip(present, sv)]
    items.sort(key=lambda d: -abs(d["shap"]))
    return {"status": "ok", "method": "KernelSHAP", "base_value": round(float(ex.expected_value), 4), "prediction": round(pred, 4),
            "contributions": items, "missing": missing, "additivity_gap": round(abs(float(ex.expected_value) + float(sv.sum()) - pred), 5),
            "model": model.info.name, "model_kind": model.info.kind, "scope_note": _scope_note(model),
            "limitations": ["Missing inputs are left missing (not imputed) and receive no attribution.",
                            "KernelSHAP is a sampling approximation; additivity gap reported above."]}


def local_lime(features: dict[str, float]) -> dict:
    from lime.lime_tabular import LimeTabularExplainer
    model = get_active_model()
    names, row, present = _vectorize(model, features)
    missing = [names[i] for i in range(len(names)) if i not in present]
    if len(present) < 2:
        return {"status": "unavailable", "reason": "At least two measured model inputs are required for a local explanation.", "missing": missing}
    ref = model.reference_sample(200, 0)
    f = _reduced_predict(model, present, len(names), np.full(len(names), np.nan))
    pnames = [names[i] for i in present]
    explainer = LimeTabularExplainer(ref[:, present], feature_names=pnames, class_names=["lower", "higher"], mode="classification",
                                     discretize_continuous=True, random_state=0)
    proba = lambda X: (lambda p: np.column_stack([1 - p, p]))(f(X))  # noqa: E731
    exp = explainer.explain_instance(row[present], proba, num_features=min(10, len(present)), num_samples=1500, labels=(1,))
    items = [{"rule": rule, "weight": round(float(w), 5), "direction": "increases" if w > 0 else "decreases"} for rule, w in exp.as_list(label=1)]
    # attach labels
    for it in items:
        for n in pnames:
            if n in it["rule"]:
                it["label"] = _label(n); it["feature"] = n; break
    return {"status": "ok", "method": "LIME", "prediction": round(float(f(row[present][None, :])[0]), 4), "local_fit_r2": round(float(exp.score), 3),
            "rules": items, "missing": missing, "model": model.info.name, "model_kind": model.info.kind, "scope_note": _scope_note(model),
            "limitations": ["LIME fits a local linear surrogate on perturbed samples; rules are approximations and can vary with the sampling seed (fixed here).",
                            "Missing inputs are left missing (not imputed) and receive no rule."]}


# ───────────────────────── Grad-CAM++ ─────────────────────────
class GradCAMPlusPlus:
    """Grad-CAM++ (Chattopadhay et al., 2018) for a torch model and a target convolutional layer."""

    def __init__(self, target_layer):
        self.acts = self.grads = None
        self.h1 = target_layer.register_forward_hook(lambda m, i, o: setattr(self, "acts", o))
        self.h2 = target_layer.register_full_backward_hook(lambda m, gi, go: setattr(self, "grads", go[0]))

    def remove(self):
        self.h1.remove(); self.h2.remove()

    def __call__(self, scalar_output) -> np.ndarray:
        scalar_output.backward(retain_graph=False)
        g, A = self.grads, self.acts  # (B,C,h,w)
        g2, g3 = g ** 2, g ** 3
        denom = 2 * g2 + (A * g3).sum(dim=(2, 3), keepdim=True)
        alpha = g2 / (denom + 1e-7 * (denom == 0))
        w = (alpha * g.clamp(min=0)).sum(dim=(2, 3), keepdim=True)
        cam = (w * A).sum(dim=1).clamp(min=0)  # (B,h,w)
        cam = cam / (cam.amax(dim=(1, 2), keepdim=True) + 1e-8)
        return cam.detach().cpu().numpy()


def gradcam_status() -> dict:
    m = get_active_model()
    if m.info.kind != "trained" or not hasattr(m, "net"):
        return {"available": False, "reason": "No trained vision-capable checkpoint is registered. Grad-CAM++ is implemented, but it is only meaningful on a trained CNN, "
                "so no heatmap is generated (a randomly initialised network would produce an arbitrary, misleading map).",
                "how_to_enable": "Place a trained multimodal checkpoint at model_store/multimodal_pcos.pt (see docs/MODEL_INTEGRATION.md)."}
    return {"available": True, "model": m.info.name}


def gradcam_for_image(preprocessed_tensor: np.ndarray, features: dict[str, float]) -> dict:
    """Run Grad-CAM++ with the registered trained checkpoint. Returns heatmap (224x224, 0..1) or raises RuntimeError if unavailable."""
    import torch
    st = gradcam_status()
    if not st["available"]:
        raise RuntimeError(st["reason"])
    m = get_active_model()
    net = m.net
    row = np.array([[features.get(k, np.nan) for k in m.feature_names]], float)
    Xp = m.pre.transform(__import__("pandas").DataFrame(row, columns=m.feature_names)) if m.pre is not None else np.nan_to_num(row)
    target = [mod for mod in net.vision.features.modules() if isinstance(mod, torch.nn.Conv2d)][-1]
    cam = GradCAMPlusPlus(target)
    try:
        net.zero_grad()
        img = torch.from_numpy(preprocessed_tensor).float().unsqueeze(0).requires_grad_(True)
        p, _ = net(torch.from_numpy(np.asarray(Xp, np.float32)), img)
        heat = cam(p.sum())[0]
    finally:
        cam.remove()
    import cv2
    return {"heatmap": cv2.resize(heat, (224, 224)), "target_layer": "last Conv2d of vision backbone", "score": float(p.item())}
