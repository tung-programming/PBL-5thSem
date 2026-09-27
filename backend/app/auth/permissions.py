from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project, User


def get_accessible_project(db: Session, project_id: UUID, user: User) -> Project:
    project = db.scalar(select(Project).where(Project.project_id == project_id))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if user.role.name != "ADMIN" and project.owner_user_id != user.user_id:
        raise HTTPException(status_code=403, detail="You do not have access to this project")
    return project
