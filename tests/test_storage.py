import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from task_board import config
from task_board.board import Board
from task_board.models import Priority, TaskDetails
from task_board.storage import StorageError, board_from_data, board_to_data, load_board, save_board

TODAY = date(2021, 12, 10)
SAMPLE_FILE = config.DATA_DIR / "board-sample.json"


def make_board() -> Board:
    board = Board.create_default()
    board.add_task(0, TaskDetails("Plan the week", Priority.HIGH, "Línea uno\nline two", date(2021, 12, 15), ("home", "ünïcode")), TODAY)
    board.add_task(1, TaskDetails("Read a book", Priority.LOW), TODAY)
    finished = board.add_task(2, TaskDetails("Pay rent", Priority.MEDIUM), TODAY)
    board.add_task(2, TaskDetails("Water plants", Priority.LOW), TODAY)
    board.archive_task(finished.id, date(2021, 12, 12))
    return board


class SaveAndLoadTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "data" / "board.json"

    def test_missing_file_gives_the_default_board(self) -> None:
        self.assertEqual(load_board(self.path), Board.create_default())

    def test_round_trip_keeps_everything(self) -> None:
        board = make_board()
        save_board(board, self.path)
        self.assertEqual(load_board(self.path), board)

    def test_file_is_utf8_with_lf_line_endings_and_no_temporary_file_left(self) -> None:
        save_board(make_board(), self.path)
        raw = self.path.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertIn("ünïcode".encode("utf-8"), raw)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_save_leaves_no_temporary_file(self) -> None:
        self.path.mkdir(parents=True)
        with self.assertRaises(StorageError):
            save_board(make_board(), self.path)

        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_dates_are_stored_as_day_month_year(self) -> None:
        save_board(make_board(), self.path)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["columns"][0]["tasks"][0]["due_on"], "15-12-2021")
        self.assertEqual(data["archive"][0]["archived_on"], "12-12-2021")

    def test_unreadable_files_are_reported(self) -> None:
        self.path.parent.mkdir(parents=True)
        for raw in (b"{not json", b"\xff\xfe\x00"):
            with self.subTest(raw=raw):
                self.path.write_bytes(raw)
                with self.assertRaises(StorageError):
                    load_board(self.path)

    def test_folder_in_place_of_the_file_is_reported(self) -> None:
        self.path.mkdir(parents=True)
        with self.assertRaises(StorageError) as context:
            load_board(self.path)

        self.assertIn("could not be read", str(context.exception))

    def test_sample_file_is_valid(self) -> None:
        board = load_board(SAMPLE_FILE)
        self.assertEqual(board.column_names(), list(config.DEFAULT_COLUMN_NAMES))
        self.assertTrue(board.archive)


class ValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data = board_to_data(make_board())

    def assert_rejected(self, expected_text: str) -> None:
        with self.assertRaises(StorageError) as context:
            board_from_data(self.data)

        self.assertIn(expected_text, str(context.exception))

    def test_valid_data_is_accepted(self) -> None:
        self.assertEqual(board_from_data(copy.deepcopy(self.data)), make_board())

    def test_error_names_the_record_and_field(self) -> None:
        self.data["columns"][0]["tasks"][0]["due_on"] = "2021-12-15"
        self.assert_rejected("Column 1, task 1, field 'due_on': Enter a real date")

    def test_wrong_types_and_missing_fields(self) -> None:
        self.data["columns"][1]["tasks"][0]["id"] = True
        self.assert_rejected("Column 2, task 1, field 'id' must be a whole number.")
        self.data["columns"][1]["tasks"][0] = {"id": 2}
        self.assert_rejected("Column 2, task 1 has no field 'title'.")
        self.data["columns"] = "none"
        self.assert_rejected("field 'columns' must be a list.")

    def test_bad_tags_and_ids_below_one(self) -> None:
        self.data["columns"][0]["tasks"][0]["tags"] = ["a.b"]
        self.assert_rejected("Column 1, task 1, field 'tags': Write each tag")
        self.data["columns"][0]["tasks"][0]["tags"] = []
        self.data["columns"][0]["tasks"][0]["id"] = 0
        self.assert_rejected("Column 1, task 1, field 'id' must be 1 or more.")

    def test_duplicate_ids_and_low_next_id(self) -> None:
        self.data["columns"][1]["tasks"][0]["id"] = 1
        self.assert_rejected("task #1 appears more than once")
        self.data["columns"][1]["tasks"][0]["id"] = 2
        self.data["next_task_id"] = 4
        self.assert_rejected("'next_task_id' must be at least 5")

    def test_completion_must_match_the_column(self) -> None:
        self.data["columns"][0]["tasks"][0]["completed_on"] = "10-12-2021"
        self.assert_rejected("Column 1, task 1, field 'completed_on' must be null")
        self.data["columns"][0]["tasks"][0]["completed_on"] = None
        self.data["columns"][2]["tasks"][0]["completed_on"] = None
        self.assert_rejected("Column 3, task 1, field 'completed_on' needs a date")

    def test_archive_dates_must_match_the_place(self) -> None:
        self.data["archive"][0]["archived_on"] = None
        self.assert_rejected("Archived task 1, field 'archived_on' needs a date")

    def test_column_names_must_be_unique(self) -> None:
        self.data["columns"][1]["name"] = "to do"
        self.assert_rejected("Column 2, field 'name': A column named")

    def test_column_count_is_limited(self) -> None:
        self.data["columns"] = []
        self.assert_rejected("holds 0 columns")
