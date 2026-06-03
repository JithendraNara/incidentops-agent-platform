"""FastAPI application entry point."""
from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.api.approvals import router as approvals_router
from app.api.eval import router as eval_router
from app.api.incidents import router as incidents_router
from app.api.runs import router as runs_router
from app.config import get_settings
from app.db.session import init_db
from app.observability.tracing import configure_tracing

logger = structlog.get_logger()
settings = get_settings()

# Prometheus metrics
REQUEST_COUNT = Counter(
    "incidentops_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "incidentops_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize resources on startup, clean up on shutdown."""
    logger.info("startup", app=settings.app_name, env=settings.app_env)
    configure_tracing()
    await init_db()
    yield
    logger.info("shutdown", app=settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Multi-agent incident & operations platform",
    lifespan=lifespan,
)

# CORS — open in dev, locked down in prod via env config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "dev" else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    """Record request count and latency for every HTTP call."""
    start = time.perf_counter()
    response: Response = await call_next(request)
    duration = time.perf_counter() - start

    if settings.enable_metrics:
        path = request.url.path
        REQUEST_COUNT.labels(
            method=request.method,
            path=path,
            status=response.status_code,
        ).inc()
        REQUEST_LATENCY.labels(
            method=request.method,
            path=path,
        ).observe(duration)

    response.headers["X-Process-Time"] = f"{duration:.4f}"
    return response


# Routers
app.include_router(incidents_router, prefix="/incidents", tags=["incidents"])
app.include_router(approvals_router, prefix="/approvals", tags=["approvals"])
app.include_router(runs_router, prefix="/runs", tags=["runs"])
app.include_router(eval_router, prefix="/eval", tags=["evaluation"])


@app.get("/healthz", tags=["meta"])
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz", tags=["meta"])
async def readyz() -> dict[str, str]:
    return {"status": "ready"}


@app.get("/metrics", tags=["meta"])
async def metrics() -> Response:
    """Prometheus scrape endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/", tags=["meta"])
async def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/healthz",
    }
