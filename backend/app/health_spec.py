"""Field specifications, unit conversion, derived values and questionnaire scoring.

Ranges here are *input plausibility limits* (to catch typos such as 0.1 vs 100), NOT diagnostic thresholds.
Clinical interpretation must use laboratory-provided reference ranges, which users may attach to each assay.
"""
from __future__ import annotations

from typing import Any

# ───────────────────────── Domain 1: clinical ─────────────────────────
CLINICAL_FIELDS = [
    dict(key="age", label="Age", unit="years", min=10, max=70, step=1, help="Age at measurement."),
    dict(key="bmi", label="BMI", unit="kg/m²", min=10, max=70, step=0.1, help="Body-mass index. Computed from height/weight if you provide both on your profile."),
    dict(key="waist_hip_ratio", label="Waist-to-hip ratio", unit="ratio", min=0.5, max=1.5, step=0.01, help="Waist circumference divided by hip circumference."),
    dict(key="bp_systolic", label="Systolic blood pressure", unit="mmHg", min=60, max=260, step=1, help="Upper number of a blood-pressure reading."),
    dict(key="bp_diastolic", label="Diastolic blood pressure", unit="mmHg", min=30, max=160, step=1, help="Lower number of a blood-pressure reading."),
    dict(key="mfg_score", label="Modified Ferriman-Gallwey score", unit="points (0–36)", min=0, max=36, step=1, help="Clinician-assessed hirsutism score across nine body areas (each 0–4)."),
]
CYCLE_OPTIONS = ["regular", "irregular", "absent"]
CLINICAL_KEYS = [f["key"] for f in CLINICAL_FIELDS] + ["cycle_regularity"]

# ───────────────────────── Domain 2: hormonal ─────────────────────────
# factor converts <unit> -> canonical unit of the analyte
HORMONAL_ANALYTES: dict[str, dict[str, Any]] = {
    "amh": dict(label="AMH", canonical="ng/mL", units={"ng/mL": 1.0, "pmol/L": 0.14}, min=0, max=60, help="Anti-Müllerian hormone."),
    "lh": dict(label="LH", canonical="mIU/mL", units={"mIU/mL": 1.0, "IU/L": 1.0}, min=0, max=150, help="Luteinizing hormone."),
    "fsh": dict(label="FSH", canonical="mIU/mL", units={"mIU/mL": 1.0, "IU/L": 1.0}, min=0.1, max=150, help="Follicle-stimulating hormone."),
    "total_testosterone": dict(label="Total testosterone", canonical="ng/dL", units={"ng/dL": 1.0, "nmol/L": 28.84, "ng/mL": 100.0}, min=0, max=400, help="Total serum testosterone."),
    "free_testosterone": dict(label="Free testosterone", canonical="pg/mL", units={"pg/mL": 1.0, "pmol/L": 0.288, "ng/dL": 10.0}, min=0, max=60, help="Free (unbound) testosterone."),
    "fasting_glucose": dict(label="Fasting glucose", canonical="mg/dL", units={"mg/dL": 1.0, "mmol/L": 18.016}, min=30, max=600, help="Fasting plasma glucose."),
    "fasting_insulin": dict(label="Fasting insulin", canonical="µIU/mL", units={"µIU/mL": 1.0, "mIU/L": 1.0, "pmol/L": 0.1394}, min=0, max=400, help="Fasting serum insulin."),
    "shbg": dict(label="SHBG", canonical="nmol/L", units={"nmol/L": 1.0}, min=0, max=500, help="Sex-hormone-binding globulin."),
    "dheas": dict(label="DHEA-S", canonical="µg/dL", units={"µg/dL": 1.0, "µmol/L": 36.9}, min=0, max=1500, help="Dehydroepiandrosterone sulfate."),
    "total_cholesterol": dict(label="Total cholesterol", canonical="mg/dL", units={"mg/dL": 1.0, "mmol/L": 38.67}, min=40, max=600, help="Lipid profile."),
    "ldl": dict(label="LDL cholesterol", canonical="mg/dL", units={"mg/dL": 1.0, "mmol/L": 38.67}, min=10, max=500, help="Lipid profile."),
    "hdl": dict(label="HDL cholesterol", canonical="mg/dL", units={"mg/dL": 1.0, "mmol/L": 38.67}, min=5, max=200, help="Lipid profile."),
    "triglycerides": dict(label="Triglycerides", canonical="mg/dL", units={"mg/dL": 1.0, "mmol/L": 88.57}, min=10, max=3000, help="Lipid profile."),
    # derived (auto-computed, can also be supplied)
    "lh_fsh_ratio": dict(label="LH/FSH ratio", canonical="ratio", units={"ratio": 1.0}, min=0, max=30, help="Computed from same-day LH and FSH when not supplied.", derived=True),
    "homa_ir": dict(label="HOMA-IR", canonical="index", units={"index": 1.0}, min=0, max=60, help="Computed as glucose (mg/dL) × insulin (µIU/mL) / 405 when not supplied.", derived=True),
}
CORE_ANALYTES = ["amh", "lh", "fsh", "total_testosterone", "free_testosterone", "fasting_glucose", "fasting_insulin", "shbg", "dheas"]
LIPID_ANALYTES = ["total_cholesterol", "ldl", "hdl", "triglycerides"]
SOURCE_OPTIONS = ["laboratory_report", "clinic_measurement", "patient_reported", "wearable_device"]


def to_canonical(analyte: str, value: float, unit: str) -> float:
    spec = HORMONAL_ANALYTES[analyte]
    if unit not in spec["units"]:
        raise ValueError(f"Unit '{unit}' is not supported for {spec['label']}. Allowed: {', '.join(spec['units'])}")
    return value * spec["units"][unit]


def homa_ir(glucose_mgdl: float, insulin_uiu: float) -> float:
    return round(glucose_mgdl * insulin_uiu / 405.0, 2)


# ───────────────────────── Domain 3: lifestyle ─────────────────────────
LIFESTYLE_FIELDS = [
    dict(key="caloric_intake", label="Daily caloric intake", unit="kcal/day", min=500, max=6000, step=10, help="Average daily energy intake."),
    dict(key="glycemic_load", label="Daily glycemic load", unit="GL/day", min=0, max=600, step=1, help="Sum of glycemic load of foods eaten in a day."),
    dict(key="dietary_fiber", label="Dietary fiber", unit="g/day", min=0, max=120, step=0.5, help="Average daily fiber."),
    dict(key="activity_met_min", label="Physical activity", unit="MET-min/week", min=0, max=15000, step=10, help="Weekly metabolic-equivalent minutes (e.g. IPAQ)."),
    dict(key="sleep_hours", label="Sleep duration", unit="hours/night", min=2, max=14, step=0.1, help="Average nightly sleep."),
    dict(key="sleep_efficiency", label="Sleep efficiency", unit="%", min=30, max=100, step=1, help="Time asleep ÷ time in bed."),
    dict(key="exercise_days", label="Exercise frequency", unit="days/week", min=0, max=7, step=1, help="Days per week with ≥ 20 min of exercise."),
    dict(key="hydration_l", label="Hydration", unit="litres/day", min=0, max=8, step=0.1, help="Average daily water intake."),
    dict(key="medication_adherence", label="Medication adherence (if applicable)", unit="% of doses", min=0, max=100, step=1, help="Leave blank if you take no prescribed medication."),
]
LIFESTYLE_KEYS = [f["key"] for f in LIFESTYLE_FIELDS]

# ───────────────────────── Domain 4: psychological ─────────────────────────
GAD7_ITEMS = ["Feeling nervous, anxious or on edge", "Not being able to stop or control worrying", "Worrying too much about different things",
              "Trouble relaxing", "Being so restless that it is hard to sit still", "Becoming easily annoyed or irritable",
              "Feeling afraid as if something awful might happen"]
PHQ8_ITEMS = ["Little interest or pleasure in doing things", "Feeling down, depressed, or hopeless",
              "Trouble falling or staying asleep, or sleeping too much", "Feeling tired or having little energy",
              "Poor appetite or overeating", "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
              "Trouble concentrating on things, such as reading the newspaper or watching television",
              "Moving or speaking so slowly that other people could have noticed — or the opposite, being so fidgety or restless that you have been moving around a lot more than usual"]
FREQ_OPTIONS = ["Not at all", "Several days", "More than half the days", "Nearly every day"]

INSTRUMENTS = {
    "gad7": dict(label="GAD-7 (anxiety symptoms)", items=GAD7_ITEMS, options=FREQ_OPTIONS, max_total=21, mode="items",
                 reference="Spitzer et al., Arch Intern Med 2006", note="Look-back period: the last 2 weeks."),
    "phq8": dict(label="PHQ-8 (depressive symptoms)", items=PHQ8_ITEMS, options=FREQ_OPTIONS, max_total=24, mode="items",
                 reference="Kroenke et al., J Affect Disord 2009", note="Look-back period: the last 2 weeks."),
    "pss10": dict(label="Perceived Stress Scale (PSS-10) total", items=[], options=[], max_total=40, mode="total",
                  reference="Cohen, Kamarck & Mermelstein, J Health Soc Behav 1983",
                  note="PSS item text is licensed by its authors, so enter the total (0–40) from a properly licensed administration."),
}


def score_psych(instrument: str, responses: list[int] | None, total: int | None) -> tuple[int, str]:
    """Return (total, descriptive band). Bands describe symptom *severity ranges of a screening score*; they are not diagnoses."""
    spec = INSTRUMENTS[instrument]
    if spec["mode"] == "items":
        if responses is None or len(responses) != len(spec["items"]):
            raise ValueError(f"{instrument.upper()} needs {len(spec['items'])} item responses")
        if any(r not in (0, 1, 2, 3) for r in responses):
            raise ValueError("Item responses must be 0–3")
        total = sum(responses)
    else:
        if total is None or not 0 <= total <= spec["max_total"]:
            raise ValueError("PSS-10 total must be between 0 and 40")
    if instrument == "gad7":
        band = "minimal" if total <= 4 else "mild" if total <= 9 else "moderate" if total <= 14 else "severe"
    elif instrument == "phq8":
        band = ("none-minimal" if total <= 4 else "mild" if total <= 9 else "moderate" if total <= 14
                else "moderately severe" if total <= 19 else "severe")
    else:
        band = "low" if total <= 13 else "moderate" if total <= 26 else "high"
    return int(total), band


# ───────────────────────── completeness ─────────────────────────
DOMAINS = ["clinical", "hormonal", "lifestyle", "psychological", "ultrasound"]
