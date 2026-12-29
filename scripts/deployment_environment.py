"""Common local settings/options, with no service selection or deployment logic."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
from typing import Callable

import release_environment as environment
from release_environment import ReleaseEnvironmentError


@dataclass(frozen=True)
class Deployment:
    root: Path
    file: Path
    revision: str
    explicit_revision: bool
    check: bool

    def require(self, *names: str) -> None:
        missing = environment.missing(names)
        if missing:
            raise ReleaseEnvironmentError(
                f"{', '.join(missing)} not set: put the required values in "
                f"{self.file}, include a shared target file, or export them."
            )

    def report(self, target: str, scope: str) -> None:
        print(
            f"Configuration: {self.file}\nTarget: {target}\n"
            f"Revision: {self.revision}\nScope: {scope}",
            flush=True,
        )

    def call(self, script: str, *arguments: str) -> int:
        return subprocess.run(
            ["bash", str(self.root / script), *arguments], cwd=self.root
        ).returncode


def load(program: str, root: Path) -> Deployment:
    parser = argparse.ArgumentParser(
        description=f"Deploy {program} using local settings."
    )
    parser.add_argument("--config", type=Path, help="Use another target file.")
    parser.add_argument("--sha", help="Deploy a committed revision (default: HEAD).")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Inspect settings locally, without deploying.",
    )
    options = parser.parse_args()
    file = options.config or environment.file_of(program)
    if options.config and not file.is_file():
        raise ReleaseEnvironmentError(f"Missing deployment configuration: {file}")
    environment.load(program, path=file)
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "rev-parse",
            "--verify",
            f"{options.sha or 'HEAD'}^{{commit}}",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ReleaseEnvironmentError(
            f"Unknown deployment commit: {options.sha or 'HEAD'}"
        )
    return Deployment(
        root, file, result.stdout.strip(), options.sha is not None, options.check
    )


def run(command: Callable[[], int]) -> int:
    try:
        return command()
    except ReleaseEnvironmentError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
