"""Pydantic request schemas (response bodies are plain dicts assembled in routers to keep provenance labels explicit)."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from . import health_spec as hs
from .security import validate_password


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str = Field(min_length=2, max_length=160)
    role: Literal["patient", "clinician"] = "patient"
    consent_privacy: bool = False

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        problems = validate_password(v)
        if problems:
            raise ValueError("Password needs " + ", ".join(problems))
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class DemoLoginIn(BaseModel):
    role: Literal["patient", "clinician", "research_admin"]


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    password: str

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        problems = validate_password(v)
        if problems:
            raise ValueError("Password needs " + ", ".join(problems))
        return v


class PatientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    date_of_birth: date | None = None
    age: int | None = Field(None, ge=10, le=70)
    height_cm: float | None = Field(None, ge=100, le=230)
    weight_kg: float | None = Field(None, ge=25, le=300)
    bmi: float | None = Field(None, ge=10, le=70)
    waist_hip_ratio: float | None = Field(None, ge=0.5, le=1.5)
    bp_systolic: int | None = Field(None, ge=60, le=260)
    bp_diastolic: int | None = Field(None, ge=30, le=160)
    cycle_regularity: Literal["regular", "irregular", "absent"] | None = None
    mfg_score: float | None = Field(None, ge=0, le=36)
    medical_history: str | None = Field(None, max_length=4000)
    symptoms: list[str] | None = None
    diagnosis_status: Literal["not_documented", "no_diagnosis", "suspected", "clinician_diagnosed"] = "not_documented"


class PatientUpdate(PatientIn):
    full_name: str | None = Field(None, min_length=2, max_length=160)
    diagnosis_status: Literal["not_documented", "no_diagnosis", "suspected", "clinician_diagnosed"] | None = None


class ConsentIn(BaseModel):
    consent_research: bool


class GrantIn(BaseModel):
    clinician_email: EmailStr


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    linked_assessment_id: str | None = None


class _Dated(BaseModel):
    patient_id: str


class ClinicalIn(_Dated):
    measured_on: date
    age: float | None = Field(None, ge=10, le=70)
    bmi: float | None = Field(None, ge=10, le=70)
    waist_hip_ratio: float | None = Field(None, ge=0.5, le=1.5)
    cycle_regularity: Literal["regular", "irregular", "absent"] | None = None
    bp_systolic: float | None = Field(None, ge=60, le=260)
    bp_diastolic: float | None = Field(None, ge=30, le=160)
    mfg_score: float | None = Field(None, ge=0, le=36)
    weight_kg: float | None = Field(None, ge=25, le=300)

    @model_validator(mode="after")
    def _any_and_bp(self):
        vals = [getattr(self, k) for k in hs.CLINICAL_KEYS]
        if all(v is None for v in vals):
            raise ValueError("Provide at least one clinical value")
        if self.bp_systolic and self.bp_diastolic and self.bp_diastolic >= self.bp_systolic:
            raise ValueError("Diastolic pressure must be lower than systolic pressure")
        if self.measured_on > date.today():
            raise ValueError("Measurement date cannot be in the future")
        return self


class AssayEntry(BaseModel):
    analyte: str
    value: float
    unit: str
    ref_low: float | None = None
    ref_high: float | None = None

    @model_validator(mode="after")
    def _check(self):
        spec = hs.HORMONAL_ANALYTES.get(self.analyte)
        if not spec:
            raise ValueError(f"Unknown analyte '{self.analyte}'")
        if self.unit not in spec["units"]:
            raise ValueError(f"{spec['label']}: unit must be one of {', '.join(spec['units'])}")
        canon = self.value * spec["units"][self.unit]
        if not spec["min"] <= canon <= spec["max"]:
            raise ValueError(f"{spec['label']}: {self.value} {self.unit} is outside the plausible input range "
                             f"({spec['min']}–{spec['max']} {spec['canonical']}). Check the value and unit.")
        if self.ref_low is not None and self.ref_high is not None and self.ref_low >= self.ref_high:
            raise ValueError(f"{spec['label']}: reference low must be below reference high")
        return self


class HormonalIn(_Dated):
    test_date: date
    source: Literal["laboratory_report", "clinic_measurement", "patient_reported", "wearable_device"] = "laboratory_report"
    lab_name: str | None = Field(None, max_length=120)
    entries: list[AssayEntry] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def _date(self):
        if self.test_date > date.today():
            raise ValueError("Test date cannot be in the future")
        return self


class LifestyleIn(_Dated):
    recorded_on: date
    caloric_intake: float | None = Field(None, ge=500, le=6000)
    glycemic_load: float | None = Field(None, ge=0, le=600)
    dietary_fiber: float | None = Field(None, ge=0, le=120)
    activity_met_min: float | None = Field(None, ge=0, le=15000)
    sleep_hours: float | None = Field(None, ge=2, le=14)
    sleep_efficiency: float | None = Field(None, ge=30, le=100)
    exercise_days: float | None = Field(None, ge=0, le=7)
    hydration_l: float | None = Field(None, ge=0, le=8)
    medication_adherence: float | None = Field(None, ge=0, le=100)

    @model_validator(mode="after")
    def _any(self):
        if all(getattr(self, k) is None for k in hs.LIFESTYLE_KEYS):
            raise ValueError("Provide at least one lifestyle value")
        if self.recorded_on > date.today():
            raise ValueError("Date cannot be in the future")
        return self


class PsychIn(_Dated):
    assessed_on: date
    instrument: Literal["gad7", "phq8", "pss10"]
    responses: list[int] | None = None
    total: int | None = None


class RiskIn(BaseModel):
    patient_id: str


class TwinInitIn(BaseModel):
    patient_id: str


class SimulateIn(BaseModel):
    patient_id: str
    name: str = Field("Scenario", max_length=120)
    caloric_shift_kcal: float = Field(0, ge=-1500, le=1500)
    glycemic_load_change_pct: float = Field(0, ge=-60, le=60)
    activity_delta_met_min: float = Field(0, ge=-3000, le=6000)
    sleep_hours: float | None = Field(None, ge=3, le=12)
    sleep_efficiency: float | None = Field(None, ge=40, le=100)
    medication_adherence_pct: float | None = Field(None, ge=0, le=100)
    horizon_months: Literal[1, 3, 6] = 6


class XaiIn(BaseModel):
    assessment_id: str


class GradcamIn(BaseModel):
    scan_id: str


class ReportIn(BaseModel):
    patient_id: str
    assessment_id: str | None = None
    scenario_ids: list[str] = []
