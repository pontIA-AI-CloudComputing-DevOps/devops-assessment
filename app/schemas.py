"""
Pydantic models for the API.

They define the shape of the data the API receives and returns.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import TITLE_MAX_LENGTH


class TaskIn(BaseModel):
    """Request body for creating a task."""

    # `model_config` contiene opciones que afectan a todo el modelo, no solo a un campo. `ConfigDict`
    # es un tipo de Pydantic v2 para almacenar dichas opciones; reemplaza a `class Config:` de v1:
    # - [ConfigDict Pydantic](https://pydantic.dev/docs/validation/latest/concepts/config/).
    # - [Configuration and Migration, changes to config](https://pydantic.dev/docs/validation/latest/get-started/migration/#changes-to-config).
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(description="The task's title.", min_length=1, max_length=TITLE_MAX_LENGTH)
    contents: str = Field(description="The task's contents.", min_length=1)
    deadline: date = Field(description="The task's due date.")


class Task(TaskIn):
    """Task as returned by the API."""

    # `from_attributes=True` hace que `Task.model_validate(task_db)` lea el valor de los campos
    # de una `TaskDB` de SQLAlchemy en vez de utilizar un `dict`. El `model_config` de una
    # clase derivada extiende el de la clase base, por lo que `str_strip_whitespace` se mantiene:
    # [Pydantic, Arbitrary class instances](https://pydantic.dev/docs/validation/latest/concepts/models/#arbitrary-class-instances).
    model_config = ConfigDict(from_attributes=True)

    id: int
    done: bool
    creation_date: datetime


class TaskUpdate(TaskIn):
    """Request body for updating a task."""

    done: bool = Field(description="Whether the task has been completed.")

class TaskStats(BaseModel):
    total: int
    completed: int
    pending: int
