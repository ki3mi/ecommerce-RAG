"""Middlewares transversales: origen, límite de cuerpo, caché y cabeceras."""
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

MAX_BODY_BYTES = 32 * 1024
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

CSP_DIRECTIVES = (
    "default-src 'self'; base-uri 'self'; font-src 'self' https: data:; form-action 'self'; "
    "frame-ancestors 'self'; img-src 'self' https: data:; object-src 'none'; script-src 'self'; "
    "script-src-attr 'none'; style-src 'self' 'unsafe-inline'"
)


def error_response(status: int, code: str, message: str, *, api: bool) -> JSONResponse:
    headers = {"Cache-Control": "no-store"} if api else None
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status, headers=headers)


class ApiGuardMiddleware(BaseHTTPMiddleware):
    """Aplica las reglas de escritura de `/api` y las cabeceras de seguridad."""

    def __init__(self, app, allowed_origins: set[str], secure_cookies: bool = False):
        super().__init__(app)
        self.allowed_origins = allowed_origins
        self.secure_cookies = secure_cookies

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        under_api = path.startswith("/api")

        if under_api and request.method not in SAFE_METHODS:
            origin = request.headers.get("Origin")
            if not origin or origin not in self.allowed_origins:
                rejected = error_response(
                    403, "ORIGIN_REJECTED", "El origen de esta solicitud no está autorizado.", api=True
                )
                self._secure_headers(rejected, under_api=True)
                return rejected
            length = request.headers.get("Content-Length")
            if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
                too_large = error_response(
                    413, "PAYLOAD_TOO_LARGE", "La solicitud supera el tamaño permitido.", api=True
                )
                self._secure_headers(too_large, under_api=True)
                return too_large

        response = await call_next(request)
        self._secure_headers(response, under_api=under_api)
        return response

    def _secure_headers(self, response: Response, *, under_api: bool) -> None:
        if under_api:
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["Content-Security-Policy"] = CSP_DIRECTIVES
        if self.secure_cookies:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


__all__ = ["ApiGuardMiddleware", "CSP_DIRECTIVES", "MAX_BODY_BYTES", "error_response"]
