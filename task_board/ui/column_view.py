"""One column of the board: its header, its cards, and a button to add a task."""

import tkinter as tk
from collections.abc import Callable
from datetime import date
from tkinter import ttk

from task_board import config
from task_board.models import Column, Task
from task_board.ui.card import TaskCard
from task_board.ui.scrolling import ScrollableFrame
from task_board.ui.theme import scaled


class ColumnView(tk.Frame):
    """
        A column of cards under a header with the column's name and task count.
        The header's menu button, a double-click on the name, and the add button call the callbacks given.
    """

    def __init__(self, parent: tk.Misc, on_add_task: Callable[[], None], on_rename: Callable[[], None], on_menu: Callable[[int, int], None]) -> None:
        super().__init__(parent, background=config.COLUMN_BACKGROUND, width=scaled(parent, config.COLUMN_WIDTH))

        # The column keeps its set width whatever its cards ask for.
        self.pack_propagate(False)
        self.cards: list[TaskCard] = []
        padding = scaled(self, config.COLUMN_PADDING)

        self._header = tk.Frame(self, background=config.COLUMN_BACKGROUND)
        self._header.pack(fill="x", padx=padding, pady=(padding, padding // 2))
        self._name_label = tk.Label(self._header, font=config.HEADER_FONT, foreground=config.TEXT_COLOR, background=config.COLUMN_BACKGROUND)
        self._name_label.pack(side="left")
        self._name_label.bind("<Double-Button-1>", lambda event: on_rename())
        self._count_label = tk.Label(self._header, font=config.SMALL_FONT, foreground=config.MUTED_TEXT_COLOR, background=config.COLUMN_BACKGROUND)
        self._count_label.pack(side="left", padx=(padding, 0))
        menu_button = ttk.Button(self._header, text=config.COLUMN_MENU_TEXT, style="Column.TButton", width=config.COLUMN_MENU_WIDTH, takefocus=False)
        menu_button.configure(command=lambda: on_menu(menu_button.winfo_rootx(), menu_button.winfo_rooty() + menu_button.winfo_height()))
        menu_button.pack(side="right")

        add_button = ttk.Button(self, text="+ Add a task", style="Column.TButton", takefocus=False, command=on_add_task)
        add_button.pack(side="bottom", fill="x", padx=padding, pady=(padding // 2, padding))
        self.cards_area = ScrollableFrame(self, tk.VERTICAL, config.COLUMN_BACKGROUND)
        self.cards_area.pack(fill="both", expand=True, padx=(padding, 0))
        self._empty_label = tk.Label(
            self.cards_area.content, font=config.SMALL_FONT, foreground=config.MUTED_TEXT_COLOR, background=config.COLUMN_BACKGROUND
        )

        self._drop_marker = tk.Frame(self.cards_area.content, background=config.ACCENT_COLOR, height=scaled(self, config.DROP_MARKER_HEIGHT))

    def background_widgets(self) -> list[tk.Widget]:
        """Returns the parts of the column outside its cards and buttons, where a click clears the selection."""

        return [self, self._header, self._name_label, self._count_label, self.cards_area.canvas, self.cards_area.content, self._empty_label]

    def show(self, column: Column, tasks: list[Task], today: date, is_finished_column: bool, is_filtered: bool) -> None:
        """Shows the column's name and task count, and a card for each of the given tasks: those of its tasks that pass the filter."""

        self._name_label.configure(text=f"{column.name} {config.FINISHED_COLUMN_MARK}" if is_finished_column else column.name)
        total = len(column.tasks)
        self._count_label.configure(text=f"{len(tasks)} of {total}" if is_filtered else str(total))
        for card in self.cards:
            card.destroy()

        padding = scaled(self, config.COLUMN_PADDING)
        gap = scaled(self, config.CARD_GAP)
        self.cards = [TaskCard(self.cards_area.content, task, today) for task in tasks]
        for card in self.cards:
            card.pack(fill="x", padx=(0, padding), pady=(0, gap))

        if self.cards:
            self._empty_label.pack_forget()
        else:
            self._empty_label.configure(text="No matching tasks" if is_filtered else "No tasks")
            self._empty_label.pack(pady=padding)

    def contains_x(self, x_root: int) -> bool:
        left = self.winfo_rootx()
        return left <= x_root < left + self.winfo_width()

    def task_before(self, y_root: int) -> int | None:
        """Returns the ID of the first card whose middle is below the pointer, or None when the pointer is past every card."""

        for card in self.cards:
            if y_root < card.winfo_rooty() + card.winfo_height() / 2:
                return card.task_id

        return None

    def show_drop_marker(self, before_task_id: int | None) -> None:
        """Draws a line in the gap where a dragged card would land: above the given card, or below the last one."""

        gap = scaled(self, config.CARD_GAP)
        if before_task_id is not None:
            card = next(card for card in self.cards if card.task_id == before_task_id)
            y = card.winfo_y() - gap / 2
        elif self.cards:
            y = self.cards[-1].winfo_y() + self.cards[-1].winfo_height() + gap / 2
        else:
            y = 0

        height = scaled(self, config.DROP_MARKER_HEIGHT)
        self._drop_marker.place(x=0, y=max(0, y - height / 2), relwidth=1, width=-scaled(self, config.COLUMN_PADDING))
        self._drop_marker.lift()

    def hide_drop_marker(self) -> None:
        self._drop_marker.place_forget()

    def scroll_near_edge(self, y_root: int) -> None:
        """Scrolls the cards while the pointer is near their top or bottom edge, so a drag can reach cards out of view."""

        canvas = self.cards_area.canvas
        top = canvas.winfo_rooty()
        margin = scaled(self, config.DRAG_SCROLL_MARGIN)
        if y_root < top + margin:
            self.cards_area.scroll(-1)
        elif y_root > top + canvas.winfo_height() - margin:
            self.cards_area.scroll(1)
