# Personal Task Board

A desktop task board written in Python 3.10. It runs on the standard library alone, with Tkinter for the window, so there is nothing to install to use it. Each task is a card, and the cards move across columns as the work moves on. You can see at a glance what is overdue, what is due today, and what is finished.

![The main window with the sample board: four tasks to do, three in progress, and four finished](docs/screenshots/main-window.png)

## Features

- **Cards** — each task has a title and a priority, and can have a due date, tags, and a description. Add, edit, and delete them.
- **Columns** — To Do, In Progress, and Done to start with. You can have up to eight; add, rename, reorder, or delete one and move its tasks elsewhere.
- **Drag and drop** — drag a card up or down its column or into another one. The menus and the keyboard do the same.
- **Due dates at a glance** — an overdue card says so in red and a card due today in amber. The status bar counts both.
- **Search and filters** — find cards by text in the title, description, or tags, and filter by priority, tag, and due date.
- **Archive** — put finished tasks away, list them, and restore or delete them.
- **Saved automatically** — every change is written to a plain JSON file you can read and back up.
- **Careful input handling** — every field is checked when a task is saved; the first field at fault is explained and focused.
- **Sharp on any screen** — sizes follow the screen's resolution, so text stays crisp at 125% or 150% scaling on Windows.

## How Tasks Are Tracked

**The last column holds the finished tasks.** A task moved into it is marked finished today, and the mark goes when it moves out. If another column becomes the last one, by moving columns or deleting the last one, the tasks in it are marked finished that day. New columns are added just before the last one, so the column of finished tasks stays where it is.

A task is **overdue** when its due date has passed and it is not finished, and **due today** when its due date is today. The **Due within 7 days** filter covers today and the seven days after it; the number of days is `DUE_SOON_DAYS` in `task_board/config.py`. Finished tasks are never overdue. The window checks once a minute whether the day has changed, so a board left open overnight shows the new day's state.

Only finished tasks are archived. A restored task goes back to the bottom of the last column and keeps the day it was finished.

Task IDs are never reused, even after a deletion.

## Windows

The **main window** has a filter bar at the top, the columns below it, and a status bar at the bottom. Each card has a colored stripe for its priority: blue for low, amber for medium, and red for high. It shows the title, the start of the description, the priority with the due date or the day it was finished, and the tags. A column's header shows how many tasks it holds; while a filter is on, it shows how many of them match, as in `1 of 3`. When there are more columns than fit, the board scrolls sideways.

Searching for `engineering` leaves the cards that mention it in a title or a description:

![The board filtered by the search engineering, with one matching card in each column](docs/screenshots/filtered-board.png)

**Dragging a card** carries its title under the pointer, and a blue line shows where it will land:

![A card being dragged from To Do into In Progress, with a blue line marking where it will land](docs/screenshots/drag-and-drop.png)

**Adding or editing a task.** A blank due date means none. Choosing another column moves the task to the bottom of that column:

![The Edit task dialog with the title, priority, due date, tags, description, and column of a task](docs/screenshots/edit-task.png)

A field that is not accepted is explained under the form and focused, and nothing is saved until every field is right:

![The Edit task dialog explaining that 31-02-2021 is not a real date](docs/screenshots/edit-task-error.png)

**The archive**, most recently archived first:

![The Archive dialog listing six archived tasks with the days they were finished and archived](docs/screenshots/archive.png)

**Deleting a column** that has tasks asks which column receives them; they go to the bottom of it. Deleting a task, or an archived task, asks first.

## Project Structure

```text
personal-task-board/
├── .venv/                      Virtual environment (not tracked)
├── data/                       Board file board.json (created by the application, not tracked)
│   └── board-sample.json       Sample board to copy to board.json
├── docs/screenshots/           Screenshots used in this file
├── task_board/                 The application package
│   ├── ui/                     The windows
│   │   ├── __init__.py
│   │   ├── app.py              The main window, its menus and keys, and main()
│   │   ├── archive_dialog.py   The list of archived tasks
│   │   ├── board_view.py       The columns side by side, selection, drag-and-drop, and arrow keys
│   │   ├── card.py             A task drawn as a card
│   │   ├── column_view.py      One column: its header, its cards, and its add button
│   │   ├── dialogs.py          The modal dialog base, column names, deleting a column, and the shortcuts
│   │   ├── filter_bar.py       The search box and filters
│   │   ├── scrolling.py        Scrolling frames and mouse-wheel scrolling
│   │   ├── task_dialog.py      Adding and editing a task
│   │   └── theme.py            Screen scaling, fonts, and ttk styles
│   ├── __init__.py
│   ├── __main__.py             Entry point for python -m task_board
│   ├── board.py                Tasks, columns, the archive, filtering, and summaries — no I/O
│   ├── config.py               Every constant in one place (files, dates, limits, defaults, layout, colors, fonts, keys)
│   ├── fields.py               Parsing, validation, and formatting of dates, task fields, tags, and column names
│   ├── models.py               Task, Column, TaskFilter, and the other records
│   └── storage.py              Saving and loading the board file
├── tests/                      unittest suite
│   ├── __init__.py
│   ├── test_board.py           Tasks, moves, columns, the archive, filters, and summaries
│   ├── test_fields.py          Field parsing and formatting
│   ├── test_storage.py         Save, load, damaged files, and the sample file
│   └── test_ui.py              The main window and dialogs: drawing, filters, keys, saving, and errors
├── .gitattributes              Line-ending, binary-file, and diff rules for Git
├── .gitignore                  Bytecode, virtual environment, coverage output, save data, editor, and OS files
├── LICENSE                     Apache License 2.0
├── README.md                   This file
└── requirements.txt            Pinned development tools
```

Dependencies flow in one direction. `models` holds plain records and `fields` checks and formats single values. `board` holds the rules and knows nothing of files or windows, and `storage` turns a board into a file and back. `ui` draws the board, passes every change to `board`, and has `storage` save the result.

Lengths in `task_board/config.py` are in pixels on a 96 DPI screen, and the windows scale them to the screen in use. `COLUMN_WIDTH` sets how wide each column is.

## Requirements

- Python 3.10.1 is all the board needs to run; it uses only the standard library. Tkinter is part of the standard library, not a pip package, so it is not in `requirements.txt`. It comes with the python.org installer for Windows; on Linux it may be a separate package, such as `python3-tk`.
- `requirements.txt` is for development only. It lists flake8 and its plugins, which check the code, and coverage, which shows how much of the code the tests run. They are pinned to exact versions that are compatible with each other and with Python 3.10.1. Keep the pip that comes with Python 3.10.1 rather than upgrading it.

## Setup

From the project root, create a virtual environment with Python 3.10.1:

```sh
python -m venv .venv
```

To run the linter and coverage as well, install the development tools into it:

```sh
.venv/Scripts/python -m pip install -r requirements.txt
```

On Linux or macOS the interpreter is `.venv/bin/python` instead of `.venv/Scripts/python`.

## How to Use

Run the board from the project root:

```sh
.venv/Scripts/python -m task_board
```

On Windows, `.venv/Scripts/pythonw -m task_board` starts it without a console window. It keeps the board in the project's `data` folder and creates that folder when it is missing.

| Mouse                          | Action                                                                                  |
|--------------------------------|-----------------------------------------------------------------------------------------|
| Click a card                   | Select it                                                                               |
| Double-click a card            | Edit it                                                                                 |
| Drag a card                    | Move it; a blue line shows where it will land                                           |
| Right-click a card             | Its menu: edit, move to a column, move up or down, archive, delete                      |
| `…` on a column                | The column's menu: add a task, rename, move left or right, archive all, delete          |
| Double-click a column's name   | Rename the column                                                                       |
| `+ Add a task`                 | Add a task to that column                                                               |
| Mouse wheel                    | Scroll the column under the pointer; with Shift, scroll the board sideways              |

| Key                     | Action                                                                   |
|-------------------------|--------------------------------------------------------------------------|
| `Ctrl+N`                | Add a task to the first column                                           |
| `Ctrl+F`                | Search                                                                   |
| `Esc`                   | Clear the search and filters, or cancel a dialog                         |
| Arrow keys              | Select another card                                                      |
| `Enter`                 | Edit the selected task; in a dialog, press the focused button or confirm |
| `Ctrl+Left, Ctrl+Right` | Move the selected task to the column on that side                        |
| `Ctrl+Up, Ctrl+Down`    | Move the selected task up or down its column                             |
| `Delete`                | Delete the selected task                                                 |
| `Ctrl+Enter`            | Save the task being edited, even from the description                    |
| `Ctrl+Q`                | Exit                                                                     |

The arrow keys and `Enter` act on the board once a card or the board has been clicked. The **Task** menu acts on the selected card.

| Field        | Accepts                                                                                                     |
|--------------|-------------------------------------------------------------------------------------------------------------|
| Title        | 2 to 80 characters on one line                                                                              |
| Priority     | Low, Medium, or High; Medium for a new task                                                                 |
| Due date     | A real date as `DD-MM-YYYY` from 2000 to 2099, or blank for none                                            |
| Tags         | Up to 5 words of up to 20 letters, digits, `-` or `_`, separated by commas or spaces                        |
| Description  | Up to 1,000 characters, with line breaks                                                                    |
| Column name  | 1 to 24 characters on one line, unique ignoring case                                                        |
| Columns      | 1 to 8                                                                                                      |

Tags are kept in lowercase, a leading `#` is dropped, and a tag given twice is kept once. A search looks for its text, ignoring case, in titles, descriptions, and tags; `#home` finds the tag `home`.

## Save Data

Everything is stored in `data/board.json` inside the project folder, as UTF-8 with LF line endings. It is rewritten after every change through a temporary file, so quitting at any point is safe. Delete it to start fresh with an empty board and the default columns.

```json
{
    "next_task_id": 3,
    "columns": [
        {
            "name": "To Do",
            "tasks": [
                {
                    "id": 1,
                    "title": "Revise for the MAT101 Differential & Integral Calculus final",
                    "description": "",
                    "priority": "Medium",
                    "due_on": "15-12-2021",
                    "tags": [
                        "mat101",
                        "exam"
                    ],
                    "created_on": "06-12-2021",
                    "completed_on": null,
                    "archived_on": null
                }
            ]
        },
        {
            "name": "Done",
            "tasks": [
                {
                    "id": 2,
                    "title": "Pay this month's rent",
                    "description": "",
                    "priority": "High",
                    "due_on": "08-12-2021",
                    "tags": [],
                    "created_on": "26-11-2021",
                    "completed_on": "06-12-2021",
                    "archived_on": null
                }
            ]
        }
    ],
    "archive": []
}
```

Columns are listed from left to right and tasks from top to bottom. Dates are stored as `DD-MM-YYYY`, and a missing date as `null`. A task in the last column has a `completed_on` date and a task in any other column has none. An archived task has both `completed_on` and `archived_on`. `next_task_id` is the ID the next new task gets, so it is always above every ID in the file.

If the file is damaged, the board names the record and field at fault, then closes without changing the file:

```text
Column 1, task 2, field 'due_on': Enter a real date as DD-MM-YYYY from 2000 to 2099, for example 15-12-2021.
```

Fix the record or move the file away, then start again.

`data/board-sample.json` ships with this repository as sample data: tasks in every column and six in the archive. Copy it to `data/board.json` to start with it loaded:

```sh
cp data/board-sample.json data/board.json
```

Its dates are set around Friday, 10-12-2021, the day the screenshots show. On a later day, its open tasks show as overdue.

## Development

Run the tests and the linter from the project root:

```sh
.venv/Scripts/python -m unittest
.venv/Scripts/python -m flake8 --max-line-length 160 task_board tests
```

`tests/test_ui.py` opens real windows, and briefly shows them for the keyboard tests; without a display, those tests are skipped.

To see how much of the code the tests run, and which lines they miss:

```sh
.venv/Scripts/python -m coverage run --source task_board -m unittest
.venv/Scripts/python -m coverage report --show-missing
```

## License

Licensed under the [Apache License 2.0](LICENSE).
