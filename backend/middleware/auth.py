"""
JWT authentication middleware.

In localhost mode (network_mode=False) every request is passed through
without a token.

In network mode (network_mode=True) every request MUST carry a valid
Bearer token — except the paths listed in _EXEMPT_PREFIXES which are
always public (health probe, login, auth status, OpenAPI docs).
"""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from config import settings
from services.auth import verify_token

# Paths that are never gated by the token check.
_EXEMPT_PREFIXES = (
    "/health",
    "/auth/",
    "/wizard/",
    "/settings/info",
    "/docs",
    "/redoc",
    "/openapi.json",
)


class JWTMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.network_mode:
            return await call_next(request)

        path = request.url.path
        if any(path == p or path.startswith(p) for p in _EXEMPT_PREFIXES):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return Response(
                content="Authorization required",
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header[7:]
        if not verify_token(token, settings.jwt_secret):
            return Response(
                content="Invalid or expired token",
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
