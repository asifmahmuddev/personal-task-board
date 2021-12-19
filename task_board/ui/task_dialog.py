"""The dialog that adds or edits a task."""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk
from typing import TypeVar

from task_board import config, fields
from task_board.fields import FieldError
from task_board.models import Priority, Task, TaskDetails
from task_board.ui.dialogs import ModalDialog
from task_board.ui.theme import scaled

ParsedValue = TypeVar("ParsedValue")


@dataclass(frozen=True)
class TaskInput:
    """What the task dialog returns: the task's fields and the index of the column it belongs in."""

    details: TaskDetails
    column_index: int


class TaskDialog(ModalDialog):
    """
        Adds a task, or edits the one given. Every field is checked on Save, and the first one at fault
        is explained and focused. Choosing another column moves the task to the bottom of that column.
    """

    def __init__(self, parent: tk.Misc, title: str, column_names: list[str], column_index: int, task: Task | None = None) -> None:
        super().__init__(parent, title)
        self._result: TaskInput | None = None

        self._title_entry = ttk.Entry(self.body, width=config.TASK_FIELD_WIDTH)
        self._add_row(0, "Title", self._title_entry)

        priority = task.details.priority if task is not None else config.DEFAULT_PRIORITY
        self._priority = tk.StringVar(value=priority.value)
        priority_frame = ttk.Frame(self.body)
        for choice in Priority:
            ttk.Radiobutton(priority_frame, text=choice.value, value=choice.value, variable=self._priority).pack(side="left", padx=(0, 2 * self.gap))

        self._add_row(1, "Priority", priority_frame)

        due_frame = ttk.Frame(self.body)
        self._due_entry = ttk.Entry(due_frame, width=config.DATE_ENTRY_WIDTH)
        self._due_entry.pack(side="left")
        ttk.Label(due_frame, text=f"{config.DATE_HINT}, or blank for none", style="Muted.TLabel").pack(side="left", padx=(self.gap, 0))
        self._add_row(2, "Due date", due_frame)

        self._tags_entry = ttk.Entry(self.body)
        self._add_row(3, "Tags", self._tags_entry)
        ttk.Label(self.body, text="Separate tags with commas or spaces", style="Muted.TLabel").grid(row=4, column=1, sticky="w")

        description_frame = ttk.Frame(self.body)
        text_padding = scaled(self, config.TEXT_PADDING)
        self._description_text = tk.Text(
            description_frame, height=config.DESCRIPTION_LINES, width=config.TASK_FIELD_WIDTH, wrap="word",
            undo=True, font=config.BODY_FONT, foreground=config.TEXT_COLOR, background=config.CARD_BACKGROUND,
            relief="flat", padx=text_padding, pady=text_padding, highlightthickness=config.FIELD_BORDER_WIDTH,
            highlightbackground=config.FIELD_BORDER_COLOR, highlightcolor=config.ACCENT_COLOR
        )

        scrollbar = ttk.Scrollbar(description_frame, orient=tk.VERTICAL, command=self._description_text.yview)
        self._description_text.configure(yscrollcommand=scrollbar.set)
        self._description_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="left", fill="y")

        # Tab moves between fields here as everywhere else in the dialog, instead of typing a tab.
        self._description_text.bind("<Tab>", lambda event: self._focus(event.widget.tk_focusNext()))
        self._description_text.bind("<Shift-Tab>", lambda event: self._focus(event.widget.tk_focusPrev()))
        self._add_row(5, "Description", description_frame, sticky="nw")

        self._column_box = ttk.Combobox(self.body, values=column_names, state="readonly")
        self._column_box.current(column_index)
        self._add_row(6, "Column", self._column_box)

        if task is not None:
            details = task.details
            self._title_entry.insert(0, details.title)
            self._due_entry.insert(0, fields.format_optional_date(details.due_on))
            self._tags_entry.insert(0, fields.format_tags(details.tags))
            self._description_text.insert("1.0", details.description)
            dates = f"Created {fields.format_date(task.created_on)}"
            if task.completed_on is not None:
                dates += f"{config.DETAIL_SEPARATOR}Finished {fields.format_date(task.completed_on)}"

            ttk.Label(self.body, text=dates, style="Muted.TLabel").grid(row=7, column=1, sticky="w", pady=(self.gap, 0))

        # Undo starts from the description as loaded.
        self._description_text.edit_reset()

        self.add_buttons(8, "Save", self._save)

        # Bound on the description too, so the key saves there without first adding a line break.
        for widget in (self, self._description_text):
            widget.bind(config.SAVE_DIALOG_KEY, self._on_save_key)

    def show(self) -> TaskInput | None:
        """Runs the dialog and returns what was entered, or None when it was cancelled."""

        self.run(self._title_entry)
        return self._result

    def _add_row(self, row: int, label: str, widget: tk.Widget, sticky: str = "w") -> None:
        ttk.Label(self.body, text=label).grid(row=row, column=0, sticky=sticky, padx=(0, 2 * self.gap), pady=self.gap)
        widget.grid(row=row, column=1, sticky="ew", pady=self.gap)

    def _save(self) -> None:
        try:
            title = self._parse(self._title_entry, fields.parse_title)
            due_on = self._parse(self._due_entry, fields.parse_optional_date)
            tags = self._parse(self._tags_entry, fields.parse_tags)
            description = self._parse(self._description_text, fields.parse_description)
        except FieldError:
            return

        details = TaskDetails(title, Priority(self._priority.get()), description, due_on, tags)
        self._result = TaskInput(details, self._column_box.current())
        self.destroy()

    def _on_save_key(self, event: tk.Event) -> str:
        self._save()
        return "break"

    def _parse(self, widget: ttk.Entry | tk.Text, parse: Callable[[str], ParsedValue]) -> ParsedValue:
        """Parses a field's text. When it is not accepted, the reason is shown, the field focused, and the FieldError raised again."""

        text = widget.get("1.0", "end-1c") if isinstance(widget, tk.Text) else widget.get()
        try:
            return parse(text)
        except FieldError as error:
            self.show_error(str(error), widget)
            raise

    @staticmethod
    def _focus(widget: tk.Widget) -> str:
        widget.focus_set()
        return "break"
