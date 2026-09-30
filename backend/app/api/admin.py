from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import require_admin
from app.db.dependencies import get_db
from app.models import AuditLog, Incident, Package, Project, Recommendation, SecurityAlert, SyncJob, User, Vulnerability
from app.schemas.api import (
    AdminAnalyticsResponse, AuditLogResponse, IncidentResponse, PackageResponse, PageOf, ProjectResponse, RecommendationResponse,
    SecurityAlertResponse, SyncJobResponse, UserResponse, VulnerabilityResponse
)
from app.services.common import paginate
from app.services.vulnerability_sync import generate_recommendations, run_full_osv_sync, run_vulnerability_impact_analysis

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


def page_result(db, statement, page, page_size):
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/users", response_model=PageOf[UserResponse])
def users(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(User).options(joinedload(User.role)).order_by(User.created_at.desc()), page, page_size)


@router.get("/projects", response_model=PageOf[ProjectResponse])
def projects(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Project).order_by(Project.created_at.desc()), page, page_size)


@router.get("/vulnerabilities", response_model=PageOf[VulnerabilityResponse])
def vulnerabilities(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Vulnerability).order_by(Vulnerability.published_at.desc().nullslast()), page, page_size)


@router.get("/sync-jobs", response_model=PageOf[SyncJobResponse])
def sync_jobs(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(SyncJob).order_by(SyncJob.started_at.desc()), page, page_size)


@router.get("/packages", response_model=PageOf[PackageResponse])
def packages(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Package).order_by(Package.ecosystem, Package.name), page, page_size)


@router.get("/alerts", response_model=PageOf[SecurityAlertResponse])
def alerts(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(SecurityAlert).order_by(SecurityAlert.created_at.desc()), page, page_size)


@router.get("/recommendations", response_model=PageOf[RecommendationResponse])
def recommendations(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Recommendation).order_by(Recommendation.created_at.desc()), page, page_size)


@router.get("/audit-logs", response_model=PageOf[AuditLogResponse])
def audit_logs(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = paginate(db, select(AuditLog).order_by(AuditLog.timestamp.desc()), page, page_size)
    return {"items": [{"audit_id": item.audit_id, "actor_id": item.actor_id, "action": item.action, "entity_type": item.entity_type, "entity_id": item.entity_id, "timestamp": item.timestamp, "metadata": item.metadata_} for item in items], "page": page, "page_size": page_size, "total": total}


@router.post("/sync", response_model=SyncJobResponse, status_code=201)
async def trigger_vulnerability_sync(request: Request, db: Session = Depends(get_db)):
    mongo_client = getattr(request.app.state, "mongo_client", None)
    
    sync_job = SyncJob(
        source="OSV",
        started_at=datetime.now(timezone.utc),
        status="RUNNING"
    )
    db.add(sync_job)
    db.flush()

    try:
        count = await run_full_osv_sync(db, mongo_client)
        alerts = run_vulnerability_impact_analysis(db)
        recs = generate_recommendations(db)

        sync_job.status = "COMPLETED"
        sync_job.records_processed = count
        sync_job.records_added = count
        sync_job.records_updated = len(alerts)
        sync_job.completed_at = datetime.now(timezone.utc)
    except Exception as exc:
        # Database failures can invalidate the current transaction. Recreate a
        # durable failed-job record after rollback instead of attempting to flush
        # on a broken session.
        db.rollback()
        sync_job = SyncJob(source="OSV", started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc), status="FAILED", records_failed=1, error_summary=f"{type(exc).__name__}: vulnerability sync failed")
        db.add(sync_job)

    db.flush()
    return sync_job


@router.get("/incidents", response_model=PageOf[IncidentResponse])
def incidents(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Incident).order_by(Incident.reported_at.desc()), page, page_size)


@router.get("/analytics", response_model=AdminAnalyticsResponse)
def analytics(db: Session = Depends(get_db)):
    return {
        "users_count": db.scalar(select(func.count()).select_from(User)) or 0,
        "projects_count": db.scalar(select(func.count()).select_from(Project)) or 0,
        "packages_count": db.scalar(select(func.count()).select_from(Package)) or 0,
        "vulnerabilities_count": db.scalar(select(func.count()).select_from(Vulnerability)) or 0,
        "open_alerts_count": db.scalar(select(func.count()).select_from(SecurityAlert).where(SecurityAlert.status == "OPEN")) or 0,
        "open_incidents_count": db.scalar(select(func.count()).select_from(Incident).where(Incident.status.in_(["REPORTED", "UNDER_INVESTIGATION"]))) or 0,
        "sync_jobs_count": db.scalar(select(func.count()).select_from(SyncJob)) or 0,
    }
