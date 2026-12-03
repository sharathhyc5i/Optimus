"""Domain errors and RFC 9457 problem responses."""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse


class ProblemError(Exception):
    """An error that maps directly to a problem+json response."""

    def __init__(
        self,
        status: int,
        slug: str,
        title: str,
        detail: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(title)
        self.status = status
        self.slug = slug
        self.title = title
        self.detail = detail
        self.headers = headers or {}


def problem_response(
    request: Request, error: ProblemError
) -> JSONResponse:  # pragma: no cover - thin wrapper
    request_id = request.headers.get("x-request-id") or ""
    body: dict[str, object] = {
        "type": f"https://optimus.app/problems/{error.slug}",
        "title": error.title,
        "status": error.status,
        "request_id": request_id,
    }
    if error.detail:
        body["detail"] = error.detail
    return JSONResponse(
        status_code=error.status,
        content=body,
        media_type="application/problem+json",
        headers=error.headers,
    )
