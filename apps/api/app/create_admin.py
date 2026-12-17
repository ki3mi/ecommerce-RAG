"""Crea la cuenta administrativa a partir de ADMIN_EMAIL y ADMIN_PASSWORD en `.env`."""
import asyncio
import re

from sqlalchemy import select

from .config import get_settings
from .core.security import password_hash
from .db import session_scope
from .models import AdminUser


async def create_admin(email: str, password: str) -> None:
    async with session_scope() as session:
        existing = (
            await session.execute(select(AdminUser).where(AdminUser.email == email))
        ).scalar_one_or_none()
        if existing is not None:
            print("La cuenta administrativa ya existe para " + email + ".")
            return
        session.add(AdminUser(email=email, password_hash=password_hash(password), role="admin"))
    print("Cuenta administrativa creada para " + email + ".")


def main() -> None:
    settings = get_settings()
    email = settings.ADMIN_EMAIL.strip().lower()
    password = settings.ADMIN_PASSWORD
    valid_email = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)) and len(email) <= 254
    if not valid_email or not (12 <= len(password) <= 128):
        print("Define ADMIN_EMAIL y una ADMIN_PASSWORD de 12 a 128 caracteres en .env.")
        raise SystemExit(1)
    asyncio.run(create_admin(email, password))


if __name__ == "__main__":
    main()
