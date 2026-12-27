#!/usr/bin/env python3
"""Run the Linux service lifecycle tests on a Linux machine from any host.

The systemd backend is verified where systemd runs: a container through
``test_service_linux_docker.py``, or a Linux machine reached over SSH
through this harness, with systemd as on a desktop:

    python application/python/scripts/service_machine_test.py run --host <host> --user root

``run`` performs four steps:

1. wait until SSH answers;
2. sync the working tree (uncommitted changes included) as a tar stream
   over SSH into a folder of the account's home;
3. create a venv there and install the tool from the synced tree
   (``--skip-install`` reuses an existing venv);
4. run the native Linux lifecycle tests remotely and stream their output;
   the exit code is the remote pytest exit code.

The account must have a systemd user session: an SSH login of root has one.
A regular account's ``loginctl enable-linger`` waits for an administrator to
answer on a real machine, so the tests do not run there; the Docker wrapper
keeps the regular account's coverage. The boot case runs only in the Docker
wrapper and is skipped here.

With the build lab (``deploy/aws-build-lab``) the machine's address, port,
and host key come from its variables:

    deploy/aws-build-lab/run.sh --system linux --user root -- \\
        python3 application/python/scripts/service_machine_test.py run
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
INNER_TEST = "application/python/tests/test_service_linux_integration.py"
# Only what the tool and its tests need; the rest of the repository is large.
SYNC_INCLUDES = (
    "core",
    "application",
    "plugins",
    "test",
    "package.json",
    "pyrightconfig.json",
)
SYNC_EXCLUDES = (
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".plugin_cache",
    "build",
    "dist",
    "sessions",
)


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------


def _ssh_base(args: argparse.Namespace) -> list[str]:
    command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]
    if args.known_hosts:
        command.extend(["-o", f"UserKnownHostsFile={args.known_hosts}"])
    if args.key:
        command.extend(["-i", os.path.expanduser(args.key)])
    if args.port:
        command.extend(["-p", str(args.port)])
    command.append(f"{args.user}@{args.host}")
    return command


def _remote(args: argparse.Namespace, command: str, *, timeout: float) -> str:
    result = subprocess.run(
        [*_ssh_base(args), command],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(
            f"remote command failed ({result.returncode}): {command}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


def wait_for_ssh(args: argparse.Namespace, timeout: float = 120.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if (
            subprocess.run(
                [*_ssh_base(args), "echo ok"],
                capture_output=True,
                timeout=20,
                check=False,
            ).returncode
            == 0
        ):
            return
        time.sleep(3.0)
    raise SystemExit(
        f"SSH to {args.user}@{args.host} did not answer within {timeout:.0f}s"
    )


def _tar_filter(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
    parts = set(Path(info.name).parts)
    for exclude in SYNC_EXCLUDES:
        if exclude in parts or info.name.endswith(exclude):
            return None
    return None if info.name.endswith(".pyc") else info


def sync_workspace(args: argparse.Namespace) -> None:
    """Stream the working tree to the machine and unpack it there."""
    workspace = args.workspace
    _remote(args, f'mkdir -p "{workspace}"', timeout=60)
    archive = ROOT / "tmp" / "service-machine-sync.tar.gz"
    archive.parent.mkdir(exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for name in SYNC_INCLUDES:
            entry = ROOT / name
            if entry.exists():
                tar.add(entry, arcname=name, filter=_tar_filter)
    with open(archive, "rb") as handle:
        subprocess.run(
            [*_ssh_base(args), f'tar xzf - -C "{workspace}"'],
            stdin=handle,
            check=True,
            timeout=1800,
        )
    archive.unlink(missing_ok=True)


def install_tool(args: argparse.Namespace) -> None:
    if args.skip_install:
        return
    venv = args.venv
    _remote(args, f'"{args.python}" -m venv "{venv}"', timeout=600)
    _remote(
        args,
        f'"{venv}/bin/python" -m pip install --disable-pip-version-check -q pytest '
        f'-e "{args.workspace}/core/python" -e "{args.workspace}/application/python"',
        timeout=1800,
    )


def run_tests(args: argparse.Namespace) -> int:
    environment = (
        f'export PYTHONPATH="{args.workspace}/core/python:{args.workspace}/application/python"; '
        "export PYTHONUNBUFFERED=1; "
    )
    command = (
        f'cd "{args.workspace}" && '
        + environment
        + f'"{args.venv}/bin/python" -m pytest {INNER_TEST} -q -p no:warnings -rs '
        '-m "integration and service" -x'
    )
    result = subprocess.run(
        [*_ssh_base(args), command],
        text=True,
        timeout=args.timeout,
        check=False,
    )
    return result.returncode


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _port_from(name: str) -> int | None:
    """The port named by an environment variable, as a number; none when unset."""
    value = os.environ.get(name)
    return int(value) if value else None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Linux service lifecycle tests on a Linux machine over SSH."
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")
    sub.required = True
    run = sub.add_parser("run", help="sync, install, and run the Linux lifecycle tests")
    # The build lab tells the machine through these; an option wins.
    run.add_argument(
        "--host",
        default=os.environ.get("CRYSTAL_LATTICE_LINUX_BUILD_HOST"),
        help="Linux host",
    )
    run.add_argument(
        "--user",
        default=os.environ.get("CRYSTAL_LATTICE_LINUX_BUILD_USER"),
        help="an account with a systemd user session (root)",
    )
    run.add_argument(
        "--port", type=int, default=_port_from("CRYSTAL_LATTICE_LINUX_BUILD_PORT")
    )
    run.add_argument("--key", default=os.environ.get("CRYSTAL_LATTICE_LINUX_BUILD_KEY"))
    run.add_argument(
        "--known-hosts", default=os.environ.get("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS")
    )
    run.add_argument("--workspace", default="$HOME/crystal-lattice-service-src")
    run.add_argument("--venv", default="$HOME/crystal-lattice-service-venv")
    run.add_argument("--python", default="python3")
    run.add_argument(
        "--skip-install", action="store_true", help="reuse the existing venv"
    )
    run.add_argument("--timeout", type=float, default=1800.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (args.host and args.user):
        raise SystemExit(
            "Give --host and --user (or run under deploy/aws-build-lab/run.sh, which sets them)"
        )
    wait_for_ssh(args)
    print(f"[machine-test] syncing {ROOT} -> {args.user}@{args.host}:{args.workspace}")
    sync_workspace(args)
    install_tool(args)
    print(f"[machine-test] running {INNER_TEST} on {args.host} as {args.user}")
    return run_tests(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
