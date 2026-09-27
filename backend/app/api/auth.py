from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models import User
from app.schemas.api import LoginRequest, TokenResponse, UserCreate, UserResponse
from app.services.auth import login_user, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201, summary="Register a user account")
def register(payload: UserCreate, db: Session = Depends(get_db)):
    return register_user(db, payload)


@router.post("/login", response_model=TokenResponse, summary="Exchange credentials for a bearer token")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    token, lifetime, user = login_user(db, payload)
    return TokenResponse(access_token=token, expires_in=lifetime, user=user)


@router.get("/me", response_model=UserResponse, summary="Get the authenticated account")
def me(user: User = Depends(get_current_user)):
    return user
