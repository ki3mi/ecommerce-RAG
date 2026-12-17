"""Tokens de sesión y de carrito: 32 bytes en base64url con hash SHA-256."""
import hashlib
import secrets
import re

_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_token() -> tuple[str, str]:
    value = secrets.token_urlsafe(32)
    return value, hash_token(value)


def read_token_hash(value: object) -> str | None:
    if isinstance(value, str) and _TOKEN_PATTERN.fullmatch(value):
        return hash_token(value)
    return None


__all__ = ["hash_token", "new_token", "read_token_hash"]
