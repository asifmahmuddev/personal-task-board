"""The look shared by every window: screen scaling, fonts, and ttk styles."""

import ctypes
import sys
import tkinter as tk
from tkinter import font as tkfont, ttk

from task_board import config


def enable_dpi_awareness() -> None:
    """Asks Windows to draw the app at the screen's real resolution instead of stretching it, so text stays sharp."""

    if sys.platform != "win32":
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(config.WINDOWS_SYSTEM_DPI_AWARE)
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()


def scaled(widget: tk.Misc, pixels: float) -> int:
    """Converts a length in pixels on a 96 DPI screen to pixels on the screen showing the widget."""

    return round(pixels * widget.winfo_fpixels("1i") / config.BASE_DPI)


def apply_theme(root: tk.Tk) -> None:
    family, size = config.BODY_FONT
    for name in ("TkDefaultFont", "TkTextFont"):
        tkfont.nametofont(name).configure(family=family, size=size)

    root.configure(background=config.WINDOW_BACKGROUND)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=config.WINDOW_BACKGROUND, foreground=config.TEXT_COLOR)
    style.configure("Muted.TLabel", foreground=config.MUTED_TEXT_COLOR, font=config.SMALL_FONT)
    style.configure("Error.TLabel", foreground=config.ERROR_COLOR)
    style.configure("Treeview", rowheight=scaled(root, config.TREE_ROW_HEIGHT))

    # Read-only drop-down lists look like the other fields instead of looking disabled.
    style.map(
        "TCombobox", fieldbackground=[("readonly", config.CARD_BACKGROUND)], selectbackground=[("readonly", config.CARD_BACKGROUND)],
        selectforeground=[("readonly", config.TEXT_COLOR)]
    )

    edges = ("background", "bordercolor", "lightcolor", "darkcolor")
    style.configure("Column.TButton", foreground=config.MUTED_TEXT_COLOR, relief="flat", padding=scaled(root, config.COLUMN_BUTTON_PADDING))
    style.configure("Column.TButton", **{edge: config.COLUMN_BACKGROUND for edge in edges})
    states = [("pressed", config.BUTTON_PRESSED_BACKGROUND), ("active", config.BUTTON_HOVER_BACKGROUND)]
    style.map("Column.TButton", **{edge: states for edge in edges})
