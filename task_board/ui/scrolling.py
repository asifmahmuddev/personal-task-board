"""A frame that scrolls its content along one axis, and mouse-wheel scrolling for every such frame."""

import tkinter as tk
from tkinter import ttk

from task_board import config
from task_board.ui.theme import scaled


class ScrollableFrame(tk.Frame):
    """
        A frame whose content scrolls along one axis and stretches to fill the other.
        Widgets go in content, and the scrollbar shows only while they do not fit.
    """

    def __init__(self, parent: tk.Misc, orient: str, background: str) -> None:
        super().__init__(parent, background=background)
        self.orient = orient
        step = scaled(self, config.SCROLL_STEP)
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0, borderwidth=0, xscrollincrement=step, yscrollincrement=step)
        self.content = tk.Frame(self.canvas, background=background)
        self._window_id = self.canvas.create_window(0, 0, window=self.content, anchor="nw")
        self._scrollbar = ttk.Scrollbar(self, orient=orient, command=self._view)
        if self.is_vertical:
            self.canvas.configure(yscrollcommand=self._scrollbar.set)
        else:
            self.canvas.configure(xscrollcommand=self._scrollbar.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.content.bind("<Configure>", lambda event: self._update())
        self.canvas.bind("<Configure>", self._on_canvas_resize)

    @property
    def is_vertical(self) -> bool:
        return self.orient == tk.VERTICAL

    def overflows(self) -> bool:
        if self.is_vertical:
            return self.content.winfo_reqheight() > self.canvas.winfo_height()

        return self.content.winfo_reqwidth() > self.canvas.winfo_width()

    def scroll(self, units: int) -> None:
        if self.overflows():
            self._view("scroll", units, "units")

    def reveal(self, widget: tk.Widget) -> None:
        """Scrolls just far enough to show a widget placed directly in content."""

        if self.is_vertical:
            start, length = widget.winfo_y(), widget.winfo_height()
            view_start, view_length, total = self.canvas.canvasy(0), self.canvas.winfo_height(), self.content.winfo_height()
        else:
            start, length = widget.winfo_x(), widget.winfo_width()
            view_start, view_length, total = self.canvas.canvasx(0), self.canvas.winfo_width(), self.content.winfo_width()

        if total <= 0:
            return
        if start < view_start:
            self._view("moveto", start / total)
        elif start + length > view_start + view_length:
            self._view("moveto", (start + length - view_length) / total)

    def _view(self, *args: object) -> None:
        if self.is_vertical:
            self.canvas.yview(*args)
        else:
            self.canvas.xview(*args)

    def _on_canvas_resize(self, event: tk.Event) -> None:
        if self.is_vertical:
            self.canvas.itemconfigure(self._window_id, width=event.width)
        else:
            self.canvas.itemconfigure(self._window_id, height=event.height)

        self._update()

    def _update(self) -> None:
        self.canvas.configure(scrollregion=(0, 0, self.content.winfo_reqwidth(), self.content.winfo_reqheight()))
        if not self.overflows():
            self._scrollbar.grid_remove()
            self._view("moveto", 0)
        elif self.is_vertical:
            self._scrollbar.grid(row=0, column=1, sticky="ns")
        else:
            self._scrollbar.grid(row=1, column=0, sticky="ew")


def install_wheel_scrolling(root: tk.Tk) -> None:
    """Scrolls the frame under the pointer with the mouse wheel, or with Shift held, the nearest frame that scrolls sideways."""

    def on_wheel(event: tk.Event, orient: str) -> None:
        frame = _scrollable_frame_at(root, event.x_root, event.y_root, orient)
        if frame is None:
            return

        # Linux reports wheel turns as buttons 4 and 5; Windows and macOS report a signed delta.
        if event.num in (4, 5):
            frame.scroll(-1 if event.num == 4 else 1)
        else:
            steps = max(1, abs(event.delta) // config.WHEEL_DELTA)
            frame.scroll(-steps if event.delta > 0 else steps)

    for sequence, orient in (
        ("<MouseWheel>", tk.VERTICAL), ("<Button-4>", tk.VERTICAL), ("<Button-5>", tk.VERTICAL),
        ("<Shift-MouseWheel>", tk.HORIZONTAL), ("<Shift-Button-4>", tk.HORIZONTAL), ("<Shift-Button-5>", tk.HORIZONTAL)
    ):
        root.bind_all(sequence, lambda event, orient=orient: on_wheel(event, orient))


def _scrollable_frame_at(root: tk.Tk, x_root: int, y_root: int, orient: str) -> ScrollableFrame | None:
    try:
        widget = root.winfo_containing(x_root, y_root)
    except KeyError:
        # The pointer is over a widget that Tk made itself, such as the list of an open combobox.
        return None

    while widget is not None:
        if isinstance(widget, ScrollableFrame) and widget.orient == orient and widget.overflows():
            return widget

        widget = widget.master

    return None
