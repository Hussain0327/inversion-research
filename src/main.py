from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.bridge import router as bridge_router
from src.api.companies import router as companies_router
from src.api.contradictions import router as contradictions_router
from src.api.documents import router as documents_router
from src.api.extractions import router as extractions_router
from src.api.health import router as health_router
from src.api.jobs import router as jobs_router
from src.api.screener import router as screener_router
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(health_router)
app.include_router(companies_router)
app.include_router(documents_router)
app.include_router(extractions_router)
app.include_router(jobs_router)
app.include_router(screener_router)
app.include_router(contradictions_router)
app.include_router(bridge_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc, path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
