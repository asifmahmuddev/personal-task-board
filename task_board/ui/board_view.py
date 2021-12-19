"""The board: its columns side by side, with card selection, drag-and-drop, and keyboard control."""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import partial
from typing import Protocol

from task_board import config
from task_board.board import Board, task_matches
from task_board.models import TaskFilter
from task_board.ui.card import TaskCard
from task_board.ui.column_view import ColumnView
from task_board.ui.scrolling import ScrollableFrame
from task_board.ui.theme import scaled


class BoardHandler(Protocol):
    """The actions the board view asks its owner to carry out."""

    def add_task(self, column_index: int) -> None:
        ...

    def edit_task(self, task_id: int) -> None:
        ...

    def delete_task(self, task_id: int) -> None:
        ...

    def move_task(self, task_id: int, column_index: int, before_task_id: int | None) -> None:
        ...

    def shift_task(self, task_id: int, offset: int) -> None:
        ...

    def rename_column(self, column_index: int) -> None:
        ...

    def show_task_menu(self, task_id: int, x_root: int, y_root: int) -> None:
        ...

    def show_column_menu(self, column_index: int, x_root: int, y_root: int) -> None:
        ...


@dataclass
class _Drag:
    """A press on a card, which becomes a drag once the pointer has moved far enough to show the ghost card."""

    task_id: int
    start_x: int
    start_y: int
    ghost: tk.Toplevel | None = None
    target: tuple[int, int | None] | None = None


class BoardView(tk.Frame):
    """
        The board's columns side by side, scrolling sideways when they do not fit.
        It keeps the selected card, moves the selection with the arrow keys, and lets cards be dragged between and within columns.
    """

    def __init__(self, parent: tk.Misc, handler: BoardHandler) -> None:
        super().__init__(parent, background=config.BOARD_BACKGROUND, takefocus=True)
        self.handler = handler
        self.selected_task_id: int | None = None
        self.column_views: list[ColumnView] = []
        self._cards: dict[int, TaskCard] = {}
        self._drag: _Drag | None = None
        self._columns_area = ScrollableFrame(self, tk.HORIZONTAL, config.BOARD_BACKGROUND)
        self._columns_area.pack(fill="both", expand=True)
        self._columns_area.content.rowconfigure(0, weight=1)
        for widget in (self, self._columns_area.canvas, self._columns_area.content):
            widget.bind("<Button-1>", self._on_background_click)

        self._bind_keys()

    def render(self, board: Board, task_filter: TaskFilter, today: date) -> None:
        """Draws the tasks that match the filter, keeping the selection while its card is still shown."""

        self._cancel_drag()
        if len(self.column_views) != len(board.columns):
            self._build_columns(len(board.columns))

        self._cards = {}
        for index, (view, column) in enumerate(zip(self.column_views, board.columns)):
            tasks = [task for task in column.tasks if task_matches(task, task_filter, today)]
            view.show(column, tasks, today, index == board.finished_column_index, task_filter.is_active)
            for card in view.cards:
                self._bind_card(card)
                self._cards[card.task_id] = card

        self.select(self.selected_task_id)

    def select(self, task_id: int | None) -> None:
        """Selects the card of a task and scrolls it into view, or selects nothing when the task's card is not shown."""

        previous = self._cards.get(self.selected_task_id)
        if previous is not None:
            previous.set_selected(False)

        card = self._cards.get(task_id)
        self.selected_task_id = None if card is None else task_id
        if card is not None:
            card.set_selected(True)
            self.after_idle(self._reveal, card)

    def _build_columns(self, count: int) -> None:
        for view in self.column_views:
            view.destroy()

        padding = scaled(self, config.BOARD_PADDING)
        gap = scaled(self, config.COLUMN_GAP)
        self.column_views = []
        for index in range(count):
            view = ColumnView(
                self._columns_area.content, on_add_task=partial(self.handler.add_task, index),
                on_rename=partial(self.handler.rename_column, index), on_menu=partial(self.handler.show_column_menu, index)
            )

            left = padding if index == 0 else gap
            right = padding if index == count - 1 else 0
            view.grid(row=0, column=index, sticky="ns", padx=(left, right), pady=padding)
            for widget in view.background_widgets():
                widget.bind("<Button-1>", self._on_background_click)

            self.column_views.append(view)

    def _bind_card(self, card: TaskCard) -> None:
        for part in card.parts:
            part.bind("<ButtonPress-1>", partial(self._on_press, card.task_id))
            part.bind("<B1-Motion>", self._on_drag)
            part.bind("<ButtonRelease-1>", self._on_release)
            part.bind("<Double-Button-1>", partial(self._on_double_click, card.task_id))
            part.bind(config.CONTEXT_MENU_EVENT, partial(self._on_context_menu, card.task_id))

    def _reveal(self, card: TaskCard) -> None:
        if not card.winfo_exists():
            return

        self.update_idletasks()
        for view in self.column_views:
            if card in view.cards:
                view.cards_area.reveal(card)
                self._columns_area.reveal(view)
                return

    def _on_background_click(self, event: tk.Event) -> None:
        self.focus_set()
        self.select(None)

    def _on_press(self, task_id: int, event: tk.Event) -> None:
        self.focus_set()
        self.select(task_id)
        self._drag = _Drag(task_id, event.x_root, event.y_root)

    def _on_double_click(self, task_id: int, event: tk.Event) -> None:
        self._cancel_drag()
        self.handler.edit_task(task_id)

    def _on_context_menu(self, task_id: int, event: tk.Event) -> None:
        self.focus_set()
        self.select(task_id)
        self.handler.show_task_menu(task_id, event.x_root, event.y_root)

    def _on_drag(self, event: tk.Event) -> None:
        drag = self._drag
        if drag is None:
            return
        if drag.ghost is None:
            moved = max(abs(event.x_root - drag.start_x), abs(event.y_root - drag.start_y))
            if moved < scaled(self, config.DRAG_THRESHOLD):
                return

            drag.ghost = self._create_ghost(drag.task_id)

        offset = scaled(self, config.GHOST_OFFSET)
        drag.ghost.geometry(f"+{event.x_root + offset}+{event.y_root + offset}")
        drag.target = self._drop_target(event.x_root, event.y_root)

    def _on_release(self, event: tk.Event) -> None:
        drag = self._drag
        self._cancel_drag()
        if drag is not None and drag.ghost is not None and drag.target is not None:
            column_index, before_task_id = drag.target
            self.handler.move_task(drag.task_id, column_index, before_task_id)

    def _drop_target(self, x_root: int, y_root: int) -> tuple[int, int | None] | None:
        """
            Returns the column under the pointer and the card the dragged one would land above, and marks that spot.
            Near an edge of the board or of a column, it also scrolls toward the cards out of view.
        """

        for view in self.column_views:
            view.hide_drop_marker()

        left = self.winfo_rootx()
        if not left <= x_root < left + self.winfo_width():
            return None

        margin = scaled(self, config.DRAG_SCROLL_MARGIN)
        if x_root < left + margin:
            self._columns_area.scroll(-1)
        elif x_root > left + self.winfo_width() - margin:
            self._columns_area.scroll(1)

        for index, view in enumerate(self.column_views):
            if view.contains_x(x_root):
                view.scroll_near_edge(y_root)
                before_task_id = view.task_before(y_root)
                view.show_drop_marker(before_task_id)
                return index, before_task_id

        return None

    def _create_ghost(self, task_id: int) -> tk.Toplevel:
        """Makes a small borderless window with the dragged card's title, which follows the pointer."""

        ghost = tk.Toplevel(self)
        ghost.overrideredirect(True)
        ghost.attributes("-alpha", config.GHOST_ALPHA)
        ghost.attributes("-topmost", True)
        padding = scaled(self, config.CARD_PADDING)
        label = tk.Label(
            ghost, text=self._cards[task_id].task_title, font=config.CARD_TITLE_FONT, foreground=config.TEXT_COLOR,
            background=config.CARD_BACKGROUND, padx=padding, pady=padding, justify="left",
            wraplength=scaled(self, config.CARD_WRAP_LENGTH), highlightthickness=scaled(self, config.CARD_BORDER_WIDTH),
            highlightbackground=config.ACCENT_COLOR
        )

        label.pack()
        return ghost

    def _cancel_drag(self) -> None:
        if self._drag is not None and self._drag.ghost is not None:
            self._drag.ghost.destroy()

        self._drag = None
        for view in self.column_views:
            view.hide_drop_marker()

    def _bind_keys(self) -> None:
        for sequence, (column_step, row_step) in config.SELECT_KEYS.items():
            self.bind(sequence, partial(self._on_select_key, column_step, row_step))
        for sequence, (column_step, row_step) in config.MOVE_KEYS.items():
            self.bind(sequence, partial(self._on_move_key, column_step, row_step))

        self.bind(config.EDIT_KEY, lambda event: self._for_selection(self.handler.edit_task))
        self.bind(config.DELETE_KEY, lambda event: self._for_selection(self.handler.delete_task))

    def _for_selection(self, action: Callable[[int], None]) -> None:
        if self.selected_task_id is not None:
            action(self.selected_task_id)

    def _selected_position(self) -> tuple[int, int] | None:
        """Returns the column index of the selected card and its row among the cards shown."""

        for column_index, view in enumerate(self.column_views):
            for row, card in enumerate(view.cards):
                if card.task_id == self.selected_task_id:
                    return column_index, row

        return None

    def _on_select_key(self, column_step: int, row_step: int, event: tk.Event) -> str:
        """Selects the next card in the key's direction, or the first card shown when none is selected."""

        position = self._selected_position()
        if position is None:
            first = next((view.cards[0] for view in self.column_views if view.cards), None)
            if first is not None:
                self.select(first.task_id)

            return "break"

        column_index, row = position
        if row_step:
            cards = self.column_views[column_index].cards
            self.select(cards[min(max(row + row_step, 0), len(cards) - 1)].task_id)
            return "break"

        # Sideways, empty columns are skipped, and the row is kept as far as the next column's cards reach.
        column_index += column_step
        while 0 <= column_index < len(self.column_views) and not self.column_views[column_index].cards:
            column_index += column_step

        if 0 <= column_index < len(self.column_views):
            cards = self.column_views[column_index].cards
            self.select(cards[min(row, len(cards) - 1)].task_id)

        return "break"

    def _on_move_key(self, column_step: int, row_step: int, event: tk.Event) -> str:
        position = self._selected_position()
        if position is None or self.selected_task_id is None:
            return "break"
        if row_step:
            self.handler.shift_task(self.selected_task_id, row_step)
        elif 0 <= position[0] + column_step < len(self.column_views):
            self.handler.move_task(self.selected_task_id, position[0] + column_step, None)

        return "break"
