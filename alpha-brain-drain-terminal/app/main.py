"""FastAPI application factory & entrypoint.

Wires the engine together: logging, CORS, the versioned router, and a couple of
operational niceties (a root redirect to the docs, structured startup logging).

Run locally:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs for interactive Swagger.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app import __version__
from app.api.ingest import router as ingest_router
from app.api.routes import router as api_router
from app.config import get_settings
from app.services import nlp_engine

# Basic structured-ish logging. In production, swap for JSON logs shipped to
# your aggregator (Datadog / Loki / CloudWatch).
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("brain_drain")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks."""
    settings = get_settings()
    logger.info(
        "Starting %s v%s [env=%s] — NLP backend: %s",
        settings.app_name, __version__, settings.environment,
        nlp_engine.active_backend(),
    )
    if nlp_engine.active_backend() != "textblob":
        # Loud warning: we're running on the degraded fallback scorer.
        logger.warning(
            "TextBlob unavailable — running on the fallback lexicon scorer. "
            "Install requirements.txt for production-grade sentiment."
        )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Application factory (keeps construction testable and importable)."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Database-backed talent-intelligence engine. Scores a company's "
            "brain-drain vulnerability (TVS, 0–100) from **ingested, persisted** "
            "executive attrition and employee sentiment — never fabricated. "
            "Unknown tickers return 404. Writes require an `X-API-Key`. "
            "Synthetic demo data is flagged `is_synthetic` and loaded via `python -m app.seed`."
        ),
        lifespan=lifespan,
    )

    # CORS — Phase 2 front-end will live on a different origin. Lock this down
    # to the real dashboard domain(s) before production; '*' is dev-only.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Mount the versioned API under the configured prefix (default /api/v1).
    app.include_router(api_router, prefix=settings.api_prefix)
    app.include_router(ingest_router, prefix=settings.api_prefix)

    _landing = Path(__file__).resolve().parent / "static" / "landing.html"

    @app.get("/", include_in_schema=False)
    async def root() -> FileResponse:
        """Serve the branded API status / landing page."""
        return FileResponse(_landing)

    return app


# The ASGI application object uvicorn looks for: `uvicorn app.main:app`.
app = create_app()
