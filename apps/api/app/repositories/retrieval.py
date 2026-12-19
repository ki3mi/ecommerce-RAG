"""Recuperación de productos por similitud de embeddings con filtros SQL."""
from dataclasses import dataclass

from pgvector.sqlalchemy import Vector
from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import EMBEDDING_DIMENSIONS, Category, Product, ProductEmbedding


@dataclass
class ProductFilters:
    """Filtros estructurados extraídos de la consulta del usuario."""

    max_price_cents: int | None = None
    min_price_cents: int | None = None
    category_id: int | None = None
    sku: str | None = None
    available: bool | None = None  # True: con stock; False: agotado

    def applied(self) -> bool:
        return any(
            value is not None
            for value in (
                self.max_price_cents,
                self.min_price_cents,
                self.category_id,
                self.sku,
                self.available,
            )
        )


def _apply_filters(statement, filters: ProductFilters | None):
    if filters is None:
        return statement
    if filters.max_price_cents is not None:
        statement = statement.where(Product.price_cents <= filters.max_price_cents)
    if filters.min_price_cents is not None:
        statement = statement.where(Product.price_cents >= filters.min_price_cents)
    if filters.category_id is not None:
        statement = statement.where(Product.category_id == filters.category_id)
    if filters.sku is not None:
        statement = statement.where(Product.sku == filters.sku)
    if filters.available is True:
        statement = statement.where(Product.stock > 0)
    elif filters.available is False:
        statement = statement.where(Product.stock == 0)
    return statement


async def search_products(
    session: AsyncSession,
    query_vector: list[float],
    *,
    filters: ProductFilters | None,
    top_k: int,
    exclude_skus: set[str] | None = None,
) -> list[tuple[Product, Category, float]]:
    """Ordena por distancia de coseno (1 - similitud) los productos publicados.

    `exclude_skus` omite los productos ya mostrados en la conversación para
    que un FOLLOW_UP que pide alternativas no repita los mismos.
    """
    query = literal(query_vector, Vector(EMBEDDING_DIMENSIONS))
    distance = func.cosine_distance(ProductEmbedding.embedding, query)
    base = (
        select(Product, Category, (1 - distance).label("score"))
        .select_from(ProductEmbedding)
        .join(Product, Product.id == ProductEmbedding.product_id)
        .join(Category, Category.id == Product.category_id)
        .where(Product.status == "published")
    )
    if exclude_skus:
        base = base.where(Product.sku.notin_(exclude_skus))
    statement = _apply_filters(base, filters).order_by(distance, Product.id.asc()).limit(top_k)
    return list((await session.execute(statement)).all())


async def find_published_by_sku(
    session: AsyncSession, sku: str
) -> tuple[Product, Category] | None:
    """Búsqueda exacta de un producto publicado; respaldo cuando el índice no lo tiene."""
    statement = (
        select(Product, Category)
        .join(Category, Category.id == Product.category_id)
        .where(Product.sku == sku, Product.status == "published")
    )
    return (await session.execute(statement)).first()


async def list_categories(session: AsyncSession) -> list[tuple[int, str, str]]:
    rows = (await session.execute(select(Category.id, Category.name, Category.slug))).all()
    return [(row.id, row.name, row.slug) for row in rows]


async def list_published_names(session: AsyncSession) -> list[str]:
    """Nombres de productos publicados: vocabulario del catálogo para el chat."""
    rows = (await session.execute(select(Product.name).where(Product.status == "published"))).all()
    return [row[0] for row in rows]


async def list_products_by_skus(
    session: AsyncSession, skus: set[str]
) -> list[tuple[str, str]]:
    """(sku, nombre) de los productos citados; permite reconocer «la Atlas»."""
    if not skus:
        return []
    rows = (
        await session.execute(select(Product.sku, Product.name).where(Product.sku.in_(skus)))
    ).all()
    return [(row.sku, row.name) for row in rows]


__all__ = [
    "ProductFilters",
    "find_published_by_sku",
    "list_categories",
    "list_products_by_skus",
    "list_published_names",
    "search_products",
]
