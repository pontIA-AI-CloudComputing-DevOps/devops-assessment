"""SQLAlchemy ORM models: how tasks are represented in the database."""

from datetime import UTC, date, datetime

from sqlalchemy import DateTime, Dialect, String, Text, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

TITLE_MAX_LENGTH = 100


# Guarda la fecha en UTC sin zona y se la vuelve a asignar al leerla, ya sea en SQLite o en PostgreSQL.
# [SQLAlchemy, Store Timezone Aware Timestamps as Timezone Naive UTC](https://docs.sqlalchemy.org/en/21/core/custom_types.html#store-timezone-aware-timestamps-as-timezone-naive-utc).
class UTCDateTime(TypeDecorator[datetime]):
    """Timezone-aware `datetime`, stored in UTC without a time zone."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is not None:
            if value.utcoffset() is None:
                raise TypeError("A timezone-aware datetime is required.")

            value = value.astimezone(UTC).replace(tzinfo=None)

        return value

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


class TaskDB(Base):
    """A row of the `task` table."""

    __tablename__ = "task"

    # Columnas tipadas con `Mapped[...]`: enfoque preferido a partir de SQLAlchemy 2.x para reemplazar `Column(...)`:
    # [SQLAlchemy, Declarative Table](https://docs.sqlalchemy.org/en/21/orm/declarative_tables.html).
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    contents: Mapped[str] = mapped_column(Text)
    deadline: Mapped[date] = mapped_column(index=True)
    done: Mapped[bool] = mapped_column(default=False)
    creation_date: Mapped[datetime] = mapped_column(UTCDateTime, default=lambda: datetime.now(UTC))
