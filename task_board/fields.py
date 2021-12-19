"""Parsing, validation, and formatting of the values the user enters: dates, task fields, tags, and column names."""

import re
from datetime import date, datetime

from task_board import config
from task_board.models import Priority


class FieldError(ValueError):
    """Raised when a value is not accepted; the message tells the user what is."""


def parse_date(text: str) -> date:
    text = text.strip()
    if re.fullmatch(config.DATE_PATTERN, text):
        try:
            value = datetime.strptime(text, config.DATE_FORMAT).date()
        except ValueError:
            pass
        else:
            if config.MIN_YEAR <= value.year <= config.MAX_YEAR:
                return value

    raise FieldError(f"Enter a real date as {config.DATE_HINT} from {config.MIN_YEAR} to {config.MAX_YEAR}, for example {config.DATE_EXAMPLE}.")


def parse_optional_date(text: str) -> date | None:
    """Parses a date, where a blank answer means no date."""

    return parse_date(text) if text.strip() else None


def format_date(value: date) -> str:
    return value.strftime(config.DATE_FORMAT)


def format_optional_date(value: date | None) -> str:
    return "" if value is None else format_date(value)


def format_long_date(value: date) -> str:
    return value.strftime(config.LONG_DATE_FORMAT)


def format_count(count: int, singular: str, plural: str) -> str:
    return f"{count:,} {singular if count == 1 else plural}"


def parse_title(text: str) -> str:
    title = text.strip()
    if not config.TITLE_MIN_LENGTH <= len(title) <= config.TITLE_MAX_LENGTH or not title.isprintable():
        raise FieldError(f"Enter a title of {config.TITLE_MIN_LENGTH} to {config.TITLE_MAX_LENGTH} characters on one line.")

    return title


def parse_description(text: str) -> str:
    """Normalizes line breaks and trims blank space around the text. A blank description is accepted."""

    description = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(description) > config.DESCRIPTION_MAX_LENGTH:
        raise FieldError(f"Keep the description to {config.DESCRIPTION_MAX_LENGTH:,} characters or fewer.")
    if not all(character.isprintable() or character == "\n" for character in description):
        raise FieldError("Use printable characters and line breaks only in the description.")

    return description


def preview_description(description: str) -> str:
    """Returns the description on one line, cut to fit on a card at the last word that fits, or inside a word too long to fit."""

    line = " ".join(description.split())
    if len(line) <= config.DESCRIPTION_PREVIEW_LENGTH:
        return line

    limit = config.DESCRIPTION_PREVIEW_LENGTH - len(config.DESCRIPTION_PREVIEW_ELLIPSIS)
    cut = line.rfind(" ", 0, limit + 1)
    return line[:limit if cut == -1 else cut] + config.DESCRIPTION_PREVIEW_ELLIPSIS


def parse_priority(text: str) -> Priority:
    try:
        return Priority(text)
    except ValueError:
        names = ", ".join(priority.value for priority in Priority)
        raise FieldError(f"Use one of {names}.") from None


def parse_tags(text: str) -> tuple[str, ...]:
    """
        Parses tags separated by commas or spaces. A leading # is dropped, tags are kept in lowercase,
        and a repeated tag is kept once, where it first appears.
    """

    tags: list[str] = []
    for word in re.split(config.TAG_SEPARATOR_PATTERN, text):
        if not word:
            continue

        tag = word.removeprefix(config.TAG_PREFIX).lower()
        if not re.fullmatch(config.TAG_PATTERN, tag):
            raise FieldError(f"Write each tag as one word of up to {config.TAG_MAX_LENGTH} letters, digits, - or _, separated by commas or spaces.")
        if tag not in tags:
            tags.append(tag)

    if len(tags) > config.MAX_TAGS_PER_TASK:
        raise FieldError(f"Give a task at most {config.MAX_TAGS_PER_TASK} tags.")

    return tuple(tags)


def format_tags(tags: tuple[str, ...]) -> str:
    """Formats tags the way they are typed in: separated by commas."""

    return ", ".join(tags)


def format_tag_labels(tags: tuple[str, ...]) -> str:
    return "  ".join(config.TAG_PREFIX + tag for tag in tags)


def parse_column_name(text: str, other_names: list[str]) -> str:
    """Parses a column name that differs, ignoring case, from every name in other_names."""

    name = text.strip()
    if not 1 <= len(name) <= config.COLUMN_NAME_MAX_LENGTH or not name.isprintable():
        raise FieldError(f"Enter a column name of 1 to {config.COLUMN_NAME_MAX_LENGTH} characters on one line.")
    if name.casefold() in (other.casefold() for other in other_names):
        raise FieldError(f'A column named "{name}" already exists.')

    return name
