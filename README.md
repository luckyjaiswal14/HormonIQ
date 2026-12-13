<div align="center">

# HormonIQ

**An Explainable AI-Driven Digital Hormonal Twin Framework for Early Risk Prediction and Personalized Preventive Management of PCOS Using Multimodal Learning**

*Understand Your Hormonal Health. Simulate Your Future. Make Informed Decisions.*

![Status](https://img.shields.io/badge/status-research%20prototype-orange)
![Backend](https://img.shields.io/badge/backend-FastAPI%20%7C%20SQLAlchemy%20%7C%20PyTorch-009688)
![Frontend](https://img.shields.io/badge/frontend-React%20%7C%20TypeScript%20%7C%20Vite-3978F6)
![Tests](https://img.shields.io/badge/backend%20tests-42%20passing-16A394)
![Use](https://img.shields.io/badge/use-education%20%26%20research%20only-E76F7A)

</div>

> **Not a medical device.** HormonIQ does not diagnose PCOS, does not give medication advice, and makes no HIPAA or GDPR compliance claim.
> **No trained model ships with this repository.** Every risk value shown out of the box is a labelled *demonstration estimate* from a transparent fixed-weight scorer. Do not enter real patient data.

![HormonIQ landing page](docs/screenshots/landing.png)

---

## Table of contents

1. [Overview](#overview)
2. [What is real and what is a placeholder](#what-is-real-and-what-is-a-placeholder)
3. [Screenshots](#screenshots)
4. [Architecture](#architecture)
5. [Quick start](#quick-start)
6. [Demo accounts and synthetic data](#demo-accounts-and-synthetic-data)
7. [Security and privacy design](#security-and-privacy-design)
8. [Reported research results](#reported-research-results)
9. [Points to verify in the source documents](#points-to-verify-in-the-source-documents)
10. [Plugging in a trained model](#plugging-in-a-trained-model)
11. [Testing](#testing)
12. [Deployment](#deployment)
13. [Project structure](#project-structure)
14. [Known limitations](#known-limitations)
15. [Roadmap](#roadmap)
16. [Responsible use and license](#responsible-use-and-license)

---

## Overview

Polycystic ovary syndrome (PCOS) is heterogeneous and is usually assessed after symptoms appear, with image-only or tabular-only tools that each miss complementary evidence. HormonIQ is a **research clinical decision support prototype** that explores a different framing:

- **Multimodal learning.** Clinical, hormonal, lifestyle and psychological data are combined with ultrasound features through a cross-attention fusion network.
- **Digital hormonal twin.** A patient-specific state-space model forecasts hormonal and metabolic markers under *what-if* lifestyle scenarios.
- **Explainability first.** Global and local SHAP, LIME rules and (when a trained network exists) Grad-CAM++ accompany every model output.
- **Honest labelling.** Every output carries its provenance (*user-entered*, *model-derived*, *simulated*, *reported*, *demo*) and every limitation is visible in the UI, API and PDF reports.

The project is a university research and education artefact. Its purpose is to provide a **well-engineered scaffold** into which a properly trained and validated model can be placed, not to claim clinical performance.

## What is real and what is a placeholder

| Component | Status |
|---|---|
| Authentication, three roles (patient, clinician, research admin), audit log, RBAC, de-identified admin view | Implemented and tested |
| Five-domain data entry with validation, unit conversion, HOMA-IR, GAD-7 / PHQ-8 / PSS-10 scoring | Implemented |
| Ultrasound upload (PNG / JPG / DICOM), quality check, 224×224 preprocessing (bilateral filter, CLAHE, ImageNet normalisation) | Implemented |
| Risk prediction | **Demo scorer**: fixed illustrative weights, clearly labelled. Replaceable by a trained checkpoint ([guide](docs/MODEL_INTEGRATION.md)) |
| Digital twin | Deterministic **baseline** with illustrative coefficients. The uncertainty band is an *assumed envelope*, not a statistical interval |
| Explainability | Exact per-feature terms for the demo scorer. KernelSHAP and LIME run on whichever model is active. Grad-CAM++ is **unavailable** without a trained network and is never faked |
| Research Results page | Numbers **transcribed** from the project's paper draft and presentation, labelled *reported, not reproduced*. ROC curves are illustrative fits to reported AUCs |
| PDF health report | Implemented (ReportLab) |

## Screenshots

| Clinician dashboard | Digital Hormonal Twin |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Twin](docs/screenshots/twin.png) |

| Explainable AI | Research results (reported, not reproduced) |
|---|---|
| ![XAI](docs/screenshots/xai.png) | ![Research](docs/screenshots/research.png) |

All screenshots show **synthetic** demonstration data.

## Architecture

```
┌────────────── React 19 + TypeScript + Vite + Tailwind ──────────────┐
│ Landing · Auth · Dashboard · Data wizard · Ultrasound · Risk · Twin │
│ XAI · CDSS · Analytics · Research · Patients · Reports · Admin      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ REST / JSON (JWT)
┌───────────────────────────────┴─────────────────────────────────────┐
│ FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic                      │
│  routers → services → ml                                            │
│  SQLite (default) or PostgreSQL · local or S3-compatible storage    │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
  ┌─────────────────────────────┴─────────────────────────────┐
  │ ml/  preprocessing · networks · risk_model · twin · xai   │
  └───────────────────────────────────────────────────────────┘
```

**Multimodal network** (`backend/app/ml/networks.py`): a tabular encoder (128-D) and a ResNet-50 image embedding (2048-D, global average pooling) are fused by multi-head cross-attention (queries from tabular features, keys and values from the image), followed by gated residual fusion and a risk head. Training objective: BCE + 0.5·MSE + 1e-4·L2.

**Digital twin**: state **S** = [AMH, LH, FSH, testosterone, glucose, insulin, HOMA-IR, BMI]; controls **U** = [caloric shift, glycaemic-load change, activity, sleep index, adherence]. The baseline uses response time constants of about 3 months (metabolic markers) and 6 months (weight). A GRU forecaster (`GRUTwinNet`) is used automatically if `twin_gru.pt` is provided.

**Model registry**: `get_active_model()` returns the trained checkpoint if and only if one exists in `MODEL_DIR`; otherwise the demo scorer. Output labels follow the active model.

## Quick start

**Requirements:** Python 3.11 to 3.14 and Node 20+. Dependencies are pinned to exact, mutually tested versions (`backend/requirements.txt`, `frontend/package-lock.json`).

**One command (macOS / Linux):**

```bash
./start.sh            # Windows: python scripts/start.py
```

On first run it creates `backend/.venv`, installs the pinned dependencies (several minutes; PyTorch is large), starts the API and the web app on **free ports**, runs an automatic register / login / `/me` smoke test, and prints the URL to open (normally http://127.0.0.1:5173). Press Ctrl-C to stop both servers. Options: `--open` opens the browser, `--no-test` skips the smoke test.

If port 8000 is already taken, the launcher says what is using it and picks the next free port automatically; the web app is pointed at the right one. To free 8000 instead: `lsof -nP -iTCP:8000 -sTCP:LISTEN`, then `kill <PID>`.

**Manual start (two terminals):**

```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000               # API docs: http://127.0.0.1:8000/docs

# 2. Frontend
cd frontend
npm install
npm run dev                                     # http://127.0.0.1:5173 (proxies /api to :8000)
# if the API is on another port:  VITE_PROXY_TARGET=http://127.0.0.1:8001 npm run dev
```

**Check that authentication works** (API must be running): `python scripts/smoke_test.py [BASE_URL]`. Pass the web app URL to test the proxy as well.

**Troubleshooting**
- *"Cannot reach the HormonIQ API"* on the login or sign-up form: the backend is not running, or something else is answering on that port. Use `./start.sh`, or check `http://127.0.0.1:8000/api/health-check`, which must return `"app":"hormoniq"`.
- `[Errno 48] Address already in use`: another process owns the port (often an earlier uvicorn). See above.
- `pip install` timed out: run the same command again; downloads resume from the cache.

**Docker (API + Postgres + nginx frontend):**

```bash
docker compose up --build        # http://localhost:8080
```

Configuration lives in `backend/.env.example` (copy to `.env`). Run migrations explicitly with `alembic upgrade head`.

## Demo accounts and synthetic data

With `DEMO_MODE=true` (default) the app seeds three clearly labelled **synthetic** patients with six months of generated history, synthetic phantom ultrasound images, assessments, twin states and scenarios:

| Patient | Demo-score profile |
|---|---|
| A | High |
| B | Intermediate |
| C | Low |

The login page offers one-click demo sessions for **Patient**, **Clinician** and **Research admin**. Demo login bypasses passwords by design; disable it with `DEMO_MODE=false` anywhere other than a local demo.

## Security and privacy design

- Roles: `patient`, `clinician`, `research_admin`. Self-registration allows only patient and clinician.
- A clinician sees only patients who granted access or whom they created. Foreign records return `404`.
- The research admin sees **de-identified** data only, and a demo admin sees only synthetic data.
- Passwords: minimum 10 characters with upper case, lower case and a digit; bcrypt hashing. JWTs have a server-side revocation list.
- Every sensitive read or write is recorded in an audit log.
- Password-reset tokens are returned in the response only when `DEV_RETURN_RESET_TOKEN=true` (development). Set it to `false` for any shared deployment.
- Uploads are type-checked and size-limited. The trained-checkpoint loader uses `torch.load(weights_only=False)`, so **only load checkpoints you produced yourself**.
- No HIPAA or GDPR compliance is claimed. This software has had no ethics review and no clinical validation.

## Reported research results

The **Research Results** page reproduces figures from the project's paper draft and internship presentation. They are experimental results **reported by the authors**. They are **not reproduced** by this application, which contains no trained model, and they are **not clinical-validation evidence**.

| Metric (test set, as reported) | Value |
|---|---|
| Accuracy | 92.65 % |
| Sensitivity | 93.20 % |
| Specificity | 92.10 % |
| F1-score | 92.65 % |
| ROC-AUC | 0.9620 |

The reported ablation accuracies (83.20 / 88.50 / 89.40 / 91.10 / 92.65 %) are likewise displayed as reported. The confusion matrix shows normalised rates derived from the reported sensitivity and specificity, because absolute counts are not given in the source documents. The ROC curves are illustrative equal-variance binormal curves constructed to match the reported AUCs; the source reports AUC values, not the underlying points.

## Points to verify in the source documents

Preparing the results page surfaced several items that the authors should check before relying on or publishing the numbers:

1. The ablation accuracies 83.20 % and 88.50 % are identical to the VGG16 and Saini baseline accuracies. Confirm that this is not a transcription or copy error.
2. Reported test precision equals specificity (92.10) and F1 equals accuracy (92.65). This is unusual and should be reconciled with the confusion matrix.
3. The paper states that *synthetic multimodal pairing* was used for fusion pre-training. Dataset size, patient-level splits, calibration and external validation are not described.
4. The presentation's wording "clinically validated" is not supported by the evaluation described in the paper.

## Plugging in a trained model

Place a checkpoint at `backend/model_store/multimodal_pcos.pt` (and optionally `twin_gru.pt`) and restart the API. The app switches over automatically, removes the demo label, and enables Grad-CAM++. The checkpoint format (config, state dict, feature names, preprocessor, reference sample, metadata) is specified in [`docs/MODEL_INTEGRATION.md`](docs/MODEL_INTEGRATION.md). Before trusting any checkpoint, report patient-level splits, data provenance, calibration, external validation and subgroup performance.

## Testing

```bash
cd backend && pytest -q            # 42 tests: ML modules, API, auth, RBAC, checkpoint loading
cd frontend && npx tsc -b && npm run build
```

Verified so far: backend tests, database migration (`alembic upgrade head`), frontend type-check and production build, and manual browser checks of the landing, auth, patient, clinician and research-admin screens with no console errors. **Not yet verified:** Docker image builds, PostgreSQL runs, mobile layout, dark-mode polish, and any real trained checkpoint.

## Deployment

See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for Docker Compose, Vercel (frontend) and Render (backend) instructions. Deploy only for synthetic-data demonstrations.

## Project structure

```
HormonIQ/
├── backend/
│   ├── app/
│   │   ├── routers/      # auth, patients, health, ultrasound, prediction, twin, xai, reports, research, analytics, demo
│   │   ├── services/     # records, storage, PDF report, demo seeding, model registry
│   │   ├── ml/           # preprocessing, networks, risk model, twin, XAI
│   │   ├── models.py     # SQLAlchemy entities
│   │   └── security.py   # auth, RBAC, de-identification, audit
│   ├── alembic/          # migrations
│   └── tests/
├── frontend/
│   └── src/              # pages, components, lib (api, auth, theme, queries)
├── scripts/              # start.py (launcher), smoke_test.py (live auth check)
├── start.sh              # one-command launcher
├── docs/                 # MODEL_INTEGRATION.md, DEPLOYMENT.md, screenshots
├── docker-compose.yml
└── render.yaml
```

## Known limitations

- The demo score is an index, not a calibrated probability.
- Twin coefficients are illustrative and not fitted to patient data; the uncertainty envelope is assumed.
- Ultrasound "candidate region" overlays are exploratory image processing, not a lesion detector.
- Grad-CAM++ is withheld until a trained network exists.
- No prospective or external validation, no ethics approval, no regulatory assessment.

## Roadmap

1. Train and evaluate the multimodal network on a documented, patient-level-split dataset with calibration and external validation.
2. Fit twin parameters to longitudinal data and replace the assumed uncertainty envelope with a validated one.
3. Add a held-out evaluation harness that regenerates the Research Results page from computed, not transcribed, metrics.
4. Ethics review and clinician usability study.

## Responsible use and license

HormonIQ is a university research and education project. It must not be used for clinical decisions, and it must not be marketed or sold as a product.

**License:** not yet specified. Add a `LICENSE` file before others reuse the code.
