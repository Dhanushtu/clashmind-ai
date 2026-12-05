"""FastAPI application entrypoint for ClashMind AI."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.init_db import init_database
from app.database.session import engine

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger("clashmind.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and migrations on application startup."""
    init_database(engine)
    logger.info(
        "ClashMind AI backend initialized",
        extra={
            "extra_fields": {
                "app_name": settings.app_name,
                "version": settings.app_version,
                "environment": settings.app_env,
                "database_url": settings.database_url,
            }
        },
    )
    yield
    logger.info("ClashMind AI backend shutting down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title="ClashMind AI — War Intelligence & Allocation API",
        description=(
            "Sprint 01 backend powering Module 1 (Deterministic War Intelligence Processor, "
            "Google OR-Tools CP-SAT War Allocation Optimizer, Greedy Baseline Comparison, "
            "and Explainable War Allocation) backed by SQLite."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(GZipMiddleware, minimum_size=1000)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        logger.info(
            "HTTP request processed",
            extra={
                "extra_fields": {
                    "method": request.method,
                    "path": str(request.url.path),
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        return response

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.get("/", tags=["Root"], summary="Backend root status")
    def read_root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health",
        }

    return application


app = create_app()
