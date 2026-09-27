from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

T = TypeVar("T")


def paginate(db: Session, statement, page: int, page_size: int) -> tuple[list[T], int]:
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    items = list(db.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all())
    return items, total


def get_or_404(db: Session, model, key, label: str | None = None):
    item = db.get(model, key)
    if item is None:
        raise HTTPException(status_code=404, detail=f"{label or model.__name__} not found")
    return item
