"""KisanSaathi-AI FastAPI Application Entry Point.

Configures lifespan startup/shutdown hooks, CORS middleware with exposed custom headers,
header sanitization, zero-leakage log filtering, standardized exception envelopes,
and /api/v1 router aggregation.
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from typing import Any, AsyncGenerator, Dict

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx

from app.api.v1 import api_v1_router
from app.core.config import get_settings, is_dummy_value
from app.core.exceptions import AppException, ServiceException
from app.core.security import (
    HeaderSanitizationMiddleware,
    ZeroLeakageLogFilter,
    register_active_secret,
    scrub_secrets,
)
from app.db.session import check_db_health, engine, init_db
from sqlalchemy.engine import make_url
import urllib.parse

# Configure logger
logger = logging.getLogger("kisansaathi")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)


def register_active_secrets(settings: Any) -> list[str]:
    """Extract and register live credentials into ZeroLeakageLogFilter and HeaderSanitizationMiddleware."""
    active_secrets: list[str] = []

    # 1. Gnani API Key
    if hasattr(settings, "GNANI_API_KEY") and settings.GNANI_API_KEY:
        val = settings.GNANI_API_KEY.get_secret_value().strip()
        if val and not is_dummy_value(val):
            active_secrets.append(val)

    # 2. Gemini API Key
    if hasattr(settings, "GEMINI_API_KEY") and settings.GEMINI_API_KEY:
        val = settings.GEMINI_API_KEY.get_secret_value().strip()
        if val and not is_dummy_value(val):
            active_secrets.append(val)

    # 3. Database Password from DATABASE_URL
    if hasattr(settings, "DATABASE_URL") and settings.DATABASE_URL:
        db_val = settings.DATABASE_URL
        url_str = db_val.get_secret_value() if hasattr(db_val, "get_secret_value") else str(db_val)
        try:
            parsed = make_url(url_str.strip())
            if parsed.password:
                pw = parsed.password.strip()
                if pw and not is_dummy_value(pw):
                    active_secrets.append(pw)
                    quoted = urllib.parse.quote(pw)
                    if quoted != pw:
                        active_secrets.append(quoted)
        except Exception:
            pass

    # Register into ZeroLeakageLogFilter
    if hasattr(ZeroLeakageLogFilter, "active_secrets") and isinstance(ZeroLeakageLogFilter.active_secrets, set):
        ZeroLeakageLogFilter.active_secrets.update(active_secrets)

    # Register into HeaderSanitizationMiddleware
    if hasattr(HeaderSanitizationMiddleware, "active_secrets") and isinstance(HeaderSanitizationMiddleware.active_secrets, set):
        HeaderSanitizationMiddleware.active_secrets.update(active_secrets)

    # Register into global active secrets
    for s in active_secrets:
        register_active_secret(s)

    return active_secrets


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown lifecycle."""
    settings = get_settings()
    app.state.settings = settings
    app.state.start_time = datetime.now(timezone.utc)
    app.state.services = {
        "database": "unknown",
        "gnani_stt": "unverified",
        "gnani_tts": "unverified",
        "gemini_ai": "unverified",
        "open_meteo": "unverified",
        "vector_store": "ready",
    }

    # 1. Attach Zero-Leakage Log Filter
    active_secrets = register_active_secrets(settings)

    log_filter = ZeroLeakageLogFilter(secrets_to_redact=active_secrets)
    logging.getLogger().addFilter(log_filter)
    logger.addFilter(log_filter)

    logger.info("=" * 60)
    logger.info("Starting %s (%s mode)", settings.APP_NAME, settings.ENVIRONMENT)
    logger.info("=" * 60)

    # 2. Initialize shared asynchronous HTTP client
    http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    )
    app.state.http_client = http_client

    # 3. Database Connectivity Check
    try:
        db_healthy = await check_db_health(engine)
        if db_healthy:
            app.state.services["database"] = "connected"
            await init_db(engine)  # Only creates what is missing
            logger.info("Database connection: VERIFIED")
        else:
            app.state.services["database"] = "unavailable"
            logger.warning("Database connection check returned False")
            if settings.is_production:
                logger.critical("FATAL: Database connection required in production mode.")
                await http_client.aclose()
                raise SystemExit(1)
    except Exception as exc:
        app.state.services["database"] = "error"
        logger.warning("Database health check error: %s", exc)
        if settings.is_production:
            logger.critical("FATAL: Database connection required in production mode.")
            await http_client.aclose()
            raise SystemExit(1) from exc

    # 4. External Provider Credential Attestation
    if settings.is_gnani_configured:
        app.state.services["gnani_stt"] = "configured"
        app.state.services["gnani_tts"] = "configured"
        logger.info(
            "Gnani Voice credentials: CONFIGURED (Key: %s)",
            settings.get_masked_secret("GNANI_API_KEY"),
        )
    else:
        app.state.services["gnani_stt"] = "development/mock"
        app.state.services["gnani_tts"] = "development/mock"
        logger.info("Gnani Voice credentials: USING DEVELOPMENT/MOCK MODE")
        if settings.is_production:
            logger.critical("FATAL: Gnani credentials required in production mode.")
            await http_client.aclose()
            raise SystemExit(1)

    if settings.is_gemini_configured:
        app.state.services["gemini_ai"] = "configured"
        logger.info(
            "Gemini AI credentials: CONFIGURED (Key: %s)",
            settings.get_masked_secret("GEMINI_API_KEY"),
        )
    else:
        app.state.services["gemini_ai"] = "development/mock"
        logger.info("Gemini AI credentials: USING DEVELOPMENT/MOCK MODE")
        if settings.is_production:
            logger.critical("FATAL: Gemini credentials required in production mode.")
            await http_client.aclose()
            raise SystemExit(1)

    app.state.services["open_meteo"] = "ready"
    logger.info("KisanSaathi-AI Backend successfully initialized and ready.")

    try:
        yield
    finally:
        logger.info("Shutting down KisanSaathi-AI Backend...")
        # Clean up database pool
        try:
            await engine.dispose()
            logger.info("Database connection pool disposed.")
        except Exception as exc:
            logger.error("Error disposing database pool: %s", exc)

        # Clean up shared HTTP client
        try:
            await http_client.aclose()
            logger.info("Shared HTTP client closed.")
        except Exception as exc:
            logger.error("Error closing HTTP client: %s", exc)

        logger.info("Shutdown complete.")


def create_app() -> FastAPI:
    """FastAPI application factory."""
    settings = get_settings()

    # Pre-register active secrets so test executions (e.g. via httpx.ASGITransport without lifespan)
    # also enjoy full zero-leakage protection
    register_active_secrets(settings)

    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Voice-first agricultural AI assistant providing Hindi speech recognition, "
            "grounded RAG knowledge retrieval, multimodal crop disease analysis, "
            "and pesticide safety validation."
        ),
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # --------------------------------------------------------------------------
    # Security & CORS Middlewares
    # --------------------------------------------------------------------------
    # Outer middleware runs after CORS to ensure no leaked headers survive
    app.add_middleware(HeaderSanitizationMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"],
        allow_headers=["*"],
        expose_headers=[
            "X-Transcript",
            "X-Response-Text",
            "X-Cited-Sources",
            "X-Latency-E2E-Ms",
            "X-Conversation-Id",
        ],
    )

    # --------------------------------------------------------------------------
    # Standard Exception Handlers (with Zero-Leakage Secret Scrubbing)
    # --------------------------------------------------------------------------
    @app.exception_handler(ServiceException)
    async def service_exception_handler(request: Request, exc: ServiceException) -> JSONResponse:
        clean_message = scrub_secrets(exc.message)
        clean_details = scrub_secrets(exc.details)
        logger.warning(
            "ServiceException on %s %s: [%s] %s",
            request.method,
            request.url.path,
            exc.error_code,
            clean_message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": clean_message,
                    "details": clean_details,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        clean_message = scrub_secrets(exc.message)
        clean_details = scrub_secrets(exc.details)
        logger.warning(
            "AppException on %s %s: [%s] %s",
            request.method,
            request.url.path,
            exc.error_code,
            clean_message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": clean_message,
                    "details": clean_details,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        clean_detail = scrub_secrets(str(exc.detail))
        logger.info(
            "HTTPException on %s %s: status=%d, detail=%s",
            request.method,
            request.url.path,
            exc.status_code,
            clean_detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "HTTP_ERROR",
                    "message": clean_detail,
                    "details": {},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Validation error on %s %s: %s",
            request.method,
            request.url.path,
            exc.errors(),
        )
        clean_errors = [
            {
                "field": " -> ".join(str(loc) for loc in err.get("loc", [])),
                "message": scrub_secrets(str(err.get("msg", "Invalid value"))),
                "type": str(err.get("type", "value_error")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed. Check request payload.",
                    "details": scrub_secrets({"errors": clean_errors}),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled internal exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred. Please try again later.",
                    "details": {},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            },
        )

    # --------------------------------------------------------------------------
    # Frontend SPA Mount (Turnkey Farm-Ready Single-Port Serving)
    # --------------------------------------------------------------------------
    from pathlib import Path
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse

    dist_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/favicon.ico", include_in_schema=False)
        @app.get("/favicon.svg", include_in_schema=False)
        async def favicon(request: Request) -> Any:
            path_name = request.url.path.lstrip("/")
            fav = dist_dir / path_name
            if fav.exists():
                return FileResponse(fav)
            return JSONResponse(status_code=404, content={"detail": "Not found"})

        @app.get("/app", include_in_schema=False)
        async def serve_app() -> FileResponse:
            """Direct dedicated UI endpoint."""
            return FileResponse(dist_dir / "index.html")

    # --------------------------------------------------------------------------
    # Root Endpoints
    # --------------------------------------------------------------------------
    @app.get("/", tags=["System"])
    async def root(request: Request) -> Any:
        """Root informational and discovery endpoint (or SPA HTML for web browsers)."""
        accept = request.headers.get("accept", "")
        if "text/html" in accept and dist_dir.exists() and (dist_dir / "index.html").exists():
            return FileResponse(dist_dir / "index.html")

        return {
            "project": settings.APP_NAME,
            "status": "running",
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "api_v1": "/api/v1",
        }

    @app.get("/health", tags=["System"])
    @app.get("/api/v1/health", tags=["System"])
    async def health(request: Request) -> Dict[str, Any]:
        """System health and dependency readiness probe."""
        services = getattr(request.app.state, "services", {})
        uptime_seconds = 0.0
        start_time = getattr(request.app.state, "start_time", None)
        if start_time:
            uptime_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()

        return {
            "status": "healthy",
            "environment": settings.ENVIRONMENT,
            "uptime_seconds": round(uptime_seconds, 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "services": services,
        }

    # --------------------------------------------------------------------------
    # Router Mounts
    # --------------------------------------------------------------------------
    app.include_router(api_v1_router, prefix="/api/v1")

    return app


# Application singleton instance
app = create_app()