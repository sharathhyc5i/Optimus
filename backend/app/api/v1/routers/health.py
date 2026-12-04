"""Liveness, readiness and metrics endpoints. These are the only unauthenticated routes."""

from __future__ import annotations

from app.core.db import ping_database
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["ops"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> JSONResponse:
    checks: dict[str, str] = {}
    state = request.app.state.db
    try:
        checks["database"] = "ok" if await ping_database(state.engine) else "fail"
    except Exception:
        checks["database"] = "fail"
    try:
        await state.redis.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "fail"
    healthy = all(value == "ok" for value in checks.values())
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ready" if healthy else "not_ready", "checks": checks},
    )


@router.get("/metrics")
async def metrics(request: Request, authorization: str | None = Header(default=None)) -> str:
    expected = request.app.state.settings.metrics_token
    if expected is None or authorization != f"Bearer {expected.get_secret_value()}":
        raise HTTPException(status_code=404)
    return "optimus_up 1\n"
