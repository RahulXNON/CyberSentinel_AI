"""Safe, consistent HTTP error responses and exception handlers."""

import logging
from typing import cast

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.types import ExceptionHandler

logger = logging.getLogger(__name__)


class DatabaseUnavailableError(Exception):
    """Raised when an operation needs a database that is unavailable."""


class AuthenticationError(Exception):
    """Raised when credentials or bearer tokens cannot be verified."""


class EmailAlreadyRegisteredError(Exception):
    """Raised when registration targets an email address that is taken."""


class ConfigurationError(Exception):
    """Raised when a required setting is missing for the requested operation."""


class NotFoundError(Exception):
    """Raised when a resource does not exist or the caller cannot see it."""


class PermissionDeniedError(Exception):
    """Raised when a member's role does not allow the attempted operation."""


class AlreadyExistsError(Exception):
    """Raised when creating a resource that already exists."""


class ProblemDetail(BaseModel):
    """A stable public error shape based on RFC 9457 problem details."""

    type: str
    title: str
    status: int
    detail: str
    request_id: str | None


def problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    problem_type: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build a JSON response that never includes exception internals."""
    problem = ProblemDetail(
        type=problem_type,
        title=title,
        status=status_code,
        detail=detail,
        request_id=getattr(request.state, "request_id", None),
    )
    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(mode="json"),
        media_type="application/problem+json",
        headers=headers,
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Normalize expected HTTP errors into the public problem format."""
    detail = (
        exc.detail if isinstance(exc.detail, str) else "Request could not be processed."
    )
    return problem_response(
        request,
        status_code=exc.status_code,
        title="Request failed",
        detail=detail,
        problem_type="about:blank",
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Avoid reflecting detailed validation structure to untrusted clients."""
    logger.info("request_validation_failed", extra={"error_count": len(exc.errors())})
    return problem_response(
        request,
        status_code=422,
        title="Validation failed",
        detail="The request did not satisfy the API contract.",
        problem_type="https://docs.cybersentinel.ai/problems/validation",
    )


async def database_unavailable_handler(
    request: Request, exc: DatabaseUnavailableError
) -> JSONResponse:
    """Return a non-sensitive readiness failure while retaining diagnostics in logs."""
    logger.warning("database_unavailable", exc_info=exc)
    return problem_response(
        request,
        status_code=503,
        title="Service unavailable",
        detail="A required service is currently unavailable.",
        problem_type="https://docs.cybersentinel.ai/problems/service-unavailable",
    )


async def authentication_error_handler(
    request: Request, exc: AuthenticationError
) -> JSONResponse:
    """Reject unverified credentials without revealing which check failed."""
    logger.info("authentication_failed")
    return problem_response(
        request,
        status_code=401,
        title="Authentication failed",
        detail="The provided credentials could not be verified.",
        problem_type="https://docs.cybersentinel.ai/problems/authentication",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def email_already_registered_handler(
    request: Request, exc: EmailAlreadyRegisteredError
) -> JSONResponse:
    """Report a registration conflict without exposing account internals."""
    return problem_response(
        request,
        status_code=409,
        title="Registration conflict",
        detail="The email address is already registered.",
        problem_type="https://docs.cybersentinel.ai/problems/registration-conflict",
    )


async def configuration_error_handler(
    request: Request, exc: ConfigurationError
) -> JSONResponse:
    """Log the missing setting while returning an opaque server error."""
    logger.error("configuration_error", exc_info=exc)
    return problem_response(
        request,
        status_code=500,
        title="Internal server error",
        detail="An unexpected error occurred.",
        problem_type="https://docs.cybersentinel.ai/problems/internal-error",
    )


async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    """Report absence identically for missing and forbidden resources."""
    return problem_response(
        request,
        status_code=404,
        title="Resource not found",
        detail="The requested resource does not exist.",
        problem_type="https://docs.cybersentinel.ai/problems/not-found",
    )


async def permission_denied_handler(
    request: Request, exc: PermissionDeniedError
) -> JSONResponse:
    """Reject an operation the member's role does not allow."""
    return problem_response(
        request,
        status_code=403,
        title="Permission denied",
        detail="Your role does not allow this operation.",
        problem_type="https://docs.cybersentinel.ai/problems/permission-denied",
    )


async def already_exists_handler(
    request: Request, exc: AlreadyExistsError
) -> JSONResponse:
    """Report a creation conflict without exposing resource internals."""
    return problem_response(
        request,
        status_code=409,
        title="Conflict",
        detail="The resource already exists.",
        problem_type="https://docs.cybersentinel.ai/problems/conflict",
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected failures and hide implementation details from clients."""
    logger.exception("unhandled_exception")
    return problem_response(
        request,
        status_code=500,
        title="Internal server error",
        detail="An unexpected error occurred.",
        problem_type="https://docs.cybersentinel.ai/problems/internal-error",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach application-wide handlers at the composition root."""
    app.add_exception_handler(
        HTTPException, cast(ExceptionHandler, http_exception_handler)
    )
    app.add_exception_handler(
        RequestValidationError, cast(ExceptionHandler, validation_exception_handler)
    )
    app.add_exception_handler(
        DatabaseUnavailableError, cast(ExceptionHandler, database_unavailable_handler)
    )
    app.add_exception_handler(
        AuthenticationError, cast(ExceptionHandler, authentication_error_handler)
    )
    app.add_exception_handler(
        EmailAlreadyRegisteredError,
        cast(ExceptionHandler, email_already_registered_handler),
    )
    app.add_exception_handler(
        ConfigurationError, cast(ExceptionHandler, configuration_error_handler)
    )
    app.add_exception_handler(NotFoundError, cast(ExceptionHandler, not_found_handler))
    app.add_exception_handler(
        PermissionDeniedError, cast(ExceptionHandler, permission_denied_handler)
    )
    app.add_exception_handler(
        AlreadyExistsError, cast(ExceptionHandler, already_exists_handler)
    )
    app.add_exception_handler(Exception, unhandled_exception_handler)
