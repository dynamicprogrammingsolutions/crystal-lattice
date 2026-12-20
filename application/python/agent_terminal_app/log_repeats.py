"""A failure that repeats: logged in full once, and as a count afterwards.

A server that proxies requests through a bridge logs every failed request.
While the bridge is unreachable, that is one error with a traceback per
request, which buries everything else in the log. The first occurrence keeps
its traceback; the repeats are counted.
"""

from __future__ import annotations

import logging
import threading
from typing import Any


class RepeatingLog:
    """Log a repeating failure in full the first time, then as a count.

    The first occurrence of a *key* is an error with its traceback. The
    second, and then every ``every``-th occurrence, is a warning without the
    traceback that says how often the failure has repeated. ``recovered``
    reports the total once the cause is gone, and starts over.
    """

    def __init__(self, logger: logging.Logger, *, every: int = 100) -> None:
        self._logger = logger
        self._every = max(2, every)
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def count(self, key: str) -> int:
        with self._lock:
            return self._counts.get(key, 0)

    def error(self, key: str, message: str, *args: Any, exc_info: Any = True) -> None:
        """Log a failure of *key*; see the class for how repeats are logged."""
        with self._lock:
            count = self._counts.get(key, 0) + 1
            self._counts[key] = count
        if count == 1:
            self._logger.error(message, *args, exc_info=exc_info or None)
            return
        if count == 2 or count % self._every == 0:
            text = (message % args) if args else message
            self._logger.warning(
                "%s [the same failure, %d times now; its traceback is with the first]",
                text,
                count,
            )

    def recovered(self, key: str, message: str) -> None:
        """Report that *key* stopped failing, when it had repeated."""
        with self._lock:
            count = self._counts.pop(key, 0)
        if count > 1:
            self._logger.info("%s [it had failed %d times]", message, count)

    def recovered_all(self, keys: tuple[str, ...], message: str) -> None:
        """Report once that every key in *keys* stopped failing."""
        with self._lock:
            total = sum(self._counts.pop(key, 0) for key in keys)
        if total > 1:
            self._logger.info("%s [%d failures in total]", message, total)


__all__ = ["RepeatingLog"]
