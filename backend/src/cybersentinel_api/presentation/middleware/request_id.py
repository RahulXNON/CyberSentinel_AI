"""Request correlation middleware."""

from uuid import UUID, uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from cybersentinel_api.logging_config import request_id_context


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a validated request identifier to logs, request state, and response."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Reuse a valid client identifier or generate a safe server identifier."""
        supplied_request_id = request.headers.get("X-Request-ID")
        request_id = self._valid_request_id(supplied_request_id) or str(uuid4())
        request.state.request_id = request_id
        token = request_id_context.set(request_id)
        try:
            response = await call_next(request)
        finally:
            request_id_context.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response

    @staticmethod
    def _valid_request_id(value: str | None) -> str | None:
        """Accept only UUID values so untrusted headers cannot poison logs."""
        if value is None:
            return None
        try:
            return str(UUID(value))
        except ValueError:
            return None
