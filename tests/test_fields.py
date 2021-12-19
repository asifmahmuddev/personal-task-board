import unittest
from datetime import date

from task_board import config, fields
from task_board.fields import FieldError
from task_board.models import Priority


class DateTest(unittest.TestCase):
    def test_parses_a_real_date(self) -> None:
        self.assertEqual(fields.parse_date(" 15-12-2021 "), date(2021, 12, 15))

    def test_rejects_other_formats_and_impossible_dates(self) -> None:
        for text in ("2021-12-15", "15/12/2021", "5-12-2021", "15-12-21", "31-02-2021", "1\u0665-12-2021", "", "today"):
            with self.subTest(text=text), self.assertRaises(FieldError):
                fields.parse_date(text)

    def test_rejects_years_out_of_range(self) -> None:
        for year in (config.MIN_YEAR - 1, config.MAX_YEAR + 1):
            with self.subTest(year=year), self.assertRaises(FieldError):
                fields.parse_date(f"01-01-{year}")

    def test_blank_optional_date_is_none(self) -> None:
        self.assertIsNone(fields.parse_optional_date("   "))
        self.assertEqual(fields.parse_optional_date("01-12-2021"), date(2021, 12, 1))

    def test_formats_dates_as_day_month_year(self) -> None:
        self.assertEqual(fields.format_date(date(2021, 12, 5)), "05-12-2021")
        self.assertEqual(fields.format_optional_date(None), "")
        self.assertTrue(fields.format_long_date(date(2021, 12, 10)).endswith("10-12-2021"))


class TaskFieldTest(unittest.TestCase):
    def test_title_is_trimmed(self) -> None:
        self.assertEqual(fields.parse_title("  Pay rent  "), "Pay rent")

    def test_title_rejects_bad_lengths_and_line_breaks(self) -> None:
        for text in ("a", "x" * (config.TITLE_MAX_LENGTH + 1), "Two\nlines", "Tab\there"):
            with self.subTest(text=text), self.assertRaises(FieldError):
                fields.parse_title(text)

    def test_description_normalizes_line_breaks(self) -> None:
        self.assertEqual(fields.parse_description("\r\nFirst\r\nSecond\rThird\n\n"), "First\nSecond\nThird")
        self.assertEqual(fields.parse_description("   "), "")

    def test_description_rejects_long_or_unprintable_text(self) -> None:
        for text in ("x" * (config.DESCRIPTION_MAX_LENGTH + 1), "Bell\a"):
            with self.subTest(text=text), self.assertRaises(FieldError):
                fields.parse_description(text)

    def test_description_preview_is_one_short_line(self) -> None:
        preview = fields.preview_description("word " * 100)
        self.assertLessEqual(len(preview), config.DESCRIPTION_PREVIEW_LENGTH)
        self.assertTrue(preview.endswith("…"))
        self.assertEqual(fields.preview_description("Line one\nline two"), "Line one line two")

    def test_description_preview_cuts_a_word_too_long_to_fit(self) -> None:
        link = "https://example.org/" + "a" * config.DESCRIPTION_PREVIEW_LENGTH
        preview = fields.preview_description(link)
        self.assertEqual(len(preview), config.DESCRIPTION_PREVIEW_LENGTH)
        self.assertTrue(preview.startswith("https://example.org/a"))
        self.assertTrue(preview.endswith("…"))

    def test_priority_accepts_only_known_names(self) -> None:
        self.assertIs(fields.parse_priority("High"), Priority.HIGH)
        with self.assertRaises(FieldError):
            fields.parse_priority("high")

    def test_counts_use_singular_or_plural(self) -> None:
        self.assertEqual(fields.format_count(1, "task", "tasks"), "1 task")
        self.assertEqual(fields.format_count(1200, "task", "tasks"), "1,200 tasks")


class TagTest(unittest.TestCase):
    def test_splits_on_commas_and_spaces(self) -> None:
        self.assertEqual(fields.parse_tags("work, home  errands,"), ("work", "home", "errands"))

    def test_drops_hash_lowercases_and_removes_repeats(self) -> None:
        self.assertEqual(fields.parse_tags("#Work work WORK"), ("work",))

    def test_blank_means_no_tags(self) -> None:
        self.assertEqual(fields.parse_tags("  "), ())

    def test_rejects_bad_tags_and_too_many(self) -> None:
        too_many = " ".join(f"tag{number}" for number in range(config.MAX_TAGS_PER_TASK + 1))
        for text in ("a.b", "#", "x" * (config.TAG_MAX_LENGTH + 1), too_many):
            with self.subTest(text=text), self.assertRaises(FieldError):
                fields.parse_tags(text)

    def test_formats_tags(self) -> None:
        self.assertEqual(fields.format_tags(("work", "home")), "work, home")
        self.assertEqual(fields.format_tag_labels(("work", "home")), "#work  #home")


class ColumnNameTest(unittest.TestCase):
    def test_name_is_trimmed(self) -> None:
        self.assertEqual(fields.parse_column_name("  Review ", ["To Do"]), "Review")

    def test_name_must_be_unique_ignoring_case(self) -> None:
        with self.assertRaises(FieldError):
            fields.parse_column_name("to do", ["To Do"])

    def test_name_rejects_bad_lengths(self) -> None:
        for text in ("", "x" * (config.COLUMN_NAME_MAX_LENGTH + 1), "Two\nlines"):
            with self.subTest(text=text), self.assertRaises(FieldError):
                fields.parse_column_name(text, [])
