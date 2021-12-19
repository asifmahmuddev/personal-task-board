"""A task drawn as a card."""

import tkinter as tk
from datetime import date

from task_board import config, fields
from task_board.board import is_due_today, is_overdue
from task_board.models import Task
from task_board.ui.theme import scaled


class TaskCard(tk.Frame):
    """A card showing the task's priority as a colored stripe, then its title, a short description, its status, and its tags."""

    def __init__(self, parent: tk.Misc, task: Task, today: date) -> None:
        super().__init__(parent, background=config.CARD_BACKGROUND, highlightthickness=scaled(parent, config.CARD_BORDER_WIDTH))
        details = task.details
        self.task_id = task.id
        self.task_title = details.title
        self.set_selected(False)

        stripe = tk.Frame(self, background=config.PRIORITY_COLORS[details.priority], width=scaled(self, config.CARD_STRIPE_WIDTH))
        stripe.pack(side="left", fill="y")
        self._body = tk.Frame(self, background=config.CARD_BACKGROUND)
        padding = scaled(self, config.CARD_PADDING)
        self._body.pack(side="left", fill="both", expand=True, padx=padding, pady=padding)

        # The card and every widget on it, which all take the same mouse bindings.
        self.parts: list[tk.Widget] = [self, stripe, self._body]

        title_color = config.FINISHED_TEXT_COLOR if task.completed_on is not None else config.TEXT_COLOR
        self._add_line(details.title, config.CARD_TITLE_FONT, title_color)
        if details.description:
            self._add_line(fields.preview_description(details.description), config.SMALL_FONT, config.MUTED_TEXT_COLOR)

        status_text, status_color = _status(task, today)
        self._add_line(status_text, config.SMALL_FONT, status_color)
        if details.tags:
            self._add_line(fields.format_tag_labels(details.tags), config.SMALL_FONT, config.TAG_COLOR)

    def set_selected(self, selected: bool) -> None:
        color = config.ACCENT_COLOR if selected else config.COLUMN_BACKGROUND
        self.configure(highlightbackground=color, highlightcolor=color)

    def _add_line(self, text: str, font: tuple[object, ...], color: str) -> None:
        label = tk.Label(
            self._body, text=text, font=font, foreground=color, background=config.CARD_BACKGROUND,
            anchor="w", justify="left", wraplength=scaled(self, config.CARD_WRAP_LENGTH)
        )

        label.pack(fill="x", pady=(0, scaled(self, config.CARD_LINE_GAP)))
        self.parts.append(label)


def _status(task: Task, today: date) -> tuple[str, str]:
    """Returns the text and color of the line giving the task's priority and where it stands against its due date."""

    details = task.details
    parts = [f"{details.priority.value} priority"]
    color = config.MUTED_TEXT_COLOR
    if task.completed_on is not None:
        parts.append(f"Finished {fields.format_date(task.completed_on)}")
    elif is_overdue(task, today):
        parts.append(f"Overdue, due {fields.format_date(details.due_on)}")
        color = config.OVERDUE_COLOR
    elif is_due_today(task, today):
        parts.append("Due today")
        color = config.DUE_TODAY_COLOR
    elif details.due_on is not None:
        parts.append(f"Due {fields.format_date(details.due_on)}")

    return config.DETAIL_SEPARATOR.join(parts), color
