"""Configuración de la aplicación leída desde `.env` en la raíz del monorepo."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", frozen=True)

    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "rag_user"
    POSTGRES_PASSWORD: str = "rag_password_dev"
    POSTGRES_DB: str = "rag_store"

    API_PORT: int = 3001
    WEB_PORT: int = 5173
    PUBLIC_ORIGIN: str | None = None

    ADMIN_EMAIL: str = "admin@nodo.local"
    ADMIN_PASSWORD: str = ""

    # Permite sobrescribir la URL completa (por ejemplo, la base de pruebas).
    DATABASE_URL: str | None = None
    # "null" desactiva el pool de conexiones (usado en pruebas con bucles cortos).
    DB_POOL: str = "pool"

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def allowed_origins(self) -> set[str]:
        if self.PUBLIC_ORIGIN:
            return {self.PUBLIC_ORIGIN.rstrip("/")}
        origins: set[str] = set()
        for port in (self.WEB_PORT, self.API_PORT):
            origins.add(f"http://127.0.0.1:{port}")
            origins.add(f"http://localhost:{port}")
        return origins

    @property
    def secure_cookies(self) -> bool:
        return bool(self.PUBLIC_ORIGIN and self.PUBLIC_ORIGIN.startswith("https:"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
