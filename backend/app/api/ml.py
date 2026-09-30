from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import User
from app.schemas.api import RiskAssessmentResponse, VulnerabilityClassifyRequest, VulnerabilityClassifyResponse
from app.services.ml_risk import assess_project_risk
from app.services.nlp_classifier import vulnerability_nlp_classifier

router = APIRouter(tags=["AIML Models"])


@router.get("/projects/{project_id}/risk-assessment", response_model=RiskAssessmentResponse, tags=["AIML Models"])
def get_project_risk_assessment(
    project_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    get_accessible_project(db, project_id, user)
    return assess_project_risk(db, project_id)


@router.post("/vulnerabilities/classify-text", response_model=VulnerabilityClassifyResponse, tags=["AIML Models"])
def classify_vulnerability_text(
    payload: VulnerabilityClassifyRequest,
    _user: User = Depends(get_current_user)
):
    return vulnerability_nlp_classifier.classify(payload.description)
