from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import Base, SessionLocal, engine
from .routers import analytics, auth, demo, health, patients, prediction, reports, research, twin, ultrasound, xai

log = logging.getLogger("hormoniq")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.auto_create_tables:
        Base.metadata.create_all(engine)
    if s.demo_mode and s.seed_demo_on_startup:
        from .services.demo import seed_demo
        with SessionLocal() as db:
            try:
                if seed_demo(db):
                    log.info("Seeded synthetic demonstration data")
            except Exception:  # noqa: BLE001
                log.exception("Demo seeding failed")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="HormonIQ API", version="1.0.0", lifespan=lifespan,
                  description="Research-prototype clinical decision support API with a Digital Hormonal Twin. Not a medical device; outputs are not diagnoses.")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$", allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def sec_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        errs = []
        for e in exc.errors():
            loc = ".".join(str(x) for x in e["loc"] if x not in ("body", "query"))
            errs.append({"field": loc, "message": str(e["msg"]).removeprefix("Value error, ")})
        return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errs})

    for r in (auth, patients, health, ultrasound, prediction, twin, xai, reports, research, analytics, demo):
        app.include_router(r.router, prefix="/api")

    @app.get("/api/health-check", tags=["meta"])
    def hc():
        return {"status": "ok", "app": "hormoniq", "demo_mode": s.demo_mode}

    return app


app = create_app()
