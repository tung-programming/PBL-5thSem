from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.auth.security import create_access_token, hash_password, verify_password
from app.models import Role, User
from app.schemas.api import LoginRequest, UserCreate


def register_user(db: Session, payload: UserCreate) -> User:
    if db.scalar(select(User.user_id).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    role = db.scalar(select(Role).where(Role.name == "USER"))
    if role is None:
        raise HTTPException(status_code=503, detail="Database roles are not initialized")
    user = User(name=payload.name.strip(), email=payload.email, password_hash=hash_password(payload.password), role=role)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from None
    return db.scalar(select(User).options(joinedload(User.role)).where(User.user_id == user.user_id))


def login_user(db: Session, payload: LoginRequest) -> tuple[str, int, User]:
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect", headers={"WWW-Authenticate": "Bearer"})
    token, lifetime = create_access_token(str(user.user_id), user.role.name)
    return token, lifetime, user
