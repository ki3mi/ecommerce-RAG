"""Dependencias compartidas por las rutas: sesión, cookies y rate limit."""
from fastapi import Depends, Request, Response

from ..core.errors import ApiError
from ..db import get_session
from ..schemas.contract import AdminUserOut
from ..services import auth as auth_service

LOGIN_RATE_LIMIT = 8
LOGIN_RATE_WINDOW = 15 * 60


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def set_admin_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        auth_service.ADMIN_COOKIE,
        token,
        max_age=int(auth_service.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookies,
        path="/api/admin",
    )


def clear_admin_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        auth_service.ADMIN_COOKIE,
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookies,
        path="/api/admin",
    )


async def require_admin(
    request: Request,
    session=Depends(get_session),
) -> AdminUserOut:
    return await auth_service.current_admin(session, request.cookies.get(auth_service.ADMIN_COOKIE))


async def login_rate_limit(request: Request) -> str:
    """Cuenta cada intento; el éxito lo descuenta (skipSuccessfulRequests)."""
    limiter = request.app.state.login_limiter
    key = client_key(request)
    if limiter.exceeded(key):
        raise ApiError(429, "RATE_LIMITED", "Demasiados intentos. Inténtalo de nuevo más tarde.")
    limiter.hit(key)
    return key


__all__ = [
    "LOGIN_RATE_LIMIT",
    "LOGIN_RATE_WINDOW",
    "clear_admin_cookie",
    "client_key",
    "login_rate_limit",
    "require_admin",
    "set_admin_cookie",
]
