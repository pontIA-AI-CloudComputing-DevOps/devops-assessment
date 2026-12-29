"""
Domain exceptions, independent of HTTP.

`main.py` maps them to HTTP status codes.
"""


class TaskError(Exception):
    """Base class for every domain error raised by `TaskManager`."""


class TaskNotFoundError(TaskError):
    """
    Raised when no task has the given ID.

    Attributes:
        task_id (int): The ID of the missing task.
    """

    task_id: int

    def __init__(self, task_id: int) -> None:
        """
        Initialize the error with the ID of the missing task.

        Args:
            task_id (int): The ID of the missing task.
        """
        super().__init__(f"No task found with ID {task_id}.")
        self.task_id = task_id
