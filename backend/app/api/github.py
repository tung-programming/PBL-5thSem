from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import User
from app.schemas.api import GitHubImportRequest, GitHubImportResponse
from app.services.github import scan_and_import_github_repository

router = APIRouter(prefix="/github", tags=["GitHub Integration"])


@router.post("/projects/{project_id}/import", response_model=GitHubImportResponse, status_code=201, tags=["GitHub Integration"])
async def import_github_repository_api(
    project_id: UUID,
    payload: GitHubImportRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    get_accessible_project(db, project_id, user)
    mongo_client = getattr(request.app.state, "mongo_client", None)

    try:
        result = await scan_and_import_github_repository(
            db, mongo_client, project_id, str(payload.repository_url), branch=payload.branch, token=payload.github_token
        )
        return result
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
