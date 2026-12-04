from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dbased.db import Base, utcnow
from dbased.ids import LENGTH, new_id


class CollectionType(StrEnum):
    RECORDS = "records"
    DOCUMENTS = "documents"


class FieldType(StrEnum):
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    DATE = "date"
    ENUM = "enum"


def _enum(cls):
    return Enum(cls, native_enum=False, length=16, values_callable=lambda e: [m.value for m in e])


class CollectionField(Base):
    __tablename__ = "collection_fields"
    __table_args__ = (UniqueConstraint("collection_id", "name"),)

    id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)
    collection_id: Mapped[str] = mapped_column(
        String(LENGTH), ForeignKey("collections.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[FieldType] = mapped_column(_enum(FieldType))
    description: Mapped[str] = mapped_column(Text, default="")
    # Allowed values; set only for `enum` fields.
    options: Mapped[list[str] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    collection: Mapped["Collection"] = relationship(back_populates="fields")


class Collection(Base):
    __tablename__ = "collections"

    id: Mapped[str] = mapped_column(String(LENGTH), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    type: Mapped[CollectionType] = mapped_column(_enum(CollectionType))
    description: Mapped[str] = mapped_column(Text, default="")
    # Access rule expression; not interpreted yet (see `dbased.rules`).
    rules: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    # SQLite doesn't enforce foreign keys here, so the ORM cascade is what removes the fields.
    fields: Mapped[list[CollectionField]] = relationship(
        back_populates="collection", cascade="all, delete-orphan", order_by=CollectionField.name
    )
