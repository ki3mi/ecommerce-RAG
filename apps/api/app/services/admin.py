"""Operaciones del panel: dashboard, productos y categorías."""
import unicodedata
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.dberrors import CATEGORY_IN_USE, CATEGORY_MISSING, integrity_error
from ..core.errors import ApiError
from ..repositories import admin as repository
from ..repositories import catalog as catalog_repository
from ..schemas.contract import AdminProductOut, CategoryOut, DashboardOut
from ..schemas.inputs import CategoryInput, CreateProductInput, ProductInput
from .catalog import get_admin_product, list_categories, to_admin_product
from .indexing import index_product_quiet


def slug_for(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    dashed = "".join(ch if ch.isalnum() else "-" for ch in without_marks.lower())
    return dashed.strip("-")


def product_values(input: ProductInput, *, updated_at) -> dict:
    return {
        "name": input.name,
        "brand": input.brand,
        "sku": input.sku,
        "category_id": input.categoryId,
        "description": input.description,
        "specifications": [item.model_dump() for item in input.specifications],
        "image_url": input.imageUrl,
        "price_cents": input.priceCents,
        "stock": input.stock,
        "featured": input.featured,
        "updated_at": updated_at,
    }


async def read_dashboard(session: AsyncSession) -> DashboardOut:
    return DashboardOut(**await repository.dashboard(session))


async def create_product(session: AsyncSession, input: CreateProductInput) -> AdminProductOut:
    base = (slug_for(input.name)[:108] or "producto") + "-" + slug_for(input.sku)
    values = {**product_values(input, updated_at=datetime.now(UTC)), "slug": base, "status": input.status}
    try:
        product = await catalog_repository.insert_product(session, values)
    except IntegrityError as error:
        translated = integrity_error(error, on_foreign_key=CATEGORY_MISSING)
        if translated is None:
            raise
        raise translated
    await index_product_quiet(session, product.id)
    return await get_admin_product(session, product.id)


async def update_product(session: AsyncSession, product_id: int, input: ProductInput) -> AdminProductOut:
    try:
        await catalog_repository.update_product(
            session, product_id, product_values(input, updated_at=datetime.now(UTC))
        )
    except IntegrityError as error:
        translated = integrity_error(error, on_foreign_key=CATEGORY_MISSING)
        if translated is None:
            raise
        raise translated
    await index_product_quiet(session, product_id)
    return await get_admin_product(session, product_id)


async def set_product_status(session: AsyncSession, product_id: int, status: str) -> AdminProductOut:
    await catalog_repository.update_product(
        session, product_id, {"status": status, "updated_at": datetime.now(UTC)}
    )
    await index_product_quiet(session, product_id)
    return await get_admin_product(session, product_id)


async def create_category(session: AsyncSession, input: CategoryInput) -> CategoryOut:
    slug = slug_for(input.name)
    if not slug:
        raise ApiError(400, "INVALID_NAME", "Escribe un nombre con letras o números.")
    try:
        category = await catalog_repository.insert_category(session, input.name, slug)
    except IntegrityError as error:
        translated = integrity_error(error, on_foreign_key=CATEGORY_IN_USE)
        if translated is None:
            raise
        raise translated
    return CategoryOut(id=category.id, name=category.name, slug=category.slug, productCount=0)


async def update_category(session: AsyncSession, category_id: int, input: CategoryInput) -> CategoryOut:
    await catalog_repository.update_category_name(session, category_id, input.name)
    category = next(
        (item for item in await list_categories(session, include_archived=True) if item.id == category_id),
        None,
    )
    if category is None:
        raise ApiError(404, "CATEGORY_NOT_FOUND", "No se encontró la categoría.")
    return category


async def delete_category(session: AsyncSession, category_id: int) -> None:
    try:
        deleted = await catalog_repository.delete_category(session, category_id)
    except IntegrityError as error:
        translated = integrity_error(error, on_foreign_key=CATEGORY_IN_USE)
        if translated is None:
            raise
        raise translated
    if not deleted:
        raise ApiError(404, "CATEGORY_NOT_FOUND", "No se encontró la categoría.")


__all__ = [
    "create_category",
    "create_product",
    "delete_category",
    "product_values",
    "read_dashboard",
    "set_product_status",
    "slug_for",
    "update_category",
    "update_product",
]
