import io
import uuid

import numpy as np
import pytest

from app.ml import image_preprocessing as ip
from tests.conftest import PW, fill_patient, register


def test_register_login_me_logout_revokes_token(client):
    email = f"u-{uuid.uuid4().hex[:6]}@example.org"
    h, u = register(client, email)
    assert client.get("/api/auth/me", headers=h).json()["email"] == email
    login = client.post("/api/auth/login", json={"email": email, "password": PW}); assert login.status_code == 200
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401  # token revoked
    assert client.post("/api/auth/login", json={"email": email, "password": "wrong"}).status_code == 401


def test_password_policy_and_privacy_consent_required(client):
    base = dict(email="weak@example.org", full_name="Weak", role="patient", consent_privacy=True)
    assert client.post("/api/auth/register", json={**base, "password": "short"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "password": PW, "consent_privacy": False}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "password": PW, "role": "research_admin"}).status_code == 422  # not self-assignable


def test_protected_routes_require_auth(client):
    assert client.get("/api/patients").status_code == 401
    assert client.get("/api/research/metrics").status_code == 401


def test_password_reset_flow(client):
    email = f"r-{uuid.uuid4().hex[:6]}@example.org"; register(client, email)
    tok = client.post("/api/auth/forgot-password", json={"email": email}).json()["dev_reset_token"]
    assert client.post("/api/auth/reset-password", json={"token": tok, "password": "An0therStrongPass"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": tok, "password": "An0therStrongPass"}).status_code == 400  # single use
    assert client.post("/api/auth/login", json={"email": email, "password": "An0therStrongPass"}).status_code == 200
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.org"}).json()
    assert "dev_reset_token" not in unknown  # no account enumeration


def test_patient_data_isolation(client, patient):
    h1, p1 = patient
    h2, p2 = register(client, f"o-{uuid.uuid4().hex[:6]}@example.org")[0], None
    p2 = client.get("/api/auth/me", headers=h2).json()["patient_id"]
    fill_patient(client, h1, p1)
    for path in (f"/api/patients/{p1}", f"/api/patients/{p1}/summary", f"/api/health/history/{p1}", f"/api/prediction/history/{p1}", f"/api/analytics/{p1}", f"/api/digital-twin/{p1}"):
        assert client.get(path, headers=h2).status_code == 404, path
    assert client.post("/api/health/lifestyle", headers=h2, json=dict(patient_id=p1, recorded_on="2026-11-03", caloric_intake=2000)).status_code == 404
    assert client.post("/api/prediction/pcos-risk", headers=h2, json={"patient_id": p1}).status_code == 404
    listing = client.get("/api/patients", headers=h2).json()
    assert [i["id"] for i in listing["items"]] == [p2]


def test_clinician_access_requires_patient_grant_and_can_be_revoked(client, patient, clinician):
    hp, pid = patient; hc, cu = clinician
    assert client.get(f"/api/patients/{pid}", headers=hc).status_code == 404
    assert client.post(f"/api/patients/{pid}/clinicians", headers=hp, json={"clinician_email": cu["email"]}).status_code == 201
    assert client.get(f"/api/patients/{pid}", headers=hc).status_code == 200
    note = client.post(f"/api/patients/{pid}/notes", headers=hc, json={"body": "Reviewed trend."}); assert note.status_code == 201
    assert client.post(f"/api/patients/{pid}/notes", headers=hp, json={"body": "x"}).status_code == 403  # patients cannot author clinician notes
    rid = client.get(f"/api/patients/{pid}/clinicians", headers=hp).json()[0]["relationship_id"]
    assert client.delete(f"/api/patients/{pid}/clinicians/{rid}", headers=hp).status_code == 200
    assert client.get(f"/api/patients/{pid}", headers=hc).status_code == 404


def test_clinician_created_patient_and_profile_history(client, clinician):
    hc, _ = clinician
    r = client.post("/api/patients", headers=hc, json={"full_name": "Created Patient", "age": 30, "height_cm": 165, "weight_kg": 70}); assert r.status_code == 201
    pid = r.json()["id"]
    up = client.put(f"/api/patients/{pid}", headers=hc, json={"weight_kg": 68, "waist_hip_ratio": 0.85}).json()
    assert up["weight_kg"] == 68
    hist = client.get(f"/api/patients/{pid}/history", headers=hc).json()
    assert hist and "weight_kg" in hist[0]["changes"]
    assert client.get(f"/api/health/history/{pid}", headers=hc).json()["clinical"][0]["waist_hip_ratio"] == 0.85  # profile edit mirrors into longitudinal record


def test_research_admin_sees_deidentified_only(client):
    ha = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "research_admin"}).json().get("access_token", "")}
    # demo seed disabled in tests -> seed explicitly
    from app.db import SessionLocal
    from app.services.demo import seed_demo
    with SessionLocal() as db:
        seed_demo(db)
    ha = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "research_admin"}).json()["access_token"]}
    items = client.get("/api/patients", headers=ha).json()["items"]
    assert len(items) == 3 and all(i["deidentified"] and "Synthetic" not in i["full_name"] and i["full_name"].startswith("Participant") for i in items)
    d = client.get(f"/api/patients/{items[0]['id']}", headers=ha).json()
    assert "medical_history" not in d and "date_of_birth" not in d
    assert client.put(f"/api/patients/{items[0]['id']}", headers=ha, json={"age": 30}).status_code in (403, 404)
    assert client.post("/api/reports/generate", headers=ha, json={"patient_id": items[0]["id"]}).status_code == 403
    assert client.get("/api/admin/audit", headers=ha).status_code == 200
    hp = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "patient"}).json()["access_token"]}
    assert client.get("/api/admin/audit", headers=hp).status_code == 403


def test_demo_data_is_labelled_synthetic_and_isolated_from_real_accounts(client, patient):
    hc = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "clinician"}).json()["access_token"]}
    items = client.get("/api/patients", headers=hc).json()["items"]
    assert len(items) == 3 and all(i["is_synthetic"] for i in items)
    hp, pid = patient
    assert all(i["id"] != pid for i in items)
    assert client.get(f"/api/patients/{items[0]['id']}", headers=hp).status_code == 404  # real patient cannot see demo patient


def test_hormonal_validation_units_and_derived_values(client, patient):
    h, pid = patient
    bad = client.post("/api/health/hormonal", headers=h, json=dict(patient_id=pid, test_date="2026-11-02", entries=[dict(analyte="amh", value=5, unit="furlongs")]))
    assert bad.status_code == 422
    bad = client.post("/api/health/hormonal", headers=h, json=dict(patient_id=pid, test_date="2026-11-02", entries=[dict(analyte="fasting_glucose", value=9000, unit="mg/dL")]))
    assert bad.status_code == 422
    fut = client.post("/api/health/hormonal", headers=h, json=dict(patient_id=pid, test_date="2999-01-01", entries=[dict(analyte="amh", value=5, unit="ng/mL")]))
    assert fut.status_code == 422
    ok = client.post("/api/health/hormonal", headers=h, json=dict(patient_id=pid, test_date="2026-11-02", entries=[
        dict(analyte="lh", value=10, unit="mIU/mL"), dict(analyte="fsh", value=5, unit="mIU/mL"), dict(analyte="fasting_glucose", value=100, unit="mg/dL"), dict(analyte="fasting_insulin", value=10, unit="µIU/mL")]))
    assert ok.status_code == 201
    d = {x["analyte"]: x["value"] for x in ok.json()["derived"]}
    assert d["lh_fsh_ratio"] == 2.0 and d["homa_ir"] == round(100 * 10 / 405, 2)


def test_clinical_and_psychological_validation(client, patient):
    h, pid = patient
    assert client.post("/api/health/clinical", headers=h, json=dict(patient_id=pid, measured_on="2026-11-01", bp_systolic=80, bp_diastolic=120)).status_code == 422
    assert client.post("/api/health/clinical", headers=h, json=dict(patient_id=pid, measured_on="2026-11-01")).status_code == 422
    r = client.post("/api/health/psychological", headers=h, json=dict(patient_id=pid, assessed_on="2026-11-01", instrument="phq8", responses=[3] * 8)); assert r.status_code == 201
    assert r.json()["total"] == 24 and r.json()["band"] == "severe" and "not a diagnosis" in r.json()["message"]
    assert client.post("/api/health/psychological", headers=h, json=dict(patient_id=pid, assessed_on="2026-11-01", instrument="gad7", responses=[1, 2])).status_code == 422
    assert client.post("/api/health/psychological", headers=h, json=dict(patient_id=pid, assessed_on="2026-11-01", instrument="pss10", total=41)).status_code == 422


def _png(seed=3):
    return ip.encode_png(ip.synthetic_phantom(seed))


def test_ultrasound_upload_validation_and_analysis(client, patient):
    h, pid = patient
    def up(name, data, **extra):
        return client.post("/api/ultrasound/upload", headers=h, data={"patient_id": pid, "scan_date": "2026-11-01", **extra}, files={"file": (name, data, "application/octet-stream")})
    assert up("x.exe", b"MZ....").status_code == 415
    assert up("fake.png", b"this is not a png at all").status_code == 422     # extension spoof
    assert up("big.png", _png() + b"\0" * (2 * 1024 * 1024)).status_code == 413   # MAX_UPLOAD_MB=1 in tests
    assert up("neg.png", _png(), afc_left="-3").status_code == 422
    r = up("../../etc/passwd.png", _png(), afc_left="14", afc_right="12"); assert r.status_code == 201, r.text
    sid = r.json()["id"]; assert "passwd" not in r.json().get("sha256", "") and r.json()["width"] == 400
    a = client.post(f"/api/ultrasound/{sid}/analyze", headers=h).json()["analysis"]
    assert a["preprocessing"]["size"] == 224 and a["preprocessing"]["training_augmentation_applied"] is False
    assert a["model_status"] == "unavailable" and "No trained ultrasound model" in a["model_output"]["message"]   # never silently fabricated
    for kind in ("original", "resized", "bilateral", "clahe", "overlay"):
        img = client.get(f"/api/ultrasound/{sid}/image?kind={kind}", headers=h); assert img.status_code == 200 and img.content[:4] == b"\x89PNG"
    h2 = register(client, f"o-{uuid.uuid4().hex[:6]}@example.org")[0]
    assert client.get(f"/api/ultrasound/{sid}/image", headers=h2).status_code == 404
    assert client.post("/api/xai/gradcam", headers=h, json={"scan_id": sid}).json()["status"] == "unavailable"


def test_risk_requires_enough_data_and_is_labelled_demo(client, patient):
    h, pid = patient
    r = client.post("/api/prediction/pcos-risk", headers=h, json={"patient_id": pid}); assert r.status_code == 422
    fill_patient(client, h, pid)
    r = client.post("/api/prediction/pcos-risk", headers=h, json={"patient_id": pid}); assert r.status_code == 201, r.text
    j = r.json()
    assert j["output_kind"] == "demo_estimate" and "DEMONSTRATION ESTIMATE" in j["label"] and j["model"]["kind"] == "demo"
    assert 0 <= j["score_low"] <= j["score"] <= j["score_high"] <= 1 and "ultrasound" in j["modalities_missing"] and j["missing"]
    hist = client.get(f"/api/prediction/history/{pid}", headers=h).json(); assert len(hist) == 1 and hist[0]["id"] == j["id"]
    assert client.get("/api/prediction/model-info", headers=h).json()["clinically_validated"] is False


def test_demo_scorer_responds_to_inputs_and_missing_data_not_imputed():
    from app.ml.risk_model import DemoRiskModel
    m = DemoRiskModel()
    hi = m.predict({"amh": 9, "lh_fsh_ratio": 3, "afc_mean": 20, "mfg_score": 15, "cycle_irregular": 1}).score
    lo = m.predict({"amh": 1.5, "lh_fsh_ratio": 0.8, "afc_mean": 5, "mfg_score": 1, "cycle_irregular": 0}).score
    assert hi > 0.7 > 0.3 > lo
    out = m.predict({"amh": 5.0, "bmi": 25})
    assert "afc_mean" in out.missing and "afc_mean" not in out.features_used and out.completeness < 0.5 and out.confidence != "moderate"


def test_twin_initialisation_requires_real_data_then_simulates_and_compares(client, patient):
    h, pid = patient
    r = client.post("/api/digital-twin/initialize", headers=h, json={"patient_id": pid}); assert r.status_code == 422 and r.json()["detail"]["missing"]
    fill_patient(client, h, pid)
    t = client.post("/api/digital-twin/initialize", headers=h, json={"patient_id": pid}); assert t.status_code == 201, t.text
    t = t.json(); assert set(t["state"]) == {"amh", "lh", "fsh", "testosterone", "glucose", "insulin", "homa_ir", "bmi"}
    assert t["state"]["testosterone"] == pytest.approx(2.2 * 28.84, rel=1e-3) and t["state"]["glucose"] == pytest.approx(5.4 * 18.016, rel=1e-3)  # unit conversion
    assert len(t["scenarios"]) == 1 and t["scenarios"][0]["kind"] == "baseline" and "RESEARCH-MODEL PROJECTION" in t["label"]
    body = dict(patient_id=pid, name="Research scenario", glycemic_load_change_pct=-30, activity_delta_met_min=1000, horizon_months=6)
    a = client.post("/api/digital-twin/simulate", headers=h, json=body).json(); b = client.post("/api/digital-twin/simulate", headers=h, json=body).json()
    assert a["trajectory"]["series"] == b["trajectory"]["series"]  # deterministic
    assert a["summary"]["insulin"]["vs_baseline_delta"] < 0 and a["trajectory"]["risk_projection"]["kind"] == "demo_estimate"
    m3 = client.post("/api/digital-twin/simulate", headers=h, json={**body, "horizon_months": 3}).json(); assert m3["trajectory"]["months"] == [0, 1, 2, 3]
    assert client.post("/api/digital-twin/simulate", headers=h, json={**body, "glycemic_load_change_pct": -99}).status_code == 422
    assert len(client.get(f"/api/digital-twin/scenarios/{pid}", headers=h).json()) == 4
    assert client.get(f"/api/digital-twin/forecast/{pid}", headers=h).json()["horizon_months"] == 6
    base_id = t["scenarios"][0]["id"]; assert client.delete(f"/api/digital-twin/scenarios/{base_id}", headers=h).status_code == 409


def test_xai_endpoints_use_real_attributions(client, patient):
    h, pid = patient; fill_patient(client, h, pid)
    aid = client.post("/api/prediction/pcos-risk", headers=h, json={"patient_id": pid}).json()["id"]
    s = client.post("/api/xai/shap", headers=h, json={"assessment_id": aid}).json()
    assert s["status"] == "ok" and s["additivity_gap"] < 0.02 and s["missing"] and "SYNTHETIC reference" in s["scope_note"]
    assert abs(s["base_value"] + sum(c["shap"] for c in s["contributions"]) - s["prediction"]) < 0.02
    l = client.post("/api/xai/lime", headers=h, json={"assessment_id": aid}).json(); assert l["status"] == "ok" and l["rules"]
    g = client.get("/api/xai/global", headers=h).json(); assert g["ranking"] and g["ranking"][0]["mean_abs_shap"] >= g["ranking"][-1]["mean_abs_shap"]
    rep = client.get(f"/api/xai/report/{aid}", headers=h).json(); assert rep["gradcam"]["available"] is False
    assert client.post("/api/xai/shap", headers=register(client, f"x-{uuid.uuid4().hex[:6]}@example.org")[0], json={"assessment_id": aid}).status_code == 404


def test_report_generation_and_download_authorisation(client, patient):
    h, pid = patient; fill_patient(client, h, pid)
    client.post("/api/prediction/pcos-risk", headers=h, json={"patient_id": pid}); client.post("/api/digital-twin/initialize", headers=h, json={"patient_id": pid})
    r = client.post("/api/reports/generate", headers=h, json={"patient_id": pid}); assert r.status_code == 201, r.text
    d = client.get(f"/api/reports/{r.json()['id']}/download", headers=h); assert d.status_code == 200 and d.content[:5] == b"%PDF-" and d.headers["content-type"] == "application/pdf"
    h2 = register(client, f"o-{uuid.uuid4().hex[:6]}@example.org")[0]
    assert client.get(f"/api/reports/{r.json()['id']}/download", headers=h2).status_code == 404


def test_research_metrics_are_labelled_as_reported(client, patient):
    h, _ = patient
    m = client.get("/api/research/metrics", headers=h).json()
    assert m["title"] == "Research Results Reference Dashboard" and "NOT REPRODUCED" in m["provenance"]["status"]
    assert m["headline"]["accuracy"] == 92.65 and m["headline"]["sensitivity"] == 93.20 and m["headline"]["specificity"] == 92.10 and m["headline"]["roc_auc"] == 0.962
    assert [a["accuracy"] for a in m["ablation"]] == [83.20, 88.50, 89.40, 91.10, 92.65]
    assert "illustrative" in m["roc"]["illustrative_note"].lower() and "not reported" in m["confusion"]["note"]


def test_analytics_returns_only_saved_data(client, patient):
    h, pid = patient
    assert client.get(f"/api/analytics/{pid}", headers=h).json()["biomarkers"] == {}
    fill_patient(client, h, pid)
    a = client.get(f"/api/analytics/{pid}", headers=h).json()
    assert a["biomarkers"]["amh"][0]["value"] == 7.1 and a["clinical"]["bmi"][0]["value"] == 29.5 and a["completeness"]["overall"] > 0
    assert client.get(f"/api/analytics/{pid}?start=2027-01-01", headers=h).json()["biomarkers"] == {}


def test_audit_log_records_access(client, patient):
    h, pid = patient; client.get(f"/api/patients/{pid}", headers=h)
    ha = {"Authorization": "Bearer " + client.post("/api/auth/demo-login", json={"role": "research_admin"}).json()["access_token"]}
    acts = {a["action"] for a in client.get("/api/admin/audit?limit=300", headers=ha).json()}
    assert {"auth.register", "patient.view"} <= acts
