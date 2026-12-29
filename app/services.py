"""
Business logic layer.

`TaskManager` decides what can be done with a task and delegates its
storage to a `TaskRepository`.
"""

import logging

from app.exceptions import TaskNotFoundError
from app.models import TaskDB
from app.repositories import TaskRepository
from app.schemas import TaskIn, TaskStats, TaskUpdate

logger = logging.getLogger(__name__)

class TaskManager:
    """
    Task operations offered by the API.

    They are independent of how tasks are stored.
    """

    _repository: TaskRepository

    def __init__(self, repository: TaskRepository) -> None:
        """
        Initialize the manager with the repository that stores tasks.

        Args:
            repository (TaskRepository): Where tasks are persisted.
        """
        self._repository = repository

    def create(self, data: TaskIn) -> TaskDB:
        """
        Store a new task built from the validated request body.

        Args:
            data (TaskIn): The validated request body.

        Returns:
            TaskDB: The created task.
        """
        task = TaskDB(**data.model_dump())
        created = self._repository.add(task)
        logger.info("Task created id=%s title=%r", created.id, created.title)
        return created

    def delete(self, task_id: int) -> None:
        """
        Delete a task.

        Args:
            task_id (int): The ID of the task.

        Raises:
            TaskNotFoundError: If no task has the given ID.
        """
        task = self.get(task_id)
        self._repository.delete(task)
        logger.info("Task deleted id=%s", task_id)

    def get(self, task_id: int) -> TaskDB:
        """
        Return the task with the given ID.

        Args:
            task_id (int): The ID of the task.

        Returns:
            TaskDB: The matching task.

        Raises:
            TaskNotFoundError: If no task has the given ID.
        """
        task = self._repository.get(task_id)

        if task is None:
            raise TaskNotFoundError(task_id)

        return task

    def list_all(self) -> list[TaskDB]:
        """
        Return every task.

        Returns:
            list[TaskDB]: Every task, or an empty list if there are
                none.
        """
        return self._repository.list_all()

    def update(self, task_id: int, data: TaskUpdate) -> TaskDB:
        """
        Update the given task with the values from the request body.

        Args:
            task_id (int): The ID of the task to update.
            data (TaskUpdate): The validated request body.

        Returns:
            TaskDB: The updated task.

        Raises:
            TaskNotFoundError: If no task has the given ID.
        """
        task = self.get(task_id)

        for field, value in data.model_dump().items():
            setattr(task, field, value)

        updated = self._repository.save(task)
        logger.info("Task updated id=%s done=%s", updated.id, updated.done)
        return updated

    def get_stats(self) -> TaskStats:
        """
        Return task count statistics.

        Returns:
            TaskStats: Total, completed, and pending task counts.
        """
        total, completed = self._repository.get_stats()
        return TaskStats(total=total, completed=completed, pending=total - completed)
