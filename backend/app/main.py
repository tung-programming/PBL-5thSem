from contextlib import asynccontextmanager
import logging
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api import admin, auth, catalog, github, ingestion, ml, projects, records
from app.config import get_settings
from app.db.mongo import create_mongo_client
from app.db.postgres import engine
from app.schemas.api import DatabaseHealthResponse, HealthResponse

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("archaeology.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.mongo_client = create_mongo_client()
    logger.info("Backend started", extra={"environment": settings.app_env})
    try:
        yield
    finally:
        app.state.mongo_client.close()
        logger.info("Backend stopped")


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        description="Project and dependency data API for Software Dependency Archaeology.",
        version="1.0.0",
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env.lower() in {"development", "test"} else None,
        redoc_url="/redoc" if settings.app_env.lower() in {"development", "test"} else None,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @application.middleware("http")
    async def request_log(request: Request, call_next):
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled request failure method=%s path=%s", request.method, request.url.path)
            raise
        logger.info("Request method=%s path=%s status=%s duration_ms=%.1f", request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        # Excluding raw input prevents credentials from being echoed in validation responses.
        errors = [{key: error[key] for key in ("loc", "msg", "type") if key in error} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @application.exception_handler(IntegrityError)
    async def integrity_error_handler(_request: Request, _exc: IntegrityError):
        return JSONResponse(status_code=409, content={"detail": "The request conflicts with existing data"})

    @application.exception_handler(SQLAlchemyError)
    async def database_error_handler(_request: Request, exc: SQLAlchemyError):
        logger.error("Database operation failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database operation failed"})

    @application.get("/health", response_model=HealthResponse, tags=["Health"], summary="Check API process health")
    def health():
        return {"status": "ok"}

    @application.get("/health/db", response_model=DatabaseHealthResponse, tags=["Health"], summary="Check PostgreSQL and MongoDB connectivity")
    def database_health(request: Request):
        postgres_status = "ok"
        mongo_status = "ok"
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            postgres_status = "unavailable"
        try:
            request.app.state.mongo_client.admin.command("ping")
        except Exception:
            mongo_status = "unavailable"
        status = "ok" if postgres_status == mongo_status == "ok" else "degraded"
        result = {"status": status, "postgres": postgres_status, "mongodb": mongo_status}
        if status != "ok":
            return JSONResponse(status_code=503, content=result)
        return result

    from fastapi import APIRouter
    versioned = APIRouter(prefix=settings.api_prefix)
    for router in (auth.router, projects.router, catalog.router, records.router, admin.router, ingestion.router, ml.router, github.router):
        versioned.include_router(router)
    application.include_router(versioned)
    return application


app = create_app()
