from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import require_admin
from app.db.dependencies import get_db
from app.models import Incident, Project, SyncJob, User, Vulnerability
from app.schemas.api import IncidentResponse, PageOf, ProjectResponse, SyncJobResponse, UserResponse, VulnerabilityResponse
from app.services.common import paginate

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


@router.get("/incidents", response_model=PageOf[IncidentResponse])
def incidents(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return page_result(db, select(Incident).order_by(Incident.reported_at.desc()), page, page_size)
