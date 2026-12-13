"""Digital Hormonal Twin engine.

S_t = [AMH, LH, FSH, Testosterone, Glucose, Insulin, HOMA-IR, BMI]            (8-D state)
U_t = [Caloric shift, Glycemic load change, Physical activity, Sleep index, Medication adherence]   (5-D control)
S_{t+1} = f(S_t, U_t, z_fused; θ_twin) + ε_t

Two interchangeable engines implement `TwinEngine`:
  * BaselineTwinEngine – DETERMINISTIC and fully transparent (no randomness). Coefficients are illustrative literature-direction
    values, NOT fitted to patient data. Used whenever no trained GRU checkpoint exists.
  * GRUTwinEngine      – wraps a trained `GRUTwinNet` checkpoint (MODEL_DIR/twin_gru.pt) when provided.

ε_t is represented as a *deterministic assumed uncertainty envelope* (never random draws shown as biology).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from ..config import get_settings

STATE_KEYS = ["amh", "lh", "fsh", "testosterone", "glucose", "insulin", "homa_ir", "bmi"]
STATE_LABELS = {"amh": "AMH", "lh": "LH", "fsh": "FSH", "testosterone": "Total testosterone", "glucose": "Fasting glucose",
                "insulin": "Fasting insulin", "homa_ir": "HOMA-IR", "bmi": "BMI"}
STATE_UNITS = {"amh": "ng/mL", "lh": "mIU/mL", "fsh": "mIU/mL", "testosterone": "ng/dL", "glucose": "mg/dL", "insulin": "µIU/mL",
               "homa_ir": "index", "bmi": "kg/m²"}
CONTROL_KEYS = ["caloric_shift", "glycemic_load_change", "physical_activity", "sleep_index", "medication_adherence"]

ASSUMED_HEIGHT_M = 1.60
TAU_METABOLIC = 3.0  # months: time-constant of the metabolic/endocrine response to lifestyle change
TAU_WEIGHT = 6.0  # months: weight-change adaptation (energy imbalance decays as body mass changes)
SIGMA_REL = {"amh": 0.03, "lh": 0.06, "fsh": 0.04, "testosterone": 0.04, "glucose": 0.012, "insulin": 0.05, "bmi": 0.004}  # assumed monthly relative spread (illustrative)

# Coefficients of the baseline engine: effect of a unit change in each normalised control on ln(variable) at full response.
# Illustrative, directionally literature-informed, NOT estimated from data.
COEF = {
    "insulin": {"gl": -0.30, "pa": -0.08, "sleep": -0.05, "adh": -0.10, "cal": -0.10},
    "glucose": {"gl": -0.04, "pa": -0.01, "cal": -0.01},
    "ln_t_from_ln_insulin": 0.30, "ln_t_from_ln_bmi": 0.40, "ln_lh_from_ln_insulin": 0.15, "ln_amh_from_ln_insulin": 0.05,
}


@dataclass
class ScenarioParams:
    """User-facing what-if controls. All are *changes relative to the patient's current habits*."""
    name: str = "Scenario"
    caloric_shift_kcal: float = 0.0  # kcal/day change (negative = deficit)
    glycemic_load_change_pct: float = 0.0  # e.g. -30 = 30 % lower glycemic load
    activity_delta_met_min: float = 0.0  # change in MET-min/week
    sleep_hours: float | None = None  # target; None = unchanged
    sleep_efficiency: float | None = None
    medication_adherence_pct: float | None = None  # target adherence if the patient is on prescribed therapy
    horizon_months: int = 6

    def is_baseline(self) -> bool:
        return (self.caloric_shift_kcal == 0 and self.glycemic_load_change_pct == 0 and self.activity_delta_met_min == 0
                and self.sleep_hours is None and self.sleep_efficiency is None and self.medication_adherence_pct is None)


def sleep_index(hours: float | None, eff: float | None) -> float | None:
    if hours is None or eff is None:
        return None
    return round(0.5 * min(hours, 8.0) / 8.0 + 0.5 * min(eff, 100.0) / 100.0, 4)


class TwinEngine(Protocol):
    name: str
    kind: str

    def forecast(self, state: dict, baseline_control: dict, params: ScenarioParams, height_m: float | None) -> dict: ...


def _phi(t: float, tau: float) -> float:
    return 1.0 - math.exp(-t / tau)


class BaselineTwinEngine:
    name = "baseline-deterministic-v1"
    kind = "baseline_deterministic"

    def assumptions(self, baseline_control: dict, params: ScenarioParams, height_m: float | None) -> list[str]:
        a = [
            "Deterministic, transparent baseline engine – no random numbers are used. Coefficients are illustrative, not fitted to patient data.",
            f"Baseline scenario = current habits maintained; no spontaneous drift is modelled. Response time-constant ≈ {TAU_METABOLIC:g} months (metabolic), {TAU_WEIGHT:g} months (body weight).",
            "Energy balance uses 7,700 kcal ≈ 1 kg body mass; activity energy ≈ MET-min × weight(kg)/60.",
            "HOMA-IR is recomputed from simulated glucose and insulin as glucose(mg/dL) × insulin(µIU/mL) / 405.",
            "Shaded bands are an ASSUMED uncertainty envelope (assumed relative biological variability growing with √time) – not a fitted statistical interval.",
            "Projections are research-model outputs, not predictions of an individual's biological response. No medication changes are recommended or modelled as advice.",
        ]
        if height_m is None:
            a.append(f"Height not on file: assumed {ASSUMED_HEIGHT_M:.2f} m to convert body-weight change to BMI change.")
        if baseline_control.get("sleep_index") is None and (params.sleep_hours is not None or params.sleep_efficiency is not None):
            a.append("No baseline sleep record: sleep inputs were ignored.")
        if baseline_control.get("medication_adherence") is None and params.medication_adherence_pct is not None:
            a.append("No baseline medication adherence recorded (no prescribed therapy documented): adherence input was ignored.")
        return a

    def forecast(self, state: dict, baseline_control: dict, params: ScenarioParams, height_m: float | None) -> dict:
        H = int(params.horizon_months)
        h = height_m or ASSUMED_HEIGHT_M
        # normalised control deviations (positive = "more of the beneficial direction")
        x_gl = -max(-60.0, min(60.0, params.glycemic_load_change_pct)) / 100.0
        x_pa = params.activity_delta_met_min / 1000.0
        x_cal = -params.caloric_shift_kcal / 500.0
        b_si = baseline_control.get("sleep_index")
        t_si = sleep_index(params.sleep_hours if params.sleep_hours is not None else baseline_control.get("sleep_hours"),
                           params.sleep_efficiency if params.sleep_efficiency is not None else baseline_control.get("sleep_efficiency"))
        x_sl = (t_si - b_si) / 0.2 if (b_si is not None and t_si is not None) else 0.0
        b_ad = baseline_control.get("medication_adherence")
        x_ad = ((params.medication_adherence_pct - b_ad) / 100.0) if (b_ad is not None and params.medication_adherence_pct is not None) else 0.0

        ci, cg = COEF["insulin"], COEF["glucose"]
        full_ln_ins = ci["gl"] * x_gl + ci["pa"] * x_pa + ci["sleep"] * x_sl + ci["adh"] * x_ad + ci["cal"] * x_cal
        full_ln_glu = cg["gl"] * x_gl + cg["pa"] * x_pa + cg["cal"] * x_cal

        w0 = state["bmi"] * h * h
        # energy-balance equivalent (kcal/day): shift minus extra activity expenditure
        kcal_eq = params.caloric_shift_kcal - params.activity_delta_met_min * w0 / 60.0 / 7.0

        months = list(range(0, H + 1))
        mean = {k: [] for k in STATE_KEYS}
        for t in months:
            ph = _phi(t, TAU_METABOLIC)
            ins = state["insulin"] * math.exp(full_ln_ins * ph)
            glu = state["glucose"] * math.exp(full_ln_glu * ph)
            dw = kcal_eq * 30.4 / 7700.0 * TAU_WEIGHT * _phi(t, TAU_WEIGHT)
            bmi = max(12.0, (w0 + dw) / (h * h))
            d_ins, d_bmi = math.log(ins / state["insulin"]), math.log(bmi / state["bmi"])
            vals = {
                "insulin": ins, "glucose": glu, "bmi": bmi,
                "testosterone": state["testosterone"] * math.exp(COEF["ln_t_from_ln_insulin"] * d_ins + COEF["ln_t_from_ln_bmi"] * d_bmi),
                "lh": state["lh"] * math.exp(COEF["ln_lh_from_ln_insulin"] * d_ins),
                "amh": state["amh"] * math.exp(COEF["ln_amh_from_ln_insulin"] * d_ins),
                "fsh": state["fsh"],
                "homa_ir": glu * ins / 405.0,
            }
            for k in STATE_KEYS:
                mean[k].append(round(vals[k], 4))
        sig = dict(SIGMA_REL); sig["homa_ir"] = math.sqrt(sig["glucose"] ** 2 + sig["insulin"] ** 2)
        traj = {}
        for k in STATE_KEYS:
            lo, hi = [], []
            for t, m in zip(months, mean[k]):
                w = 1.96 * sig[k] * math.sqrt(t)
                lo.append(round(m * math.exp(-w), 4)); hi.append(round(m * math.exp(w), 4))
            traj[k] = {"mean": mean[k], "lo": lo, "hi": hi, "unit": STATE_UNITS[k], "label": STATE_LABELS[k]}
        return {"months": months, "series": traj, "engine": self.name, "kind": self.kind,
                "assumptions": self.assumptions(baseline_control, params, height_m),
                "applied_controls": {"x_glycemic_load_reduction": round(x_gl, 3), "x_activity_per_1000_met": round(x_pa, 3),
                                     "x_calorie_deficit_per_500kcal": round(x_cal, 3), "x_sleep": round(x_sl, 3), "x_adherence": round(x_ad, 3),
                                     "target_sleep_index": t_si, "energy_balance_kcal_per_day": round(kcal_eq, 1)}}


class GRUTwinEngine:
    """Uses a trained GRUTwinNet (MODEL_DIR/twin_gru.pt: {'state_dict','state_mean','state_std','control_scale','z_dim'})."""
    name = "gru-twin-checkpoint"
    kind = "trained_gru"

    def __init__(self, path: Path):
        import torch
        from .networks import GRUTwinNet
        ck = torch.load(path, map_location="cpu", weights_only=False)
        self.torch = torch
        self.net = GRUTwinNet(z_dim=ck.get("z_dim", 128), hidden=ck.get("hidden", 64))
        self.net.load_state_dict(ck["state_dict"]); self.net.eval()
        self.mu, self.sd = np.array(ck["state_mean"], np.float32), np.array(ck["state_std"], np.float32)
        self.cscale = np.array(ck.get("control_scale", [500, 0.3, 1000, 0.2, 1.0]), np.float32)

    def forecast(self, state: dict, baseline_control: dict, params: ScenarioParams, height_m: float | None) -> dict:
        t = self.torch
        s0 = (np.array([state[k] for k in STATE_KEYS], np.float32) - self.mu) / self.sd
        u = np.array([params.caloric_shift_kcal, params.glycemic_load_change_pct / 100.0, params.activity_delta_met_min, 0.0,
                      0.0], np.float32) / self.cscale
        H = params.horizon_months
        with t.no_grad():
            traj = self.net.rollout(t.from_numpy(s0)[None], t.from_numpy(np.tile(u, (H, 1)))[None], t.zeros(1, self.net.z_dim))[0].numpy()
        vals = np.vstack([s0[None], traj]) * self.sd + self.mu
        series = {k: {"mean": [round(float(v), 4) for v in vals[:, i]], "lo": None, "hi": None, "unit": STATE_UNITS[k], "label": STATE_LABELS[k]}
                  for i, k in enumerate(STATE_KEYS)}
        return {"months": list(range(H + 1)), "series": series, "engine": self.name, "kind": self.kind,
                "assumptions": ["Forecast produced by a user-supplied GRU checkpoint; z_fused is set to zeros unless supplied by the caller."],
                "applied_controls": {}}


def get_twin_engine() -> TwinEngine:
    p = Path(get_settings().model_dir) / "twin_gru.pt"
    if p.exists():
        try:
            return GRUTwinEngine(p)
        except Exception:  # noqa: BLE001
            pass
    return BaselineTwinEngine()


def summarize(traj: dict, base_traj: dict | None = None) -> dict:
    """Month-end change summary used by the UI and report."""
    s = {}
    for k in STATE_KEYS:
        m = traj["series"][k]["mean"]
        s[k] = {"start": m[0], "end": m[-1], "delta": round(m[-1] - m[0], 4), "pct": round((m[-1] / m[0] - 1) * 100, 2) if m[0] else None}
        if base_traj is not None:
            b = base_traj["series"][k]["mean"][-1]
            s[k]["vs_baseline_delta"] = round(m[-1] - b, 4)
    return s
