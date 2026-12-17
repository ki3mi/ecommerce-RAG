"""Punto de entrada de desarrollo: `python -m app` (agrega `--no-reload`)."""
import sys

import uvicorn

from .config import get_settings


def main() -> None:
    settings = get_settings()
    reload = "--no-reload" not in sys.argv
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=settings.API_PORT,
        reload=reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
