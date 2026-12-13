#!/usr/bin/env python3
"""One-command launcher for HormonIQ (macOS / Linux / Windows).

    python scripts/start.py            # set up (first run only), start API + web app, run smoke test
    python scripts/start.py --no-test  # skip the smoke test
    python scripts/start.py --open     # also open the browser

* Creates backend/.venv and installs backend/requirements.txt (re-installs only when that file changes).
* Runs `npm install` in frontend/ if needed.
* Picks FREE ports: the API starts at 8000 and the web app at 5173; if a port is busy the next free one is used
  and the web app is automatically pointed at the right API port.
* Waits until the API reports it is really HormonIQ, then runs scripts/smoke_test.py (register, login, /me).
* Ctrl-C stops everything.
"""
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
VENV = BACKEND / ".venv"
IS_WIN = os.name == "nt"
VPY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
args = set(sys.argv[1:])


def say(msg):
    print(f"\033[1;36m[HormonIQ]\033[0m {msg}", flush=True)


def die(msg):
    print(f"\033[1;31m[HormonIQ] ERROR:\033[0m {msg}", flush=True)
    sys.exit(1)


def port_free(port):
    for host in ("127.0.0.1", "0.0.0.0"):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
            try:
                s.bind((host, port))
            except OSError:
                return False
    return True


def free_port(start):
    for p in range(start, start + 50):
        if port_free(p):
            return p
    die(f"No free port found in {start}-{start + 49}.")


def who_uses(port):
    if shutil.which("lsof"):
        out = subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.strip().splitlines()
        return out[1] if len(out) > 1 else ""
    return ""


def get_json(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def wait_for(url, proc, label, check, seconds=120):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if proc.poll() is not None:
            return False
        try:
            if check(get_json(url)):
                return True
        except Exception:
            pass
        time.sleep(0.7)
    return False


# ---- 1. prerequisites ------------------------------------------------------------------------------------------
if sys.version_info < (3, 11):
    die(f"Python 3.11 or newer is required (this is {sys.version.split()[0]}). Install it from python.org or Homebrew.")
if not shutil.which("node") or not shutil.which("npm"):
    die("Node.js 20+ and npm are required. Install from https://nodejs.org")

# ---- 2. backend environment ------------------------------------------------------------------------------------
if not VPY.exists():
    say("Creating Python virtual environment (backend/.venv) ...")
    subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
req = BACKEND / "requirements.txt"
stamp = VENV / ".req-hash"
digest = hashlib.sha256(req.read_bytes()).hexdigest()
if not stamp.exists() or stamp.read_text() != digest:
    say("Installing backend dependencies (first run takes several minutes: PyTorch is large) ...")
    r = subprocess.run([str(VPY), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req)])
    if r.returncode != 0:
        die("pip install failed. Scroll up for the reason. A network time-out is the usual cause: just run this command again.")
    stamp.write_text(digest)

# ---- 3. frontend dependencies ---------------------------------------------------------------------------------
if not (FRONTEND / "node_modules").exists():
    say("Installing frontend dependencies (npm install) ...")
    if subprocess.run(["npm", "install"], cwd=FRONTEND, shell=IS_WIN).returncode != 0:
        die("npm install failed.")

# ---- 4. ports -------------------------------------------------------------------------------------------------
api_port = free_port(8000)
if api_port != 8000:
    say(f"Port 8000 is already in use ({who_uses(8000) or 'unknown program'}). Using port {api_port} instead.")
    say("To free 8000 instead:  lsof -nP -iTCP:8000 -sTCP:LISTEN   then   kill <PID>")
web_port = free_port(5173)
if web_port != 5173:
    say(f"Port 5173 is busy. Using {web_port} for the web app.")

procs = []


def _signal_group(p, sig):
    try:
        if IS_WIN:
            p.terminate() if sig == signal.SIGTERM else p.kill()
        else:
            os.killpg(os.getpgid(p.pid), sig)  # children run in their own process group (npm -> node)
    except (ProcessLookupError, PermissionError):
        pass


def stop_all(*_):
    for p in procs:
        if p.poll() is None:
            _signal_group(p, signal.SIGTERM)
    for p in procs:
        try:
            p.wait(timeout=8)
        except Exception:
            _signal_group(p, signal.SIGKILL if not IS_WIN else signal.SIGTERM)


def _on_term(*_):
    raise KeyboardInterrupt


signal.signal(signal.SIGTERM, _on_term)
if hasattr(signal, "SIGHUP"):
    signal.signal(signal.SIGHUP, _on_term)


try:
    # ---- 5. API ----------------------------------------------------------------------------------------------------
    say(f"Starting API on http://127.0.0.1:{api_port} ...")
    api_log = open(ROOT / "backend" / "api.log", "w")
    api = subprocess.Popen([str(VPY), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
                           cwd=BACKEND, stdout=api_log, stderr=subprocess.STDOUT, start_new_session=not IS_WIN)
    procs.append(api)
    if not wait_for(f"http://127.0.0.1:{api_port}/api/health-check", api, "api", lambda j: j.get("app") == "hormoniq"):
        api_log.flush()
        tail = (ROOT / "backend" / "api.log").read_text()[-2500:]
        die(f"The API did not start. Last log lines (backend/api.log):\n{tail}")
    say("API is up (database tables created and demo data seeded on first start).")

    # ---- 6. web app ------------------------------------------------------------------------------------------------
    say(f"Starting web app on http://127.0.0.1:{web_port} ...")
    env = dict(os.environ, VITE_PROXY_TARGET=f"http://127.0.0.1:{api_port}")
    web_log = open(ROOT / "frontend" / "web.log", "w")
    web = subprocess.Popen(["npx", "vite", "--host", "127.0.0.1", "--port", str(web_port), "--strictPort"], cwd=FRONTEND, env=env,
                           stdout=web_log, stderr=subprocess.STDOUT, shell=IS_WIN, start_new_session=not IS_WIN)
    procs.append(web)
    ok = wait_for(f"http://127.0.0.1:{web_port}/api/health-check", web, "web", lambda j: j.get("app") == "hormoniq")
    if not ok:
        die("The web app did not start or cannot reach the API. See frontend/web.log")

    # ---- 7. smoke test ---------------------------------------------------------------------------------------------
    if "--no-test" not in args:
        say("Running auth smoke test through the web app's proxy (register, login, /me) ...")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "smoke_test.py"), f"http://127.0.0.1:{web_port}"])
        if r.returncode != 0:
            die("Smoke test failed (details above).")

    url = f"http://127.0.0.1:{web_port}"
    print(f"\n\033[1;32m  HormonIQ is running ->  {url}\033[0m\n  API docs: http://127.0.0.1:{api_port}/docs\n  Press Ctrl-C to stop.\n", flush=True)
    if "--open" in args:
        webbrowser.open(url)
    while all(p.poll() is None for p in procs):
        time.sleep(1)
    die("A server process exited unexpectedly. See backend/api.log and frontend/web.log")
except KeyboardInterrupt:
    say("Stopping ...")
finally:
    stop_all()
