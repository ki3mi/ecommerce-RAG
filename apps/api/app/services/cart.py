"""Operaciones del carrito anónimo: stock, precios y persistencia por cookie."""
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import ApiError
from ..core.tokens import new_token, read_token_hash
from ..repositories import cart as repository
from ..schemas.contract import CartLineOut, CartOut

CART_COOKIE = "nodo_cart"
CART_LIFETIME = timedelta(days=30)


@dataclass
class CartChange:
    action: str  # "add" | "set" | "remove"
    product_id: int
    quantity: int = 0


async def cart_snapshot(session: AsyncSession, cart_id: int | None) -> CartOut:
    rows = await repository.snapshot_items(session, cart_id)
    lines: list[CartLineOut] = []
    for item, product in rows:
        published = product.status == "published"
        if not published or product.stock == 0:
            state = "unavailable"
        elif item.quantity > product.stock:
            state = "limited"
        else:
            state = "available"
        lines.append(
            CartLineOut(
                productId=product.id,
                name=product.name if published else "Producto retirado",
                slug=product.slug if published else None,
                imageUrl=product.image_url if published else None,
                priceCents=product.price_cents if published else None,
                stock=product.stock if published else 0,
                quantity=item.quantity,
                state=state,
                subtotalCents=product.price_cents * item.quantity if state == "available" else 0,
            )
        )
    return CartOut(
        lines=lines,
        itemCount=sum(line.quantity for line in lines),
        subtotalCents=sum(line.subtotalCents for line in lines),
    )


async def get_cart(session: AsyncSession, cookie_value: object) -> CartOut:
    token_hash = read_token_hash(cookie_value)
    cart = await repository.get_active_cart(session, token_hash) if token_hash else None
    return await cart_snapshot(session, cart.id if cart else None)


async def change_cart(
    session: AsyncSession, cookie_value: object, change: CartChange
) -> tuple[CartOut, str | None]:
    """Aplica la operación y devuelve el carrito junto con la cookie nueva si corresponde."""
    token_hash = read_token_hash(cookie_value)
    now = datetime.now(UTC)
    expires = now + CART_LIFETIME

    cart = await repository.get_active_cart(session, token_hash, for_update=True) if token_hash else None
    cart_id = cart.id if cart else None
    session_token: str | None = None

    if change.action == "remove":
        if cart_id is None:
            return await cart_snapshot(session, None), None
        await repository.remove_item(session, cart_id, change.product_id)
    else:
        product = await repository.get_product_for_update(session, change.product_id)
        if product is None or product.status != "published":
            raise ApiError(404, "PRODUCT_NOT_FOUND", "El producto ya no está en el catálogo.")
        item = await repository.get_item(session, cart_id, change.product_id) if cart_id else None
        requested = change.quantity + (
            item.quantity if change.action == "add" and item is not None else 0
        )
        if requested > product.stock:
            message = (
                f"Hay {product.stock} unidades disponibles."
                if product.stock
                else "El producto está agotado."
            )
            raise ApiError(409, "INSUFFICIENT_STOCK", message)

        if cart_id is None:
            session_token, generated_hash = new_token()
            created = await repository.create_cart(session, generated_hash, expires)
            cart_id = created.id
        await repository.upsert_item(session, cart_id, change.product_id, requested)

    await repository.touch_cart(session, cart_id, expires)
    return await cart_snapshot(session, cart_id), session_token


__all__ = ["CART_COOKIE", "CART_LIFETIME", "CartChange", "cart_snapshot", "change_cart", "get_cart"]
