"""FastAPI application entry point.

Run (from the `backend` folder):  uvicorn app.main:app --reload
"""
from __future__ import annotations

import json
import logging
import math
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, Request
from fastapi.encoders import ENCODERS_BY_TYPE
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_data import router as data_router
from app.api.routes_dr import router as dr_router
from app.core.config import get_settings
from app.database.session import SessionLocal, init_db
from app.services import analytics
from app.services.datastore import generate_and_store, store

logger = logging.getLogger("dr_platform")

# numpy scalars -> plain Python for JSON serialisation
for _t, _f in ((np.integer, int), (np.int64, int), (np.int32, int), (np.floating, float), (np.float64, float),
               (np.float32, float), (np.bool_, bool)):
    ENCODERS_BY_TYPE[_t] = _f


def _sanitize(obj):
    """Replace NaN/inf (not valid JSON) with null."""
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


class SafeJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(_sanitize(content), ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8")


def bootstrap() -> None:
    """Create tables and, on first start, generate the synthetic demo dataset."""
    init_db()
    settings = get_settings()
    with SessionLocal() as db:
        snap = store.get(db)
        if snap.matrix.empty and settings.auto_seed:
            logger.info("Empty database: generating the synthetic demonstration dataset")
            generate_and_store(db)
            snap = store.get(db)
        if not snap.matrix.empty and analytics.latest_run(db) is None:
            analytics.run_segmentation(db, snap, None, 4, 8, settings.random_seed)


@asynccontextmanager
async def lifespan(_: FastAPI):
    bootstrap()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="No-wire Demand Response platform (academic prototype). All customer data is SYNTHETIC.",
    default_response_class=SafeJSONResponse,
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-API-Key"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return SafeJSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "version": settings.version}


app.include_router(data_router, prefix="/api")
app.include_router(dr_router, prefix="/api")

# Serve the built React application (single-container deployment)
_dist = settings.frontend_dist
if (_dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return SafeJSONResponse(status_code=404, content={"detail": "Not Found"})
        candidate = (_dist / full_path).resolve()
        if full_path and candidate.is_file() and _dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
