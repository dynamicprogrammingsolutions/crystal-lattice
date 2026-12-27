"""Another computer of a target's system, reached over SSH.

One way to reach a build machine for everything that builds on one: the
management application's build (`desktop/crystal-lattice-manage/scripts/
build.py`) and the tool's release command (`application/python/scripts/
release_cli.py`) both call these functions.

A machine is named by an option of the run (`--machine user@host[:port]`,
`--known-hosts`, `--user`, `--host`, `--port`, `--key`, `--workspace`, or
the same with a system's name in front), by the environment of the target's
system (`CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`, `_PORT`, `_KEY`,
`_WORKSPACE`, or the same with `LINUX`; `CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS`
for host keys), or by `CRYSTAL_LATTICE_BUILD_MACHINE`, a `user@host[:port]`
for any system. An address never goes into the repository.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Callable, Mapping

SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]

#: What names a system in a target's own terms.
SYSTEMS = {"win32": "windows", "linux": "linux"}


class MachineError(RuntimeError):
    """A machine that cannot be used; the message is the whole complaint."""


@dataclass(frozen=True)
class Machine:
    """Another computer of the target's system, reached over SSH."""

    user: str
    host: str
    port: int | None = None
    key: str | None = None
    #: Where the tree is placed there: a path, or an expression of its shell.
    workspace: str = ""
    #: A file of known host keys for machines whose keys are new each time.
    known_hosts: str | None = None
    #: The system of the machine, which says how its paths are written.
    system: str = "linux"

    def path(self, *parts: str) -> str:
        """A path on the machine, in its own notation."""
        separator = "\\" if self.system == "windows" else "/"
        return separator.join(
            str(part).rstrip("/\\") for part in (self.workspace, *parts) if str(part)
        )

    @property
    def name(self) -> str:
        return f"{self.user}@{self.host}"


def default_workspace(system: str) -> str:
    """Where a machine keeps the tree when nothing names a place.

    Linux's is an expression of its shell, so that the place belongs to the
    user that is signed in.
    """
    if system == "windows":
        return r"C:\crystal-lattice-build"
    return "$HOME/crystal-lattice-build"


def parse_named(named: str) -> tuple[str, str, str | None]:
    """``user@host[:port]`` into its three parts."""

    user, _, host = named.rpartition("@")
    if not (user and host):
        raise MachineError(
            f"--machine is a user and a host, user@host[:port]: {named!r}"
        )
    host, _, port = host.partition(":")
    return user, host, port or None


def machine_for_system(
    system: str,
    option: Callable[[str], object],
    environ: Mapping[str, str] | None = None,
) -> Machine | None:
    """The machine named for *system*, or None when there is none.

    ``option(name)`` gives an option of this run (``machine``,
    ``known_hosts``, ``user``, ``host``, ``port``, ``key``, ``workspace``).
    An option wins over the environment of the target's system, which wins
    over the environment of any system.
    """

    environ = os.environ if environ is None else environ

    def given(name: str) -> str | None:
        of_system = f"CRYSTAL_LATTICE_{system.upper()}_BUILD_{name.upper()}"
        # The variables of the target's system first, then those of any system.
        return (
            option(name)
            or environ.get(of_system)
            or environ.get(f"CRYSTAL_LATTICE_BUILD_{name.upper()}")
        )

    user, host, port, key, workspace = (
        given(name) for name in ("user", "host", "port", "key", "workspace")
    )
    named = option("machine") or (
        # For any system, when the system's own variables name no machine.
        None
        if (user and host)
        else environ.get("CRYSTAL_LATTICE_BUILD_MACHINE")
    )
    if named:
        user, host, port = parse_named(str(named))
    if not (user and host):
        return None
    known_hosts = option("known_hosts") or environ.get(
        "CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS"
    )
    return Machine(
        user=str(user),
        host=str(host),
        port=int(port) if port else None,  # type: ignore[arg-type]
        key=str(key) if key else None,
        workspace=str(workspace) if workspace else default_workspace(system),
        known_hosts=str(known_hosts) if known_hosts else None,
        system=system,
    )


def ssh_command(machine: Machine) -> list[str]:
    """SSH in batch mode: it must know the machine's host key beforehand
    (`known_hosts`, else the user's own file), and it never prompts."""
    command = ["ssh", *SSH_OPTIONS]
    if machine.known_hosts:
        command += ["-o", f"UserKnownHostsFile={machine.known_hosts}"]
    if machine.port:
        command += ["-p", str(machine.port)]
    if machine.key:
        command += ["-i", str(Path(machine.key).expanduser())]
    return command + [f"{machine.user}@{machine.host}"]


def powershell(script: str) -> list[str]:
    """A PowerShell command for a session that passes through another shell."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-EncodedCommand",
        encoded,
    ]
