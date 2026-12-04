import asyncio
import inspect
import logging
import time
from datetime import UTC, datetime

from croniter import croniter
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbased import tasks
from dbased.db import SessionLocal, utcnow
from dbased.models import Task, TaskStatus
from dbased.tasks import RegisteredTask

logger = logging.getLogger(__name__)


def next_run(cron: str, after: datetime) -> datetime:
    """First time strictly after `after` that matches `cron`, evaluated in UTC."""
    return croniter(cron, after.astimezone(UTC)).get_next(datetime).astimezone(UTC)


def _fmt(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def sync(session: Session) -> None:
    """Make the tasks table match the registered tasks; the code is the source of truth."""
    now = utcnow()
    rows = {row.name: row for row in session.scalars(select(Task))}

    for name, row in rows.items():
        if name not in tasks.registry:
            logger.info("Removing task %s (no longer registered).", name)
            session.delete(row)

    for name, registered in tasks.registry.items():
        row = rows.get(name)
        if row is None:
            logger.info("Adding task %s (%s).", name, registered.cron)
            session.add(Task(name=name, cron=registered.cron, next_execution=next_run(registered.cron, now)))
            continue
        if row.cron != registered.cron:
            logger.info("Rescheduling task %s: %s -> %s.", name, row.cron, registered.cron)
            row.cron = registered.cron
            row.next_execution = next_run(registered.cron, now)
        if row.status == TaskStatus.RUNNING:
            # The server stopped mid-run.
            logger.warning(
                "Task %s was still running when the server stopped (started %s); marking it failed.",
                name,
                _fmt(row.last_execution) if row.last_execution else "unknown",
            )
            row.status = TaskStatus.FAILED
        if row.next_execution is None:
            row.next_execution = next_run(row.cron, now)
        elif row.next_execution <= now:
            # Kept as is, so the missed run happens once right away.
            logger.info("Task %s missed its run at %s; running it now.", name, _fmt(row.next_execution))

    session.commit()


async def run_task(registered: RegisteredTask) -> None:
    """Run a task, recording its status and execution times in the tasks table."""
    with SessionLocal() as session:
        row = session.scalar(select(Task).where(Task.name == registered.name))
        row.status = TaskStatus.RUNNING
        row.last_execution = utcnow()
        session.commit()
        logger.info("Running task %s.", registered.name)
        started = time.monotonic()

        error = None
        try:
            if inspect.iscoroutinefunction(registered.func):
                await registered.func()
            else:
                await asyncio.to_thread(registered.func)
        except Exception as exc:
            error = exc
        elapsed = time.monotonic() - started
        row.status = TaskStatus.FAILED if error else TaskStatus.WAITING
        row.next_execution = next_run(row.cron, utcnow())
        session.commit()

        if error:
            logger.error(
                "Task %s failed after %.2fs; next run at %s.",
                registered.name,
                elapsed,
                _fmt(row.next_execution),
                exc_info=error,
            )
        else:
            logger.info(
                "Task %s finished in %.2fs; next run at %s.", registered.name, elapsed, _fmt(row.next_execution)
            )


async def _loop(registered: RegisteredTask) -> None:
    while True:
        with SessionLocal() as session:
            next_execution = session.scalar(select(Task.next_execution).where(Task.name == registered.name))
        delay = (next_execution - utcnow()).total_seconds()
        if delay > 0:
            logger.debug("Task %s sleeping until %s (%.0fs).", registered.name, _fmt(next_execution), delay)
            await asyncio.sleep(delay)
        try:
            await run_task(registered)
        except Exception:
            # Errors from the task itself are handled in run_task; this is the bookkeeping failing (e.g. the DB).
            logger.exception("Scheduler loop for task %s crashed; it won't run again until restart.", registered.name)
            raise


async def start() -> list[asyncio.Task]:
    """Sync the tasks table and start one loop per registered task."""
    with SessionLocal() as session:
        sync(session)
    if tasks.registry:
        logger.info("Scheduler started with %d task(s): %s.", len(tasks.registry), ", ".join(tasks.registry))
    else:
        logger.info("Scheduler started with no registered tasks.")
    return [asyncio.create_task(_loop(registered), name=f"task:{name}") for name, registered in tasks.registry.items()]


async def stop(handles: list[asyncio.Task]) -> None:
    # Cancelling can't interrupt a sync task already running in a worker thread; that run finishes on its own.
    for handle in handles:
        handle.cancel()
    await asyncio.gather(*handles, return_exceptions=True)
    logger.info("Scheduler stopped.")
