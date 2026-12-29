#!/usr/bin/env python3
"""Run a command with a program's release environment loaded.

    with_release_env.py <program> [--need NAME ...] [--why TEXT] -- <command> ...

``<program>`` is ``cli``, ``manage`` or ``desktop``: its file
(``~/.config/crystal-lattice/<program>-release.env``) is read as
``scripts/release_environment.py`` describes, and put into the environment
the command runs with (nothing the process already has is overridden).
Every ``--need NAME`` is required first: a missing one is complained about,
naming the file, and the command is not run. The command runs through the
shell, so ``$NAME`` in it is expanded with what was loaded — which is how
an npm script hands a value over (``\\$MACOS_BUILD_NUMBER``).

The exit status is the command's.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_environment as environment  # noqa: E402
from release_environment import ReleaseEnvironmentError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] in ("-h", "--help"):
        print(__doc__, file=sys.stderr)
        return 0 if arguments else 2
    program = arguments.pop(0)
    needed: list[str] = []
    why = "the command needs it"
    while arguments and arguments[0] != "--":
        option = arguments.pop(0)
        if option == "--need" and arguments:
            needed.append(arguments.pop(0))
        elif option == "--why" and arguments:
            why = arguments.pop(0)
        else:
            print(f"error: unknown option or missing value: {option}", file=sys.stderr)
            return 2
    if not arguments or arguments[0] != "--" or len(arguments) < 2:
        print("error: no command after --", file=sys.stderr)
        return 2
    command = arguments[1:]
    try:
        environment.load(program)
        environment.require(program, needed, why)
    except ReleaseEnvironmentError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    shell = shutil.which("sh") or "/bin/sh"
    # A word with ``$NAME`` is left for the shell, which expands it with what
    # was loaded; any other word is quoted as it is.
    joined = " ".join(part if "$" in part else shlex.quote(part) for part in command)
    completed = subprocess.run([shell, "-c", joined], env=dict(os.environ))
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
