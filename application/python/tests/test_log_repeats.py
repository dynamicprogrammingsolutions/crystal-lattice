"""A failure that repeats is logged in full once and as a count afterwards."""

from __future__ import annotations
import logging
from typing import Iterator

import pytest

from agent_terminal_app.log_repeats import RepeatingLog


class _Capture(logging.Handler):
    def __init__(self, level: int = logging.NOTSET) -> None:
        super().__init__(level=level)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)

    def lines(self, level: int) -> list[str]:
        return [
            record.getMessage() for record in self.records if record.levelno == level
        ]


@pytest.fixture
def capture() -> Iterator[_Capture]:
    handler = _Capture(level=logging.DEBUG)
    logger = logging.getLogger("repeating_test")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    logger.handlers = [handler]
    yield handler
    logger.handlers = []


def _fail() -> None:
    try:
        raise ConnectionError("bridge is unreachable")
    except ConnectionError:
        raise


def test_the_first_failure_carries_its_traceback_and_the_repeats_are_counted(
    capture: _Capture,
) -> None:
    logger = logging.getLogger("repeating_test")
    repeats = RepeatingLog(logger)
    for number in range(1, 6):
        try:
            _fail()
        except ConnectionError as exc:
            repeats.error("requests", "Request %d failed: %s", number, exc)
    errors = capture.lines(logging.ERROR)
    warnings = capture.lines(logging.WARNING)
    assert len(errors) == 1 and errors[0] == "Request 1 failed: bridge is unreachable"
    assert capture.records[0].exc_info is not None
    assert capture.records[0].exc_info[0] is ConnectionError
    # The second failure says that it repeated; the ones after it are silent.
    assert warnings == [
        "Request 2 failed: bridge is unreachable [the same failure, 2 times now; its traceback is with the first]"
    ]
    assert len(capture.records) == 2
    assert repeats.count("requests") == 5


def test_every_hundredth_repeat_is_mentioned(capture: _Capture) -> None:
    repeats = RepeatingLog(logging.getLogger("repeating_test"), every=100)
    for number in range(1, 203):
        repeats.error("requests", "Request %d failed", number)
    import re

    counts = re.findall(r"(\d+) times now", "\n".join(capture.lines(logging.WARNING)))
    assert counts == ["2", "100", "200"]


def test_keys_are_counted_apart(capture: _Capture) -> None:
    repeats = RepeatingLog(logging.getLogger("repeating_test"))
    repeats.error("a", "A failed")
    repeats.error("b", "B failed")
    repeats.error("a", "A failed")
    repeats.error("b", "B failed")
    assert len(capture.lines(logging.ERROR)) == 2
    assert len(capture.lines(logging.WARNING)) == 2
    assert (repeats.count("a"), repeats.count("b")) == (2, 2)


def test_recovery_is_reported_once_and_starts_over(capture: _Capture) -> None:
    repeats = RepeatingLog(logging.getLogger("repeating_test"))
    repeats.recovered("requests", "Requests are served again")
    assert capture.records == []  # nothing had failed
    repeats.error("requests", "Request failed")
    repeats.recovered("requests", "Requests are served again")
    assert len(capture.lines(logging.ERROR)) == 1
    assert capture.lines(logging.INFO) == []  # a single failure needs no recovery line
    repeats.error("requests", "Request failed")
    repeats.error("requests", "Request failed")
    repeats.recovered("requests", "Requests are served again")
    repeats.recovered("requests", "Requests are served again")
    assert capture.lines(logging.INFO) == [
        "Requests are served again [it had failed 2 times]"
    ]
    assert repeats.count("requests") == 0
    # After a recovery the next failure is a first failure again.
    capture.records.clear()
    repeats.error("requests", "Request failed")
    assert len(capture.lines(logging.ERROR)) == 1


def test_recovered_all_reports_one_line_for_several_keys(capture: _Capture) -> None:
    repeats = RepeatingLog(logging.getLogger("repeating_test"))
    for _ in range(3):
        repeats.error("one", "One failed")
        repeats.error("two", "Two failed")
    capture.records.clear()
    repeats.recovered_all(("one", "two", "three"), "Served again")
    assert capture.lines(logging.INFO) == ["Served again [6 failures in total]"]


def test_a_failure_can_be_logged_without_a_traceback(capture: _Capture) -> None:
    repeats = RepeatingLog(logging.getLogger("repeating_test"))
    repeats.error("requests", "Request failed", exc_info=False)
    assert capture.records[0].exc_info is None
