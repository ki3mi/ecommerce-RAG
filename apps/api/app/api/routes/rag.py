"""Ruta del chat RAG de la tienda: recuperación semántica + generación."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.errors import ApiError
from ...db import get_session
from ...schemas.contract import ChatAnswer
from ...schemas.inputs import ChatInput
from ...services import rag as rag_service
from ..deps import client_key

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatAnswer)
async def chat(
    body: ChatInput,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ChatAnswer:
    """Responde una consulta del cliente con productos recuperados del catálogo."""
    limiter = request.app.state.chat_limiter
    key = client_key(request)
    if limiter.exceeded(key):
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Has enviado muchos mensajes. Espera un momento y vuelve a intentarlo.",
        )
    limiter.hit(key)
    return await rag_service.ask(
        session,
        body.message,
        [turn.model_dump() for turn in body.history],
    )


__all__ = ["router"]
