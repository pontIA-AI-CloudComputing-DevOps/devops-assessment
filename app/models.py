"""SQLAlchemy ORM models: how tasks are represented in the database."""

from datetime import UTC, date, datetime

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

TITLE_MAX_LENGTH = 100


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
    # SQLite no guarda la zona horaria, así que `creation_date` se escribe en UTC, pero se lee
    # sin zona. Se corregiría guardándola en UTC sin zona y volviendo a asignársela al leer:
    # [SQLAlchemy, Store Timezone Aware Timestamps as Timezone Naive UTC](https://docs.sqlalchemy.org/en/21/core/custom_types.html#store-timezone-aware-timestamps-as-timezone-naive-utc).
    creation_date: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))
