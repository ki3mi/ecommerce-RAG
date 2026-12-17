"""Modelos de respuesta: replican el contrato JSON de la API original."""
from typing import Literal, Union

from pydantic import BaseModel, Field

CURRENCY = "PEN"

ProductStatus = Literal["published", "archived"]
CartLineState = Literal["available", "limited", "unavailable"]


class Specification(BaseModel):
    name: str
    value: str


class CategoryRef(BaseModel):
    id: int
    name: str
    slug: str


class CategoryOut(CategoryRef):
    productCount: int = 0


class ProductOut(BaseModel):
    id: int
    slug: str
    sku: str
    name: str
    brand: str
    category: CategoryRef
    description: str
    specifications: list[Specification]
    imageUrl: str
    priceCents: int
    currency: str = CURRENCY
    stock: int
    available: bool
    featured: bool
    updatedAt: str


class AdminProductOut(ProductOut):
    status: ProductStatus


class ProductPageOut(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    pageSize: int


class AdminProductPageOut(BaseModel):
    items: list[AdminProductOut]
    total: int
    page: int
    pageSize: int


class CartLineOut(BaseModel):
    productId: int
    name: str
    slug: str | None
    imageUrl: str | None
    priceCents: int | None
    stock: int
    quantity: int
    state: CartLineState
    subtotalCents: int


class CartOut(BaseModel):
    lines: list[CartLineOut]
    itemCount: int
    subtotalCents: int
    currency: str = CURRENCY


class AdminUserOut(BaseModel):
    id: int
    email: str
    role: Literal["admin"]


class DashboardCategory(BaseModel):
    id: int
    name: str
    products: int
    units: int


class LowStockItem(BaseModel):
    id: int
    name: str
    sku: str
    stock: int


class SoldOutItem(BaseModel):
    id: int
    name: str
    sku: str


class DashboardOut(BaseModel):
    publishedProducts: int
    availableUnits: int
    outOfStock: int
    activeCarts: int
    categories: list[DashboardCategory]
    lowStock: list[LowStockItem]
    soldOut: list[SoldOutItem]


class HealthOut(BaseModel):
    status: str = "ok"


# --- Chats de demostración -------------------------------------------------


class ChatProduct(BaseModel):
    id: int
    name: str
    sku: str
    slug: str
    imageUrl: str
    priceCents: int
    currency: str = CURRENCY
    stock: int


class ChatSale(BaseModel):
    id: int
    name: str
    sku: str
    unitsSold: int


class ChatInventory(BaseModel):
    id: int
    name: str
    sku: str
    stock: int


class ShopTopSellersReply(BaseModel):
    kind: Literal["shop-top-sellers"] = "shop-top-sellers"
    products: list[ChatProduct]


class RecommendationReply(BaseModel):
    kind: Literal["recommendation"] = "recommendation"
    product: ChatProduct | None


class SalesSummaryReply(BaseModel):
    kind: Literal["sales-summary"] = "sales-summary"
    leader: ChatSale | None
    productCount: int
    totalUnitsSold: int


class AdminTopSellersReply(BaseModel):
    kind: Literal["admin-top-sellers"] = "admin-top-sellers"
    products: list[ChatSale]


class LowStockReply(BaseModel):
    kind: Literal["low-stock"] = "low-stock"
    products: list[ChatInventory]


class ProductStatsProduct(ChatProduct):
    unitsSold: int


class ProductStatsReply(BaseModel):
    kind: Literal["product-stats"] = "product-stats"
    product: ProductStatsProduct | None


ChatReply = Union[
    ShopTopSellersReply,
    RecommendationReply,
    SalesSummaryReply,
    AdminTopSellersReply,
    LowStockReply,
    ProductStatsReply,
]


# --- Chat RAG --------------------------------------------------------------


class ChatAnswer(BaseModel):
    """Respuesta del asistente con recuperación semántica."""

    reply: str
    products: list[ChatProduct]


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorOut(BaseModel):
    error: ErrorBody


__all__ = [
    "AdminProductOut",
    "AdminProductPageOut",
    "AdminTopSellersReply",
    "AdminUserOut",
    "CURRENCY",
    "CartLineOut",
    "CartOut",
    "CategoryOut",
    "CategoryRef",
    "ChatAnswer",
    "ChatInventory",
    "ChatProduct",
    "ChatReply",
    "ChatSale",
    "DashboardCategory",
    "DashboardOut",
    "ErrorOut",
    "HealthOut",
    "LowStockItem",
    "LowStockReply",
    "ProductOut",
    "ProductPageOut",
    "ProductStatsProduct",
    "ProductStatsReply",
    "ProductStatus",
    "RecommendationReply",
    "SalesSummaryReply",
    "SoldOutItem",
    "ShopTopSellersReply",
    "Specification",
]
