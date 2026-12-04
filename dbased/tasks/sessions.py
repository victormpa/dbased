import logging

from sqlalchemy import delete, or_

from dbased import config
from dbased.db import SessionLocal, utcnow
from dbased.models import AdminSession, UserSession
from dbased.tasks import task

logger = logging.getLogger(__name__)


def _delete_unusable(model: type[UserSession] | type[AdminSession]) -> int:
    """Delete rows of `model` that have expired or been deactivated; return how many were deleted."""
    with SessionLocal() as session:
        result = session.execute(delete(model).where(or_(model.expires_at <= utcnow(), model.active.is_(False))))
        session.commit()
    return result.rowcount


@task("cleanup_sessions", config.SESSION_CLEANUP_CRON)
def cleanup_sessions() -> None:
    """Delete user sessions that have expired or been deactivated."""
    deleted = _delete_unusable(UserSession)
    if deleted:
        logger.info("Deleted %d user session(s) that were expired or inactive.", deleted)
    else:
        logger.info("No expired or inactive user sessions to delete.")


@task("cleanup_admin_sessions", config.SESSION_CLEANUP_CRON)
def cleanup_admin_sessions() -> None:
    """Delete admin sessions that have expired or been deactivated."""
    deleted = _delete_unusable(AdminSession)
    if deleted:
        logger.info("Deleted %d admin session(s) that were expired or inactive.", deleted)
    else:
        logger.info("No expired or inactive admin sessions to delete.")
