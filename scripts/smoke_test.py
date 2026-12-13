#!/usr/bin/env python3
"""Live smoke test: register -> login -> /me -> wrong password -> weak password -> demo login.

Usage: python scripts/smoke_test.py [BASE_URL]      (default http://127.0.0.1:8000, or the Vite URL to test the proxy too)
Needs only the Python standard library. Exit code 0 = all checks passed.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + "/api" + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:200].decode(errors="replace")}


failures = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   {info}" if info and not ok else ""))
    if not ok:
        failures.append(name)


st, hc = call("GET", "/health-check")
check("API reachable and is HormonIQ", st == 200 and hc.get("app") == "hormoniq", f"status={st} body={hc}")
if st != 200 or hc.get("app") != "hormoniq":
    print(f"\nNothing HormonIQ answered at {BASE}. Something else may be using that port, or the backend is not running.")
    sys.exit(1)

email = f"smoke{int(time.time())}@example.com"
pw = "Str0ngPassw0rd"
st, reg = call("POST", "/auth/register", {"full_name": "Smoke Test", "email": email, "password": pw, "role": "patient", "consent_privacy": True})
check("register (201)", st == 201 and "access_token" in reg, f"status={st} body={reg}")
st, dup = call("POST", "/auth/register", {"full_name": "Smoke Test", "email": email, "password": pw, "role": "patient", "consent_privacy": True})
check("duplicate e-mail rejected", st in (400, 409, 422), f"status={st}")
st, lg = call("POST", "/auth/login", {"email": email, "password": pw})
token = lg.get("access_token")
check("login (200)", st == 200 and bool(token), f"status={st} body={lg}")
st, me = call("GET", "/auth/me", token=token)
check("/auth/me returns the same user", st == 200 and (me.get("email") or me.get("user", {}).get("email")) == email, f"status={st} body={me}")
st, _ = call("POST", "/auth/login", {"email": email, "password": "WrongPass123"})
check("wrong password rejected (401)", st == 401, f"status={st}")
st, _ = call("POST", "/auth/register", {"full_name": "Weak", "email": f"w{email}", "password": "short", "role": "patient", "consent_privacy": True})
check("weak password rejected (422)", st == 422, f"status={st}")
st, _ = call("GET", "/auth/me")
check("/auth/me without token rejected (401)", st == 401, f"status={st}")
st, dm = call("POST", "/auth/demo-login", {"role": "clinician"})
check("demo login (clinician)", st == 200 and "access_token" in dm, f"status={st}")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED: {', '.join(failures)}")
    sys.exit(1)
print("All checks passed.")
