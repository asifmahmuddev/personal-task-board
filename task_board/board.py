"""The rules of the board: tasks, columns, the archive, filtering, and summaries. It reads no files and draws nothing."""

from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from task_board import config, fields
from task_board.models import BoardSummary, Column, DueFilter, Task, TaskDetails, TaskFilter


class BoardError(Exception):
    """Raised when an action would break one of the board's rules; the message is written for the user."""


def is_overdue(task: Task, today: date) -> bool:
    due_on = task.details.due_on
    return task.completed_on is None and due_on is not None and due_on < today


def is_due_today(task: Task, today: date) -> bool:
    return task.completed_on is None and task.details.due_on == today


def is_due_soon(task: Task, today: date) -> bool:
    """Tells whether an unfinished task is due from today through the next DUE_SOON_DAYS days."""

    due_on = task.details.due_on
    return task.completed_on is None and due_on is not None and today <= due_on <= today + timedelta(days=config.DUE_SOON_DAYS)


_DUE_CHECKS = {
    DueFilter.OVERDUE: is_overdue,
    DueFilter.DUE_TODAY: is_due_today,
    DueFilter.DUE_SOON: is_due_soon,
}


def task_matches(task: Task, task_filter: TaskFilter, today: date) -> bool:
    """Tells whether a task meets every part of the filter. The text is looked for, ignoring case, in the title, description, and tags."""

    details = task.details
    if task_filter.priority is not None and details.priority is not task_filter.priority:
        return False
    if task_filter.tag is not None and task_filter.tag not in details.tags:
        return False
    if task_filter.due is not DueFilter.ANY and not _DUE_CHECKS[task_filter.due](task, today):
        return False
    if not task_filter.text:
        return True

    text = task_filter.text.casefold()
    searched = (details.title, details.description, *(config.TAG_PREFIX + tag for tag in details.tags))
    return any(text in value.casefold() for value in searched)


@dataclass
class Board:
    """
        The columns of tasks, from left to right, and the archive.
        The last column holds the finished tasks: a task there has a completion date, and a task anywhere else has none.
    """

    columns: list[Column]
    archive: list[Task] = field(default_factory=list)
    next_task_id: int = 1

    @classmethod
    def create_default(cls) -> "Board":
        return cls([Column(name) for name in config.DEFAULT_COLUMN_NAMES])

    @property
    def finished_column_index(self) -> int:
        return len(self.columns) - 1

    @property
    def finished_column(self) -> Column:
        return self.columns[-1]

    def column_names(self) -> list[str]:
        return [column.name for column in self.columns]

    def locate_task(self, task_id: int) -> tuple[int, int]:
        """Returns the index of the column holding a task and the task's position in it."""

        for column_index, column in enumerate(self.columns):
            for position, task in enumerate(column.tasks):
                if task.id == task_id:
                    return column_index, position

        raise BoardError(f"Task #{task_id} is not on the board.")

    def get_task(self, task_id: int) -> Task:
        column_index, position = self.locate_task(task_id)
        return self.columns[column_index].tasks[position]

    def all_tags(self) -> list[str]:
        return sorted({tag for column in self.columns for task in column.tasks for tag in task.details.tags})

    def summarize(self, today: date) -> BoardSummary:
        tasks = [task for column in self.columns for task in column.tasks]
        return BoardSummary(
            total=len(tasks),
            overdue=sum(is_overdue(task, today) for task in tasks),
            due_today=sum(is_due_today(task, today) for task in tasks),
            finished=len(self.finished_column.tasks),
            archived=len(self.archive),
        )

    def add_task(self, column_index: int, details: TaskDetails, today: date) -> Task:
        """Adds a task to the bottom of a column and gives it the next unused ID."""

        column = self._column(column_index)
        task = self._with_completion(Task(self.next_task_id, details, created_on=today), column_index, today)
        column.tasks.append(task)
        self.next_task_id += 1
        return task

    def update_task(self, task_id: int, details: TaskDetails) -> None:
        column_index, position = self.locate_task(task_id)
        tasks = self.columns[column_index].tasks
        tasks[position] = replace(tasks[position], details=details)

    def delete_task(self, task_id: int) -> None:
        column_index, position = self.locate_task(task_id)
        del self.columns[column_index].tasks[position]

    def move_task(self, task_id: int, column_index: int, before_task_id: int | None, today: date) -> None:
        """Moves a task into a column, just above the task before_task_id there, or to the bottom when it is None."""

        target = self._column(column_index)
        if before_task_id is not None and all(task.id != before_task_id for task in target.tasks):
            raise BoardError(f'Task #{before_task_id} is not in the column "{target.name}".')
        if before_task_id == task_id:
            return

        source_index, position = self.locate_task(task_id)
        task = self.columns[source_index].tasks.pop(position)
        insert_at = len(target.tasks)
        if before_task_id is not None:
            insert_at = next(index for index, other in enumerate(target.tasks) if other.id == before_task_id)

        target.tasks.insert(insert_at, self._with_completion(task, column_index, today))

    def shift_task(self, task_id: int, offset: int) -> None:
        """Moves a task up its column for a negative offset or down for a positive one, stopping at either end."""

        column_index, position = self.locate_task(task_id)
        tasks = self.columns[column_index].tasks
        new_position = min(max(position + offset, 0), len(tasks) - 1)
        tasks.insert(new_position, tasks.pop(position))

    def add_column(self, name_text: str) -> None:
        """Adds a column just before the last one, so the column of finished tasks stays last."""

        if len(self.columns) >= config.MAX_COLUMNS:
            raise BoardError(f"A board can have at most {config.MAX_COLUMNS} columns.")

        name = fields.parse_column_name(name_text, self.column_names())
        self.columns.insert(self.finished_column_index, Column(name))

    def rename_column(self, column_index: int, name_text: str) -> None:
        column = self._column(column_index)
        other_names = [other.name for other in self.columns if other is not column]
        column.name = fields.parse_column_name(name_text, other_names)

    def move_column(self, column_index: int, new_index: int, today: date) -> None:
        """Moves a column to a new place. When that changes the last column, completion dates follow the new one."""

        self._column(column_index)
        self._column(new_index)
        self.columns.insert(new_index, self.columns.pop(column_index))
        self._refresh_completion(today)

    def delete_column(self, column_index: int, target_index: int | None, today: date) -> None:
        """Deletes a column. Its tasks move to the bottom of the target column, which must be given when there are any."""

        column = self._column(column_index)
        if len(self.columns) == 1:
            raise BoardError("A board needs at least one column.")
        if column.tasks:
            if target_index is None or target_index == column_index:
                raise BoardError(f'Choose another column for the tasks in "{column.name}".')

            self._column(target_index).tasks.extend(column.tasks)

        del self.columns[column_index]
        self._refresh_completion(today)

    def archive_task(self, task_id: int, today: date) -> None:
        column_index, position = self.locate_task(task_id)
        if column_index != self.finished_column_index:
            raise BoardError(f'Only finished tasks, in the column "{self.finished_column.name}", can be archived.')

        task = self.columns[column_index].tasks.pop(position)
        self.archive.append(replace(task, archived_on=today))

    def archive_finished_tasks(self, today: date) -> int:
        """Moves every task in the last column to the archive and returns how many were moved."""

        finished_tasks = self.finished_column.tasks
        count = len(finished_tasks)
        self.archive.extend(replace(task, archived_on=today) for task in finished_tasks)
        finished_tasks.clear()
        return count

    def restore_task(self, task_id: int) -> None:
        """Puts an archived task back at the bottom of the last column."""

        task = self.archive.pop(self._archive_position(task_id))
        self.finished_column.tasks.append(replace(task, archived_on=None))

    def delete_archived_task(self, task_id: int) -> None:
        del self.archive[self._archive_position(task_id)]

    def _column(self, column_index: int) -> Column:
        if not 0 <= column_index < len(self.columns):
            raise BoardError(f"Column {column_index + 1} does not exist.")

        return self.columns[column_index]

    def _archive_position(self, task_id: int) -> int:
        for position, task in enumerate(self.archive):
            if task.id == task_id:
                return position

        raise BoardError(f"Task #{task_id} is not in the archive.")

    def _with_completion(self, task: Task, column_index: int, today: date) -> Task:
        """Returns the task with a completion date if it is in the last column, keeping an earlier date, and without one elsewhere."""

        if column_index == self.finished_column_index:
            return task if task.completed_on is not None else replace(task, completed_on=today)

        return task if task.completed_on is None else replace(task, completed_on=None)

    def _refresh_completion(self, today: date) -> None:
        for column_index, column in enumerate(self.columns):
            column.tasks[:] = [self._with_completion(task, column_index, today) for task in column.tasks]
