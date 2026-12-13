# Deployment (education / research demos only)

* **Docker (local full stack):** `docker compose up --build` then open http://localhost:8080 (Postgres, API with `alembic upgrade head`, nginx frontend).
* **Frontend on Vercel:** root `frontend/`, build `npm run build`, output `dist`, env `VITE_API_URL=https://<your-api-host>`. `vercel.json` provides SPA rewrites.
* **Backend on Render:** `render.yaml` (Docker). Set `CORS_ORIGINS` to the frontend URL and `DEV_RETURN_RESET_TOKEN=false`. `postgres://` URLs are normalised automatically.
* Set a real `SECRET_KEY`. Leave `DEMO_MODE=true` only for synthetic demos; demo login bypasses passwords.
* Uploaded scans are stored on local disk (`STORAGE_DIR`) or S3 (`STORAGE_BACKEND=s3`, needs `boto3`). Free hosting disks are ephemeral.
* Do not enter real patient data: there is no compliance review (no HIPAA/GDPR claim is made), no ethics approval, and no clinical validation.
