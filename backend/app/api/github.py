from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import User
from app.schemas.api import GitHubBrowseRequest, GitHubBranchRequest, GitHubImportRequest, GitHubImportResponse
from app.services.github import scan_and_import_github_repository
from app.services.github import fetch_repository_branches, fetch_user_repositories

router = APIRouter(prefix="/github", tags=["GitHub Integration"])


@router.post("/repositories", tags=["GitHub Integration"], summary="List repositories available to a GitHub token")
async def list_github_repositories(payload: GitHubBrowseRequest, _user: User = Depends(get_current_user)):
    try:
        return {"items": await fetch_user_repositories(payload.github_token)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="GitHub repository listing failed; check the token and GitHub availability") from exc


@router.post("/branches", tags=["GitHub Integration"], summary="List branches in a repository")
async def list_github_branches(payload: GitHubBranchRequest, _user: User = Depends(get_current_user)):
    try:
        return {"items": await fetch_repository_branches(str(payload.repository_url), payload.github_token)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="GitHub branch listing failed; check repository access and GitHub availability") from exc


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
