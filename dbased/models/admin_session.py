from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from dbased.db import Base
from dbased.ids import LENGTH, new_id


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)
    admin_id: Mapped[str] = mapped_column(String(LENGTH), ForeignKey("admins.id"), index=True)
    hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime]
    active: Mapped[bool] = mapped_column(default=True)
