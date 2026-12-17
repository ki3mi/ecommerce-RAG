"""Sesiones administrativas: login, verificación y cierre."""
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import ApiError
from ..core.security import UNUSED_HASH, password_matches
from ..core.tokens import new_token, read_token_hash
from ..models import AdminUser
from ..repositories import admin as repository
from ..schemas.contract import AdminUserOut

ADMIN_COOKIE = "nodo_admin"
SESSION_LIFETIME = timedelta(hours=8)


def to_admin_user(user: AdminUser) -> AdminUserOut:
    return AdminUserOut(id=user.id, email=user.email, role="admin")


async def login(
    session: AsyncSession, email: str, password: str, previous_token_hash: str | None
) -> tuple[AdminUserOut, str]:
    admin = await repository.find_user_by_email(session, email)
    # Se verifica siempre para no revelar qué correpos existen.
    verified = password_matches(password, admin.password_hash if admin else UNUSED_HASH)
    if admin is None or not verified or admin.role != "admin":
        raise ApiError(401, "INVALID_CREDENTIALS", "El correo o la contraseña son incorrectos.")

    token, token_hash = new_token()
    expires = datetime.now(UTC) + SESSION_LIFETIME
    await repository.create_session(session, token_hash, admin.id, expires, previous_token_hash)
    return to_admin_user(admin), token


async def current_admin(session: AsyncSession, cookie_value: object) -> AdminUserOut:
    token_hash = read_token_hash(cookie_value)
    admin = await repository.user_for_session(session, token_hash) if token_hash else None
    if admin is None:
        raise ApiError(401, "AUTH_REQUIRED", "Inicia sesión para acceder al panel.")
    if admin.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Esta acción requiere acceso de administrador.")
    return to_admin_user(admin)


async def logout(session: AsyncSession, cookie_value: object) -> None:
    await repository.delete_session(session, read_token_hash(cookie_value))


__all__ = ["ADMIN_COOKIE", "SESSION_LIFETIME", "current_admin", "login", "logout", "to_admin_user"]
