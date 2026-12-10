"""Standard error envelope: {"error": {"code", "message", "details"}}."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None,
                 details: Any = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ProviderNotConfiguredError(AppError):
    status_code = 412
    code = "provider_not_configured"


class ProviderUnavailableError(AppError):
    status_code = 503
    code = "provider_unavailable"


class CancelledError(AppError):
    status_code = 409
    code = "cancelled"


def classify_exception(exc: BaseException, default: str = "internal_error") -> str:
    """Stable error code for unexpected exceptions, so the frontend can show a localized explanation.
    Only adds codes; the envelope shape is unchanged."""
    name = type(exc).__name__
    text = str(exc).lower()
    if name == "OutOfMemoryError" or "cuda out of memory" in text or "cublas_status_alloc_failed" in text:
        return "gpu_out_of_memory"
    return default


def envelope(code: str, message: str, details: Any = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=envelope(exc.code, exc.message, exc.details))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code,
                            content=envelope(f"http_{exc.status_code}", str(exc.detail)))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content=envelope("validation_error", "Invalid request",
                                                               jsonable_errors(exc.errors())))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        return JSONResponse(status_code=500, content=envelope(classify_exception(exc), f"{type(exc).__name__}: {exc}"))


def jsonable_errors(errors: list) -> list:
    out = []
    for e in errors:
        out.append({k: (v if isinstance(v, (str, int, float, list, type(None))) else str(v))
                    for k, v in e.items() if k != "ctx"})
    return out


from pydantic import BaseModel as _BM  # noqa: E402


class _ErrorBody(_BM):
    code: str
    message: str
    details: Any = None


class ErrorEnvelopeDoc(_BM):
    """Standard error envelope returned by every endpoint on failure."""
    error: _ErrorBody
