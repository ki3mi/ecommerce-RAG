"""Traducción de excepciones a la respuesta JSON de error de la API."""
import json
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError

from ..core.errors import ApiError
from ..core.dberrors import DUPLICATE_MESSAGE, sqlstate

logger = logging.getLogger("nodo.api")

DATABASE_MESSAGE = "La tienda está temporalmente fuera de servicio. Inténtalo de nuevo."


def error_payload(status: int, code: str, message: str) -> JSONResponse:
    headers = {"Cache-Control": "no-store"} if status else None
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, error: ApiError) -> JSONResponse:
        return error_payload(error.status_code, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def _invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
        issues = error.errors()
        first = issues[0] if issues else {}
        if first.get("type") in {"json_invalid", "json_type"}:
            return error_payload(400, "INVALID_JSON", "El cuerpo de la solicitud debe ser JSON válido.")
        location = first.get("loc") or ()
        field = str(location[-1]) if location else None
        if field is None:
            return error_payload(400, "INVALID_INPUT", "Revisa los datos enviados.")
        return error_payload(400, "INVALID_INPUT", f"Revisa el campo «{field}».")

    @app.exception_handler(json.JSONDecodeError)
    async def _invalid_json(request: Request, error: json.JSONDecodeError) -> JSONResponse:
        return error_payload(400, "INVALID_JSON", "El cuerpo de la solicitud debe ser JSON válido.")

    @app.exception_handler(IntegrityError)
    async def _integrity(request: Request, error: IntegrityError) -> JSONResponse:
        if sqlstate(error) == "23505":
            return error_payload(409, "DUPLICATE", DUPLICATE_MESSAGE)
        logger.warning("Violación de integridad sin traducir: %s", sqlstate(error))
        return error_payload(409, "INVALID_RELATION", "La operación no se puede completar con los datos enviados.")

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    @app.exception_handler(TimeoutError)
    async def _database_unavailable(request: Request, error: Exception) -> JSONResponse:
        logger.warning("Base de datos no disponible: %s", type(error).__name__)
        return error_payload(503, "DATABASE_UNAVAILABLE", DATABASE_MESSAGE)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, error: Exception) -> JSONResponse:
        logger.exception("Error interno de la tienda")
        return error_payload(500, "INTERNAL_ERROR", "Ocurrió un error. Inténtalo de nuevo.")


__all__ = ["error_payload", "register_exception_handlers"]
