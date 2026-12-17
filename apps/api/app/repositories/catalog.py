"""Consultas del catálogo público y administrativo."""
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Category, Product
from ..schemas.inputs import CatalogFilters


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _apply_filters(stmt, filters: CatalogFilters):
    if filters.status is not None:
        stmt = stmt.where(Product.status == filters.status)
    if filters.category:
        stmt = stmt.where(Category.slug == filters.category)
    if filters.sku:
        stmt = stmt.where(Product.sku == filters.sku)
    if filters.minPriceCents is not None:
        stmt = stmt.where(Product.price_cents >= filters.minPriceCents)
    if filters.maxPriceCents is not None:
        stmt = stmt.where(Product.price_cents <= filters.maxPriceCents)
    if filters.available is not None:
        stmt = stmt.where(Product.stock > 0 if filters.available == "true" else Product.stock == 0)
    if filters.featured is not None:
        stmt = stmt.where(Product.featured.is_(filters.featured == "true"))
    if filters.q:
        pattern = _like(filters.q)
        stmt = stmt.where(
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.brand.ilike(pattern, escape="\\"),
                Product.sku.ilike(pattern, escape="\\"),
            )
        )
    return stmt


def _sort(sort: str) -> list:
    if sort == "price-asc":
        return [Product.price_cents.asc()]
    if sort == "price-desc":
        return [Product.price_cents.desc()]
    if sort == "name":
        return [Product.name.asc()]
    if sort == "newest":
        return [Product.created_at.desc()]
    return [Product.featured.desc(), Product.created_at.desc()]


def _base_query():
    return select(Product, Category).join(Category, Category.id == Product.category_id)


async def list_products(
    session: AsyncSession, filters: CatalogFilters
) -> tuple[list[tuple[Product, Category]], int]:
    filtered = _apply_filters(_base_query(), filters)
    count_stmt = _apply_filters(
        select(func.count()).select_from(Product).join(Category, Category.id == Product.category_id),
        filters,
    )
    total = (await session.execute(count_stmt)).scalar_one()
    stmt = (
        filtered.order_by(*_sort(filters.sort), Product.id.asc())
        .limit(filters.pageSize)
        .offset((filters.page - 1) * filters.pageSize)
    )
    return list((await session.execute(stmt)).all()), total


async def get_product_by_slug(
    session: AsyncSession, slug: str, *, published_only: bool = True
) -> tuple[Product, Category] | None:
    stmt = _base_query().where(Product.slug == slug)
    if published_only:
        stmt = stmt.where(Product.status == "published")
    return (await session.execute(stmt)).first()


async def get_admin_product(session: AsyncSession, product_id: int) -> tuple[Product, Category] | None:
    return (await session.execute(_base_query().where(Product.id == product_id))).first()


async def insert_product(session: AsyncSession, values: dict) -> Product:
    product = Product(**values)
    session.add(product)
    await session.flush()
    await session.refresh(product)
    return product


async def update_product(session: AsyncSession, product_id: int, values: dict) -> None:
    await session.execute(
        Product.__table__.update().where(Product.id == product_id).values(**values)
    )


async def list_categories(
    session: AsyncSession, include_archived: bool = False
) -> list[tuple[Category, int]]:
    count = select(Product.category_id, func.count().label("count")).group_by(Product.category_id)
    if not include_archived:
        count = count.where(Product.status == "published")
    subquery = count.subquery()
    stmt = (
        select(Category, func.coalesce(subquery.c.count, 0))
        .outerjoin(subquery, subquery.c.category_id == Category.id)
        .order_by(Category.id)
    )
    return list((await session.execute(stmt)).all())


async def insert_category(session: AsyncSession, name: str, slug: str) -> Category:
    category = Category(name=name, slug=slug)
    session.add(category)
    await session.flush()
    await session.refresh(category)
    return category


async def update_category_name(session: AsyncSession, category_id: int, name: str) -> None:
    await session.execute(
        Category.__table__.update().where(Category.id == category_id).values(name=name)
    )


async def delete_category(session: AsyncSession, category_id: int) -> int:
    result = await session.execute(
        Category.__table__.delete().where(Category.id == category_id)
    )
    return result.rowcount or 0
