"""Errores de aplicación con código de negocio y estado HTTP."""
from fastapi import status


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def invalid_input(field: str | None = None) -> ApiError:
    message = f"Revisa el campo «{field}»." if field else "Revisa los datos enviados."
    return ApiError(status.HTTP_400_BAD_REQUEST, "INVALID_INPUT", message)


__all__ = ["ApiError", "invalid_input"]
