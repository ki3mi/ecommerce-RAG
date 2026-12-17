"""Consultas de los chats de demostración (ranking y recomendaciones)."""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import DemoProductSale, Product

PRODUCT_COLUMNS = (
    Product.id,
    Product.name,
    Product.sku,
    Product.slug,
    Product.image_url,
    Product.price_cents,
    Product.stock,
)
RANKING_SIZE = 3


async def best_sellers(session: AsyncSession) -> list[tuple]:
    stmt = (
        select(*PRODUCT_COLUMNS, DemoProductSale.units_sold)
        .join(DemoProductSale, DemoProductSale.product_id == Product.id)
        .where(Product.status == "published", DemoProductSale.units_sold > 0)
        .order_by(DemoProductSale.units_sold.desc(), Product.id.asc())
        .limit(RANKING_SIZE)
    )
    return list((await session.execute(stmt)).all())


async def random_product(
    session: AsyncSession,
    previous_product_id: int | None = None,
    *,
    prefer_in_stock: bool = False,
    with_sales: bool = False,
) -> tuple | None:
    columns = list(PRODUCT_COLUMNS)
    stmt = select(*columns)
    if with_sales:
        stmt = stmt.add_columns(DemoProductSale.units_sold).outerjoin(
            DemoProductSale, DemoProductSale.product_id == Product.id
        )
    stmt = stmt.where(Product.status == "published")
    if prefer_in_stock:
        stmt = stmt.order_by((Product.stock > 0).desc())
    if previous_product_id is not None:
        stmt = stmt.order_by((Product.id == previous_product_id).asc())
    # ORDER BY (id = anterior) ASC deja el producto anterior al final; RANDOM()
    # desempata entre el resto para no repetir la recomendación entre turnos.
    rows = list((await session.execute(stmt.order_by(func.random()))).all())
    return rows[0] if rows else None


async def low_stock(session: AsyncSession) -> list[tuple]:
    stmt = (
        select(Product.id, Product.name, Product.sku, Product.stock)
        .where(Product.status == "published")
        .order_by(Product.stock.asc(), Product.id.asc())
        .limit(RANKING_SIZE)
    )
    return list((await session.execute(stmt)).all())
