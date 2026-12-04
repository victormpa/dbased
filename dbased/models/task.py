from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from dbased.db import Base
from dbased.ids import LENGTH, new_id


class TaskStatus(StrEnum):
    NEW = "new"
    WAITING = "waiting"
    RUNNING = "running"
    FAILED = "failed"


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    cron: Mapped[str] = mapped_column(String(255))
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, native_enum=False, length=16, values_callable=lambda e: [m.value for m in e]),
        default=TaskStatus.NEW,
    )
    last_execution: Mapped[datetime | None]
    next_execution: Mapped[datetime | None]
