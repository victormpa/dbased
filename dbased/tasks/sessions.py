import logging

from sqlalchemy import delete, or_

from dbased import config
from dbased.db import SessionLocal, utcnow
from dbased.models import AdminSession, UserSession
from dbased.tasks import task

logger = logging.getLogger(__name__)


@task("cleanup_sessions", config.SESSION_CLEANUP_CRON)
def cleanup_sessions() -> None:
    """Delete user and admin sessions that have expired or been deactivated."""
    now = utcnow()
    deleted = {}
    with SessionLocal() as session:
        for model in (UserSession, AdminSession):
            result = session.execute(delete(model).where(or_(model.expires_at <= now, model.active.is_(False))))
            deleted[model.__tablename__] = result.rowcount
        session.commit()

    if any(deleted.values()):
        logger.info(
            "Deleted %d user session(s) and %d admin session(s) that were expired or inactive.",
            deleted[UserSession.__tablename__],
            deleted[AdminSession.__tablename__],
        )
    else:
        logger.info("No expired or inactive sessions to delete.")
