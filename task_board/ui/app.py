"""The main window, and the program's entry point."""

import sys
import tkinter as tk
from collections.abc import Callable
from datetime import date
from functools import partial
from pathlib import Path
from tkinter import messagebox, ttk

from task_board import config, fields
from task_board.board import Board, BoardError
from task_board.storage import StorageError, load_board, save_board
from task_board.ui.archive_dialog import ArchiveDialog
from task_board.ui.board_view import BoardView
from task_board.ui.dialogs import MoveTasksDialog, NameDialog, ShortcutsDialog
from task_board.ui.filter_bar import FilterBar
from task_board.ui.scrolling import install_wheel_scrolling
from task_board.ui.task_dialog import TaskDialog
from task_board.ui.theme import apply_theme, enable_dpi_awareness, scaled


def _state(enabled: bool) -> str:
    return "normal" if enabled else "disabled"


class TaskBoardApp:
    """
        The main window: the menu bar, the filter bar, the board, and the status bar.
        Every change to the board is saved at once, and the board is then drawn again.
    """

    def __init__(self, root: tk.Tk, board: Board, board_file: Path) -> None:
        self.root = root
        self.board = board
        self.board_file = board_file
        self.today = date.today()
        root.title(config.APP_TITLE)
        root.geometry(f"{scaled(root, config.WINDOW_WIDTH)}x{scaled(root, config.WINDOW_HEIGHT)}")
        root.minsize(scaled(root, config.WINDOW_MIN_WIDTH), scaled(root, config.WINDOW_MIN_HEIGHT))

        self.filter_bar = FilterBar(root, on_change=self.render)
        self.filter_bar.pack(fill="x")
        ttk.Separator(root).pack(fill="x")
        status_bar = ttk.Frame(root, padding=scaled(root, config.STATUS_PADDING))
        status_bar.pack(side="bottom", fill="x")
        self._summary_label = ttk.Label(status_bar)
        self._summary_label.pack(side="left")
        self._date_label = ttk.Label(status_bar)
        self._date_label.pack(side="right")
        ttk.Separator(root).pack(side="bottom", fill="x")
        self.board_view = BoardView(root, handler=self)
        self.board_view.pack(fill="both", expand=True)

        self._task_menu = tk.Menu(root, tearoff=False)
        self._column_menu = tk.Menu(root, tearoff=False)
        self._build_menu_bar()
        self._bind_keys()
        install_wheel_scrolling(root)
        self.render()
        root.after(config.DATE_CHECK_INTERVAL_MS, self._check_date)

    def render(self) -> None:
        """Draws the board as it is now, through the current filters, and updates the status bar."""

        self.filter_bar.set_tags(self.board.all_tags())
        self.board_view.render(self.board, self.filter_bar.task_filter, self.today)
        summary = self.board.summarize(self.today)
        parts = (
            fields.format_count(summary.total, "task", "tasks"), f"{summary.overdue:,} overdue", f"{summary.due_today:,} due today",
            f"{summary.finished:,} finished", f"{summary.archived:,} archived"
        )

        self._summary_label.configure(text=config.DETAIL_SEPARATOR.join(parts))
        self._date_label.configure(text=fields.format_long_date(self.today))

    def add_task(self, column_index: int) -> None:
        task_input = TaskDialog(self.root, "New task", self.board.column_names(), column_index).show()
        if task_input is None:
            return

        task = self.board.add_task(task_input.column_index, task_input.details, self.today)
        self._save_and_render()
        self.board_view.select(task.id)

    def edit_task(self, task_id: int) -> None:
        column_index, _ = self.board.locate_task(task_id)
        task = self.board.get_task(task_id)
        task_input = TaskDialog(self.root, f"Edit task #{task_id}", self.board.column_names(), column_index, task).show()
        if task_input is None:
            return

        def apply() -> None:
            self.board.update_task(task_id, task_input.details)
            if task_input.column_index != column_index:
                self.board.move_task(task_id, task_input.column_index, None, self.today)

        self._change(apply)

    def delete_task(self, task_id: int) -> None:
        title = self.board.get_task(task_id).details.title
        message = f'Delete task #{task_id}, "{title}"? This cannot be undone.'
        if messagebox.askyesno("Delete task", message, icon="warning", default="no", parent=self.root):
            self._change(lambda: self.board.delete_task(task_id))

    def move_task(self, task_id: int, column_index: int, before_task_id: int | None) -> None:
        self._change(lambda: self.board.move_task(task_id, column_index, before_task_id, self.today))

    def shift_task(self, task_id: int, offset: int) -> None:
        self._change(lambda: self.board.shift_task(task_id, offset))

    def archive_task(self, task_id: int) -> None:
        self._change(lambda: self.board.archive_task(task_id, self.today))

    def archive_finished_tasks(self) -> None:
        finished_column = self.board.finished_column
        if not finished_column.tasks:
            messagebox.showinfo(config.APP_TITLE, f'There are no finished tasks in "{finished_column.name}" to archive.', parent=self.root)
            return

        self._change(lambda: self.board.archive_finished_tasks(self.today))

    def show_archive(self) -> None:
        ArchiveDialog(self.root, self.board, on_restore=self.restore_task, on_delete=self.delete_archived_task).show()

    def restore_task(self, task_id: int) -> None:
        self._change(lambda: self.board.restore_task(task_id))

    def delete_archived_task(self, task_id: int) -> None:
        self._change(lambda: self.board.delete_archived_task(task_id))

    def add_column(self) -> None:
        if NameDialog(self.root, "New column", "", self.board.add_column).show():
            self._save_and_render()

    def rename_column(self, column_index: int) -> None:
        name = self.board.columns[column_index].name
        if NameDialog(self.root, "Rename column", name, partial(self.board.rename_column, column_index)).show():
            self._save_and_render()

    def move_column(self, column_index: int, new_index: int) -> None:
        self._change(lambda: self.board.move_column(column_index, new_index, self.today))

    def delete_column(self, column_index: int) -> None:
        column = self.board.columns[column_index]
        target_index = None
        if column.tasks:
            other_columns = [(index, other.name) for index, other in enumerate(self.board.columns) if index != column_index]
            target_index = MoveTasksDialog(self.root, column.name, len(column.tasks), other_columns).show()
            if target_index is None:
                return
        elif not messagebox.askyesno("Delete column", f'Delete the empty column "{column.name}"?', parent=self.root):
            return

        self._change(lambda: self.board.delete_column(column_index, target_index, self.today))

    def show_task_menu(self, task_id: int, x_root: int, y_root: int) -> None:
        self._fill_task_menu(self._task_menu, task_id)
        self._popup(self._task_menu, x_root, y_root)

    def show_column_menu(self, column_index: int, x_root: int, y_root: int) -> None:
        menu = self._column_menu
        menu.delete(0, "end")
        column = self.board.columns[column_index]
        is_last = column_index == self.board.finished_column_index
        menu.add_command(label="Add a task", command=lambda: self.add_task(column_index))
        menu.add_command(label="Rename…", command=lambda: self.rename_column(column_index))
        menu.add_command(label="Move left", state=_state(column_index > 0), command=lambda: self.move_column(column_index, column_index - 1))
        menu.add_command(label="Move right", state=_state(not is_last), command=lambda: self.move_column(column_index, column_index + 1))
        menu.add_separator()
        if is_last:
            menu.add_command(label="Archive all tasks", state=_state(bool(column.tasks)), command=self.archive_finished_tasks)

        menu.add_command(label="Delete column…", state=_state(len(self.board.columns) > 1), command=lambda: self.delete_column(column_index))
        self._popup(menu, x_root, y_root)

    def _fill_task_menu(self, menu: tk.Menu, task_id: int | None) -> None:
        """Fills a menu with the actions for a task, or with a single disabled hint when there is no task."""

        for submenu in menu.winfo_children():
            submenu.destroy()

        menu.delete(0, "end")
        if task_id is None:
            menu.add_command(label="Select a card first", state="disabled")
            return

        column_index, position = self.board.locate_task(task_id)
        column_size = len(self.board.columns[column_index].tasks)
        menu.add_command(label="Edit…", accelerator="Enter", command=lambda: self.edit_task(task_id))
        move_menu = tk.Menu(menu, tearoff=False)
        for index, column in enumerate(self.board.columns):
            move_menu.add_command(label=column.name, state=_state(index != column_index), command=partial(self.move_task, task_id, index, None))

        menu.add_cascade(label="Move to", menu=move_menu)
        menu.add_command(label="Move up", accelerator="Ctrl+Up", state=_state(position > 0), command=lambda: self.shift_task(task_id, -1))
        menu.add_command(label="Move down", accelerator="Ctrl+Down", state=_state(position < column_size - 1), command=lambda: self.shift_task(task_id, 1))
        menu.add_separator()
        menu.add_command(label="Archive", state=_state(column_index == self.board.finished_column_index), command=lambda: self.archive_task(task_id))
        menu.add_command(label="Delete…", accelerator="Del", command=lambda: self.delete_task(task_id))

    @staticmethod
    def _popup(menu: tk.Menu, x_root: int, y_root: int) -> None:
        try:
            menu.tk_popup(x_root, y_root)
        finally:
            menu.grab_release()

    def _build_menu_bar(self) -> None:
        menu_bar = tk.Menu(self.root)
        board_menu = tk.Menu(menu_bar, tearoff=False)
        board_menu.add_command(label="New task", accelerator="Ctrl+N", command=lambda: self.add_task(0))
        board_menu.add_command(label="New column…", command=self.add_column)
        board_menu.add_separator()
        board_menu.add_command(label="Archive finished tasks", command=self.archive_finished_tasks)
        board_menu.add_command(label="Show archive…", command=self.show_archive)
        board_menu.add_separator()
        board_menu.add_command(label="Exit", accelerator="Ctrl+Q", command=self.root.destroy)
        menu_bar.add_cascade(label="Board", underline=0, menu=board_menu)

        selected_task_menu = tk.Menu(menu_bar, tearoff=False)
        selected_task_menu.configure(postcommand=lambda: self._fill_task_menu(selected_task_menu, self.board_view.selected_task_id))
        menu_bar.add_cascade(label="Task", underline=0, menu=selected_task_menu)

        view_menu = tk.Menu(menu_bar, tearoff=False)
        view_menu.add_command(label="Search", accelerator="Ctrl+F", command=self.filter_bar.focus_search)
        view_menu.add_command(label="Clear filters", accelerator="Esc", command=self.filter_bar.clear)
        menu_bar.add_cascade(label="View", underline=0, menu=view_menu)

        help_menu = tk.Menu(menu_bar, tearoff=False)
        help_menu.add_command(label="Keyboard shortcuts", command=lambda: ShortcutsDialog(self.root).show())
        menu_bar.add_cascade(label="Help", underline=0, menu=help_menu)
        self.root.configure(menu=menu_bar)

    def _bind_keys(self) -> None:
        for sequence in config.NEW_TASK_KEYS:
            self.root.bind(sequence, lambda event: self.add_task(0))
        for sequence in config.SEARCH_KEYS:
            self.root.bind(sequence, lambda event: self.filter_bar.focus_search())
        for sequence in config.QUIT_KEYS:
            self.root.bind(sequence, lambda event: self.root.destroy())

        self.root.bind(config.CLEAR_FILTERS_KEY, lambda event: self.filter_bar.clear())

    def _change(self, action: Callable[[], object]) -> None:
        """Applies a change to the board, then saves and redraws it. When the change breaks a rule, the reason is shown instead."""

        try:
            action()
        except BoardError as error:
            messagebox.showerror(config.APP_TITLE, str(error), parent=self.root)
            return

        self._save_and_render()

    def _save_and_render(self) -> None:
        try:
            save_board(self.board, self.board_file)
        except StorageError as error:
            messagebox.showerror(config.APP_TITLE, f"{error}\n\nThe change is shown but not saved.", parent=self.root)

        self.render()

    def _check_date(self) -> None:
        """Redraws the board once the day has changed, so due dates are judged against the new day."""

        today = date.today()
        if today != self.today:
            self.today = today
            self.render()

        self.root.after(config.DATE_CHECK_INTERVAL_MS, self._check_date)


def main() -> None:
    """Opens the board saved in the data folder, or a new one, and runs the window until it is closed."""

    enable_dpi_awareness()
    root = tk.Tk()
    apply_theme(root)
    try:
        board = load_board(config.BOARD_FILE)
    except StorageError as error:
        root.withdraw()
        message = f"The board in {config.BOARD_FILE} could not be loaded.\n\n{error}\n\nFix the record, or move the file away to start a new board."
        messagebox.showerror(config.APP_TITLE, message)
        root.destroy()
        sys.exit(1)

    TaskBoardApp(root, board, config.BOARD_FILE)
    root.mainloop()
