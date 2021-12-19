"""The search box and filters above the board."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from task_board import config
from task_board.models import DueFilter, Priority, TaskFilter
from task_board.ui.theme import scaled

_DUE_FILTERS_BY_LABEL = {label: due_filter for due_filter, label in config.DUE_FILTER_LABELS.items()}


class FilterBar(ttk.Frame):
    """A search box and drop-down filters. on_change is called whenever they change, a moment after typing stops."""

    def __init__(self, parent: tk.Misc, on_change: Callable[[], None]) -> None:
        super().__init__(parent, padding=scaled(parent, config.TOOLBAR_PADDING))
        self._on_change = on_change
        self._pending_change: str | None = None
        self._gap = scaled(self, config.CONTROL_GAP)
        self._search_text = tk.StringVar()
        self._priority = tk.StringVar(value=config.ANY_PRIORITY_LABEL)
        self._tag = tk.StringVar(value=config.ANY_TAG_LABEL)
        self._due = tk.StringVar(value=config.DUE_FILTER_LABELS[DueFilter.ANY])

        ttk.Label(self, text="Search").pack(side="left")
        self._search_entry = ttk.Entry(self, textvariable=self._search_text, width=config.SEARCH_ENTRY_WIDTH)
        self._search_entry.pack(side="left", padx=(self._gap, 2 * self._gap))
        self._search_text.trace_add("write", lambda *args: self._schedule_change())
        priority_labels = [config.ANY_PRIORITY_LABEL, *(priority.value for priority in Priority)]
        self._add_filter(self._priority, priority_labels, max(map(len, priority_labels)))
        self._tag_box = self._add_filter(self._tag, [config.ANY_TAG_LABEL], config.TAG_FILTER_WIDTH)
        due_labels = list(config.DUE_FILTER_LABELS.values())
        self._add_filter(self._due, due_labels, max(map(len, due_labels)))
        ttk.Button(self, text="Clear", command=self.clear).pack(side="left")

    @property
    def task_filter(self) -> TaskFilter:
        priority = self._priority.get()
        tag = self._tag.get()
        return TaskFilter(
            text=self._search_text.get().strip(),
            priority=None if priority == config.ANY_PRIORITY_LABEL else Priority(priority),
            tag=None if tag == config.ANY_TAG_LABEL else tag,
            due=_DUE_FILTERS_BY_LABEL[self._due.get()],
        )

    def set_tags(self, tags: list[str]) -> None:
        """Offers the given tags in the tag filter, which goes back to any tag when its tag is no longer in use."""

        self._tag_box.configure(values=[config.ANY_TAG_LABEL, *tags])
        if self._tag.get() not in tags:
            self._tag.set(config.ANY_TAG_LABEL)

    def clear(self) -> None:
        self._search_text.set("")
        self._priority.set(config.ANY_PRIORITY_LABEL)
        self._tag.set(config.ANY_TAG_LABEL)
        self._due.set(config.DUE_FILTER_LABELS[DueFilter.ANY])
        self._report_change()

    def focus_search(self) -> None:
        self._search_entry.focus_set()
        self._search_entry.select_range(0, "end")

    def _add_filter(self, variable: tk.StringVar, values: list[str], width: int) -> ttk.Combobox:
        box = ttk.Combobox(self, textvariable=variable, values=values, state="readonly", width=width)
        box.bind("<<ComboboxSelected>>", lambda event: self._on_select(box))
        box.pack(side="left", padx=(0, self._gap))
        return box

    def _on_select(self, box: ttk.Combobox) -> None:
        box.selection_clear()
        self._report_change()

    def _schedule_change(self) -> None:
        if self._pending_change is not None:
            self.after_cancel(self._pending_change)

        self._pending_change = self.after(config.SEARCH_DELAY_MS, self._report_change)

    def _report_change(self) -> None:
        if self._pending_change is not None:
            self.after_cancel(self._pending_change)
            self._pending_change = None

        self._on_change()
