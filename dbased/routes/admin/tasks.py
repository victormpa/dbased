from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from dbased.auth import get_current_admin
from dbased.db import get_session
from dbased.models import Admin, Task, TaskStatus

router = APIRouter()


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    cron: str
    status: TaskStatus
    last_execution: datetime | None
    next_execution: datetime | None


@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(
    admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_session)],
):
    return db.scalars(select(Task).order_by(Task.name)).all()
