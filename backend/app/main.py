from contextlib import asynccontextmanager
import logging
import time
import asyncio
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api import admin, auth, catalog, github, ingestion, ml, notifications, projects, records
from app.config import get_settings
from app.db.mongo import create_mongo_client
from app.db.postgres import engine
from app.db.postgres import SessionLocal
from app.models import SyncJob
from app.schemas.api import DatabaseHealthResponse, HealthResponse
from app.services.vulnerability_sync import generate_recommendations, run_full_osv_sync, run_vulnerability_impact_analysis

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("archaeology.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.mongo_client = create_mongo_client()
    logger.info("Backend started", extra={"environment": settings.app_env})
    sync_task = None
    if settings.auto_vulnerability_sync and settings.app_env.lower() != "test":
        sync_task = asyncio.create_task(_scheduled_vulnerability_sync(app), name="scheduled-vulnerability-sync")
    try:
        yield
    finally:
        if sync_task:
            sync_task.cancel()
            try:
                await sync_task
            except asyncio.CancelledError:
                pass
        app.state.mongo_client.close()
        logger.info("Backend stopped")


async def _scheduled_vulnerability_sync(app: FastAPI) -> None:
    """Run vulnerability intelligence sync daily without blocking API startup."""
    interval = max(1, settings.vulnerability_sync_interval_hours) * 3600
    while True:
        await asyncio.sleep(interval)
        started = datetime.now(timezone.utc)
        try:
            with SessionLocal() as db:
                job = SyncJob(source="OSV", started_at=started, status="RUNNING")
                db.add(job)
                db.flush()
                try:
                    count = await run_full_osv_sync(db, app.state.mongo_client)
                    alerts = run_vulnerability_impact_analysis(db)
                    generate_recommendations(db)
                    job.status = "COMPLETED"
                    job.records_processed = count
                    job.records_added = count
                    job.records_updated = len(alerts)
                    job.completed_at = datetime.now(timezone.utc)
                    db.commit()
                except Exception as exc:
                    db.rollback()
                    failed = SyncJob(source="OSV", started_at=started, completed_at=datetime.now(timezone.utc), status="FAILED", records_failed=1, error_summary=f"{type(exc).__name__}: scheduled sync failed")
                    db.add(failed)
                    db.commit()
                    logger.exception("Scheduled vulnerability sync failed")
        except Exception:
            logger.exception("Could not persist scheduled vulnerability synchronization result")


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
    for router in (auth.router, projects.router, catalog.router, records.router, admin.router, ingestion.router, ml.router, github.router, notifications.router):
        versioned.include_router(router)
    application.include_router(versioned)
    return application


app = create_app()
