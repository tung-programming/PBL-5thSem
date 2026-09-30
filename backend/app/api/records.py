from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import DependencyScan, Incident, IncidentEvidence, Recommendation, SecurityAlert, User
from app.schemas.api import (
    AlertUpdate, EvidenceCreate, EvidenceResponse, IncidentCreate, IncidentResponse, IncidentUpdate,
    PageOf, RecommendationResponse, RecommendationUpdate, ScanCreate, ScanResponse, SecurityAlertResponse,
)
from app.services.common import get_or_404, paginate
from app.services.audit import write_audit_log

router = APIRouter(tags=["Scans", "Alerts", "Recommendations", "Incidents"])


@router.post("/projects/{project_id}/scans", response_model=ScanResponse, status_code=201, tags=["Scans"])
def create_scan(project_id: UUID, payload: ScanCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    scan = DependencyScan(project_id=project_id, repository_commit=payload.repository_commit, status="PENDING")
    db.add(scan)
    db.flush()
    return scan


@router.get("/projects/{project_id}/scans", response_model=PageOf[ScanResponse], tags=["Scans"])
def list_scans(project_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(DependencyScan).where(DependencyScan.project_id == project_id).order_by(DependencyScan.timestamp.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/projects/{project_id}/scans/{scan_id}", response_model=ScanResponse, tags=["Scans"])
def get_scan(project_id: UUID, scan_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    scan = db.scalar(select(DependencyScan).where(DependencyScan.scan_id == scan_id, DependencyScan.project_id == project_id))
    if scan is None:
        raise HTTPException(404, "Scan not found")
    return scan


@router.get("/projects/{project_id}/alerts", response_model=PageOf[SecurityAlertResponse], tags=["Alerts"])
def list_project_alerts(project_id: UUID, severity: str | None = None, status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(SecurityAlert).where(SecurityAlert.project_id == project_id)
    if severity:
        statement = statement.where(SecurityAlert.severity == severity.upper())
    if status:
        statement = statement.where(SecurityAlert.status == status.upper())
    items, total = paginate(db, statement.order_by(SecurityAlert.created_at.desc()), page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/alerts/{alert_id}", response_model=SecurityAlertResponse, tags=["Alerts"])
def get_alert(alert_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    alert = get_or_404(db, SecurityAlert, alert_id, "Alert")
    get_accessible_project(db, alert.project_id, user)
    return alert


@router.patch("/alerts/{alert_id}", response_model=SecurityAlertResponse, tags=["Alerts"])
def update_alert(alert_id: UUID, payload: AlertUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    alert = get_or_404(db, SecurityAlert, alert_id, "Alert")
    get_accessible_project(db, alert.project_id, user)
    alert.status = payload.status
    alert.resolved_at = datetime.now(timezone.utc) if payload.status == "RESOLVED" else None
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="ALERT_STATUS_CHANGED", entity_type="SECURITY_ALERT", entity_id=alert.alert_id, metadata={"status": payload.status})
    return alert


@router.get("/projects/{project_id}/recommendations", response_model=PageOf[RecommendationResponse], tags=["Recommendations"])
def list_recommendations(project_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(Recommendation).where(Recommendation.project_id == project_id).order_by(Recommendation.created_at.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/recommendations/{recommendation_id}", response_model=RecommendationResponse, tags=["Recommendations"])
def get_recommendation(recommendation_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    recommendation = get_or_404(db, Recommendation, recommendation_id, "Recommendation")
    get_accessible_project(db, recommendation.project_id, user)
    return recommendation


@router.patch("/recommendations/{recommendation_id}", response_model=RecommendationResponse, tags=["Recommendations"])
def update_recommendation(recommendation_id: UUID, payload: RecommendationUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    recommendation = get_or_404(db, Recommendation, recommendation_id, "Recommendation")
    get_accessible_project(db, recommendation.project_id, user)
    recommendation.status = payload.status
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="RECOMMENDATION_STATUS_CHANGED", entity_type="RECOMMENDATION", entity_id=recommendation.recommendation_id, metadata={"status": payload.status})
    return recommendation


@router.post("/projects/{project_id}/incidents", response_model=IncidentResponse, status_code=201, tags=["Incidents"])
def create_incident(project_id: UUID, payload: IncidentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    incident = Incident(project_id=project_id, reported_by=user.user_id, **payload.model_dump(), status="REPORTED")
    db.add(incident)
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="INCIDENT_REPORTED", entity_type="INCIDENT", entity_id=incident.incident_id)
    return incident


@router.get("/projects/{project_id}/incidents", response_model=PageOf[IncidentResponse], tags=["Incidents"])
def list_project_incidents(project_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(Incident).where(Incident.project_id == project_id).order_by(Incident.reported_at.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/incidents/{incident_id}", response_model=IncidentResponse, tags=["Incidents"])
def get_incident(incident_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    incident = get_or_404(db, Incident, incident_id, "Incident")
    get_accessible_project(db, incident.project_id, user)
    return incident


@router.patch("/incidents/{incident_id}", response_model=IncidentResponse, tags=["Incidents"])
def update_incident(incident_id: UUID, payload: IncidentUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    incident = get_or_404(db, Incident, incident_id, "Incident")
    get_accessible_project(db, incident.project_id, user)
    if user.role.name != "ADMIN" and payload.status not in {"REPORTED", "RESOLVED", "DISMISSED"}:
        raise HTTPException(403, "Only an administrator can assign investigation states")
    incident.status = payload.status
    incident.resolved_at = datetime.now(timezone.utc) if payload.status == "RESOLVED" else None
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="INCIDENT_STATUS_CHANGED", entity_type="INCIDENT", entity_id=incident.incident_id, metadata={"status": payload.status})
    return incident


def accessible_incident(db: Session, incident_id: UUID, user: User) -> Incident:
    incident = get_or_404(db, Incident, incident_id, "Incident")
    get_accessible_project(db, incident.project_id, user)
    return incident


@router.post("/incidents/{incident_id}/evidence", response_model=EvidenceResponse, status_code=201, tags=["Incidents"])
def add_incident_evidence(incident_id: UUID, payload: EvidenceCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    accessible_incident(db, incident_id, user)
    evidence = IncidentEvidence(incident_id=incident_id, evidence_type=payload.evidence_type, metadata_=payload.metadata)
    db.add(evidence)
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="INCIDENT_EVIDENCE_ADDED", entity_type="INCIDENT", entity_id=incident_id, metadata={"evidence_type": payload.evidence_type})
    return {"evidence_id": evidence.evidence_id, "incident_id": evidence.incident_id, "evidence_type": evidence.evidence_type, "metadata": evidence.metadata_, "created_at": evidence.created_at}


@router.get("/incidents/{incident_id}/evidence", response_model=PageOf[EvidenceResponse], tags=["Incidents"])
def list_incident_evidence(incident_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    accessible_incident(db, incident_id, user)
    rows, total = paginate(db, select(IncidentEvidence).where(IncidentEvidence.incident_id == incident_id).order_by(IncidentEvidence.created_at.desc()), page, page_size)
    items = [{"evidence_id": row.evidence_id, "incident_id": row.incident_id, "evidence_type": row.evidence_type, "metadata": row.metadata_, "created_at": row.created_at} for row in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": total}
