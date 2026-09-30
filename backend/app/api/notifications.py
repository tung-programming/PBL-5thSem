from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models import Notification, User
from app.schemas.api import NotificationResponse, NotificationUpdate, PageOf
from app.services.common import paginate

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=PageOf[NotificationResponse])
def list_notifications(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    statement = select(Notification).where(Notification.user_id == user.user_id).order_by(Notification.created_at.desc())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.patch("/{notification_id}", response_model=NotificationResponse)
def update_notification(notification_id: UUID, payload: NotificationUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    notification = db.scalar(select(Notification).where(Notification.notification_id == notification_id, Notification.user_id == user.user_id))
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.read_at = datetime.now(timezone.utc) if payload.is_read else None
    db.flush()
    return notification
