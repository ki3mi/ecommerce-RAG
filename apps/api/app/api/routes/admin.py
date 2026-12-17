"""Rutas del panel administrativo: sesión, dashboard, catálogo y chats."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.errors import ApiError
from ...db import get_session
from ...schemas.contract import (
    AdminProductOut,
    AdminProductPageOut,
    AdminUserOut,
    CategoryOut,
    ChatReply,
    DashboardOut,
)
from ...schemas.inputs import (
    CatalogFilters,
    CategoryInput,
    CreateProductInput,
    LoginInput,
    ProductInput,
    StatusInput,
    admin_chat_params,
    catalog_params,
)
from ...services import admin as admin_service
from ...services import auth as auth_service
from ...services import catalog as catalog_service
from ...services.chat import admin_chat
from ..deps import clear_admin_cookie, login_rate_limit, require_admin, set_admin_cookie

admin_router = APIRouter(prefix="/api/admin", tags=["administración"])


def _check_id(value: int) -> None:
    if value < 1 or value > 4_294_967_295:
        raise ApiError(400, "INVALID_INPUT", "Revisa los datos enviados.")


@admin_router.post("/session", response_model=AdminUserOut)
async def login(
    body: LoginInput,
    request: Request,
    response: Response,
    key: str = Depends(login_rate_limit),
    session: AsyncSession = Depends(get_session),
) -> AdminUserOut:
    previous = auth_service.read_token_hash(request.cookies.get(auth_service.ADMIN_COOKIE))
    user, token = await auth_service.login(session, body.email, body.password, previous)
    request.app.state.login_limiter.release(key)
    set_admin_cookie(request, response, token)
    return user


@admin_router.get("/session", response_model=AdminUserOut, dependencies=[Depends(require_admin)])
async def read_session(admin: AdminUserOut = Depends(require_admin)) -> AdminUserOut:
    return admin


@admin_router.delete("/session", status_code=204, dependencies=[Depends(require_admin)])
async def delete_session(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> None:
    await auth_service.logout(session, request.cookies.get(auth_service.ADMIN_COOKIE))
    clear_admin_cookie(request, response)


@admin_router.get("/dashboard", response_model=DashboardOut, dependencies=[Depends(require_admin)])
async def dashboard(session: AsyncSession = Depends(get_session)) -> DashboardOut:
    return await admin_service.read_dashboard(session)


@admin_router.get("/products", response_model=AdminProductPageOut, dependencies=[Depends(require_admin)])
async def list_products(
    filters: CatalogFilters = Depends(catalog_params),
    session: AsyncSession = Depends(get_session),
) -> AdminProductPageOut:
    return await catalog_service.list_admin_products(session, filters)


@admin_router.get(
    "/products/{product_id}", response_model=AdminProductOut, dependencies=[Depends(require_admin)]
)
async def get_product(product_id: int, session: AsyncSession = Depends(get_session)) -> AdminProductOut:
    _check_id(product_id)
    return await catalog_service.get_admin_product(session, product_id)


@admin_router.post(
    "/products", response_model=AdminProductOut, status_code=201, dependencies=[Depends(require_admin)]
)
async def create_product(
    body: CreateProductInput, session: AsyncSession = Depends(get_session)
) -> AdminProductOut:
    return await admin_service.create_product(session, body)


@admin_router.put(
    "/products/{product_id}", response_model=AdminProductOut, dependencies=[Depends(require_admin)]
)
async def update_product(
    product_id: int,
    body: ProductInput,
    session: AsyncSession = Depends(get_session),
) -> AdminProductOut:
    _check_id(product_id)
    return await admin_service.update_product(session, product_id, body)


@admin_router.patch(
    "/products/{product_id}/status",
    response_model=AdminProductOut,
    dependencies=[Depends(require_admin)],
)
async def set_product_status(
    product_id: int,
    body: StatusInput,
    session: AsyncSession = Depends(get_session),
) -> AdminProductOut:
    _check_id(product_id)
    return await admin_service.set_product_status(session, product_id, body.status)


@admin_router.get("/categories", response_model=list[CategoryOut], dependencies=[Depends(require_admin)])
async def list_categories(session: AsyncSession = Depends(get_session)) -> list[CategoryOut]:
    return await catalog_service.list_categories(session, include_archived=True)


@admin_router.post(
    "/categories", response_model=CategoryOut, status_code=201, dependencies=[Depends(require_admin)]
)
async def create_category(
    body: CategoryInput, session: AsyncSession = Depends(get_session)
) -> CategoryOut:
    return await admin_service.create_category(session, body)


@admin_router.put(
    "/categories/{category_id}", response_model=CategoryOut, dependencies=[Depends(require_admin)]
)
async def update_category(
    category_id: int,
    body: CategoryInput,
    session: AsyncSession = Depends(get_session),
) -> CategoryOut:
    _check_id(category_id)
    return await admin_service.update_category(session, category_id, body)


@admin_router.delete(
    "/categories/{category_id}", status_code=204, dependencies=[Depends(require_admin)]
)
async def delete_category(category_id: int, session: AsyncSession = Depends(get_session)) -> None:
    _check_id(category_id)
    await admin_service.delete_category(session, category_id)


@admin_router.get("/chat/demo", response_model=ChatReply, dependencies=[Depends(require_admin)])
async def admin_demo(
    params: tuple[str, int | None] = Depends(admin_chat_params),
    session: AsyncSession = Depends(get_session),
) -> ChatReply:
    return await admin_chat(session, params[0], params[1])


__all__ = ["admin_router"]
