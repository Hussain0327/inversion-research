"""FastAPI application entry point and middleware configuration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.api.auth import router as auth_router
from src.api.bridge import router as bridge_router
from src.api.chat import router as chat_router
from src.api.companies import router as companies_router
from src.api.contradictions import router as contradictions_router
from src.api.documents import router as documents_router
from src.api.extractions import router as extractions_router
from src.api.health import router as health_router
from src.api.jobs import router as jobs_router
from src.api.rate_limit import limiter
from src.api.screener import router as screener_router
from src.config import settings
from src.utils.logging import get_logger, setup_logging

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    logger.info("Starting Inversion Thesis Engine")
    from src.storage.s3_compatible import S3CompatibleStorage

    app.state.storage = S3CompatibleStorage()
    yield
    logger.info("Shutting down Inversion Thesis Engine")


app = FastAPI(
    title="Inversion Thesis Engine",
    description="Evidence system for PE deal evaluation",
    version="0.1.0",
    lifespan=lifespan,
)

allowed_origins = (
    ["http://localhost:3000", "http://localhost:5173", "http://localhost:8501"]
    if settings.is_dev
    else [origin.strip() for origin in settings.ALLOWED_ORIGINS.split(",") if origin.strip()]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Routers
app.include_router(health_router)
app.include_router(companies_router)
app.include_router(documents_router)
app.include_router(extractions_router)
app.include_router(jobs_router)
app.include_router(screener_router)
app.include_router(contradictions_router)
app.include_router(bridge_router)
app.include_router(chat_router)
app.include_router(auth_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc, path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
