from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbased.auth import DUMMY_HASH, create_admin_session, verify_password
from dbased.db import get_session
from dbased.models import Admin
from dbased.routes.auth import Email, LoginRequest, TokenOut

router = APIRouter(prefix="/_")


class AdminCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: Email
    # Upper bound keeps attackers from making the server hash huge inputs.
    password: str = Field(min_length=8, max_length=1024)


@router.get("/", response_class=HTMLResponse)
def console():
    # Placeholder until the console UI is served from here.
    return "<!doctype html><title>dbased console</title>"


@router.post("/auth", response_model=TokenOut)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_session)]):
    admin = db.scalar(select(Admin).where(Admin.email == payload.email))
    if admin is None:
        verify_password(payload.password, DUMMY_HASH)
    if admin is None or not verify_password(payload.password, admin.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, admin_session = create_admin_session(db, admin)
    return TokenOut(access_token=token, expires_at=admin_session.expires_at)
