from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dbased.auth import DUMMY_HASH, create_user_session, get_current_user, hash_password, verify_password
from dbased.db import get_session
from dbased.models import User

router = APIRouter()

# Lowercased so the unique index can't hold two spellings of the same address.
Email = Annotated[EmailStr, AfterValidator(lambda value: value.strip().lower())]


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: Email
    # Upper bound keeps attackers from making the server hash huge inputs.
    password: str = Field(min_length=8, max_length=1024)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=1024)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    created_at: datetime
    updated_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime


@router.post("/users", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def create_user(payload: UserCreate, db: Annotated[Session, Depends(get_session)]):
    user = User(name=payload.name, email=payload.email, password=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already registered")
    return user


@router.post("/auth", response_model=TokenOut)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_session)]):
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        verify_password(payload.password, DUMMY_HASH)
    if user is None or not verify_password(payload.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, user_session = create_user_session(db, user)
    return TokenOut(access_token=token, expires_at=user_session.expires_at)


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(get_current_user)]):
    return user
