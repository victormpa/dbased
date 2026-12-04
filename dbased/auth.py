import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbased.db import get_session, utcnow
from dbased.models import User, UserSession

SESSION_TTL = timedelta(days=30)

password_hash = PasswordHash.recommended()
# Verified against when a login email is unknown, so response time doesn't reveal which emails exist.
DUMMY_HASH = password_hash.hash("dummy-password")

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except UnknownHashError:
        return False


def hash_token(token: str) -> str:
    # Tokens are 256-bit random values, so a fast hash is enough (unlike passwords).
    return hashlib.sha256(token.encode()).hexdigest()


def create_user_session(db: Session, user: User) -> tuple[str, UserSession]:
    """Create a session for `user` and return the raw token; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    user_session = UserSession(user_id=user.id, hash=hash_token(token), expires_at=utcnow() + SESSION_TTL)
    db.add(user_session)
    db.commit()
    return token, user_session


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_session)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user = db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.hash == hash_token(credentials.credentials),
            UserSession.active.is_(True),
            UserSession.expires_at > utcnow(),
        )
    )
    if user is None:
        raise unauthorized
    return user
