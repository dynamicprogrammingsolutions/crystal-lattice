"""Lanes: the environments of a build run one after another or together
(``run_lanes`` in ``release_base.py``, chosen by a preset's ``parallel``).

Only the local targets share what forbids overlap; GitHub, each machine and
each container are free to build while this Mac builds. Together, a lane's
output stays its own, a failure in one lane does not stop the others, and
the failures are raised together.
"""

from __future__ import annotations

import contextlib
import io
import sys
import threading
import time
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_base  # noqa: E402


def test_one_after_another_runs_in_order_and_stops_at_the_first_failure() -> None:
    events: list[str] = []

    def work(name: str, outcome: str):
        def run():
            events.append(name)
            if outcome == "fail":
                raise release_base.ReleaseError(f"{name} broke")
            return name

        return run

    done = release_base.run_lanes(
        [("a", work("a", "ok")), ("b", work("b", "ok"))], together=False
    )
    assert done == {"a": "a", "b": "b"} and events == ["a", "b"]

    events.clear()
    with pytest.raises(release_base.ReleaseError, match="a broke"):
        release_base.run_lanes(
            [("a", work("a", "fail")), ("b", work("b", "ok"))], together=False
        )
    assert events == ["a"], "the lane after a failure does not start"


def test_together_every_lane_runs_at_once_and_its_output_stays_its_own(
    capsys: pytest.CaptureFixture[str],
) -> None:
    threads: dict[str, int] = {}
    started: dict[str, float] = {}

    def work(name: str, seconds: float):
        def run():
            threads[name] = threading.get_ident()
            started[name] = time.monotonic()
            print(f"{name}: building")
            time.sleep(seconds)
            print(f"{name}: built")
            return name.upper()

        return run

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        done = release_base.run_lanes(
            [
                ("github", work("github", 0.4)),
                ("machine:x", work("machine:x", 0.2)),
                ("local", work("local", 0.1)),
            ],
            together=True,
            log=lambda line: print(line),
        )
    assert done == {"github": "GITHUB", "machine:x": "MACHINE:X", "local": "LOCAL"}
    # Three threads, all at work before the first finished: the last one
    # started long before the longest lane was over.
    assert len(set(threads.values())) == 3
    assert max(started.values()) - min(started.values()) < 0.35
    text = out.getvalue()
    # Each lane's lines are together under its title, not interleaved.
    for name in ("github", "machine:x", "local"):
        heading = f"--- {name} (last lines; all of it in its log) ---"
        block = text[text.index(heading) :]
        block = block[: block.find("\n--- ", 1) if "\n--- " in block[1:] else None]
        assert f"{name}: building\n{name}: built" in block
    assert text.index("== github: done") < text.index(
        "--- github (last lines; all of it in its log) ---"
    )
    assert text.count(": started") == 3
    # Nothing of the lanes reached the terminal while they ran.
    assert capsys.readouterr().out == ""


def test_together_a_failure_does_not_stop_the_others_and_all_failures_are_raised(
    capsys: pytest.CaptureFixture[str],
) -> None:
    finished: list[str] = []

    def ok(name: str):
        def run():
            time.sleep(0.15)
            finished.append(name)
            return "made"

        return run

    def broken(name: str):
        def run():
            print(f"{name}: signing a file")
            time.sleep(0.05)
            raise release_base.ReleaseError("Apple did not notarize x.dmg")

        return run

    with pytest.raises(
        release_base.ReleaseError,
        match=r"these lanes failed: container:x: Apple did not notarize x\.dmg",
    ):
        release_base.run_lanes(
            [("container:x", broken("container:x")), ("machine:y", ok("machine:y"))],
            together=True,
            log=print,
            say=print,
        )
    assert finished == ["machine:y"], "the other lane ran to its end"
    captured = capsys.readouterr()
    assert "container:x: signing a file" in captured.out
    assert "== container:x: FAILED" in captured.out


def test_two_failures_are_both_named() -> None:
    def broke(name: str):
        def run():
            raise RuntimeError("no")

        return run

    with pytest.raises(release_base.ReleaseError, match="a: no; b: no"):
        release_base.run_lanes(
            [("a", broke("a")), ("b", broke("b"))],
            together=True,
            log=lambda line: None,
        )


def test_the_terminal_is_restored_after_the_lanes() -> None:
    before = sys.stdout
    release_base.run_lanes([("x", lambda: 1)], together=True, log=lambda line: None)
    assert sys.stdout is before
    try:
        release_base.run_lanes([], together=True, log=lambda line: None)
    finally:
        assert sys.stdout is before


def test_each_lane_writes_a_live_log_that_can_be_followed(tmp_path: Path) -> None:
    """A build that takes three quarters of an hour must not be silent for
    three quarters of an hour: each lane's output is written to its own
    file while it runs, and the lane says when it starts."""

    def slow():
        print("first line")
        time.sleep(0.2)
        print("record: done")
        return "made"

    release_base.run_lanes(
        [("machine:windows-arm64", slow), ("local", lambda: "here")],
        together=True,
        log=lambda line: None,
        say=lambda line: None,
        lane_dir=tmp_path,
    )
    written = (tmp_path / "machine_windows-arm64.log").read_text()
    assert "first line\n" in written and "record: done\n" in written
    assert (tmp_path / "local.log").exists()
