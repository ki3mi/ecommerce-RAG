"""Entradas y parámetros de consulta validados con Pydantic."""
import re
from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, Field, StringConstraints, field_validator

from ..core.errors import invalid_input

NumericId = Annotated[int, Field(ge=1, le=4_294_967_295)]
PriceCents = Annotated[int, Field(ge=0, le=100_000_000)]
StockUnits = Annotated[int, Field(ge=0, le=100_000)]
Quantity = Annotated[int, Field(ge=1, le=100_000)]

SortOption = Literal["featured", "price-asc", "price-desc", "name", "newest"]
BooleanFilter = Literal["true", "false"]
ProductStatusLiteral = Literal["published", "archived"]

LOCAL_PHOTO = re.compile(r"^/images/[a-zA-Z0-9][a-zA-Z0-9_-]*\.(?:avif|webp|png|jpe?g)$")
SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,47}$")


class CatalogFilters(BaseModel):
    q: str | None = None
    sku: str | None = None
    category: str | None = None
    minPriceCents: int | None = None
    maxPriceCents: int | None = None
    available: BooleanFilter | None = None
    featured: BooleanFilter | None = None
    sort: SortOption = "featured"
    page: int = 1
    pageSize: int = 12
    status: ProductStatusLiteral | None = None

    @field_validator("q", "sku", "category", mode="before")
    @classmethod
    def _trim(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


async def catalog_params(
    q: Annotated[str | None, Query(max_length=120)] = None,
    sku: Annotated[str | None, Query(max_length=48)] = None,
    category: Annotated[str | None, Query(max_length=100)] = None,
    minPriceCents: Annotated[int | None, Query(ge=0, le=100_000_000)] = None,
    maxPriceCents: Annotated[int | None, Query(ge=0, le=100_000_000)] = None,
    available: BooleanFilter | None = None,
    featured: BooleanFilter | None = None,
    sort: SortOption = "featured",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=48)] = 12,
    status: ProductStatusLiteral | None = None,
) -> CatalogFilters:
    if minPriceCents is not None and maxPriceCents is not None and minPriceCents > maxPriceCents:
        raise invalid_input("maxPriceCents")
    return CatalogFilters(
        q=q,
        sku=sku,
        category=category,
        minPriceCents=minPriceCents,
        maxPriceCents=maxPriceCents,
        available=available,
        featured=featured,
        sort=sort,
        page=page,
        pageSize=pageSize,
        status=status,
    )


class AddCartItem(BaseModel):
    productId: NumericId
    quantity: Quantity = 1


class SetCartItem(BaseModel):
    quantity: Quantity


class LoginInput(BaseModel):
    email: str
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        email = value.strip().lower()
        if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Correo no válido")
        return email


class CategoryInput(BaseModel):
    name: Annotated[str, StringConstraints(min_length=2, max_length=80, strip_whitespace=True)]


class SpecificationInput(BaseModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=80, strip_whitespace=True)]
    value: Annotated[str, StringConstraints(min_length=1, max_length=300, strip_whitespace=True)]


class ProductInput(BaseModel):
    name: Annotated[str, StringConstraints(min_length=2, max_length=120, strip_whitespace=True)]
    brand: Annotated[str, StringConstraints(min_length=1, max_length=80, strip_whitespace=True)]
    sku: str
    categoryId: NumericId
    description: Annotated[str, StringConstraints(min_length=1, max_length=4000, strip_whitespace=True)]
    specifications: Annotated[list[SpecificationInput], Field(max_length=24)]
    imageUrl: Annotated[str, StringConstraints(max_length=1024, strip_whitespace=True)]
    priceCents: PriceCents
    stock: StockUnits
    featured: bool

    @field_validator("sku")
    @classmethod
    def _sku(cls, value: str) -> str:
        sku = value.strip().upper()
        if not SKU_PATTERN.fullmatch(sku):
            raise ValueError("SKU no válido")
        return sku

    @field_validator("imageUrl")
    @classmethod
    def _image(cls, value: str) -> str:
        if LOCAL_PHOTO.fullmatch(value):
            return value
        if re.fullmatch(r"https://[^\s]+", value):
            return value
        raise ValueError("Imagen no válida")


class CreateProductInput(ProductInput):
    status: ProductStatusLiteral = "published"


class StatusInput(BaseModel):
    status: ProductStatusLiteral


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(min_length=1, max_length=500, strip_whitespace=True)]


class ChatInput(BaseModel):
    message: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    history: Annotated[list[ChatTurn], Field(default_factory=list, max_length=20)]

    @field_validator("message")
    @classmethod
    def _message(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("Mensaje vacío")
        return message


async def shop_chat_params(
    view: Literal["top-sellers", "recommendation"],
    previousProductId: NumericId | None = None,
) -> tuple[str, int | None]:
    return view, previousProductId


async def admin_chat_params(
    view: Literal["sales-summary", "top-sellers", "low-stock", "product-stats"],
    previousProductId: NumericId | None = None,
) -> tuple[str, int | None]:
    return view, previousProductId


__all__ = [
    "AddCartItem",
    "CatalogFilters",
    "CategoryInput",
    "ChatInput",
    "ChatTurn",
    "CreateProductInput",
    "LoginInput",
    "ProductInput",
    "SetCartItem",
    "SpecificationInput",
    "StatusInput",
    "admin_chat_params",
    "catalog_params",
    "shop_chat_params",
]
