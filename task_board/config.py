"""Every constant of the task board: files, dates, field limits, defaults, layout, colors, fonts, and keys."""

import sys
from pathlib import Path

from task_board.models import DueFilter, Priority

# ----- Files -----
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
BOARD_FILE = DATA_DIR / "board.json"
TEMP_FILE_SUFFIX = ".tmp"
FILE_ENCODING = "utf-8"
JSON_INDENT = 4

# ----- Dates -----
DATE_FORMAT = "%d-%m-%Y"
DATE_PATTERN = r"[0-9]{2}-[0-9]{2}-[0-9]{4}"
DATE_HINT = "DD-MM-YYYY"
DATE_EXAMPLE = "15-12-2021"
LONG_DATE_FORMAT = "%A, %d-%m-%Y"
MIN_YEAR = 2000
MAX_YEAR = 2099
DUE_SOON_DAYS = 7
DATE_CHECK_INTERVAL_MS = 60_000

# ----- Tasks -----
TITLE_MIN_LENGTH = 2
TITLE_MAX_LENGTH = 80
DESCRIPTION_MAX_LENGTH = 1000
DESCRIPTION_PREVIEW_LENGTH = 90
DESCRIPTION_PREVIEW_ELLIPSIS = " …"
TAG_MAX_LENGTH = 20
TAG_PATTERN = rf"[\w-]{{1,{TAG_MAX_LENGTH}}}"
TAG_SEPARATOR_PATTERN = r"[,\s]+"
TAG_PREFIX = "#"
MAX_TAGS_PER_TASK = 5
DEFAULT_PRIORITY = Priority.MEDIUM

# ----- Columns -----
COLUMN_NAME_MAX_LENGTH = 24
MAX_COLUMNS = 8
DEFAULT_COLUMN_NAMES = ("To Do", "In Progress", "Done")

# ----- Window -----
APP_TITLE = "Personal Task Board"
DETAIL_SEPARATOR = "  ·  "
# Lengths in pixels are for a 96 DPI screen; they are scaled to the screen in use.
BASE_DPI = 96
WINDOWS_SYSTEM_DPI_AWARE = 1
WINDOW_WIDTH = 1180
WINDOW_HEIGHT = 740
WINDOW_MIN_WIDTH = 720
WINDOW_MIN_HEIGHT = 460
TOOLBAR_PADDING = 10
STATUS_PADDING = 6
CONTROL_GAP = 8
SEARCH_DELAY_MS = 200
SEARCH_ENTRY_WIDTH = 28
TAG_FILTER_WIDTH = 14

# ----- Board -----
BOARD_PADDING = 12
COLUMN_WIDTH = 296
COLUMN_GAP = 12
COLUMN_PADDING = 8
CARD_GAP = 8
CARD_PADDING = 10
CARD_BORDER_WIDTH = 2
CARD_STRIPE_WIDTH = 5
CARD_LINE_GAP = 2
# Text width inside a card, leaving room for the column's scrollbar.
CARD_WRAP_LENGTH = 224
SCROLL_STEP = 36
WHEEL_DELTA = 120
DRAG_THRESHOLD = 6
DRAG_SCROLL_MARGIN = 36
DROP_MARKER_HEIGHT = 3
GHOST_OFFSET = 12
GHOST_ALPHA = 0.85
COLUMN_BUTTON_PADDING = 4
COLUMN_MENU_TEXT = "…"
COLUMN_MENU_WIDTH = 3
FINISHED_COLUMN_MARK = "✓"

# ----- Dialogs -----
DIALOG_PADDING = 16
FIELD_GAP = 6
DIALOG_WRAP_LENGTH = 420
TASK_FIELD_WIDTH = 48
DATE_ENTRY_WIDTH = 12
NAME_ENTRY_WIDTH = 30
DESCRIPTION_LINES = 6
TEXT_PADDING = 4
# One pixel at any scaling, like the borders of the other fields.
FIELD_BORDER_WIDTH = 1
SHORTCUT_ROW_GAP = 2
ARCHIVE_ROWS = 12
TREE_ROW_HEIGHT = 24
# Identifier, heading, and width of each column in the archive list.
ARCHIVE_COLUMNS = (
    ("id", "ID", 56),
    ("title", "Title", 300),
    ("priority", "Priority", 80),
    ("tags", "Tags", 160),
    ("finished", "Finished", 96),
    ("archived", "Archived", 96),
)

# ----- Filters -----
ANY_PRIORITY_LABEL = "Any priority"
ANY_TAG_LABEL = "Any tag"
DUE_FILTER_LABELS = {
    DueFilter.ANY: "Any due date",
    DueFilter.OVERDUE: "Overdue",
    DueFilter.DUE_TODAY: "Due today",
    DueFilter.DUE_SOON: f"Due within {DUE_SOON_DAYS} days",
}

# ----- Colors -----
WINDOW_BACKGROUND = "#F5F7FA"
BOARD_BACKGROUND = "#E8ECF1"
COLUMN_BACKGROUND = "#DCE2E9"
BUTTON_HOVER_BACKGROUND = "#CBD3DD"
BUTTON_PRESSED_BACKGROUND = "#BAC4D0"
CARD_BACKGROUND = "#FFFFFF"
FIELD_BORDER_COLOR = "#9E9A91"
TEXT_COLOR = "#1F2933"
MUTED_TEXT_COLOR = "#5F6B7A"
FINISHED_TEXT_COLOR = "#7B8794"
ACCENT_COLOR = "#2F6FDE"
TAG_COLOR = "#2A5DB0"
OVERDUE_COLOR = "#C62828"
DUE_TODAY_COLOR = "#B45309"
ERROR_COLOR = "#C62828"
PRIORITY_COLORS = {
    Priority.LOW: "#5B9BD5",
    Priority.MEDIUM: "#E3A21A",
    Priority.HIGH: "#D64545",
}

# ----- Fonts -----
FONT_FAMILY = "Segoe UI"
BODY_FONT = (FONT_FAMILY, 10)
SMALL_FONT = (FONT_FAMILY, 9)
CARD_TITLE_FONT = (FONT_FAMILY, 10, "bold")
HEADER_FONT = (FONT_FAMILY, 11, "bold")

# ----- Keys -----
NEW_TASK_KEYS = ("<Control-n>", "<Control-N>")
SEARCH_KEYS = ("<Control-f>", "<Control-F>")
QUIT_KEYS = ("<Control-q>", "<Control-Q>")
CLEAR_FILTERS_KEY = "<Escape>"
EDIT_KEY = "<Return>"
DELETE_KEY = "<Delete>"
SAVE_DIALOG_KEY = "<Control-Return>"
# Column and row steps for the keys that move the selection, and for the keys that move the selected task.
SELECT_KEYS = {"<Left>": (-1, 0), "<Right>": (1, 0), "<Up>": (0, -1), "<Down>": (0, 1)}
MOVE_KEYS = {"<Control-Left>": (-1, 0), "<Control-Right>": (1, 0), "<Control-Up>": (0, -1), "<Control-Down>": (0, 1)}
CONTEXT_MENU_EVENT = "<Button-2>" if sys.platform == "darwin" else "<Button-3>"
SHORTCUT_HELP = (
    ("Ctrl+N", "Add a task to the first column"),
    ("Ctrl+F", "Search"),
    ("Esc", "Clear the search and filters"),
    ("Arrow keys", "Select another card"),
    ("Enter", "Edit the selected task"),
    ("Ctrl+Left, Ctrl+Right", "Move the selected task to the column on that side"),
    ("Ctrl+Up, Ctrl+Down", "Move the selected task up or down its column"),
    ("Delete", "Delete the selected task"),
    ("Ctrl+Enter", "Save the task being edited"),
    ("Ctrl+Q", "Exit"),
)
