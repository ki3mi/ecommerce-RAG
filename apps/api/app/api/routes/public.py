"""Rutas públicas: salud, catálogo, carrito y chats de demostración."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.errors import ApiError
from ...db import get_session
from ...schemas.contract import CartOut, CategoryOut, ChatReply, HealthOut, ProductOut, ProductPageOut
from ...schemas.inputs import (
    AddCartItem,
    CatalogFilters,
    SetCartItem,
    admin_chat_params,
    catalog_params,
    shop_chat_params,
)
from ...services import cart as cart_service
from ...services import catalog as catalog_service
from ...services import chat as chat_service

health_router = APIRouter(tags=["salud"])
catalog_router = APIRouter(prefix="/api", tags=["catálogo"])
cart_router = APIRouter(prefix="/api/cart", tags=["carrito"])
chat_router = APIRouter(prefix="/api/chat", tags=["chat"])


@health_router.get("/api/health", response_model=HealthOut)
async def health(session: AsyncSession = Depends(get_session)) -> HealthOut:
    await session.execute(text("SELECT 1"))
    return HealthOut()


@catalog_router.get("/products", response_model=ProductPageOut)
async def list_products(
    filters: CatalogFilters = Depends(catalog_params),
    session: AsyncSession = Depends(get_session),
) -> ProductPageOut:
    return await catalog_service.list_public_products(session, filters)


@catalog_router.get("/products/{slug}", response_model=ProductOut)
async def get_product(slug: str, session: AsyncSession = Depends(get_session)) -> ProductOut:
    if not slug or len(slug) > 160:
        raise ApiError(400, "INVALID_INPUT", "Revisa los datos enviados.")
    return await catalog_service.get_public_product(session, slug)


@catalog_router.get("/categories", response_model=list[CategoryOut])
async def list_categories(session: AsyncSession = Depends(get_session)) -> list[CategoryOut]:
    return await catalog_service.list_categories(session)


@cart_router.get("", response_model=CartOut)
async def read_cart(
    request: Request, session: AsyncSession = Depends(get_session)
) -> CartOut:
    return await cart_service.get_cart(session, request.cookies.get(cart_service.CART_COOKIE))


@cart_router.post("/items", response_model=CartOut)
async def add_item(
    body: AddCartItem,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> CartOut:
    cart, token = await cart_service.change_cart(
        session,
        request.cookies.get(cart_service.CART_COOKIE),
        cart_service.CartChange("add", body.productId, body.quantity),
    )
    if token:
        _set_cart_cookie(request, response, token)
    return cart


@cart_router.put("/items/{product_id}", response_model=CartOut)
async def set_item(
    product_id: int,
    body: SetCartItem,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> CartOut:
    _check_product_id(product_id)
    cart, token = await cart_service.change_cart(
        session,
        request.cookies.get(cart_service.CART_COOKIE),
        cart_service.CartChange("set", product_id, body.quantity),
    )
    if token:
        _set_cart_cookie(request, response, token)
    return cart


@cart_router.delete("/items/{product_id}", response_model=CartOut)
async def remove_item(
    product_id: int,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> CartOut:
    _check_product_id(product_id)
    cart, token = await cart_service.change_cart(
        session,
        request.cookies.get(cart_service.CART_COOKIE),
        cart_service.CartChange("remove", product_id),
    )
    if token:
        _set_cart_cookie(request, response, token)
    return cart


@chat_router.get("/demo", response_model=ChatReply)
async def shop_demo(
    params: tuple[str, int | None] = Depends(shop_chat_params),
    session: AsyncSession = Depends(get_session),
) -> ChatReply:
    return await chat_service.shop_chat(session, params[0], params[1])


def _check_product_id(product_id: int) -> None:
    if product_id < 1 or product_id > 4_294_967_295:
        raise ApiError(400, "INVALID_INPUT", "Revisa los datos enviados.")


def _set_cart_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        cart_service.CART_COOKIE,
        token,
        max_age=int(cart_service.CART_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookies,
        path="/api/cart",
    )


__all__ = ["cart_router", "catalog_router", "chat_router", "health_router"]
