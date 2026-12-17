"""Persistencia del carrito anónimo (sesión por cookie)."""
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Cart, CartItem, Product


async def get_active_cart(
    session: AsyncSession, token_hash: str, *, for_update: bool = False
) -> Cart | None:
    stmt = select(Cart).where(Cart.token_hash == token_hash, Cart.expires_at > datetime.now(UTC))
    if for_update:
        stmt = stmt.with_for_update()
    return (await session.execute(stmt)).scalars().first()


async def create_cart(session: AsyncSession, token_hash: str, expires_at: datetime) -> Cart:
    cart = Cart(token_hash=token_hash, expires_at=expires_at, updated_at=datetime.now(UTC))
    session.add(cart)
    await session.flush()
    await session.refresh(cart)
    return cart


async def get_item(session: AsyncSession, cart_id: int, product_id: int) -> CartItem | None:
    return (
        await session.execute(
            select(CartItem).where(CartItem.cart_id == cart_id, CartItem.product_id == product_id)
        )
    ).scalars().first()


async def get_product_for_update(session: AsyncSession, product_id: int) -> Product | None:
    return (
        await session.execute(select(Product).where(Product.id == product_id).with_for_update())
    ).scalars().first()


async def upsert_item(session: AsyncSession, cart_id: int, product_id: int, quantity: int) -> None:
    item = await get_item(session, cart_id, product_id)
    if item is None:
        session.add(CartItem(cart_id=cart_id, product_id=product_id, quantity=quantity))
    else:
        item.quantity = quantity
    await session.flush()


async def remove_item(session: AsyncSession, cart_id: int, product_id: int) -> None:
    await session.execute(
        delete(CartItem).where(CartItem.cart_id == cart_id, CartItem.product_id == product_id)
    )


async def touch_cart(session: AsyncSession, cart_id: int, expires_at: datetime) -> None:
    await session.execute(
        update(Cart)
        .where(Cart.id == cart_id)
        .values(expires_at=expires_at, updated_at=datetime.now(UTC))
    )


async def snapshot_items(session: AsyncSession, cart_id: int | None) -> list[tuple[CartItem, Product]]:
    if cart_id is None:
        return []
    stmt = (
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.cart_id == cart_id)
        .order_by(CartItem.product_id)
    )
    return list((await session.execute(stmt)).all())
