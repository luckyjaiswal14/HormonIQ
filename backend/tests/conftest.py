import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="hormoniq-test-")
os.environ.update(DATABASE_URL=f"sqlite:///{_tmp}/test.db", STORAGE_DIR=f"{_tmp}/storage", MODEL_DIR=f"{_tmp}/models", SEED_DEMO_ON_STARTUP="false",
                  SECRET_KEY="test-secret-key-not-for-production-use-0123456789", DEMO_MODE="true", MAX_UPLOAD_MB="1")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

PW = "Str0ngPassw0rd!"


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


def register(client, email, role="patient", name="Test User"):
    r = client.post("/api/auth/register", json={"email": email, "password": PW, "full_name": name, "role": role, "consent_privacy": True})
    assert r.status_code == 201, r.text
    j = r.json()
    return {"Authorization": f"Bearer {j['access_token']}"}, j["user"]


@pytest.fixture()
def patient(client):
    import uuid
    h, u = register(client, f"p-{uuid.uuid4().hex[:8]}@example.org")
    return h, u["patient_id"]


@pytest.fixture()
def clinician(client):
    import uuid
    h, u = register(client, f"c-{uuid.uuid4().hex[:8]}@example.org", role="clinician", name="Dr Test")
    return h, u


def fill_patient(client, h, pid):
    """Save a realistic set of records via the real API."""
    ok = lambda r: (r.status_code in (200, 201), r.text)  # noqa: E731
    r = client.post("/api/health/clinical", headers=h, json=dict(patient_id=pid, measured_on="2026-11-01", age=27, bmi=29.5, waist_hip_ratio=0.88, cycle_regularity="irregular",
                                                                  bp_systolic=124, bp_diastolic=80, mfg_score=11)); assert ok(r)[0], r.text
    r = client.post("/api/health/hormonal", headers=h, json=dict(patient_id=pid, test_date="2026-11-02", entries=[
        dict(analyte="amh", value=7.1, unit="ng/mL"), dict(analyte="lh", value=12, unit="mIU/mL"), dict(analyte="fsh", value=5, unit="mIU/mL"),
        dict(analyte="total_testosterone", value=2.2, unit="nmol/L"), dict(analyte="free_testosterone", value=2.6, unit="pg/mL"),
        dict(analyte="fasting_glucose", value=5.4, unit="mmol/L"), dict(analyte="fasting_insulin", value=17, unit="µIU/mL")])); assert ok(r)[0], r.text
    r = client.post("/api/health/lifestyle", headers=h, json=dict(patient_id=pid, recorded_on="2026-11-03", caloric_intake=2300, glycemic_load=150, activity_met_min=700, sleep_hours=6.2, sleep_efficiency=80)); assert ok(r)[0], r.text
    r = client.post("/api/health/psychological", headers=h, json=dict(patient_id=pid, assessed_on="2026-11-03", instrument="gad7", responses=[1, 1, 2, 1, 0, 1, 1])); assert ok(r)[0], r.text
