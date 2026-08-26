"""
main.py — FastAPI application entry point (stub).
Phase 6 will wire the real router and mount the UI static files.
"""
import logging
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.api.routes import router, limiter

logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "msg": "%(message)s"}'
)

from contextlib import asynccontextmanager
import threading
import os
from src.ingestion.pipeline import run_pipeline

@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("AUTO_INGEST_ON_STARTUP", "true").lower() == "true":
        logging.info("Starting automated ingestion in the background...")
        # Start ingestion in a separate thread so it doesn't block the server startup
        t = threading.Thread(target=run_pipeline, kwargs={"dry_run": False, "force_refresh": False})
        t.daemon = True
        t.start()
    yield

app = FastAPI(
    title="Mutual Fund FAQ Assistant",
    version="1.0.0",
    description=(
        "Facts-only RAG-based FAQ assistant for 10 ICICI Prudential and "
        "Nippon India mutual fund schemes."
    ),
    lifespan=lifespan
)

# API routes
app.include_router(router, prefix="/api")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Serve UI static files at root (Phase 7 will populate ui/)
# Mount is behind try/except so the app still starts if ui/ is a placeholder.
try:
    app.mount("/", StaticFiles(directory="ui", html=True), name="ui")
except RuntimeError:
    pass  # ui/ directory not yet populated — fine during early phases
