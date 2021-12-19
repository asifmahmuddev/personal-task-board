import tempfile
import tkinter as tk
import unittest
from datetime import date, timedelta
from pathlib import Path
from tkinter import ttk
from unittest import mock

from task_board.board import Board
from task_board.models import Priority, Task, TaskDetails, TaskFilter
from task_board.storage import load_board
from task_board.ui.app import TaskBoardApp
from task_board.ui.archive_dialog import ArchiveDialog
from task_board.ui.dialogs import NameDialog
from task_board.ui.task_dialog import TaskDialog
from task_board.ui.theme import apply_theme

TODAY = date(2021, 12, 10)


class FixedDate(date):
    @classmethod
    def today(cls) -> date:
        return TODAY


def find_widgets(parent: tk.Misc, kind: type) -> list[tk.Misc]:
    """Returns every widget of the given kind inside parent, in the order they were made."""

    found: list[tk.Misc] = []
    for child in parent.winfo_children():
        if isinstance(child, kind):
            found.append(child)

        found.extend(find_widgets(child, kind))

    return found


class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"No display: {error}")

        self.root.withdraw()
        self.addCleanup(self.close_window)
        clock = mock.patch("task_board.ui.app.date", FixedDate)
        clock.start()
        self.addCleanup(clock.stop)
        apply_theme(self.root)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "board.json"
        self.board = Board.create_default()
        self.first = self.board.add_task(0, TaskDetails("Write the report", Priority.HIGH, tags=("work",)), TODAY).id
        self.second = self.board.add_task(0, TaskDetails("Buy milk", Priority.LOW, tags=("home",)), TODAY).id
        self.finished = self.board.add_task(2, TaskDetails("Pay rent", Priority.MEDIUM), TODAY).id
        self.app = TaskBoardApp(self.root, self.board, self.path)
        self.view = self.app.board_view

    def close_window(self) -> None:
        # Pending idle callbacks would otherwise run against a destroyed window.
        self.root.update_idletasks()
        self.root.destroy()

    def shown_ids(self) -> list[list[int]]:
        return [[card.task_id for card in column_view.cards] for column_view in self.view.column_views]

    def press(self, sequence: str, widget: tk.Misc | None = None) -> None:
        """Sends a key press to a widget, the board when none is given."""

        target = self.view if widget is None else widget

        # Tk delivers key events only to the focused widget of a window on screen.
        self.root.deiconify()
        target.winfo_toplevel().deiconify()
        target.focus_force()
        self.root.update()
        target.event_generate(sequence, when="now")

    def test_draws_a_card_for_each_task(self) -> None:
        self.assertEqual(self.shown_ids(), [[self.first, self.second], [], [self.finished]])
        self.assertFalse(self.path.exists())

    def test_cards_show_the_description_and_where_the_task_stands(self) -> None:
        due_dates = (TODAY - timedelta(days=1), TODAY, TODAY + timedelta(days=3))
        for title, due_on in zip(("Overdue task", "Task due today", "Later task"), due_dates):
            self.board.add_task(1, TaskDetails(title, Priority.LOW, "Short note", due_on), TODAY)

        self.app.render()
        lines = [[label.cget("text") for label in find_widgets(card, tk.Label)] for card in self.view.column_views[1].cards]
        self.assertEqual([card_lines[1] for card_lines in lines], ["Short note"] * 3)
        self.assertEqual(
            [card_lines[2] for card_lines in lines],
            ["Low priority  ·  Overdue, due 09-12-2021", "Low priority  ·  Due today", "Low priority  ·  Due 13-12-2021"]
        )

    def test_filter_hides_cards_that_do_not_match(self) -> None:
        self.view.render(self.board, TaskFilter(text="milk"), TODAY)
        self.assertEqual(self.shown_ids(), [[self.second], [], []])
        self.view.render(self.board, TaskFilter(priority=Priority.HIGH), TODAY)
        self.assertEqual(self.shown_ids(), [[self.first], [], []])

    def test_selection_is_cleared_when_its_card_is_hidden(self) -> None:
        self.view.select(self.first)
        self.view.render(self.board, TaskFilter(text="milk"), TODAY)
        self.assertIsNone(self.view.selected_task_id)

    def test_move_is_saved_and_drawn(self) -> None:
        self.app.move_task(self.first, 1, None)
        self.assertEqual(self.shown_ids(), [[self.second], [self.first], [self.finished]])
        self.assertEqual(load_board(self.path), self.board)

    def test_arrow_keys_select_and_control_arrows_move(self) -> None:
        self.view.select(self.first)
        self.press("<Down>")
        self.assertEqual(self.view.selected_task_id, self.second)
        self.press("<Right>")
        self.assertEqual(self.view.selected_task_id, self.finished)
        self.press("<Control-Left>")
        self.assertEqual(self.shown_ids(), [[self.first, self.second], [self.finished], []])
        self.assertIsNone(self.board.get_task(self.finished).completed_on)
        self.assertEqual(self.view.selected_task_id, self.finished)

    def test_control_up_moves_within_the_column(self) -> None:
        self.view.select(self.second)
        self.press("<Control-Up>")
        self.assertEqual(self.shown_ids()[0], [self.second, self.first])

    def test_delete_asks_first(self) -> None:
        with mock.patch("task_board.ui.app.messagebox.askyesno", return_value=False):
            self.app.delete_task(self.first)

        self.assertEqual(self.shown_ids()[0], [self.first, self.second])
        with mock.patch("task_board.ui.app.messagebox.askyesno", return_value=True):
            self.app.delete_task(self.first)

        self.assertEqual(self.shown_ids()[0], [self.second])
        self.assertEqual(load_board(self.path), self.board)

    def test_archive_finished_tasks(self) -> None:
        self.app.archive_finished_tasks()
        self.assertEqual([task.id for task in self.board.archive], [self.finished])
        self.assertEqual(self.shown_ids()[2], [])

    def test_archive_dialog_lists_the_newest_first_and_restores_or_deletes(self) -> None:
        older = self.board.add_task(2, TaskDetails("Old bill", Priority.LOW), TODAY).id
        self.board.archive_task(older, TODAY - timedelta(days=1))
        self.app.archive_task(self.finished)
        dialog = ArchiveDialog(self.root, self.board, on_restore=self.app.restore_task, on_delete=self.app.delete_archived_task)
        tree = find_widgets(dialog, ttk.Treeview)[0]
        buttons = {button.cget("text"): button for button in find_widgets(dialog, ttk.Button)}
        self.assertEqual(tree.get_children(), (str(self.finished), str(older)))

        buttons["Restore"].invoke()
        self.assertEqual(tree.get_children(), (str(older),))
        self.assertEqual(self.shown_ids()[2], [self.finished])

        with mock.patch("task_board.ui.archive_dialog.messagebox.askyesno", return_value=True):
            buttons["Delete…"].invoke()

        self.assertEqual(tree.get_children(), ())
        self.assertEqual(load_board(self.path), self.board)

    def test_broken_rule_is_shown_and_nothing_is_saved(self) -> None:
        with mock.patch("task_board.ui.app.messagebox.showerror") as show_error:
            self.app.archive_task(self.first)

        show_error.assert_called_once()
        self.assertIn("Only finished tasks", show_error.call_args.args[1])
        self.assertFalse(self.path.exists())

    def test_save_failure_is_reported(self) -> None:
        self.path.mkdir()
        with mock.patch("task_board.ui.app.messagebox.showerror") as show_error:
            self.app.move_task(self.first, 1, None)

        show_error.assert_called_once()
        self.assertIn("could not be saved", show_error.call_args.args[1])
        self.assertEqual(self.shown_ids()[1], [self.first])

    def test_enter_confirms_a_dialog_or_presses_its_focused_button(self) -> None:
        names: list[str] = []
        dialog = NameDialog(self.root, "Rename column", "To Do", names.append)
        cancel = next(button for button in find_widgets(dialog, ttk.Button) if button.cget("text") == "Cancel")
        self.press("<Return>", cancel)
        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(names, [])

        dialog = NameDialog(self.root, "Rename column", "To Do", names.append)
        self.press("<Return>", find_widgets(dialog, ttk.Entry)[0])
        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(names, ["To Do"])

    def test_control_enter_in_the_description_saves_without_adding_a_line(self) -> None:
        task = Task(99, TaskDetails("x", Priority.LOW, "Notes"), TODAY)
        dialog = TaskDialog(self.root, "Edit task", self.board.column_names(), 0, task)
        description = find_widgets(dialog, tk.Text)[0]
        self.press("<Control-Return>", description)
        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(description.get("1.0", "end-1c"), "Notes")

        dialog = TaskDialog(self.root, "Edit task", self.board.column_names(), 0, self.board.get_task(self.first))
        self.press("<Control-Return>", find_widgets(dialog, tk.Text)[0])
        self.assertFalse(dialog.winfo_exists())

    def test_column_changes_rebuild_the_columns(self) -> None:
        self.board.add_column("Review")
        self.app.render()
        self.assertEqual(len(self.view.column_views), 4)
        self.app.move_column(2, 3)
        self.assertEqual(self.board.column_names(), ["To Do", "In Progress", "Done", "Review"])
        self.assertIsNone(self.board.get_task(self.finished).completed_on)
