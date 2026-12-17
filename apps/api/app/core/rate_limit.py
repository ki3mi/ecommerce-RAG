"""Límite de intentos en memoria para el inicio de sesión administrativo."""
import time
from collections import defaultdict


class RateLimiter:
    """Ventana fija por dirección IP: solo los intentos fallidos cuentan."""

    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def _prune(self, key: str, now: float) -> list[float]:
        stale = [item for item in self._attempts[key] if now - item >= self.window_seconds]
        if stale:
            self._attempts[key] = [item for item in self._attempts[key] if now - item < self.window_seconds]
        return self._attempts[key]

    def exceeded(self, key: str) -> bool:
        now = time.monotonic()
        return len(self._prune(key, now)) >= self.limit

    def hit(self, key: str) -> None:
        self._attempts[key].append(time.monotonic())

    def release(self, key: str) -> None:
        """Los intentos exitosos no consumen cuota (equivale a skipSuccessfulRequests)."""
        attempts = self._attempts.get(key)
        if attempts:
            attempts.pop()


__all__ = ["RateLimiter"]
