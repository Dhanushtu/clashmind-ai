"""Domain exceptions and FastAPI error response handlers."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger("clashmind.exceptions")


class ClashMindError(Exception):
    """Base application error carrying HTTP status and machine-readable code."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "CLASHMIND_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(ClashMindError):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, identifier: Any) -> None:
        super().__init__(
            f"{resource} with id={identifier!r} was not found.",
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "identifier": identifier},
        )


class ConflictError(ClashMindError):
    """Raised on duplicate or conflicting resource state."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="RESOURCE_CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class DomainValidationError(ClashMindError):
    """Raised when domain invariants are violated."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="DOMAIN_VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )


class OptimizationEngineError(ClashMindError):
    """Raised when the OR-Tools solver encounters an unexpected internal error."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="OPTIMIZATION_ENGINE_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


class LLMProviderError(ClashMindError):
    """Raised when an optional Gemini LLM provider call fails, times out, or returns invalid JSON."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="LLM_PROVIDER_ERROR",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error handlers to the FastAPI application."""

    @app.exception_handler(ClashMindError)
    async def handle_clashmind_error(request: Request, exc: ClashMindError) -> JSONResponse:
        logger.warning(
            "Domain error on request",
            extra={
                "extra_fields": {
                    "path": str(request.url.path),
                    "code": exc.code,
                    "status_code": exc.status_code,
                    "detail": exc.message,
                }
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = jsonable_encoder(exc.errors(), custom_encoder={Exception: str})
        logger.warning(
            "Request validation failed",
            extra={
                "extra_fields": {
                    "path": str(request.url.path),
                    "errors": safe_errors,
                }
            },
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Input validation failed. Review field errors.",
                    "details": safe_errors,
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                    "details": None,
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server exception",
            extra={"extra_fields": {"path": str(request.url.path)}},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected internal server error occurred.",
                    "details": None,
                }
            },
        )
