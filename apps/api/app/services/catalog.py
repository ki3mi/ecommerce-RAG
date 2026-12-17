"""Reglas de negocio del catálogo: conversión a contratos y errores 404."""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import ApiError
from ..models import Category, Product
from ..repositories import catalog as repository
from ..schemas.contract import (
    AdminProductOut,
    AdminProductPageOut,
    CategoryOut,
    CategoryRef,
    ProductOut,
    ProductPageOut,
    Specification,
)
from ..schemas.inputs import CatalogFilters


def iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def to_product(product: Product, category: Category) -> ProductOut:
    specifications = product.specifications or []
    return ProductOut(
        id=product.id,
        slug=product.slug,
        sku=product.sku,
        name=product.name,
        brand=product.brand,
        category=CategoryRef(id=category.id, name=category.name, slug=category.slug),
        description=product.description,
        specifications=[Specification(**item) for item in specifications],
        imageUrl=product.image_url,
        priceCents=product.price_cents,
        stock=product.stock,
        available=product.stock > 0,
        featured=bool(product.featured),
        updatedAt=iso_utc(product.updated_at),
    )


def to_admin_product(product: Product, category: Category) -> AdminProductOut:
    base = to_product(product, category).model_dump()
    return AdminProductOut(**base, status=product.status)


async def list_public_products(session: AsyncSession, filters: CatalogFilters) -> ProductPageOut:
    rows, total = await repository.list_products(
        session, CatalogFilters(**{**filters.model_dump(), "status": "published"})
    )
    return ProductPageOut(
        items=[to_product(product, category) for product, category in rows],
        total=total,
        page=filters.page,
        pageSize=filters.pageSize,
    )


async def list_admin_products(
    session: AsyncSession, filters: CatalogFilters
) -> AdminProductPageOut:
    rows, total = await repository.list_products(session, filters)
    return AdminProductPageOut(
        items=[to_admin_product(product, category) for product, category in rows],
        total=total,
        page=filters.page,
        pageSize=filters.pageSize,
    )


async def get_public_product(session: AsyncSession, slug: str) -> ProductOut:
    row = await repository.get_product_by_slug(session, slug)
    if row is None:
        raise ApiError(404, "PRODUCT_NOT_FOUND", "El producto no está en el catálogo.")
    return to_product(*row)


async def get_admin_product(session: AsyncSession, product_id: int) -> AdminProductOut:
    row = await repository.get_admin_product(session, product_id)
    if row is None:
        raise ApiError(404, "PRODUCT_NOT_FOUND", "No se encontró el producto.")
    return to_admin_product(*row)


async def list_categories(session: AsyncSession, include_archived: bool = False) -> list[CategoryOut]:
    rows = await repository.list_categories(session, include_archived)
    return [
        CategoryOut(id=category.id, name=category.name, slug=category.slug, productCount=int(count))
        for category, count in rows
    ]


async def find_category(session: AsyncSession, category_id: int) -> CategoryOut | None:
    categories = await list_categories(session, include_archived=True)
    return next((item for item in categories if item.id == category_id), None)


__all__ = [
    "find_category",
    "get_admin_product",
    "get_public_product",
    "iso_utc",
    "list_admin_products",
    "list_categories",
    "list_public_products",
    "to_admin_product",
    "to_product",
]
