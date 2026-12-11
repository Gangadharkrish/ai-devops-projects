"""FastAPI entry point. Run with: uvicorn app.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.database import init_db

settings = get_settings()
setup_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting {}", settings.service_name)
    logger.info("CORS origins: {}", settings.cors_origin_list)
    # Log only WHETHER the key is set, never the key itself
    logger.info("OpenRouter key configured: {}", bool(settings.openrouter_api_key.get_secret_value()))
    init_db(settings.database_url)  # history; the app still runs if this fails
    yield
    logger.info("Shutting down {}", settings.service_name)


app = FastAPI(title="AI Kubernetes Agent API", version="0.1.0", lifespan=lifespan)

# Allow the browser frontend (a different origin/port) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
