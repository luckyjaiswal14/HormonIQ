"""SQLAlchemy ORM models (normalized). Every table has created_at; domain tables are indexed by patient + date."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


# ───────────────────────── identity ─────────────────────────
class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(24), index=True)  # patient | clinician | research_admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RevokedToken(Base, TimestampMixin):
    __tablename__ = "revoked_tokens"
    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PasswordResetToken(Base, TimestampMixin):
    __tablename__ = "password_reset_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class ClinicianProfile(Base, TimestampMixin):
    __tablename__ = "clinician_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    specialty: Mapped[str | None] = mapped_column(String(120), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(160), nullable=True)
    license_verified: Mapped[bool] = mapped_column(Boolean, default=False)  # never auto-verified in this prototype


class PatientProfile(Base, TimestampMixin):
    __tablename__ = "patient_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    pseudonym: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    bmi: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_hip_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    bp_systolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bp_diastolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cycle_regularity: Mapped[str | None] = mapped_column(String(24), nullable=True)  # regular|irregular|absent
    mfg_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    medical_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptoms: Mapped[list | None] = mapped_column(JSON, nullable=True)
    diagnosis_status: Mapped[str] = mapped_column(String(32), default="not_documented")
    consent_research: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProfileHistory(Base, TimestampMixin):
    __tablename__ = "profile_history"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    changed_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    changes: Mapped[dict] = mapped_column(JSON)  # {field: [old, new]}


class PatientClinicianRelationship(Base, TimestampMixin):
    __tablename__ = "patient_clinician_relationships"
    __table_args__ = (UniqueConstraint("patient_id", "clinician_user_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    clinician_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    granted_by: Mapped[str] = mapped_column(String(24), default="patient")  # patient | clinician_created | demo
    active: Mapped[bool] = mapped_column(Boolean, default=True)


# ───────────────────────── health data ─────────────────────────
class _PatientRecord(TimestampMixin):
    """Common columns for patient-owned records."""
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    entered_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="manual_entry")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class ClinicalMeasurement(Base, _PatientRecord):
    __tablename__ = "clinical_measurements"
    __table_args__ = (Index("ix_clinical_patient_date", "patient_id", "measured_on"),)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    measured_on: Mapped[date] = mapped_column(Date)
    age: Mapped[float | None] = mapped_column(Float, nullable=True)
    bmi: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_hip_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    cycle_regularity: Mapped[str | None] = mapped_column(String(24), nullable=True)
    bp_systolic: Mapped[float | None] = mapped_column(Float, nullable=True)
    bp_diastolic: Mapped[float | None] = mapped_column(Float, nullable=True)
    mfg_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)


class HormonalAssay(Base, _PatientRecord):
    __tablename__ = "hormonal_assays"
    __table_args__ = (Index("ix_assay_patient_analyte_date", "patient_id", "analyte", "test_date"),)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    analyte: Mapped[str] = mapped_column(String(32))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    test_date: Mapped[date] = mapped_column(Date)
    ref_low: Mapped[float | None] = mapped_column(Float, nullable=True)  # laboratory-provided, optional
    ref_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    lab_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    derived: Mapped[bool] = mapped_column(Boolean, default=False)  # e.g. auto-computed HOMA-IR / LH:FSH


class LifestyleRecord(Base, _PatientRecord):
    __tablename__ = "lifestyle_records"
    __table_args__ = (Index("ix_lifestyle_patient_date", "patient_id", "recorded_on"),)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    recorded_on: Mapped[date] = mapped_column(Date)
    caloric_intake: Mapped[float | None] = mapped_column(Float, nullable=True)
    glycemic_load: Mapped[float | None] = mapped_column(Float, nullable=True)
    dietary_fiber: Mapped[float | None] = mapped_column(Float, nullable=True)
    activity_met_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    sleep_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    sleep_efficiency: Mapped[float | None] = mapped_column(Float, nullable=True)
    exercise_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    hydration_l: Mapped[float | None] = mapped_column(Float, nullable=True)
    medication_adherence: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-100 %, where applicable


class PsychologicalAssessment(Base, _PatientRecord):
    __tablename__ = "psychological_assessments"
    __table_args__ = (Index("ix_psych_patient_date", "patient_id", "assessed_on"),)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    assessed_on: Mapped[date] = mapped_column(Date)
    instrument: Mapped[str] = mapped_column(String(12))  # gad7 | phq8 | pss10
    item_responses: Mapped[list | None] = mapped_column(JSON, nullable=True)
    total_score: Mapped[int] = mapped_column(Integer)
    band: Mapped[str] = mapped_column(String(40))


# ───────────────────────── ultrasound ─────────────────────────
class UltrasoundScan(Base, _PatientRecord):
    __tablename__ = "ultrasound_scans"
    __table_args__ = (Index("ix_scan_patient_date", "patient_id", "scan_date"),)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    scan_date: Mapped[date] = mapped_column(Date)
    storage_key: Mapped[str] = mapped_column(String(200))  # opaque server-generated key, never the user's filename
    original_filename_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_format: Mapped[str] = mapped_column(String(12))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    dicom_meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # PHI tags deliberately dropped
    afc_left: Mapped[float | None] = mapped_column(Float, nullable=True)  # clinician-reported manual measurements
    afc_right: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_left_ml: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_right_ml: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class UltrasoundAnalysis(Base, TimestampMixin):
    __tablename__ = "ultrasound_analyses"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    scan_id: Mapped[str] = mapped_column(ForeignKey("ultrasound_scans.id", ondelete="CASCADE"), index=True)
    preprocessing: Mapped[dict] = mapped_column(JSON)
    quality: Mapped[dict] = mapped_column(JSON)
    candidate_regions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    model_status: Mapped[str] = mapped_column(String(40))  # unavailable | demo | trained
    model_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    artifacts: Mapped[dict] = mapped_column(JSON)  # storage keys for preprocessed/overlay images


# ───────────────────────── models & predictions ─────────────────────────
class ModelVersion(Base, TimestampMixin):
    __tablename__ = "model_versions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), index=True)
    version: Mapped[str] = mapped_column(String(24))
    kind: Mapped[str] = mapped_column(String(24))  # demo | trained
    clinically_validated: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (UniqueConstraint("name", "version"),)


class RiskAssessment(Base, TimestampMixin):
    __tablename__ = "risk_assessments"
    __table_args__ = (Index("ix_risk_patient_created", "patient_id", "created_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"))
    requested_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    score: Mapped[float] = mapped_column(Float)
    score_low: Mapped[float] = mapped_column(Float)
    score_high: Mapped[float] = mapped_column(Float)
    risk_class: Mapped[str] = mapped_column(String(40))
    completeness: Mapped[float] = mapped_column(Float)
    output_kind: Mapped[str] = mapped_column(String(24))  # demo_estimate | trained_model
    features_used: Mapped[dict] = mapped_column(JSON)
    missing: Mapped[list] = mapped_column(JSON)
    contributions: Mapped[list] = mapped_column(JSON)
    limitations: Mapped[list] = mapped_column(JSON)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class ModelInference(Base, TimestampMixin):
    __tablename__ = "model_inferences"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("risk_assessments.id", ondelete="CASCADE"), index=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"))
    modalities_used: Mapped[list] = mapped_column(JSON)
    modalities_missing: Mapped[list] = mapped_column(JSON)
    latency_ms: Mapped[float] = mapped_column(Float)
    raw_output: Mapped[dict] = mapped_column(JSON)


class ExplainabilityResult(Base, TimestampMixin):
    __tablename__ = "explainability_results"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    assessment_id: Mapped[str | None] = mapped_column(ForeignKey("risk_assessments.id", ondelete="CASCADE"), index=True, nullable=True)
    scan_id: Mapped[str | None] = mapped_column(ForeignKey("ultrasound_scans.id", ondelete="CASCADE"), nullable=True)
    method: Mapped[str] = mapped_column(String(16))  # shap | lime | gradcam
    status: Mapped[str] = mapped_column(String(24))  # ok | unavailable
    payload: Mapped[dict] = mapped_column(JSON)


# ───────────────────────── digital twin ─────────────────────────
class DigitalTwinState(Base, TimestampMixin):
    __tablename__ = "digital_twin_states"
    __table_args__ = (Index("ix_twin_patient_created", "patient_id", "created_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"))
    state: Mapped[dict] = mapped_column(JSON)  # S_t: 8 named components
    state_sources: Mapped[dict] = mapped_column(JSON)  # which record/date each component came from
    control: Mapped[dict] = mapped_column(JSON)  # U_t baseline (current lifestyle)
    assumptions: Mapped[list] = mapped_column(JSON)
    engine: Mapped[str] = mapped_column(String(40))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class DigitalTwinForecast(Base, TimestampMixin):
    __tablename__ = "digital_twin_forecasts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    twin_state_id: Mapped[str] = mapped_column(ForeignKey("digital_twin_states.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    horizon_months: Mapped[int] = mapped_column(Integer)
    trajectory: Mapped[dict] = mapped_column(JSON)
    engine: Mapped[str] = mapped_column(String(40))


class SimulationScenario(Base, TimestampMixin):
    __tablename__ = "simulation_scenarios"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    twin_state_id: Mapped[str] = mapped_column(ForeignKey("digital_twin_states.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16), default="intervention")  # baseline | intervention
    parameters: Mapped[dict] = mapped_column(JSON)
    horizon_months: Mapped[int] = mapped_column(Integer, default=6)
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    result: Mapped["SimulationResult"] = relationship(back_populates="scenario", uselist=False, cascade="all, delete-orphan")


class SimulationResult(Base, TimestampMixin):
    __tablename__ = "simulation_results"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("simulation_scenarios.id", ondelete="CASCADE"), unique=True)
    trajectory: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)
    engine: Mapped[str] = mapped_column(String(40))
    scenario: Mapped[SimulationScenario] = relationship(back_populates="result")


# ───────────────────────── clinical workflow ─────────────────────────
class ClinicalNote(Base, TimestampMixin):
    __tablename__ = "clinical_notes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    author_name: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text)
    linked_assessment_id: Mapped[str | None] = mapped_column(String(32), nullable=True)


class HealthReport(Base, TimestampMixin):
    __tablename__ = "health_reports"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    generated_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assessment_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(200))
    size_bytes: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    patient_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
