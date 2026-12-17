"""Cliente HTTP de Ollama: embeddings con bge-m3 y generación con qwen3."""
import logging

import httpx

from ..config import get_settings
from ..models import EMBEDDING_DIMENSIONS
from .errors import ApiError

logger = logging.getLogger("nodo.api")

UNAVAILABLE_MESSAGE = "El asistente no está disponible en este momento. Inténtalo de nuevo."


def unavailable() -> ApiError:
    return ApiError(503, "CHAT_UNAVAILABLE", UNAVAILABLE_MESSAGE)


async def embed_text(text: str) -> list[float]:
    """Devuelve el vector de bge-m3 para `text` (1024 dimensiones)."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_EMBED_TIMEOUT) as client:
            response = await client.post(
                settings.OLLAMA_URL.rstrip("/") + "/api/embeddings",
                json={
                    "model": settings.OLLAMA_EMBED_MODEL,
                    "prompt": text,
                    "keep_alive": settings.OLLAMA_KEEP_ALIVE,
                },
            )
        response.raise_for_status()
        vector = response.json().get("embedding")
    except (httpx.HTTPError, ValueError, TypeError) as error:
        logger.warning("Embeddings no disponibles: %s", type(error).__name__)
        raise unavailable() from error
    if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
        logger.warning("Vector inválido: se esperaban %s dimensiones", EMBEDDING_DIMENSIONS)
        raise unavailable()
    return vector


async def chat_completion(messages: list[dict[str, str]]) -> str:
    """Genera la respuesta del asistente con qwen3 (sin streaming)."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_CHAT_TIMEOUT) as client:
            response = await client.post(
                settings.OLLAMA_URL.rstrip("/") + "/api/chat",
                json={
                    "model": settings.OLLAMA_CHAT_MODEL,
                    "messages": messages,
                    "stream": False,
                    "keep_alive": settings.OLLAMA_KEEP_ALIVE,
                    "options": {"temperature": 0.2},
                },
            )
        response.raise_for_status()
        content = response.json().get("message", {}).get("content")
    except (httpx.HTTPError, ValueError, TypeError) as error:
        logger.warning("Generación no disponible: %s", type(error).__name__)
        raise unavailable() from error
    if not isinstance(content, str) or not content.strip():
        logger.warning("Ollama devolvió una respuesta vacía")
        raise unavailable()
    return content.strip()


async def is_available() -> bool:
    """Comprueba que Ollama responda; se usa para omitir pruebas sin servicio."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(settings.OLLAMA_URL.rstrip("/") + "/api/tags")
        return response.status_code == 200
    except httpx.HTTPError:
        return False


__all__ = ["chat_completion", "embed_text", "is_available", "unavailable"]
