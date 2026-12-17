"""Consultas del panel administrativo: dashboard y sesiones de acceso."""
from datetime import UTC, datetime

from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AdminSession, AdminUser, Cart, CartItem, Category, Product


async def dashboard(session: AsyncSession) -> dict:
    now = datetime.now(UTC)

    category_counts = (
        select(Product.category_id, func.count().label("products"), func.sum(Product.stock).label("units"))
        .where(Product.status == "published")
        .group_by(Product.category_id)
        .subquery()
    )
    category_rows = (
        await session.execute(
            select(
                Category.id,
                Category.name,
                func.coalesce(category_counts.c.products, 0).label("products"),
                func.coalesce(category_counts.c.units, 0).label("units"),
            )
            .outerjoin(category_counts, category_counts.c.category_id == Category.id)
            .order_by(Category.name)
        )
    ).all()

    sold_out = (
        await session.execute(
            select(Product.id, Product.name, Product.sku)
            .where(Product.status == "published", Product.stock == 0)
            .order_by(Product.name)
        )
    ).all()
    low_stock = (
        await session.execute(
            select(Product.id, Product.name, Product.sku, Product.stock)
            .where(Product.status == "published", Product.stock.between(1, 5))
            .order_by(Product.stock, Product.name)
        )
    ).all()

    active_carts = (
        await session.execute(
            select(func.count(Cart.id))
            .where(Cart.expires_at > now)
            .where(exists(select(CartItem.cart_id).where(CartItem.cart_id == Cart.id)))
        )
    ).scalar_one()

    categories = [
        {"id": row.id, "name": row.name, "products": int(row.products), "units": int(row.units)}
        for row in category_rows
    ]
    return {
        "publishedProducts": sum(item["products"] for item in categories),
        "availableUnits": sum(item["units"] for item in categories),
        "outOfStock": len(sold_out),
        "activeCarts": int(active_carts),
        "categories": categories,
        "lowStock": [
            {"id": row.id, "name": row.name, "sku": row.sku, "stock": row.stock}
            for row in low_stock
        ],
        "soldOut": [
            {"id": row.id, "name": row.name, "sku": row.sku} for row in sold_out
        ],
    }


async def find_user_by_email(session: AsyncSession, email: str) -> AdminUser | None:
    return (await session.execute(select(AdminUser).where(AdminUser.email == email))).scalars().first()


async def create_session(
    session: AsyncSession, token_hash: str, user_id: int, expires_at: datetime, previous_hash: str | None
) -> None:
    await session.execute(delete(AdminSession).where(AdminSession.expires_at <= datetime.now(UTC)))
    if previous_hash:
        await session.execute(delete(AdminSession).where(AdminSession.token_hash == previous_hash))
    session.add(AdminSession(token_hash=token_hash, user_id=user_id, expires_at=expires_at))


async def user_for_session(session: AsyncSession, token_hash: str) -> AdminUser | None:
    stmt = (
        select(AdminUser)
        .join(AdminSession, AdminSession.user_id == AdminUser.id)
        .where(AdminSession.token_hash == token_hash, AdminSession.expires_at > datetime.now(UTC))
    )
    return (await session.execute(stmt)).scalars().first()


async def delete_session(session: AsyncSession, token_hash: str | None) -> None:
    if token_hash:
        await session.execute(delete(AdminSession).where(AdminSession.token_hash == token_hash))


async def find_user_by_id(session: AsyncSession, user_id: int) -> AdminUser | None:
    return (await session.execute(select(AdminUser).where(AdminUser.id == user_id))).scalars().first()
