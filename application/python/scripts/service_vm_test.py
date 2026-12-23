#!/usr/bin/env python3
"""Run the Windows service lifecycle tests in a Windows VM from any host.

The Windows backend can only be verified on Windows. This harness drives a
Windows VM (UTM on Apple Silicon, or any Windows host reachable over SSH)
so the native test runs without leaving macOS/Linux:

    python application/python/scripts/service_vm_test.py vm-up --vm "Windows 11"
    python application/python/scripts/service_vm_test.py run --host 192.168.64.5 --user tester
    python application/python/scripts/service_vm_test.py vm-down --vm "Windows 11"

``run`` performs four steps:

1. wait until SSH answers;
2. sync the working tree (uncommitted changes included) as a tar stream
   over SSH into the remote workspace (Windows ships ``tar.exe``);
3. optionally create a venv and install the CLI from the synced tree
   (``--skip-install`` reuses an existing venv);
4. run the native Windows lifecycle test remotely and stream its output;
   the exit code is the remote pytest exit code.

One-time VM setup (manual, see
``application/python/docs/development/service-verification.md``): a Windows
11 ARM VM with OpenSSH Server enabled and key-based login for the user.
Any Windows machine reached over SSH serves too; the build lab
(``deploy/aws-build-lab``) names a cloud machine through
``CRYSTAL_LATTICE_WINDOWS_BUILD_HOST``, ``_USER``, ``_PORT``, ``_KEY``, and
``CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS``, so that its ``run.sh`` needs no options:

    deploy/aws-build-lab/run.sh --system windows -- \
        python application/python/scripts/service_vm_test.py run

UTM control (``vm-up``/``vm-down``/``vm-ip``) uses ``utmctl`` from UTM's
macOS app bundle; set ``UTMCTL`` when it is not found automatically.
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
# Under the user profile: the SSH user is not elevated and cannot create
# directories at the drive root. cmd.exe expands %USERPROFILE% remotely.
DEFAULT_REMOTE_WORKSPACE = r"%USERPROFILE%\crystal-lattice-src"
DEFAULT_REMOTE_VENV = r"%USERPROFILE%\crystal-lattice-venv"
INNER_TEST = "application/python/tests/test_service_windows_integration.py"
# Only what the CLI and its tests need; the rest of the repository is large
# and irrelevant on the VM.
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
UTMCTL_CANDIDATES = (
    "/Applications/UTM.app/Contents/MacOS/utmctl",
    "/Applications/UTM.app/Contents/MacOS/xpc/utmctl",
)


def _utmctl() -> str:
    override = os.environ.get("UTMCTL")
    if override:
        return override
    found = subprocess.run(
        ["which", "utmctl"], capture_output=True, text=True
    ).stdout.strip()
    if found:
        return found
    for candidate in UTMCTL_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    raise SystemExit(
        "utmctl not found; install UTM (brew install --cask utm) or set UTMCTL to its path"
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


def _remote(
    args: argparse.Namespace, command: str, *, timeout: float, check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [*_ssh_base(args), command],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if check and result.returncode != 0:
        raise SystemExit(
            f"remote command failed ({result.returncode}): {command}\n{result.stdout}\n{result.stderr}"
        )
    return result


def wait_for_ssh(args: argparse.Namespace, timeout: float = 300.0) -> None:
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
    """Stream the working tree to the VM and unpack it there."""
    workspace = args.workspace
    _remote(args, f'if not exist "{workspace}" mkdir "{workspace}"', timeout=60)
    archive = ROOT / "tmp" / "service-vm-sync.tar.gz"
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


def install_cli(args: argparse.Namespace) -> None:
    if args.skip_install:
        return
    venv = args.venv
    python = args.python
    remote_python = f'"{venv}\\Scripts\\python.exe"'
    _remote(
        args,
        f'if not exist "{venv}" "{python}" -m venv "{venv}"',
        timeout=600,
    )
    _remote(
        args,
        f'{remote_python} -m pip install --disable-pip-version-check -q pytest -e "{args.workspace}\\core\\python" -e "{args.workspace}\\application\\python"',
        timeout=1800,
    )


def run_tests(args: argparse.Namespace) -> int:
    env_prefix = (
        f"set PYTHONPATH={args.workspace}\\core\\python;{args.workspace}\\application\\python&& "
        f"set PYTHONUNBUFFERED=1&& "
    )
    # SSH sessions start in the user's home directory; run from the workspace.
    command = (
        f'cd /d "{args.workspace}" && '
        + env_prefix
        + f'"{args.venv}\\Scripts\\python.exe" -m pytest {INNER_TEST} -q -p no:warnings -rs '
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
# UTM helpers
# ---------------------------------------------------------------------------


def utm(args: argparse.Namespace, *utm_args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [_utmctl(), *utm_args], capture_output=True, text=True, check=False
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _port_from(name: str) -> int | None:
    """The port named by an environment variable, as a number; none when unset."""
    value = os.environ.get(name)
    return int(value) if value else None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Windows service lifecycle tests in a Windows VM over SSH."
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")
    sub.required = True

    run = sub.add_parser(
        "run", help="sync, install, and run the Windows lifecycle test"
    )
    # The build lab (deploy/aws-build-lab) names its cloud machine through
    # these; an option wins.
    run.add_argument(
        "--host",
        default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST"),
        help="Windows host name or IP",
    )
    run.add_argument(
        "--user",
        default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_USER"),
        help="Windows user with SSH key login",
    )
    run.add_argument(
        "--port", type=int, default=_port_from("CRYSTAL_LATTICE_WINDOWS_BUILD_PORT")
    )
    run.add_argument(
        "--key",
        default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_KEY"),
        help="SSH private key",
    )
    run.add_argument(
        "--known-hosts",
        default=os.environ.get("CRYSTAL_LATTICE_BUILD_KNOWN_HOSTS"),
        help="the machine's host keys",
    )
    run.add_argument("--workspace", default=DEFAULT_REMOTE_WORKSPACE)
    run.add_argument("--venv", default=DEFAULT_REMOTE_VENV)
    run.add_argument(
        "--python", default="python", help="Windows Python used to create the venv"
    )
    run.add_argument(
        "--skip-install", action="store_true", help="reuse the existing venv"
    )
    run.add_argument("--timeout", type=float, default=1800.0)

    for verb, help_text in (
        ("vm-up", "start the UTM VM and print its IP address"),
        ("vm-down", "shut the UTM VM down"),
        ("vm-ip", "print the VM's IP address"),
    ):
        child = sub.add_parser(verb, help=help_text)
        child.add_argument("--vm", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.verb == "vm-up":
        result = utm(args, "start", args.vm)
        if result.returncode != 0:
            print(result.stderr.strip() or result.stdout.strip(), file=sys.stderr)
            return result.returncode
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            ip = utm(args, "ip-address", args.vm).stdout.strip().splitlines()
            if ip:
                print(ip[-1])
                return 0
            time.sleep(2.0)
        print("VM started but no IP address yet", file=sys.stderr)
        return 1
    if args.verb == "vm-down":
        # Ask the guest to shut down; fall back to a power-off event.
        result = utm(args, "stop", args.vm, "--request")
        if result.returncode != 0:
            result = utm(args, "stop", args.vm, "--force")
        return result.returncode
    if args.verb == "vm-ip":
        ip = utm(args, "ip-address", args.vm).stdout.strip().splitlines()
        print(ip[-1] if ip else "")
        return 0 if ip else 1

    if not (args.host and args.user):
        raise SystemExit(
            "Give --host and --user (or run under deploy/aws-build-lab/run.sh, which sets them)"
        )
    wait_for_ssh(args)
    workspace = _remote(args, f"echo {args.workspace}", timeout=30).stdout.strip()
    print(f"[vm-test] syncing {ROOT} -> {args.user}@{args.host}:{workspace}")
    sync_workspace(args)
    install_cli(args)
    print(f"[vm-test] running {INNER_TEST} on {args.host}")
    return run_tests(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
