import unittest
from datetime import date, timedelta

from task_board import config
from task_board.board import Board, BoardError, task_matches
from task_board.fields import FieldError
from task_board.models import DueFilter, Priority, TaskDetails, TaskFilter

TODAY = date(2021, 12, 10)
TODO, DOING, DONE = 0, 1, 2


def make_details(title: str = "Task", **changes: object) -> TaskDetails:
    return TaskDetails(title, changes.pop("priority", Priority.MEDIUM), **changes)


class BoardTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.board = Board.create_default()

    def add(self, column_index: int = TODO, title: str = "Task", **changes: object) -> int:
        return self.board.add_task(column_index, make_details(title, **changes), TODAY).id

    def titles(self, column_index: int) -> list[str]:
        return [task.details.title for task in self.board.columns[column_index].tasks]


class TaskTest(BoardTestCase):
    def test_default_board_has_the_default_columns(self) -> None:
        self.assertEqual(self.board.column_names(), list(config.DEFAULT_COLUMN_NAMES))

    def test_ids_increase_and_are_never_reused(self) -> None:
        first = self.add()
        self.board.delete_task(first)
        self.assertEqual(self.add(), first + 1)

    def test_task_added_to_last_column_is_finished_today(self) -> None:
        self.assertIsNone(self.board.get_task(self.add(TODO)).completed_on)
        self.assertEqual(self.board.get_task(self.add(DONE)).completed_on, TODAY)

    def test_update_keeps_the_id_and_place(self) -> None:
        self.add(title="First")
        task_id = self.add(title="Second")
        self.board.update_task(task_id, make_details("Renamed", priority=Priority.HIGH))
        self.assertEqual(self.titles(TODO), ["First", "Renamed"])
        self.assertIs(self.board.get_task(task_id).details.priority, Priority.HIGH)

    def test_missing_task_is_an_error(self) -> None:
        with self.assertRaises(BoardError):
            self.board.delete_task(99)


class MoveTest(BoardTestCase):
    def test_move_to_bottom_of_another_column(self) -> None:
        task_id = self.add(title="A")
        self.add(DOING, "B")
        self.board.move_task(task_id, DOING, None, TODAY)
        self.assertEqual(self.titles(DOING), ["B", "A"])
        self.assertEqual(self.titles(TODO), [])

    def test_move_before_another_task(self) -> None:
        a, b, c = self.add(title="A"), self.add(title="B"), self.add(title="C")
        self.board.move_task(c, TODO, a, TODAY)
        self.assertEqual(self.titles(TODO), ["C", "A", "B"])
        self.board.move_task(c, TODO, b, TODAY)
        self.assertEqual(self.titles(TODO), ["A", "C", "B"])

    def test_move_before_itself_changes_nothing(self) -> None:
        a = self.add(title="A")
        self.add(title="B")
        self.board.move_task(a, TODO, a, TODAY)
        self.assertEqual(self.titles(TODO), ["A", "B"])

    def test_move_before_a_task_in_another_column_is_an_error(self) -> None:
        a, b = self.add(title="A"), self.add(DOING, "B")
        for before_task_id in (b, a):
            with self.subTest(before_task_id=before_task_id), self.assertRaises(BoardError):
                self.board.move_task(a, DONE, before_task_id, TODAY)

        self.assertEqual(self.titles(TODO), ["A"])

    def test_moving_into_and_out_of_the_last_column_sets_and_clears_completion(self) -> None:
        task_id = self.add()
        self.board.move_task(task_id, DONE, None, TODAY)
        self.assertEqual(self.board.get_task(task_id).completed_on, TODAY)
        self.board.move_task(task_id, DOING, None, TODAY)
        self.assertIsNone(self.board.get_task(task_id).completed_on)

    def test_moving_within_the_last_column_keeps_the_completion_date(self) -> None:
        first = self.add(DONE, "A")
        self.add(DONE, "B")
        self.board.move_task(first, DONE, None, TODAY + timedelta(days=3))
        self.assertEqual(self.board.get_task(first).completed_on, TODAY)

    def test_shift_stops_at_either_end(self) -> None:
        a = self.add(title="A")
        self.add(title="B")
        self.board.shift_task(a, -1)
        self.assertEqual(self.titles(TODO), ["A", "B"])
        self.board.shift_task(a, 1)
        self.assertEqual(self.titles(TODO), ["B", "A"])
        self.board.shift_task(a, 5)
        self.assertEqual(self.titles(TODO), ["B", "A"])


class ColumnTest(BoardTestCase):
    def test_new_column_goes_before_the_last(self) -> None:
        self.board.add_column(" Review ")
        self.assertEqual(self.board.column_names(), ["To Do", "In Progress", "Review", "Done"])

    def test_column_names_are_unique_and_limited_in_number(self) -> None:
        with self.assertRaises(FieldError):
            self.board.add_column("done")

        for number in range(config.MAX_COLUMNS - len(self.board.columns)):
            self.board.add_column(f"Extra {number}")

        with self.assertRaises(BoardError):
            self.board.add_column("One too many")

    def test_rename_may_keep_the_same_name_in_another_case(self) -> None:
        self.board.rename_column(TODO, "TO DO")
        self.assertEqual(self.board.columns[TODO].name, "TO DO")
        with self.assertRaises(FieldError):
            self.board.rename_column(TODO, "Done")

    def test_moving_a_column_last_finishes_its_tasks(self) -> None:
        todo_task = self.add(TODO)
        done_task = self.add(DONE)
        self.board.move_column(TODO, DONE, TODAY + timedelta(days=1))
        self.assertEqual(self.board.column_names(), ["In Progress", "Done", "To Do"])
        self.assertEqual(self.board.get_task(todo_task).completed_on, TODAY + timedelta(days=1))
        self.assertIsNone(self.board.get_task(done_task).completed_on)

    def test_deleting_a_column_moves_its_tasks(self) -> None:
        self.add(DOING, "A")
        self.add(TODO, "B")
        with self.assertRaises(BoardError):
            self.board.delete_column(DOING, None, TODAY)

        self.board.delete_column(DOING, TODO, TODAY)
        self.assertEqual(self.board.column_names(), ["To Do", "Done"])
        self.assertEqual(self.titles(0), ["B", "A"])

    def test_deleting_the_last_column_finishes_the_tasks_of_the_new_last(self) -> None:
        task_id = self.add(DOING)
        self.board.delete_column(DONE, None, TODAY)
        self.assertEqual(self.board.get_task(task_id).completed_on, TODAY)

    def test_the_only_column_cannot_be_deleted(self) -> None:
        self.board.delete_column(DONE, None, TODAY)
        self.board.delete_column(DOING, None, TODAY)
        with self.assertRaises(BoardError):
            self.board.delete_column(TODO, None, TODAY)

    def test_missing_column_is_an_error(self) -> None:
        with self.assertRaises(BoardError):
            self.board.move_column(TODO, 7, TODAY)


class ArchiveTest(BoardTestCase):
    def test_only_finished_tasks_are_archived(self) -> None:
        task_id = self.add(TODO)
        with self.assertRaises(BoardError):
            self.board.archive_task(task_id, TODAY)

    def test_archive_and_restore(self) -> None:
        task_id = self.add(DONE)
        later = TODAY + timedelta(days=2)
        self.board.archive_task(task_id, later)
        self.assertEqual(self.board.archive[0].archived_on, later)
        self.assertEqual(self.titles(DONE), [])
        self.board.restore_task(task_id)
        restored = self.board.get_task(task_id)
        self.assertIsNone(restored.archived_on)
        self.assertEqual(restored.completed_on, TODAY)
        self.assertEqual(self.board.archive, [])

    def test_archive_every_finished_task(self) -> None:
        self.add(DONE, "A")
        self.add(DONE, "B")
        self.add(TODO, "C")
        self.assertEqual(self.board.archive_finished_tasks(TODAY), 2)
        self.assertEqual([task.details.title for task in self.board.archive], ["A", "B"])
        self.assertEqual(self.titles(DONE), [])

    def test_delete_archived_task(self) -> None:
        task_id = self.add(DONE)
        self.board.archive_task(task_id, TODAY)
        self.board.delete_archived_task(task_id)
        self.assertEqual(self.board.archive, [])
        with self.assertRaises(BoardError):
            self.board.restore_task(task_id)


class FilterAndSummaryTest(BoardTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.overdue = self.add(TODO, "Pay rent", due_on=TODAY - timedelta(days=1), tags=("money",))
        self.due_today = self.add(TODO, "Call the bank", due_on=TODAY, priority=Priority.HIGH)
        self.due_soon = self.add(DOING, "Write report", description="Quarterly numbers", due_on=TODAY + timedelta(days=config.DUE_SOON_DAYS))
        self.finished = self.add(DONE, "Old bill", due_on=TODAY - timedelta(days=9), tags=("money", "home"))

    def matching(self, **criteria: object) -> set[int]:
        task_filter = TaskFilter(**criteria)
        tasks = [task for column in self.board.columns for task in column.tasks]
        return {task.id for task in tasks if task_matches(task, task_filter, TODAY)}

    def test_empty_filter_matches_everything(self) -> None:
        self.assertFalse(TaskFilter().is_active)
        self.assertEqual(self.matching(), {self.overdue, self.due_today, self.due_soon, self.finished})

    def test_text_is_found_in_title_description_and_tags_ignoring_case(self) -> None:
        self.assertEqual(self.matching(text="BANK"), {self.due_today})
        self.assertEqual(self.matching(text="quarterly"), {self.due_soon})
        self.assertEqual(self.matching(text="#mon"), {self.overdue, self.finished})

    def test_priority_and_tag(self) -> None:
        self.assertEqual(self.matching(priority=Priority.HIGH), {self.due_today})
        self.assertEqual(self.matching(tag="home"), {self.finished})

    def test_due_filters_skip_finished_tasks(self) -> None:
        self.assertEqual(self.matching(due=DueFilter.OVERDUE), {self.overdue})
        self.assertEqual(self.matching(due=DueFilter.DUE_TODAY), {self.due_today})
        self.assertEqual(self.matching(due=DueFilter.DUE_SOON), {self.due_today, self.due_soon})

    def test_criteria_combine(self) -> None:
        self.assertEqual(self.matching(tag="money", due=DueFilter.OVERDUE), {self.overdue})

    def test_summary_and_tags(self) -> None:
        self.board.archive_task(self.finished, TODAY)
        summary = self.board.summarize(TODAY)
        self.assertEqual((summary.total, summary.overdue, summary.due_today, summary.finished, summary.archived), (3, 1, 1, 0, 1))
        self.assertEqual(self.board.all_tags(), ["money"])
