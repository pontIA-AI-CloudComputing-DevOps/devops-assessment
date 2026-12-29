"""Data access layer."""

from abc import ABC, abstractmethod

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy import func, select
from app.models import TaskDB


class TaskRepository(ABC):
    """
    Storage contract for `TaskDB` instances.

    It is independent of the persistence framework behind it.
    """

    @abstractmethod
    def add(self, task: TaskDB) -> TaskDB:
        """
        Store a new task and return it with its generated fields set.

        The generated fields are `id` and any column defaults.

        Args:
            task (TaskDB): The object to insert into the database.

        Returns:
            TaskDB: The inserted record.
        """

    @abstractmethod
    def delete(self, task: TaskDB) -> None:
        """
        Delete a task.

        Args:
            task (TaskDB): A record previously obtained from this
                repository.
        """

    @abstractmethod
    def get(self, task_id: int) -> TaskDB | None:
        """
        Return the task with the given ID.

        Args:
            task_id (int): The ID of the task to retrieve.

        Returns:
            TaskDB | None: The matching record, or `None` if there is
                none.
        """

    @abstractmethod
    def list_all(self) -> list[TaskDB]:
        """
        Return every task, ordered by `id`.

        Returns:
            list[TaskDB]: All stored records, or an empty list if
                there are none.
        """

    @abstractmethod
    def save(self, task: TaskDB) -> TaskDB:
        """
        Save the changes made to an existing task and return it.

        Args:
            task (TaskDB): An already modified record previously
                obtained from this repository.

        Returns:
            TaskDB: The updated record, reloaded from the database.
        """

    @abstractmethod
    def get_stats(self) -> tuple[int, int]:
        """
        Return the total and completed task counts.

        Returns:
            tuple[int, int]: A pair `(total, completed)` with the total
                number of stored tasks and how many are marked as done.
        """


class SQLAlchemyTaskRepository(TaskRepository):
    """
    `TaskRepository` backed by a SQLAlchemy session.

    The database it talks to is set by `Settings.db_url`.
    """

    _session: Session
    

    def __init__(self, session: Session):
        """
        Initialize the repository with the session it operates on.

        Args:
            session (Session): The SQLAlchemy session used for every
                operation.
        """
        self._session = session

    def add(self, task: TaskDB) -> TaskDB:
        self._session.add(task)
        self._session.commit()
        self._session.refresh(task)
        return task

    def delete(self, task: TaskDB) -> None:
        self._session.delete(task)
        self._session.commit()

    def get(self, task_id: int) -> TaskDB | None:
        return self._session.get(TaskDB, task_id)

    def list_all(self) -> list[TaskDB]:
        return list(self._session.scalars(select(TaskDB).order_by(TaskDB.id)))

    def save(self, task: TaskDB) -> TaskDB:
        self._session.commit()  # `add()` no es necesario. La sesión rastrea objetos con cambios pendientes.
        self._session.refresh(task)
        return task

    def get_stats(self) -> tuple[int, int]:
        total = self._session.scalar(select(func.count(TaskDB.id))) or 0
        completed = (
            self._session.scalar(
                select(func.count(TaskDB.id)).where(TaskDB.done.is_(True))
            )
            or 0
        )
        return total, completed
