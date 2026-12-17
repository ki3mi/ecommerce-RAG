"""Fábrica de la aplicación FastAPI: capas, middlewares y rutas."""
import logging
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse

from .api.deps import LOGIN_RATE_LIMIT, LOGIN_RATE_WINDOW
from .api.errors import register_exception_handlers
from .api.middleware import ApiGuardMiddleware
from .api.routes.admin import admin_router
from .api.routes.public import cart_router, catalog_router, chat_router, health_router
from .api.routes.rag import router as rag_router
from .config import PROJECT_ROOT, get_settings
from .core.errors import ApiError
from .core.rate_limit import RateLimiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

WEB_DIST = PROJECT_ROOT / "apps" / "web" / "dist"


def _api_fallback_router() -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.api_route(
        "/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    async def not_found(path: str) -> None:
        raise ApiError(404, "NOT_FOUND", "La ruta solicitada no existe.")

    return router


def _mount_frontend(app: FastAPI, web_dist: Path) -> None:
    """Sirve la SPA compilada cuando existe `apps/web/dist/index.html`."""
    index = web_dist / "index.html"

    @app.get("/{path:path}")
    async def spa(path: str) -> FileResponse:
        if path:
            target = (web_dist / path).resolve()
            if target.is_relative_to(web_dist.resolve()) and target.is_file():
                return FileResponse(target)
            if "." in Path(path).name:
                raise ApiError(404, "NOT_FOUND", "La ruta solicitada no existe.")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def create_app(*, serve_frontend: bool = True) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Nodo Tecnología API", version="1.0.0", docs_url="/docs", openapi_url="/openapi.json")

    app.state.settings = settings
    app.state.login_limiter = RateLimiter(LOGIN_RATE_LIMIT, LOGIN_RATE_WINDOW)
    app.state.chat_limiter = RateLimiter(settings.CHAT_RATE_LIMIT, settings.CHAT_RATE_WINDOW)

    app.add_middleware(
        ApiGuardMiddleware,
        allowed_origins=settings.allowed_origins,
        secure_cookies=settings.secure_cookies,
    )
    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(catalog_router)
    app.include_router(cart_router)
    app.include_router(chat_router)
    app.include_router(admin_router)
    app.include_router(rag_router)
    app.include_router(_api_fallback_router())

    if serve_frontend and (WEB_DIST / "index.html").is_file():
        _mount_frontend(app, WEB_DIST)

    return app


app = create_app()

__all__ = ["WEB_DIST", "app", "create_app"]
