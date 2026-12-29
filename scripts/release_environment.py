"""Operation environments: one file per program, loaded by its commands.

Deployment entry points use the same assignment/include format and precedence
as release commands. Their files end in ``-deploy.env``.

A release command needs a few values that are facts of the machine it runs
on, not of the repository: the region of the AWS store, the address of the
Windows build machine, the Apple signing key. They live outside the
repository, in ``~/.config/crystal-lattice/<program>-release.env`` —
``cli-release.env``, ``manage-release.env``, ``desktop-release.env`` — and
the commands of that program load the file themselves. Nothing the process
already has is overridden: a workflow's variables and an explicit export win.

The file is a list of assignments, as a shell would read them::

    AWS_REGION=us-east-1
    export CRYSTAL_LATTICE_WINDOWS_BUILD_HOST=...   # export is optional
    . "$HOME/.config/crystal-lattice/windows-build.env"   # shared concerns
    CRYSTAL_APPLE_KEY_PATH="$HOME/.config/crystal-lattice/apple/AuthKey.p8"

Comments (``#``) and blank lines are ignored; a value in double quotes has
``$NAME`` and ``${NAME}`` expanded (against the environment with the file's
own values so far); a value in single quotes is literal; an unquoted value
may hold no spaces. ``.`` and ``source`` include another file the same way.

A command says what it needs with :func:`require`, which complains before
anything is done, naming what is missing and where it goes.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Iterable


def config_directory() -> Path:
    """Where the files are: ``$CRYSTAL_LATTICE_CONFIG_DIR``, or
    ``~/.config/crystal-lattice``."""

    return Path(
        os.environ.get("CRYSTAL_LATTICE_CONFIG_DIR")
        or (Path.home() / ".config" / "crystal-lattice")
    )


#: The file of each program's release commands.
FILE_OF = {
    "cli": "cli-release.env",
    "manage": "manage-release.env",
    "desktop": "desktop-release.env",
    "bridge": "bridge-deploy.env",
    "authentik": "authentik-deploy.env",
    "portal": "portal-deploy.env",
    "cloud": "cloud-deploy.env",
}
#: The concerns a command may need, by name.
AWS = ("AWS_REGION",)
APPLE = ("CRYSTAL_APPLE_KEY_ID", "CRYSTAL_APPLE_ISSUER_ID", "CRYSTAL_APPLE_KEY_PATH")
WINDOWS_MACHINE = (
    "CRYSTAL_LATTICE_WINDOWS_BUILD_HOST",
    "CRYSTAL_LATTICE_WINDOWS_BUILD_USER",
)

ASSIGNMENT = re.compile(
    r"^(?:export[ \t]+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>.*)$"
)
INCLUDE = re.compile(r"^(?:\.|source)[ \t]+(?P<file>.+)$")
VARIABLE = re.compile(
    r"\$(?:\{(?P<braced>[A-Za-z_][A-Za-z0-9_]*)\}|(?P<plain>[A-Za-z_][A-Za-z0-9_]*))"
)


class ReleaseEnvironmentError(Exception):
    """A file that cannot be read, or a value a command needs that nothing
    sets. The message is the complaint."""


def file_of(program: str) -> Path:
    """Where a program's release environment is, whether or not it exists."""

    try:
        name = FILE_OF[program]
    except KeyError as error:
        raise ReleaseEnvironmentError(
            f"{program!r} is not a program with a release environment"
        ) from error
    return config_directory() / name


def _expanded(text: str, values: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group("braced") or match.group("plain")
        return values.get(name, os.environ.get(name, ""))

    return VARIABLE.sub(replace, text)


def _value(raw: str, values: dict[str, str], where: Path, number: int) -> str:
    raw = raw.strip()
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        return raw[1:-1]
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        return _expanded(raw[1:-1], values)
    if raw.startswith(("'", '"')):
        raise ReleaseEnvironmentError(
            f"{where}:{number}: a quote opens the value and does not close it"
        )
    if "#" in raw:
        raw = raw.split("#", 1)[0].rstrip()
    if not raw:
        return ""
    if any(character.isspace() for character in raw):
        raise ReleaseEnvironmentError(
            f"{where}:{number}: a value with spaces goes in double quotes"
        )
    return _expanded(raw, values)


def read(program: str, *, path: Path | None = None) -> dict[str, str]:
    """The names and values a program's file sets; nothing when the file does
    not exist. ``$VAR`` is expanded against the environment and the values
    read so far (an unknown name is empty)."""

    return _read_file(file_of(program) if path is None else path, {}, [])


def _read_file(
    path: Path, values: dict[str, str], included_by: list[Path]
) -> dict[str, str]:
    resolved = path.expanduser()
    try:
        text = resolved.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        if included_by:
            raise ReleaseEnvironmentError(
                f"{resolved}, included by {included_by[-1]}, does not exist"
            ) from error
        return values
    except OSError as error:
        raise ReleaseEnvironmentError(f"{resolved} cannot be read: {error}") from error
    if resolved in included_by:
        raise ReleaseEnvironmentError(f"{resolved} includes itself")
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        included = INCLUDE.match(line)
        if included:
            named = _value(included.group("file"), values, resolved, number)
            _read_file(Path(named), values, [*included_by, resolved])
            continue
        assignment = ASSIGNMENT.match(line)
        if assignment is None:
            raise ReleaseEnvironmentError(
                f"{resolved}:{number}: neither an assignment nor an included file: {line}"
            )
        values[assignment.group("name")] = _value(
            assignment.group("value"), values, resolved, number
        )
    return values


def load(
    program: str, environ: dict[str, str] | None = None, *, path: Path | None = None
) -> dict[str, str]:
    """Put the program's file into ``environ`` (the process's by default),
    every name it does not have yet; return what was added."""

    target = os.environ if environ is None else environ
    added = {}
    for name, value in read(program, path=path).items():
        if name not in target or not target[name]:
            target[name] = value
            added[name] = value
    return added


def missing(names: Iterable[str], environ: dict[str, str] | None = None) -> list[str]:
    """The names nothing sets (absent or empty)."""

    source = os.environ if environ is None else environ
    return [name for name in names if not source.get(name)]


def complaint(program: str, missing: Iterable[str], why: str) -> str:
    names = list(missing)
    if not names:
        return ""
    return (
        f"{', '.join(names)} {'is' if len(names) == 1 else 'are'} not set: {why}. "
        f"Put {'it' if len(names) == 1 else 'them'} in {file_of(program)} "
        "(the file may include another with `. file`), or export "
        f"{'it' if len(names) == 1 else 'them'} for this command."
    )


def require(
    program: str, names: Iterable[str], why: str, environ: dict[str, str] | None = None
) -> None:
    """Complain, before anything is done, when a name the command needs is
    set nowhere."""

    lacking = missing(names, environ)
    if lacking:
        raise ReleaseEnvironmentError(complaint(program, lacking, why))
