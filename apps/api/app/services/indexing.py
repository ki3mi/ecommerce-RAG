"""Indexación de productos en pgvector: documento, hash y embeddings de bge-m3."""
import hashlib
import logging

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..core import ollama
from ..models import Category, Product, ProductEmbedding

logger = logging.getLogger("nodo.api")


def build_document(product: Product, category: Category) -> str:
    """Texto representativo del producto. Sin precio ni stock: se leen en tiempo real."""
    specifications = product.specifications or []
    details = "; ".join(
        f"{item.get('name')}: {item.get('value')}"
        for item in specifications
        if isinstance(item, dict) and item.get("name")
    )
    parts = [
        product.name,
        f"Marca: {product.brand}",
        f"Categoría: {category.name}",
        f"SKU: {product.sku}",
        product.description,
    ]
    if details:
        parts.append(f"Características: {details}")
    return "\n".join(parts)


def document_hash(document: str) -> str:
    return hashlib.sha256(document.encode("utf-8")).hexdigest()


async def _product_row(session: AsyncSession, product_id: int) -> tuple[Product, Category] | None:
    stmt = (
        select(Product, Category)
        .join(Category, Category.id == Product.category_id)
        .where(Product.id == product_id)
    )
    return (await session.execute(stmt)).first()


async def index_product(session: AsyncSession, product_id: int) -> bool:
    """Embedde el producto si su contenido cambió. Devuelve True si hubo escritura."""
    row = await _product_row(session, product_id)
    if row is None:
        return False
    product, category = row
    document = build_document(product, category)
    digest = document_hash(document)
    current = (
        await session.execute(
            select(ProductEmbedding.content_hash).where(ProductEmbedding.product_id == product_id)
        )
    ).scalar_one_or_none()
    if current == digest:
        return False

    vector = await ollama.embed_text(document)
    statement = pg_insert(ProductEmbedding).values(
        product_id=product_id,
        content_hash=digest,
        embedding=vector,
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[ProductEmbedding.product_id],
            set_={
                "content_hash": statement.excluded.content_hash,
                "embedding": statement.excluded.embedding,
                "updated_at": func.now(),
            },
        )
    )
    return True


async def index_product_quiet(session: AsyncSession, product_id: int) -> bool:
    """Indexa sin interrumpir la operación del panel si Ollama no responde."""
    try:
        return await index_product(session, product_id)
    except Exception as error:  # el panel debe seguir funcionando sin Ollama
        logger.warning("No se pudo indexar el producto %s: %s", product_id, type(error).__name__)
        return False


async def reindex_all(session: AsyncSession) -> tuple[int, int]:
    """Reindexa todo el catálogo. Devuelve (embedidos, sin cambios)."""
    product_ids = (await session.execute(select(Product.id))).scalars().all()
    indexed = 0
    unchanged = 0
    for product_id in product_ids:
        if await index_product(session, product_id):
            indexed += 1
        else:
            unchanged += 1
    return indexed, unchanged


async def indexed_count(session: AsyncSession) -> int:
    return int(
        (await session.execute(select(func.count(ProductEmbedding.product_id)))).scalar_one()
    )


__all__ = [
    "build_document",
    "document_hash",
    "index_product",
    "index_product_quiet",
    "indexed_count",
    "reindex_all",
]
