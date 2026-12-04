import hashlib
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbased import config
from dbased.db import get_session, utcnow
from dbased.models import Admin, AdminSession, User, UserSession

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


def _new_token() -> tuple[str, str]:
    """Return a raw token and its hash; only the hash is stored."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def create_user_session(db: Session, user: User) -> tuple[str, UserSession]:
    """Create a session for `user` and return the raw token; only its hash is stored."""
    token, token_hash = _new_token()
    user_session = UserSession(user_id=user.id, hash=token_hash, expires_at=utcnow() + config.SESSION_TTL)
    db.add(user_session)
    db.commit()
    return token, user_session


def create_admin_session(db: Session, admin: Admin) -> tuple[str, AdminSession]:
    """Create a session for `admin` and return the raw token; only its hash is stored."""
    token, token_hash = _new_token()
    admin_session = AdminSession(admin_id=admin.id, hash=token_hash, expires_at=utcnow() + config.SESSION_TTL)
    db.add(admin_session)
    db.commit()
    return token, admin_session


def _session_owner(credentials: HTTPAuthorizationCredentials | None, db: Session, owner, session_model, owner_id):
    """Return the `owner` row whose live session matches the bearer token, or raise 401."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    found = db.scalar(
        select(owner)
        .join(session_model, owner_id == owner.id)
        .where(
            session_model.hash == hash_token(credentials.credentials),
            session_model.active.is_(True),
            session_model.expires_at > utcnow(),
        )
    )
    if found is None:
        raise unauthorized
    return found


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_session)],
) -> User:
    return _session_owner(credentials, db, User, UserSession, UserSession.user_id)


def get_current_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_session)],
) -> Admin:
    return _session_owner(credentials, db, Admin, AdminSession, AdminSession.admin_id)
