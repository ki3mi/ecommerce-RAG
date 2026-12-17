"""Hash de contraseñas con scrypt compatible con la implementación anterior de Node.

Formato: `<salt_hex>:<hash_hex>` con salt de 16 bytes y derivación de 64 bytes
(scrypt N=16384, r=8, p=1), que son los valores por defecto de `crypto.scrypt`.
"""
import hashlib
import hmac
import secrets

_SALT_BYTES = 16
_KEY_BYTES = 64
_N, _R, _P = 16384, 8, 1
UNUSED_HASH = "0" * 32 + ":" + "0" * 128


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=_KEY_BYTES, maxmem=64 * 1024 * 1024
    )
    return salt.hex() + ":" + digest.hex()


def password_matches(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=len(expected) or _KEY_BYTES,
        maxmem=64 * 1024 * 1024,
    )
    return hmac.compare_digest(expected, actual)


__all__ = ["UNUSED_HASH", "password_hash", "password_matches"]
