"""Register -> login -> /me round trip plus the failure cases a user is most likely to hit."""
import uuid


def _body(email, pw="Str0ngPassw0rd", role="patient"):
    return {"full_name": "Smoke Test", "email": email, "password": pw, "role": role, "consent_privacy": True}


def test_register_login_me(client):
    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json=_body(email))
    assert r.status_code == 201 and r.json()["access_token"]
    assert client.post("/api/auth/register", json=_body(email)).status_code in (400, 409, 422)
    r = client.post("/api/auth/login", json={"email": email, "password": "Str0ngPassw0rd"})
    assert r.status_code == 200
    tok = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200 and (me.json().get("email") or me.json()["user"]["email"]) == email
    assert client.post("/api/auth/login", json={"email": email, "password": "WrongPass123"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_register_rejects_weak_password_and_admin_role(client):
    assert client.post("/api/auth/register", json=_body("weak@example.com", pw="short")).status_code == 422
    assert client.post("/api/auth/register", json=_body("adm@example.com", role="research_admin")).status_code in (400, 403, 422)


def test_long_password_does_not_crash(client):
    # bcrypt 5 raises on >72 bytes; the app must reject cleanly, never 500
    r = client.post("/api/auth/register", json=_body("long@example.com", pw="Aa1" + "x" * 100))
    assert r.status_code in (201, 422)


def test_health_check_identifies_app(client):
    assert client.get("/api/health-check").json()["app"] == "hormoniq"
