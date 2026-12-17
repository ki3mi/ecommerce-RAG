"""Reindexa todo el catálogo en pgvector: `python -m app.reindex` (npm run db:index)."""
import asyncio

from .db import session_scope
from .services.indexing import reindex_all


async def main() -> None:
    try:
        async with session_scope() as session:
            indexed, unchanged = await reindex_all(session)
    except Exception as error:
        message = getattr(error, "message", type(error).__name__)
        print(f"No se pudo generar el índice vectorial: {message}")
        raise SystemExit(1) from error
    print(f"Índice actualizado: {indexed} productos embedidos, {unchanged} sin cambios.")


if __name__ == "__main__":
    asyncio.run(main())
