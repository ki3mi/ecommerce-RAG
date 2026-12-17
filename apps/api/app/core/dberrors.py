"""Traduce violaciones de integridad de PostgreSQL a errores de la API."""
from sqlalchemy.exc import IntegrityError

from .errors import ApiError

DUPLICATE_MESSAGE = "Ya existe un registro con ese nombre, código o enlace."
CATEGORY_IN_USE = "Mueve los productos asociados antes de eliminar la categoría."
CATEGORY_MISSING = "La categoría seleccionada ya no está disponible."


def sqlstate(error: Exception) -> str | None:
    orig = getattr(error, "orig", None)
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def integrity_error(error: IntegrityError, *, on_foreign_key: str) -> ApiError | None:
    state = sqlstate(error)
    if state == "23505":
        return ApiError(409, "DUPLICATE", DUPLICATE_MESSAGE)
    if state == "23503":
        return ApiError(409, on_foreign_key, CATEGORY_IN_USE if on_foreign_key == "CATEGORY_IN_USE" else CATEGORY_MISSING)
    return None


__all__ = ["CATEGORY_IN_USE", "CATEGORY_MISSING", "DUPLICATE_MESSAGE", "integrity_error", "sqlstate"]
