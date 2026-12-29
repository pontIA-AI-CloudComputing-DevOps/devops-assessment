"""
FastAPI application: routes, authentication and dependencies.

Exposes the task CRUD under `/tasks`, protected by HTTP Basic
authentication, plus the public `/` and `/health` endpoints.
"""

import logging
import secrets
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.database import engine, get_db
from app.exceptions import TaskNotFoundError
from app.models import TaskDB
from app.repositories import SQLAlchemyTaskRepository
from app.schemas import Task, TaskIn, TaskStats, TaskUpdate
from app.services import TaskManager

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Constants
APP_DESCRIPTION = "Task management app."
APP_TITLE = "DevOps Assessment"
NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {"description": "Task not found."}
}


_security = HTTPBasic()


def require_auth(credentials: Annotated[HTTPBasicCredentials, Depends(_security)]) -> str:
    """
    Check the request's HTTP Basic credentials against the settings.

    Both values are compared with `secrets.compare_digest`, which is
    designed to prevent timing attacks.

    Args:
        credentials (HTTPBasicCredentials): The credentials, provided by
            `HTTPBasic`.

    Returns:
        str: The authenticated user name.

    Raises:
        HTTPException: 401, with a `WWW-Authenticate: Basic` header, if
            the user name or the password is wrong.
    """
    user_ok = secrets.compare_digest(
        credentials.username.encode(),
        settings.auth_user.encode()
    )
    pass_ok = secrets.compare_digest(
        credentials.password.encode(),
        settings.auth_password.encode()
    )
    if not (user_ok and pass_ok):
        logger.warning("Failed authentication attempt user=%r", credentials.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Create the database schema on startup."""
    models.Base.metadata.create_all(engine)
    yield


app = FastAPI(
    lifespan=lifespan,
    title=APP_TITLE,
    description=APP_DESCRIPTION,
    version=settings.app_version
)

_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_task_mgr(db: Annotated[Session, Depends(get_db)]) -> TaskManager:
    """
    Build a `TaskManager` that works on the request's database session.

    Args:
        db (Session): The session, provided by `database.get_db`.

    Returns:
        TaskManager: A `TaskManager` backed by a
            `SQLAlchemyTaskRepository`.
    """
    return TaskManager(SQLAlchemyTaskRepository(db))


# Alias `Annotated` de la dependencia. Forma recomendada por FastAPI para declarar `Depends`:
# [FastAPI, Share Annotated dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies).
TaskManagerDep = Annotated[TaskManager, Depends(get_task_mgr)]


@app.exception_handler(TaskNotFoundError)
async def task_not_found_handler(request: Request, exc: TaskNotFoundError) -> JSONResponse:
    """
    Turn a `TaskNotFoundError` into a 404 response.

    Args:
        request (Request): The request that failed.
        exc (TaskNotFoundError): The raised exception.

    Returns:
        JSONResponse: A 404 response whose `detail` names the missing ID.
    """
    logger.warning("Task not found: %s", exc)
    return JSONResponse(
        content={"detail": str(exc)},
        status_code=status.HTTP_404_NOT_FOUND
    )


#region Endpoints

@app.get("/")
def root() -> dict[str, str]:
    """Return the API's welcome message."""
    return {"message": APP_DESCRIPTION}


@app.get("/health")
def health() -> dict[str, str]:
    """Return the service status, for health checks."""
    return {"status": "ok"}


@app.get("/tasks", dependencies=[Depends(require_auth)], response_model=list[Task])
def list_tasks(mgr: TaskManagerDep) -> list[TaskDB]:
    """
    Return every task.

    \f
    Args:
        mgr (TaskManager): Injected by `get_task_mgr`.

    Returns:
        list[TaskDB]: Every task, serialized as `list[Task]`.
    """
    return mgr.list_all()


@app.post(
    "/tasks",
    dependencies=[Depends(require_auth)],
    response_model=Task,
    status_code=status.HTTP_201_CREATED
)
def create_task(task: TaskIn, mgr: TaskManagerDep) -> TaskDB:
    """
    Create a task.

    \f
    Args:
        task (TaskIn): The validated request body.
        mgr (TaskManager): Injected by `get_task_mgr`.

    Returns:
        TaskDB: The created task, serialized as `Task`.
    """
    return mgr.create(task)

@app.get(
    "/tasks/stats",
    dependencies=[Depends(require_auth)],
    response_model=TaskStats,
)
def get_task_stats(mgr: TaskManagerDep) -> TaskStats:
    """
    Return task count statistics.

    \f
    Args:
        mgr (TaskManager): Injected by `get_task_mgr`.

    Returns:
        TaskStats: Total, completed, and pending task counts.
    """
    return mgr.get_stats()

@app.get(
    "/tasks/{task_id}",
    dependencies=[Depends(require_auth)],
    responses=NOT_FOUND_RESPONSE,
    response_model=Task
)
def get_task(task_id: int, mgr: TaskManagerDep) -> TaskDB:
    """
    Return a task by its ID.

    \f
    Args:
        task_id (int): ID of the requested task, from the URL path.
        mgr (TaskManager): Injected by `get_task_mgr`.

    Returns:
        TaskDB: The requested task, serialized as `Task`.
    """
    return mgr.get(task_id)


@app.put(
    "/tasks/{task_id}",
    dependencies=[Depends(require_auth)],
    responses=NOT_FOUND_RESPONSE,
    response_model=Task
)
def update_task(task_id: int, task: TaskUpdate, mgr: TaskManagerDep) -> TaskDB:
    """
    Update the given task.

    \f
    Args:
        task_id (int): ID of the task to update, from the URL path.
        task (TaskUpdate): The validated request body.
        mgr (TaskManager): Injected by `get_task_mgr`.

    Returns:
        TaskDB: The updated task, serialized as `Task`.
    """
    return mgr.update(task_id, task)


@app.delete(
    "/tasks/{task_id}",
    dependencies=[Depends(require_auth)],
    responses=NOT_FOUND_RESPONSE,
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_task(task_id: int, mgr: TaskManagerDep) -> None:
    """
    Delete a task.

    \f
    Args:
        task_id (int): ID of the task to delete, from the URL path.
        mgr (TaskManager): Injected by `get_task_mgr`.
    """
    mgr.delete(task_id)

# endregion