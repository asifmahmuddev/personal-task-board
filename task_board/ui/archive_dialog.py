"""The dialog listing the archived tasks."""

import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

from task_board import config, fields
from task_board.board import Board
from task_board.ui.dialogs import ModalDialog
from task_board.ui.theme import scaled


class ArchiveDialog(ModalDialog):
    """Lists the archived tasks, most recently archived first, and restores or deletes the selected one through the callbacks given."""

    def __init__(self, parent: tk.Misc, board: Board, on_restore: Callable[[int], None], on_delete: Callable[[int], None]) -> None:
        super().__init__(parent, "Archive")
        self._board = board
        self._on_restore = on_restore
        self._on_delete = on_delete

        list_frame = ttk.Frame(self.body)
        list_frame.grid(row=0, column=0, columnspan=2, sticky="nsew")
        column_ids = [column_id for column_id, _, _ in config.ARCHIVE_COLUMNS]
        self._tree = ttk.Treeview(list_frame, columns=column_ids, show="headings", height=config.ARCHIVE_ROWS, selectmode="browse")
        for column_id, heading, width in config.ARCHIVE_COLUMNS:
            self._tree.heading(column_id, text=heading, anchor="w")
            self._tree.column(column_id, width=scaled(self, width), anchor="w", stretch=column_id == "title")

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="left", fill="y")
        self._tree.bind("<<TreeviewSelect>>", lambda event: self._update_buttons())

        self._count_label = ttk.Label(self.body, style="Muted.TLabel")
        self._count_label.grid(row=1, column=0, sticky="w", pady=(self.gap, 0))
        actions = ttk.Frame(self.body)
        actions.grid(row=1, column=1, sticky="e", pady=(self.gap, 0))
        self._restore_button = ttk.Button(actions, text="Restore", command=self._restore)
        self._restore_button.pack(side="left")
        self._delete_button = ttk.Button(actions, text="Delete…", command=self._delete)
        self._delete_button.pack(side="left", padx=(self.gap, 0))
        self.add_buttons(2, "Close", self.destroy, cancel_text=None)
        self._refresh()

    def show(self) -> None:
        self.run(self._tree)

    def _refresh(self) -> None:
        self._tree.delete(*self._tree.get_children())
        tasks = sorted(self._board.archive, key=lambda task: (task.archived_on, task.id), reverse=True)
        for task in tasks:
            details = task.details
            values = (
                f"#{task.id}", details.title, details.priority.value, fields.format_tags(details.tags),
                fields.format_optional_date(task.completed_on), fields.format_optional_date(task.archived_on)
            )

            self._tree.insert("", "end", iid=str(task.id), values=values)

        if tasks:
            first = str(tasks[0].id)
            self._tree.selection_set(first)
            self._tree.focus(first)

        self._count_label.configure(text=fields.format_count(len(tasks), "archived task", "archived tasks"))
        self._update_buttons()

    def _selected_task_id(self) -> int | None:
        selection = self._tree.selection()
        return int(selection[0]) if selection else None

    def _update_buttons(self) -> None:
        state = "!disabled" if self._selected_task_id() is not None else "disabled"
        self._restore_button.state([state])
        self._delete_button.state([state])

    def _restore(self) -> None:
        task_id = self._selected_task_id()
        if task_id is not None:
            self._on_restore(task_id)
            self._refresh()

    def _delete(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            return

        title = self._tree.set(str(task_id), "title")
        if messagebox.askyesno(
            "Delete task", f'Delete archived task #{task_id}, "{title}"? This cannot be undone.', icon="warning", default="no", parent=self
        ):
            self._on_delete(task_id)
            self._refresh()
