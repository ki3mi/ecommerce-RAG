"""Prepara la base de pruebas `rag_store_test` y fija las credenciales del panel."""
import asyncio
import os
import random
import string
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

TEST_DB = os.environ.get("TEST_POSTGRES_DB", "rag_store_test")

from app.config import Settings  # noqa: E402

_settings = Settings()
# La URL de la base de pruebas tiene prioridad sobre `.env` y el pool se
# desactiva para que cada consulta abra su conexión en el bucle vigente.
os.environ["DATABASE_URL"] = (
    f"postgresql+asyncpg://{_settings.POSTGRES_USER}:{_settings.POSTGRES_PASSWORD}"
    f"@{_settings.POSTGRES_HOST}:{_settings.POSTGRES_PORT}/{TEST_DB}"
)
os.environ["DB_POOL"] = "null"

ADMIN_EMAIL = "prueba@nodo.local"
TABLES = (
    "admin_sessions, admin_users, cart_items, carts, "
    "demo_product_sales, products, categories"
)


async def _create_database() -> None:
    conn = await asyncpg.connect(
        user=_settings.POSTGRES_USER,
        password=_settings.POSTGRES_PASSWORD,
        host=_settings.POSTGRES_HOST,
        port=_settings.POSTGRES_PORT,
        database=_settings.POSTGRES_DB,
    )
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", TEST_DB
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    finally:
        await conn.close()


def _migrate() -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_DIR,
        check=True,
        env=dict(os.environ),
    )


async def _reset(password: str) -> None:
    from app.core.security import password_hash
    from app.db import session_scope
    from app.models import AdminUser
    from app.seed import seed_catalog
    from sqlalchemy import text

    async with session_scope() as session:
        await session.execute(text(f"TRUNCATE TABLE {TABLES} RESTART IDENTITY CASCADE"))
    await seed_catalog()
    async with session_scope() as session:
        session.add(
            AdminUser(email=ADMIN_EMAIL, password_hash=password_hash(password), role="admin")
        )


@pytest.fixture(scope="session", autouse=True)
def database():
    asyncio.run(_create_database())
    _migrate()
    password = "".join(random.choices(string.ascii_letters + string.digits, k=24))
    asyncio.run(_reset(password))
    yield {"email": ADMIN_EMAIL, "password": password}


@pytest.fixture()
def app():
    from app.main import create_app

    return create_app(serve_frontend=False)
