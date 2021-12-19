"""Saving the board to its JSON file and loading it back."""

import contextlib
import json
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

from task_board import config, fields
from task_board.board import Board
from task_board.fields import FieldError
from task_board.models import Column, Task, TaskDetails

ParsedValue = TypeVar("ParsedValue")

_TYPE_NAMES = {dict: "an object", list: "a list", str: "text", int: "a whole number"}


class StorageError(Exception):
    """Raised when the board file cannot be read or written, or holds data the board does not accept; the message names the place at fault."""


def load_board(path: Path) -> Board:
    """Loads the board saved in the file, or returns a new default board when there is no file yet."""

    if not path.exists():
        return Board.create_default()

    try:
        data = json.loads(path.read_text(encoding=config.FILE_ENCODING))
    except OSError as error:
        raise StorageError(f"The file could not be read: {error.strerror or error}.") from error
    except UnicodeDecodeError as error:
        raise StorageError("The file is not UTF-8 text.") from error
    except json.JSONDecodeError as error:
        raise StorageError(f"The file is not valid JSON: {error.msg} at line {error.lineno}, column {error.colno}.") from error

    return board_from_data(data)


def save_board(board: Board, path: Path) -> None:
    """
        Writes the board to a temporary file, then puts that in place of the old file, so the file always holds a whole board.
        When saving fails, the temporary file is removed and the old file is left as it was.
    """

    text = json.dumps(board_to_data(board), indent=config.JSON_INDENT, ensure_ascii=False) + "\n"
    temp_path = path.with_name(path.name + config.TEMP_FILE_SUFFIX)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_path, "w", encoding=config.FILE_ENCODING, newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, path)
    except OSError as error:
        with contextlib.suppress(OSError):
            temp_path.unlink()

        raise StorageError(f"The board could not be saved to {path}: {error.strerror or error}.") from error


def board_to_data(board: Board) -> dict[str, Any]:
    return {
        "next_task_id": board.next_task_id,
        "columns": [{"name": column.name, "tasks": [_task_to_data(task) for task in column.tasks]} for column in board.columns],
        "archive": [_task_to_data(task) for task in board.archive],
    }


def board_from_data(data: Any) -> Board:
    """Builds a board from the file's parsed JSON, checking every record against the board's rules."""

    where = "The board"
    record = _expect(data, dict, where)
    next_task_id = _read(record, "next_task_id", int, where)
    column_records = _read(record, "columns", list, where)
    if not 1 <= len(column_records) <= config.MAX_COLUMNS:
        raise StorageError(f"{where}, field 'columns' holds {len(column_records)} columns instead of 1 to {config.MAX_COLUMNS}.")

    seen_ids: set[int] = set()
    columns: list[Column] = []
    for number, column_record in enumerate(column_records, start=1):
        is_last = number == len(column_records)
        columns.append(_column_from_data(column_record, f"Column {number}", [column.name for column in columns], is_last, seen_ids))

    archive = [
        _task_from_data(task_record, f"Archived task {number}", seen_ids, finished=True, archived=True)
        for number, task_record in enumerate(_read(record, "archive", list, where), start=1)
    ]

    lowest_next_id = max(seen_ids, default=0) + 1
    if next_task_id < lowest_next_id:
        raise StorageError(f"{where}, field 'next_task_id' must be at least {lowest_next_id}, above every task ID.")

    return Board(columns, archive, next_task_id)


def _column_from_data(data: Any, where: str, previous_names: list[str], is_last: bool, seen_ids: set[int]) -> Column:
    record = _expect(data, dict, where)
    name = _parse(record, "name", where, lambda text: fields.parse_column_name(text, previous_names))
    tasks = [
        _task_from_data(task_record, f"{where}, task {number}", seen_ids, finished=is_last, archived=False)
        for number, task_record in enumerate(_read(record, "tasks", list, where), start=1)
    ]

    return Column(name, tasks)


def _task_from_data(data: Any, where: str, seen_ids: set[int], finished: bool, archived: bool) -> Task:
    """Builds a task, recording its ID in seen_ids. A finished task needs completed_on, and an archived one needs archived_on as well."""

    record = _expect(data, dict, where)
    task_id = _read(record, "id", int, where)
    if task_id < 1:
        raise StorageError(f"{where}, field 'id' must be 1 or more.")
    if task_id in seen_ids:
        raise StorageError(f"{where}, field 'id': task #{task_id} appears more than once.")

    seen_ids.add(task_id)
    details = TaskDetails(
        title=_parse(record, "title", where, fields.parse_title),
        description=_parse(record, "description", where, fields.parse_description),
        priority=_parse(record, "priority", where, fields.parse_priority),
        due_on=_parse_optional_date(record, "due_on", where),
        tags=_parse_tags(record, where),
    )

    created_on = _parse(record, "created_on", where, fields.parse_date)
    completed_on = _parse_optional_date(record, "completed_on", where)
    archived_on = _parse_optional_date(record, "archived_on", where)
    if (completed_on is not None) != finished:
        problem = "needs a date, because the task is finished" if finished else "must be null, because the task is not in the last column"
        raise StorageError(f"{where}, field 'completed_on' {problem}.")
    if (archived_on is not None) != archived:
        problem = "needs a date, because the task is archived" if archived else "must be null, because the task is on the board"
        raise StorageError(f"{where}, field 'archived_on' {problem}.")

    return Task(task_id, details, created_on, completed_on, archived_on)


def _task_to_data(task: Task) -> dict[str, Any]:
    details = task.details
    return {
        "id": task.id,
        "title": details.title,
        "description": details.description,
        "priority": details.priority.value,
        "due_on": _date_to_data(details.due_on),
        "tags": list(details.tags),
        "created_on": fields.format_date(task.created_on),
        "completed_on": _date_to_data(task.completed_on),
        "archived_on": _date_to_data(task.archived_on),
    }


def _date_to_data(value: date | None) -> str | None:
    return None if value is None else fields.format_date(value)


def _expect(value: Any, kind: type, where: str) -> Any:
    # A JSON true or false is a bool, which Python also counts as an int.
    if isinstance(value, bool) or not isinstance(value, kind):
        raise StorageError(f"{where} must be {_TYPE_NAMES[kind]}.")

    return value


def _read(record: dict[str, Any], key: str, kind: type, where: str) -> Any:
    if key not in record:
        raise StorageError(f"{where} has no field '{key}'.")

    return _expect(record[key], kind, f"{where}, field '{key}'")


def _parse(record: dict[str, Any], key: str, where: str, parse: Callable[[str], ParsedValue]) -> ParsedValue:
    text = _read(record, key, str, where)
    try:
        return parse(text)
    except FieldError as error:
        raise StorageError(f"{where}, field '{key}': {error}") from error


def _parse_optional_date(record: dict[str, Any], key: str, where: str) -> date | None:
    if key in record and record[key] is None:
        return None

    return _parse(record, key, where, fields.parse_date)


def _parse_tags(record: dict[str, Any], where: str) -> tuple[str, ...]:
    tags = _read(record, "tags", list, where)
    for tag in tags:
        _expect(tag, str, f"{where}, each tag in field 'tags'")

    try:
        return fields.parse_tags(" ".join(tags))
    except FieldError as error:
        raise StorageError(f"{where}, field 'tags': {error}") from error
