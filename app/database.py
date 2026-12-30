"""Database infrastructure."""

from collections.abc import Generator

from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

db_url = make_url(settings.db_url)

# Aiven entrega la URL con el esquema `postgres://`, que SQLAlchemy no reconoce. Se sustituye por
# el dialecto y el controlador, psycopg 3, sin cambiar el resto de la URL (`sslmode` incluido):
# Antes:   `postgres://user:password@host:1234/defaultdb?sslmode=require`
# Después: `postgresql+psycopg://user:password@host:1234/defaultdb?sslmode=require`
# [SQLAlchemy, psycopg](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html#module-sqlalchemy.dialects.postgresql.psycopg).
if db_url.drivername in ("postgres", "postgresql"):
    db_url = db_url.set(drivername="postgresql+psycopg")

# Necesario con FastAPI para SQLite porque una misma petición puede utilizar más de un hilo:
# [FastAPI, SQL databases](https://fastapi.tiangolo.com/tutorial/sql-databases/#create-an-engine).
connect_args = {"check_same_thread": False} if db_url.get_backend_name() == "sqlite" else {}

# `pool_pre_ping=True` comprueba cada conexión antes de usarla y la renueva si el servidor la cerró:
# [SQLAlchemy, Disconnect Handling - Pessimistic](https://docs.sqlalchemy.org/en/21/core/pooling.html#disconnect-handling-pessimistic).
engine = create_engine(db_url, connect_args=connect_args, pool_pre_ping=True)

# Con `autoflush=False`, los cambios pendientes no se envían a la BD hasta llamar a `flush()` o `commit()`:
# [SQLAlchemy, Flushing](https://docs.sqlalchemy.org/en/21/orm/session_basics.html#flushing).
SessionLocal = sessionmaker(bind=engine, autoflush=False)


# Recomendado a partir de SQLAlchemy 2.x, en sustitución de `declarative_base()`:
# [SQLAlchemy, Declarative Mapping](https://docs.sqlalchemy.org/en/21/orm/mapping_styles.html#declarative-mapping).
class Base(DeclarativeBase):
    """
    Base class for every ORM model.

    The table definitions of every model are kept in `Base.metadata`.
    """


# Recomendado por FastAPI: la sesión se cierra aunque el «endpoint» termine con error:
# [FastAPI, Dependencies with yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/).
def get_db() -> Generator[Session]:
    """Yield a database session per request and close it afterwards."""
    with SessionLocal() as db:
        yield db
