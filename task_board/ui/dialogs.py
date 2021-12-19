"""Modal dialogs: the shared base, a column's name, where a deleted column's tasks go, and the keyboard shortcuts."""

import tkinter as tk
from collections.abc import Callable
from functools import partial
from tkinter import ttk

from task_board import config, fields
from task_board.board import BoardError
from task_board.fields import FieldError
from task_board.ui.theme import scaled


class ModalDialog(tk.Toplevel):
    """
        A dialog that blocks the window below it until it is closed. Subclasses lay out their fields in body
        with grid, add the buttons, and call run. Escape and the window's close button cancel it.
    """

    def __init__(self, parent: tk.Misc, title: str) -> None:
        super().__init__(parent)

        # Hidden until run places it, so it does not flash at the default position.
        self.withdraw()
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.gap = scaled(self, config.FIELD_GAP)
        self.body = ttk.Frame(self, padding=scaled(self, config.DIALOG_PADDING))
        self.body.pack(fill="both", expand=True)
        self.body.columnconfigure(1, weight=1)
        self._error_label = ttk.Label(self.body, style="Error.TLabel", wraplength=scaled(self, config.DIALOG_WRAP_LENGTH))
        self.bind("<Escape>", lambda event: self.destroy())

    def add_buttons(self, row: int, confirm_text: str, on_confirm: Callable[[], None], cancel_text: str | None = "Cancel") -> None:
        """Adds the error line and, below it, the buttons. Enter presses the focused button, adds a line in a text box, and confirms elsewhere."""

        self._error_label.grid(row=row, column=0, columnspan=2, sticky="w", pady=(self.gap, 0))
        buttons = ttk.Frame(self.body)
        buttons.grid(row=row + 1, column=0, columnspan=2, sticky="e", pady=(self.gap, 0))
        ttk.Button(buttons, text=confirm_text, command=on_confirm, default="active").pack(side="left")
        if cancel_text is not None:
            ttk.Button(buttons, text=cancel_text, command=self.destroy).pack(side="left", padx=(self.gap, 0))

        self.bind("<Return>", partial(self._on_return, on_confirm))

    def show_error(self, message: str, widget: tk.Widget) -> None:
        self._error_label.configure(text=message)
        widget.focus_set()
        if isinstance(widget, ttk.Entry):
            widget.select_range(0, "end")

    def run(self, focus_widget: tk.Widget) -> None:
        """Shows the dialog centered over its parent window and waits until it is closed."""

        self.update_idletasks()
        parent = self.master.winfo_toplevel()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        focus_widget.focus_set()
        self.wait_window()

    @staticmethod
    def _on_return(on_confirm: Callable[[], None], event: tk.Event) -> None:
        if isinstance(event.widget, ttk.Button):
            event.widget.invoke()
        elif not isinstance(event.widget, tk.Text):
            on_confirm()


class NameDialog(ModalDialog):
    """Asks for a column name and passes it to submit; when submit raises FieldError or BoardError, the reason is shown and the name asked again."""

    def __init__(self, parent: tk.Misc, title: str, initial_name: str, submit: Callable[[str], None]) -> None:
        super().__init__(parent, title)
        self._submit = submit
        self._accepted = False
        ttk.Label(self.body, text="Name").grid(row=0, column=0, sticky="w", padx=(0, self.gap))
        self._entry = ttk.Entry(self.body, width=config.NAME_ENTRY_WIDTH)
        self._entry.insert(0, initial_name)
        self._entry.select_range(0, "end")
        self._entry.grid(row=0, column=1, sticky="ew")
        self.add_buttons(1, "Save", self._confirm)

    def show(self) -> bool:
        """Runs the dialog and tells whether a name was accepted."""

        self.run(self._entry)
        return self._accepted

    def _confirm(self) -> None:
        try:
            self._submit(self._entry.get())
        except (FieldError, BoardError) as error:
            self.show_error(str(error), self._entry)
            return

        self._accepted = True
        self.destroy()


class MoveTasksDialog(ModalDialog):
    """Confirms deleting a column that has tasks and asks which column receives them."""

    def __init__(self, parent: tk.Misc, column_name: str, task_count: int, other_columns: list[tuple[int, str]]) -> None:
        super().__init__(parent, "Delete column")
        self._other_columns = other_columns
        self._target_index: int | None = None
        tasks = fields.format_count(task_count, "task", "tasks")
        message = f'Delete the column "{column_name}"? Its {tasks} move to the bottom of this column:'
        ttk.Label(self.body, text=message, wraplength=scaled(self, config.DIALOG_WRAP_LENGTH)).grid(row=0, column=0, columnspan=2, sticky="w")
        self._target_box = ttk.Combobox(self.body, values=[name for _, name in other_columns], state="readonly")
        self._target_box.current(0)
        self._target_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(self.gap, 0))
        self.add_buttons(2, "Delete column", self._confirm)

    def show(self) -> int | None:
        """Runs the dialog and returns the index of the column chosen for the tasks, or None when cancelled."""

        self.run(self._target_box)
        return self._target_index

    def _confirm(self) -> None:
        self._target_index = self._other_columns[self._target_box.current()][0]
        self.destroy()


class ShortcutsDialog(ModalDialog):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, "Keyboard shortcuts")
        row_gap = scaled(self, config.SHORTCUT_ROW_GAP)
        for row, (keys, action) in enumerate(config.SHORTCUT_HELP):
            ttk.Label(self.body, text=keys, font=config.CARD_TITLE_FONT).grid(row=row, column=0, sticky="w", padx=(0, 3 * self.gap), pady=row_gap)
            ttk.Label(self.body, text=action).grid(row=row, column=1, sticky="w", pady=row_gap)

        self.add_buttons(len(config.SHORTCUT_HELP), "Close", self.destroy, cancel_text=None)

    def show(self) -> None:
        self.run(self.body)
