"""Guion de los chats de demostración: consulta las vistas del catálogo."""
from sqlalchemy.ext.asyncio import AsyncSession

from ..repositories import chat as repository
from ..schemas.contract import (
    AdminTopSellersReply,
    ChatInventory,
    ChatProduct,
    ChatReply,
    ChatSale,
    LowStockReply,
    ProductStatsProduct,
    ProductStatsReply,
    RecommendationReply,
    SalesSummaryReply,
    ShopTopSellersReply,
)

ChatRow = tuple


def to_chat_product(row: ChatRow) -> ChatProduct:
    mapping = row._mapping if hasattr(row, "_mapping") else row
    return ChatProduct(
        id=mapping["id"],
        name=mapping["name"],
        sku=mapping["sku"],
        slug=mapping["slug"],
        imageUrl=mapping["image_url"],
        priceCents=mapping["price_cents"],
        stock=mapping["stock"],
    )


async def shop_chat(
    session: AsyncSession, view: str, previous_product_id: int | None
) -> ShopTopSellersReply | RecommendationReply:
    if view == "top-sellers":
        products = [to_chat_product(row) for row in await repository.best_sellers(session)]
        return ShopTopSellersReply(products=products)
    row = await repository.random_product(session, previous_product_id, prefer_in_stock=True)
    return RecommendationReply(product=to_chat_product(row) if row else None)


async def admin_chat(
    session: AsyncSession, view: str, previous_product_id: int | None
) -> ChatReply:
    if view == "low-stock":
        rows = await repository.low_stock(session)
        products = [
            ChatInventory(id=row.id, name=row.name, sku=row.sku, stock=row.stock) for row in rows
        ]
        return LowStockReply(products=products)

    if view == "product-stats":
        row = await repository.random_product(session, previous_product_id, with_sales=True)
        if row is None:
            return ProductStatsReply(product=None)
        mapping = row._mapping
        return ProductStatsReply(
            product=ProductStatsProduct(**to_chat_product(row).model_dump(), unitsSold=mapping["units_sold"] or 0)
        )

    rows = await repository.best_sellers(session)
    sales = [
        ChatSale(id=row.id, name=row.name, sku=row.sku, unitsSold=row.units_sold) for row in rows
    ]
    if view == "sales-summary":
        return SalesSummaryReply(
            leader=sales[0] if sales else None,
            productCount=len(sales),
            totalUnitsSold=sum(sale.unitsSold for sale in sales),
        )
    return AdminTopSellersReply(products=sales)


__all__ = ["admin_chat", "shop_chat", "to_chat_product"]
