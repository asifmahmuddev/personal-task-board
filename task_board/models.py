"""The records the board is made of: tasks, columns, filters, and summaries."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum, auto


class Priority(Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class DueFilter(Enum):
    ANY = auto()
    OVERDUE = auto()
    DUE_TODAY = auto()
    DUE_SOON = auto()


@dataclass(frozen=True)
class TaskDetails:
    """The fields of a task that the user enters."""

    title: str
    priority: Priority
    description: str = ""
    due_on: date | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Task:
    """A task on the board or in the archive. A finished task has completed_on set, and an archived one also has archived_on."""

    id: int
    details: TaskDetails
    created_on: date
    completed_on: date | None = None
    archived_on: date | None = None


@dataclass
class Column:
    """A named column holding its tasks from top to bottom."""

    name: str
    tasks: list[Task] = field(default_factory=list)


@dataclass(frozen=True)
class TaskFilter:
    """What a task must match to be shown. The defaults match every task."""

    text: str = ""
    priority: Priority | None = None
    tag: str | None = None
    due: DueFilter = DueFilter.ANY

    @property
    def is_active(self) -> bool:
        return self != TaskFilter()


@dataclass(frozen=True)
class BoardSummary:
    total: int
    overdue: int
    due_today: int
    finished: int
    archived: int
