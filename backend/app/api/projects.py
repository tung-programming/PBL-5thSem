from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import Project, Repository, User
from app.schemas.api import PageOf, ProjectCreate, ProjectResponse, ProjectUpdate, RepositoryCreate, RepositoryResponse
from app.services.common import paginate
from app.services.audit import write_audit_log

router = APIRouter(tags=["Projects", "Repositories"])


@router.post("/projects", response_model=ProjectResponse, status_code=201, tags=["Projects"])
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = Project(owner_user_id=user.user_id, **payload.model_dump())
    db.add(project)
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="PROJECT_CREATED", entity_type="PROJECT", entity_id=project.project_id)
    return project


@router.get("/projects", response_model=PageOf[ProjectResponse], tags=["Projects"])
def list_projects(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    statement = select(Project)
    if user.role.name != "ADMIN":
        statement = statement.where(Project.owner_user_id == user.user_id)
    statement = statement.order_by(Project.created_at.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
def get_project(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return get_accessible_project(db, project_id, user)


@router.patch("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
def update_project(project_id: UUID, payload: ProjectUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_accessible_project(db, project_id, user)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.flush()
    write_audit_log(db, actor_id=user.user_id, action="PROJECT_UPDATED", entity_type="PROJECT", entity_id=project.project_id)
    return project


@router.delete("/projects/{project_id}", status_code=204, tags=["Projects"])
def delete_project(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = get_accessible_project(db, project_id, user)
    write_audit_log(db, actor_id=user.user_id, action="PROJECT_DELETED", entity_type="PROJECT", entity_id=project.project_id)
    db.delete(project)
    return Response(status_code=204)


@router.post("/projects/{project_id}/repositories", response_model=RepositoryResponse, status_code=201, tags=["Repositories"])
def create_repository(project_id: UUID, payload: RepositoryCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    repository_data = payload.model_dump()
    repository_data["repository_url"] = str(payload.repository_url)
    repository = Repository(project_id=project_id, **repository_data)
    db.add(repository)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Repository is already registered for this project") from None
    return repository


@router.get("/projects/{project_id}/repositories", response_model=PageOf[RepositoryResponse], tags=["Repositories"])
def list_repositories(project_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(Repository).where(Repository.project_id == project_id).order_by(Repository.created_at.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/repositories/{repository_id}", response_model=RepositoryResponse, tags=["Repositories"])
def get_repository(repository_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    repository = db.get(Repository, repository_id)
    if repository is None:
        raise HTTPException(404, "Repository not found")
    get_accessible_project(db, repository.project_id, user)
    return repository
