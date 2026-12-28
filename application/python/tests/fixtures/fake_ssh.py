#!/usr/bin/env python3
"""A stand-in for ``ssh``, for the tests of the tool's machine way.

Used by tests through a ``bin/ssh`` that runs this file. The command a
machine is asked to run is the last argument, as the real ``ssh`` gets it:

    tar -xf - -C "<folder>      (a stream into the machine)
    tar -C "<folder>" -cf - …   (the result, read from $FAKE_SSH_RESULT)
    anything else               (answered with exit code 0)

Every call is appended to ``$FAKE_SSH_LOG`` as one JSON line. The names of
the members of every stream copied into the machine are appended to
``$FAKE_SSH_RECEIVED``, one stream a line. The folder a result is asked
from is written to ``$FAKE_SSH_FETCHED_FROM``.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import sys
import tarfile


def main(argv: list[str]) -> int:
    where = os.environ.get("FAKE_SSH_LOG")
    if where:
        with open(where, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")
    if not argv:
        return 2
    command = argv[-1]
    if command.startswith("tar -xf - -C"):
        names: list[str] = []
        with tarfile.open(
            fileobj=io.BytesIO(sys.stdin.buffer.read()), mode="r:*"
        ) as tar:
            names = [member.name for member in tar]
        received = os.environ.get("FAKE_SSH_RECEIVED")
        if received:
            with open(received, "a", encoding="utf-8") as handle:
                handle.write(" ".join(names) + "\n")
        return 0
    if command.startswith("tar -C "):
        folder = re.match(r'tar -C "([^"]+)" -cf - ', command)
        assert folder is not None, command
        asked = os.environ.get("FAKE_SSH_FETCHED_FROM")
        if asked:
            Path(asked).write_text(folder.group(1), encoding="utf-8")
        result = os.environ.get("FAKE_SSH_RESULT", "")
        if not result:
            print(f"tar: could not chdir to '{folder.group(1)}'", file=sys.stderr)
            return 1
        sys.stdout.buffer.write(Path(result).read_bytes())
        return 0
    return int(os.environ.get("FAKE_SSH_EXIT", "0"))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
