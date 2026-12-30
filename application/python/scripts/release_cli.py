#!/usr/bin/env python3
"""Build, store and release the command-line tool's archives by commit.

One entry point for every environment (CLIDIST-091): a GitHub runner, this
machine (natively, or under Rosetta for the Intel target), the Linux
container, and a machine over SSH all call the same subcommands.

A build is of a commit, never of a version label. ``build`` checks the
commit's sources out into a scratch worktree, builds one target's archive
from them, runs the target's scenarios against that archive where it was
built, and writes a record beside the archive: digest, size, environment,
time, and the scenarios that passed. No record is written when a scenario
fails or is skipped, because an archive counts only after its scenarios
passed.

    release_cli.py build --target darwin-arm64 [--sha SHA] [--environment local]
    release_cli.py targets
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import partial
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import Any, Callable

from build_runtime_archive import build_with_runtime, find_managed_runtime
from progress import StepLogger

# The preset format is a repository-wide module (both products read it).
REPOSITORY_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(REPOSITORY_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_SCRIPTS))
import release_environment as environment  # noqa: E402
from release_environment import ReleaseEnvironmentError  # noqa: E402

from build_container import (  # noqa: E402  # after the repository's scripts
    ContainerError,
    docker_command,
    ensure_image,
)
from code_signing import SigningError, signing_identity  # noqa: E402
from windows_installer import build_installer, installer_name  # noqa: E402
from build_machine import (  # noqa: E402  # after the repository's scripts
    Machine,
    MachineError,
    machine_for_system,
    powershell,
    ssh_command,
)
from release_base import (  # noqa: E402
    ARCHIVE_PACKAGE,
    ARCHIVE_VARIABLE,
    ENVIRONMENTS,
    RECORD_NAME,
    ROOT,
    build_number,
    TARGETS,
    TARGET_NAMES,
    Lane,
    ReleaseError,
    Target,
    cache_dir,
    commit_of,
    commit_on_origin as commit_is_on_origin,
    fetch_text_with_error,
    file_version,
    git,
    locate_archive,
    python_declared,
    release_checks,
    release_dir,
    run_lanes,
    resolve_commit,
    sha256_of,
    stored_version,
    version_of,
)


def checkout(repo: Path, commit: str) -> Path:
    """A detached scratch worktree of ``commit`` under ``repo/tmp``."""

    parent = Path(os.environ.get("CRYSTAL_RELEASE_WORKTREES") or (repo / "tmp"))
    destination = parent / f"release-src-{commit[:12]}"
    remove_checkout(repo, destination)
    (repo / "tmp").mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "add", "--detach", str(destination), commit)
    return destination


def remove_checkout(repo: Path, source: Path) -> None:
    if not source.exists():
        try:
            git(repo, "worktree", "prune")
        except subprocess.CalledProcessError:
            pass
        return
    try:
        git(repo, "worktree", "remove", "--force", str(source))
    except subprocess.CalledProcessError:
        pass
    shutil.rmtree(source, ignore_errors=True)


def uv_command() -> list[str]:
    if shutil.which("uv"):
        return ["uv"]
    try:
        import uv  # noqa: F401
    except ImportError:
        raise ReleaseError(
            "uv is required to fetch the Python runtime: python -m pip install uv"
        ) from None
    return [sys.executable, "-m", "uv"]


def provision_runtime(request: str, cache: Path, progress: StepLogger) -> Path:
    """The uv-managed runtime ``request`` asks for, installed once under
    ``cache`` and reused by every later build."""

    install_dir = cache / request
    if install_dir.is_dir():
        try:
            return find_managed_runtime(install_dir)
        except RuntimeError:
            shutil.rmtree(install_dir, ignore_errors=True)
    cache.mkdir(parents=True, exist_ok=True)
    # uv reads a request that names an existing path of its working directory
    # as that path, not as a download, and it creates the install directory
    # (named after the request) before it reads the request: so it runs from
    # an empty directory, never from the cache.
    # On Windows, ``uv python install`` registers the interpreter in the user's
    # registry, where the ``py`` launcher lists it: a build's runtime is
    # nobody's Python (2026-12-29: a machine's ``py -0p`` named a runtime
    # under a build's workspace).
    registry = ["--no-registry"] if sys.platform == "win32" else []
    with tempfile.TemporaryDirectory(prefix="crystal-uv-") as empty:
        progress.run_visible(
            [
                *uv_command(),
                "python",
                "install",
                "--install-dir",
                str(install_dir.resolve()),
                *registry,
                "--no-bin",
                "--python-preference",
                "only-managed",
                request,
            ],
            cwd=Path(empty),
        )
    return find_managed_runtime(install_dir)


def runtime_python(runtime: Path) -> Path:
    """The runtime's own interpreter: at its root on Windows (a standalone
    runtime is not a venv), under ``bin`` elsewhere."""

    for candidate in (
        runtime / "python.exe",
        runtime / "Scripts" / "python.exe",
        runtime / "bin" / "python3",
        runtime / "bin" / "python",
    ):
        if candidate.exists():
            return candidate
    raise ReleaseError(f"The runtime {runtime.name} has no interpreter")


def describe_builder(runtime: Path, environment: str) -> dict[str, str | None]:
    """What built the archive. Never the machine's name: only what a reader
    of the record needs to judge the archive."""

    python = runtime_python(runtime)
    try:
        asked = subprocess.run(
            [
                str(python),
                "-c",
                "import platform, sys; "
                "print(platform.machine()); "
                "print('.'.join(str(part) for part in sys.version_info[:3]))",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise ReleaseError(
            f"The runtime {runtime.name} cannot run on this machine "
            f"({platform.system()} {platform.machine()}), so the archive "
            "cannot be built here."
        ) from error
    interpreter_machine, interpreter_version = asked.stdout.split("\n")[:2]
    host_machine = platform.machine()
    uv_version = subprocess.run(
        [*uv_command(), "--version"], check=True, capture_output=True, text=True
    ).stdout.strip()
    return {
        "environment": environment,
        "host_system": platform.system(),
        "host_machine": host_machine,
        "interpreter_machine": interpreter_machine,
        "interpreter_version": interpreter_version,
        "via": (
            "rosetta"
            if platform.system() == "Darwin"
            and host_machine == "arm64"
            and interpreter_machine == "x86_64"
            else None
        ),
        "python_runtime": runtime.name,
        "uv": uv_version,
    }


def run_scenarios(
    source: Path,
    target: Target,
    archive: Path,
    *,
    python: Path,
    progress: StepLogger,
) -> list[dict[str, Any]]:
    """The target's scenarios, run against ``archive`` from the commit's
    own sources, with ``python``: the runtime the archive was built from,
    which reports the target's platform (under Rosetta too). The first
    failure stops the build: nothing is recorded."""

    results: list[dict[str, Any]] = []
    for name in target.scenarios:
        progress.step(f"Scenario {name} against {archive.name}")
        started = time.monotonic()
        try:
            subprocess.run(
                [
                    str(python),
                    str(
                        source
                        / "application"
                        / "python"
                        / "scripts"
                        / "run_distribution_smoke.py"
                    ),
                    name,
                ],
                cwd=str(source),
                env={**os.environ, ARCHIVE_VARIABLE: str(archive)},
                check=True,
            )
        except subprocess.CalledProcessError as error:
            raise ReleaseError(
                f"Scenario {name} failed against {archive.name} (exit code "
                f"{error.returncode}); the archive is not recorded."
            ) from error
        results.append(
            {
                "name": name,
                "result": "passed",
                "seconds": round(time.monotonic() - started, 1),
            }
        )
    return results


def make_record(
    *,
    target: Target,
    commit: str,
    archive: Path,
    builder: dict[str, str | None],
    scenarios: list[dict[str, Any]],
    installer: Path | None = None,
) -> dict[str, Any]:
    return {
        "schema": 1,
        "target": target.name,
        "commit": commit,
        "version": version_of(archive),
        "archive": {
            "name": archive.name,
            "sha256": sha256_of(archive),
            "bytes": archive.stat().st_size,
        },
        # A Windows target's `setup.exe`, made from the archive beside it
        # (from the commits that make it: none before 0.2.8).
        **(
            {
                "installer": {
                    "name": installer.name,
                    "sha256": sha256_of(installer),
                    "bytes": installer.stat().st_size,
                }
            }
            if installer is not None
            else {}
        ),
        "builder": builder,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scenarios": scenarios,
    }


def build(args: argparse.Namespace) -> dict[str, Any]:
    target = TARGETS[args.target]
    repo = Path(args.repo).resolve()
    commit = commit_of(repo, args.sha)
    output = (
        Path(args.output).resolve()
        if args.output
        else release_dir(repo, commit) / target.name
    )
    output.mkdir(parents=True, exist_ok=True)
    # A record of an earlier build must not outlive the archive it described.
    (output / RECORD_NAME).unlink(missing_ok=True)
    progress = StepLogger(
        total_steps=4
        + len(target.scenarios)
        + (1 if target.platform == "windows" else 0)
    )
    # On a machine the commit's tree is already there; here it is checked
    # out into a scratch worktree.
    source = Path(args.source).resolve() if args.source else checkout(repo, commit)
    try:
        progress.step(f"Preparing the Python runtime of {target.name}")
        runtime = provision_runtime(
            target.python, cache_dir(repo, "uv-python"), progress
        )
        builder = describe_builder(runtime, args.environment)

        # On a Mac with the release key named, the code in the package is
        # signed before it is archived: an application that carries the
        # archive can then be notarized (Apple's service looks inside it).
        identity = None
        if target.name.startswith("darwin") and sys.platform == "darwin":
            try:
                identity = signing_identity()
            except SigningError as error:
                raise ReleaseError(str(error)) from error
            if identity:
                builder["runtime_signing_identity"] = identity
                progress.detail(
                    "the code in the package is signed with the release identity "
                    "before it is archived"
                )

        progress.step(f"Building the archive of {target.name} from {commit[:12]}")
        with tempfile.TemporaryDirectory(prefix="crystal-release-build-") as temporary:
            build_with_runtime(
                runtime,
                argparse.Namespace(
                    version=None,
                    platform_name=target.platform,
                    arch=target.arch,
                    output=output,
                ),
                temp_dir=Path(temporary),
                progress=progress,
                root=source,
                pip_cache=cache_dir(repo, "pip-cache"),
                signing_identity=identity,
            )
        archive = locate_archive(output, target)
        installer = None
        if target.platform == "windows":
            # The one-line PowerShell installer and the setup.exe are both
            # offered, and both made when the tool is released: the setup.exe
            # is the archive and install.ps1 as one program, compiled here,
            # on the host that made the archive.
            progress.step(f"Building the Windows installer of {target.name}")
            installer = build_installer(
                archive,
                target=target,
                source=source,
                output=output,
                log=progress.detail,
            )
        # The unpacked package stays in the scratch checkout; the scenarios
        # use the archive.
        shutil.rmtree(source / "build" / ARCHIVE_PACKAGE, ignore_errors=True)

        if args.skip_scenarios:
            progress.detail(
                "scenarios skipped at the caller's request: no record is written"
            )
            return {"archive": str(archive), "record": None}

        scenarios = run_scenarios(
            source,
            target,
            archive,
            python=runtime_python(runtime),
            progress=progress,
        )
        record = make_record(
            target=target,
            commit=commit,
            archive=archive,
            builder=builder,
            scenarios=scenarios,
            installer=installer,
        )
        record_path = output / RECORD_NAME
        record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        progress.detail(f"archive: {archive}")
        progress.detail(f"sha256: {record['archive']['sha256']}")
        if installer is not None:
            progress.detail(f"installer: {installer}")
            progress.detail(f"sha256: {record['installer']['sha256']}")
        progress.detail(f"record: {record_path}")
        return {"archive": str(archive), "record": record}
    finally:
        if not args.source and not args.keep_source:
            remove_checkout(repo, source)


def target_table() -> dict[str, dict[str, Any]]:
    return {
        name: {
            "platform": target.platform,
            "arch": target.arch,
            "python": target.python,
            "suffix": target.suffix,
            "scenarios": list(target.scenarios),
            "runner": target.runner,
        }
        for name, target in TARGETS.items()
    }


def print_targets(args: argparse.Namespace) -> None:
    print(json.dumps(target_table(), indent=2))


def add_build_parser(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    targets = commands.add_parser("targets", help="print the native targets as JSON")
    targets.set_defaults(handler=print_targets)

    build_parser = commands.add_parser(
        "build", help="build one target's archive of one commit"
    )
    build_parser.add_argument("--target", choices=sorted(TARGETS), required=True)
    build_parser.add_argument(
        "--sha", default=None, help="the commit to build (default: HEAD)"
    )
    build_parser.add_argument(
        "--repo",
        type=Path,
        default=ROOT,
        help="the repository to build from (default: the one this command is in)",
    )
    build_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="where the archive and its record go "
        "(default: build/release/<commit>/<target>)",
    )
    build_parser.add_argument(
        "--environment",
        choices=ENVIRONMENTS,
        default="local",
        help="where this build runs, for the record (default: local)",
    )
    build_parser.add_argument(
        "--skip-scenarios",
        action="store_true",
        help="build only: no record is written, so the archive cannot count",
    )
    build_parser.add_argument(
        "--keep-source", action="store_true", help="keep the scratch checkout"
    )
    build_parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="an existing checkout of the commit (a machine's copy of its tree)",
    )
    build_parser.set_defaults(handler=build)


def build_arguments(**given: Any) -> argparse.Namespace:
    """The ``build`` command's options, with their defaults, for a call from
    the driver. Taken from the command's own parser, so that an option the
    build reads is never missing (a hand-made namespace lacked ``source``)."""

    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command")
    add_build_parser(commands)
    arguments = vars(commands.choices["build"].parse_args(["--target", "darwin-arm64"]))
    arguments.update(given)
    return argparse.Namespace(**arguments)


def named_targets(names: list[str], option: str) -> list[str]:
    """The targets ``names`` names, in the order of ``TARGETS``; a
    ``ReleaseError`` naming an unknown one."""

    unknown = [name for name in names if name not in TARGETS]
    if unknown or not names:
        raise ReleaseError(
            f"unknown target(s) in {option}: " + ", ".join(unknown or ["<none>"])
        )
    return [target for target in TARGETS if target in set(names)]


def chosen_targets(given: str | None) -> list[str] | None:
    """The targets of a comma-separated ``--targets``; every target when
    nothing is given."""

    if not given:
        return None
    return named_targets(
        [name.strip() for name in given.split(",") if name.strip()], "--targets"
    )


def selected_targets(args: argparse.Namespace) -> list[str] | None:
    """What ``plan`` and ``run`` are told to build: every ``--target``
    (repeatable) and every name of ``--targets`` (comma-separated); every
    target when neither is given."""

    names = [name for name in (getattr(args, "target", None) or []) if name]
    for given in (getattr(args, "targets", None) or "").split(","):
        if given.strip():
            names.append(given.strip())
    if not names:
        return None
    return named_targets(names, "--target")


def store_put(args: argparse.Namespace) -> dict[str, Any]:
    import build_store

    repo = Path(args.repo).resolve()
    commit = commit_of(repo, args.sha)
    bucket = build_store.resolve_bucket(args.bucket, args.profile)
    result = build_store.put(
        repo,
        commit,
        bucket=bucket,
        targets=chosen_targets(args.targets),
        replace=args.replace,
        dry_run=args.dry_run,
        log=print,
    )
    if not result["stored"]:
        raise ReleaseError(
            f"nothing counts as built for {commit[:12]} under "
            f"{release_dir(repo, commit)}: build a target first"
        )
    return result


def store_get(args: argparse.Namespace) -> dict[str, Any]:
    import build_store

    repo = Path(args.repo).resolve()
    commit = commit_of(repo, args.sha)
    bucket = build_store.resolve_bucket(args.bucket, args.profile)
    targets = chosen_targets(args.targets) or list(TARGETS)
    destination = release_dir(repo, commit)
    missing = build_store.get(commit, destination, bucket=bucket, targets=targets)
    verified = (
        None if missing else build_store.verify_fetched(destination, commit, targets)
    )
    return {
        "commit": commit,
        "bucket": bucket,
        "directory": str(destination),
        "missing": missing,
        "verified": verified,
    }


def store_status(args: argparse.Namespace) -> dict[str, Any]:
    import build_store

    commit = commit_of(Path(args.repo).resolve(), args.sha)
    bucket = build_store.resolve_bucket(args.bucket, args.profile)
    return build_store.status(
        commit, bucket=bucket, targets=chosen_targets(args.targets) or list(TARGETS)
    )


def add_store_parser(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    store = commands.add_parser("store", help="the build store: put, get, status")
    sub = store.add_subparsers(dest="store_command", required=True)
    for name, help_text in (
        ("put", "store what was built for a commit on this machine"),
        ("get", "fetch a commit's archives and records, verified"),
        ("status", "what the store holds for a commit"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument(
            "--sha", default=None, required=name != "put", help="the commit"
        )
        command.add_argument("--repo", type=Path, default=ROOT)
        command.add_argument("--bucket", default=None, help="the store's bucket")
        command.add_argument(
            "--profile",
            choices=("prod", "test"),
            default="prod",
            help="whose stack names the bucket (default: prod)",
        )
        command.add_argument(
            "--targets", default=None, help="comma-separated targets (default: all)"
        )
        command.add_argument("--dry-run", action="store_true")
        if name == "put":
            command.add_argument(
                "--replace",
                action="store_true",
                help="replace an archive that is stored with another digest",
            )
        command.set_defaults(handler=globals()[f"store_{name}"])


# The release side -------------------------------------------------------------

BUILD_WORKFLOW = "build-crystal-lattice-cli.yml"
RELEASE_WORKFLOW = "release-crystal-lattice-cli.yml"
# The workflows are started from this branch, so that the command that
# builds or releases is today's, whatever commit it works on.
TOOLING_REF = "main"
TAG_PREFIX = "crystal-lattice-cli-v"
# What this command can do itself; a preset may name more (the loader knows
# the format), and the driver says so when it meets one it cannot do yet.
AVAILABLE_ENVIRONMENTS = ("local", "github", "machine", "container")
RUN_DISCOVERY_ATTEMPTS = 30
RUN_DISCOVERY_SECONDS = 10
DOWNLOAD_VARIABLES = (
    "CLI_DOWNLOADS_BUCKET",
    "CLI_DOWNLOADS_PREFIX",
    "CLI_DOWNLOADS_BASE_URL",
    "CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID",
)


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["gh", *args], check=check, capture_output=True, text=True
        )
    except FileNotFoundError:
        raise ReleaseError(
            "the GitHub CLI is required for workflows and releases: "
            "https://cli.github.com"
        ) from None


def github_repo(repo: Path) -> str:
    """``owner/name`` of the repository: the workflow's variable, else the
    ``origin`` remote."""

    named = os.environ.get("GITHUB_REPOSITORY")
    if named:
        return named
    try:
        remote = git(repo, "remote", "get-url", "origin")
    except subprocess.CalledProcessError:
        raise ReleaseError(f"{repo} has no origin remote") from None
    matched = re.match(
        r"(?:https://github\.com/|git@github\.com:)([^/]+/[^/]+?)(?:\.git)?$", remote
    )
    if not matched:
        raise ReleaseError(f"cannot read owner/name from the remote {remote!r}")
    return matched.group(1)


#: What of today's tree is laid over a released commit's checkout before a
#: publisher runs: the publishers belong to the mechanism, which moves on (a
#: tag older than an option can still be published or made current); the
#: installers they publish are the commit's own.
PUBLISHERS = ("deploy/aws-cli-downloads", "deploy/aws-manage-downloads")


def with_todays_publishers(source: Path) -> Path:
    """Today's publishers over ``source`` (a commit's checkout)."""

    for name in PUBLISHERS:
        if (ROOT / name).is_dir() and (ROOT / name).resolve() != (
            source / name
        ).resolve():
            shutil.copytree(ROOT / name, source / name, dirs_exist_ok=True)
    return source


def pyproject_at(repo: Path, commit: str) -> str:
    """The text of ``application/python/pyproject.toml`` as ``commit`` has
    it."""

    shown = subprocess.run(
        ["git", "-C", str(repo), "show", f"{commit}:application/python/pyproject.toml"],
        check=True,
        capture_output=True,
        text=True,
    )
    return shown.stdout


def declared_version(repo: Path, commit: str) -> str:
    """The version the commit declares — its ``[tool.crystal-lattice]`` table
    in ``application/python/pyproject.toml`` — in the spelling of files."""

    try:
        numbers = stored_version(pyproject_at(repo, commit))
    except ReleaseError as error:
        raise ReleaseError(
            f"the commit {commit[:12]} declares no release in "
            f"application/python/pyproject.toml ({error})"
        ) from error
    return file_version(numbers)


def python_spelling_at(repo: Path, commit: str) -> str | None:
    """What the commit's ``[project] version`` says: the generated Python
    spelling of its release, which a release checks against the pair."""

    return python_declared(pyproject_at(repo, commit))


def tag_of(version: str) -> str:
    return f"{TAG_PREFIX}{version}"


def remote_tag(repo: Path, tag: str) -> str | None:
    """The commit the origin's tag names, or nothing when the origin has no
    such tag. The origin decides whether a tag exists for a release: one that
    is only local releases nothing, and the workflow's checkout would not
    find it."""

    shown = subprocess.run(
        ["git", "-C", str(repo), "ls-remote", "--tags", "origin", f"refs/tags/{tag}"],
        capture_output=True,
        text=True,
    )
    if shown.returncode != 0:
        raise ReleaseError(
            f"the origin of {repo} could not be asked for the tag {tag}: "
            f"{shown.stderr.strip()}"
        )
    named = None
    for line in shown.stdout.splitlines():
        commit, _, name = line.partition("\t")
        name = name.strip()
        if name == f"refs/tags/{tag}^{{}}":  # an annotated tag: the commit it points to
            return commit
        if name == f"refs/tags/{tag}":
            named = commit
    return named


def commit_of_tag(repo: Path, tag: str) -> str | None:
    shown = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/tags/{tag}^{{commit}}",
        ],
        capture_output=True,
        text=True,
    )
    return shown.stdout.strip() if shown.returncode == 0 else None


def load_preset(repo: Path, name: str | None) -> Any:
    import release_presets

    return release_presets.load("cli", TARGET_NAMES, name=name, repo=repo)


def store_report(commit: str, bucket: str) -> dict[str, Any]:
    import build_store

    return build_store.status(commit, bucket=bucket)


#: The domain of each profile, as `deploy/aws-cli-downloads/lib/common.sh`
#: defaults it; the tool's files are served under `/crystal-lattice-cli`
#: there. A workflow passes the stack's own value, the tool's base, in
#: `CLI_DOWNLOADS_BASE_URL`.
DOMAIN_OF_PROFILE = {
    "prod": "https://download.crystallattice.dev",
    "test": "https://download.crystallattice.dev.dynamicprogrammingsolutions.com",
}
DOWNLOADS_PATH = "crystal-lattice-cli"


def download_base_url(args: argparse.Namespace) -> str:
    """Where the tool's files are served: the tool's base, its latest.txt
    beside them. (The domain alone was the default until 2026-12-29, and the
    workflow was given the tool's base: the same command read
    `/crystal-lattice-cli/latest.txt` from the first and
    `/crystal-lattice-cli/crystal-lattice-cli/latest.txt` from the second.)"""

    given = os.environ.get("CLI_DOWNLOADS_BASE_URL")
    base = given or f"{DOMAIN_OF_PROFILE[args.profile]}/{DOWNLOADS_PATH}"
    return base.rstrip("/")


def missing_of(report: dict[str, Any]) -> list[str]:
    """What the store lacks for a release: the targets that are not stored."""

    return [
        f"{name} ({state['state']})"
        for name, state in report["targets"].items()
        if state["state"] != "stored"
    ]


def current_version_at(base_url: str, *, attempts: int = 3) -> str | None:
    """The version the domain's `latest.txt` names, or nothing when it could
    not be read, or names none (``current_version_read`` says which)."""

    return current_version_read(base_url, attempts=attempts)[0]


def current_version_read(
    base_url: str, *, attempts: int = 3
) -> tuple[str | None, str | None]:
    """The version the domain's `latest.txt` names, or nothing and why: the
    text could not be read (the last read's error), or names none. The text
    is asked for up to *attempts* times, five seconds apart: the release's
    own workflow reads it seconds after it was written and the distribution
    invalidated, and the reads failed there without a word of the cause
    (2026-12-29, runs 52633018945 and 52634324844)."""

    why = "it names none"
    for attempt in range(1, attempts + 1):
        shown, error = fetch_text_with_error(f"{base_url}/latest.txt")
        if shown and shown.strip():
            return shown.strip().removeprefix(f"{TAG_PREFIX}"), None
        why = f"it could not be read ({error})" if error else "it names none"
        if attempt < attempts:
            time.sleep(5)
    return None, why


def machine_answers(machine: Machine) -> str | None:
    """Nothing when the machine answers over SSH; a complaint when it does
    not. The address stays out of the complaint's first words: it is named
    by the machine's own settings.

    The login runs no command: whether SSH admits the account is the whole
    question, and no command is the same on every shell (``true`` is not a
    command on Windows, whose machines this probe called "not answering")."""

    try:
        answered = subprocess.run(
            [
                *ssh_command(machine),
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=5",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=40,
        )
    except FileNotFoundError:
        return "ssh is not installed here"
    except subprocess.TimeoutExpired:
        return "the machine did not answer in time"
    if answered.returncode != 0:
        lines = [line for line in answered.stderr.splitlines() if line.strip()]
        reason = lines[-1].strip() if lines else f"exit code {answered.returncode}"
        return f"the machine does not answer ({reason})"
    return None


def preflight(
    args: argparse.Namespace,
    commit: str,
    version: str,
    missing: list[str],
    to_build: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The checks before a release of ``commit``, with this command's facts:
    the store, the tag on the origin, the download domain of the profile,
    and what this machine would need to build what is missing."""

    repo = Path(args.repo).resolve()
    base = download_base_url(args)

    def probe(where: str, target: str) -> str | None:
        if where == "local":
            try:
                uv_command()
            except ReleaseError as error:
                return str(error)
            if TARGETS[target].platform == "darwin":
                lacking = environment.missing(environment.APPLE)
                if lacking:
                    return environment.complaint(
                        "cli", lacking, f"{target} is signed on this Mac"
                    )
            return None
        if where == "machine":
            named = TARGETS[target]
            machine = machine_for_target(named, args)
            if machine is None:
                return (
                    f"no machine is named for {target}: give --machine user@host "
                    f"(or CRYSTAL_LATTICE_{named.platform.upper()}_BUILD_HOST and _USER)"
                )
            return machine_answers(machine)
        if where == "container":
            try:
                docker_command()
            except ContainerError as error:
                return str(error)
            return None
        return f"the {where} environment does not build the tool yet"

    return release_checks(
        version=version,
        tag=tag_of(version),
        commit=commit,
        missing=missing,
        tag_on_origin=lambda: remote_tag(repo, tag_of(version)),
        base_url=base,
        first_file=f"crystal-lattice-cli/{ARCHIVE_PACKAGE}-v{version}-darwin-arm64.tar.gz",
        current_version=lambda: current_version_at(base),
        to_build=to_build,
        probe=probe,
        commit_on_origin=lambda: commit_is_on_origin(repo, commit),
        python_spelling=lambda: python_spelling_at(repo, commit),
    )


def cannot_release(commit: str, checks: dict[str, Any]) -> str:
    """The complaint of a release that may not start, in the order of the
    checks: the store first, with the names of what it lacks."""

    parts = []
    for check in checks["checks"]:
        if not (check["blocking"] and check["ok"] is False):
            continue
        if check["name"].startswith("the store"):
            parts.append(
                f"the store does not hold a complete build of {commit[:12]}: "
                + check["detail"].removeprefix("missing: ")
            )
        else:
            parts.append(check["detail"])
    return "; ".join(parts)


def plan_of(
    repo: Path,
    commit: str,
    *,
    preset: str | None,
    bucket: str | None,
    targets: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Where each target of the commit is built, and whether it is already
    in the store or built on this machine. The build matrix lists the
    GitHub targets that are not stored yet, or all of them when ``force``."""

    chosen = load_preset(repo, preset)
    report = store_report(commit, bucket) if bucket else None
    planned: dict[str, Any] = {}
    for name, placement in chosen.targets.items():
        if targets is not None and name not in targets:
            continue
        stored = (
            report is not None
            and report["targets"].get(name, {}).get("state") == "stored"
        )
        planned[name] = {
            "where": placement.where,
            "via": placement.via,
            "available": placement.where in AVAILABLE_ENVIRONMENTS,
            "stored": stored,
            "built_here": (release_dir(repo, commit) / name / RECORD_NAME).is_file(),
        }
    matrix = [
        {"target": name, "runner": TARGETS[name].runner}
        for name, state in planned.items()
        if state["where"] == "github" and (force or not state["stored"])
    ]
    return {
        "commit": commit,
        "version": declared_version(repo, commit),
        "preset": {
            "name": chosen.name,
            "description": chosen.description,
            "parallel": chosen.parallel,
        },
        "targets": planned,
        "matrix": {"include": matrix},
        "complete": report["complete"] if report else None,
        "missing": missing_of(report) if report else None,
    }


def run_ids(workflow: str, slug: str, commit: str, event: str) -> list[str]:
    """The ids of the workflow's runs. A tag's push run carries the released
    commit as its head; a run started by hand carries the head of the branch
    it was started from, so only push runs are looked up by commit (the
    others are told apart by what appeared since)."""

    scope = ["--commit", commit] if event == "push" else ["--branch", TOOLING_REF]
    listed = gh(
        "run",
        "list",
        "--repo",
        slug,
        "--workflow",
        workflow,
        "--event",
        event,
        *scope,
        "--limit",
        "20",
        "--json",
        "databaseId",
        "--jq",
        ".[].databaseId",
    )
    return [line for line in listed.stdout.split() if line]


def wait_for_run(
    workflow: str, slug: str, commit: str, before: list[str], event: str
) -> str:
    """The id of the run that appeared for ``commit`` since ``before``."""

    for attempt in range(RUN_DISCOVERY_ATTEMPTS):
        fresh = [
            run for run in run_ids(workflow, slug, commit, event) if run not in before
        ]
        if fresh:
            return fresh[0]
        if attempt + 1 < RUN_DISCOVERY_ATTEMPTS:
            time.sleep(RUN_DISCOVERY_SECONDS)
    raise ReleaseError(
        f"no run of {workflow} appeared for {commit[:12]} "
        f"({RUN_DISCOVERY_ATTEMPTS * RUN_DISCOVERY_SECONDS} seconds)"
    )


def dispatch(
    workflow: str,
    slug: str,
    commit: str,
    inputs: dict[str, str],
    *,
    event: str,
    before: list[str],
    dry_run: bool,
    watch: bool,
) -> dict[str, Any]:
    command = [
        "gh",
        "workflow",
        "run",
        workflow,
        "--repo",
        slug,
        "--ref",
        TOOLING_REF,
        *[part for name, value in inputs.items() for part in ("-f", f"{name}={value}")],
    ]
    if dry_run:
        print(" ".join(command))
        return {"dispatched": False, "command": command[1:]}
    gh(*command[1:])
    run_id = wait_for_run(workflow, slug, commit, before, event)
    if watch:
        watch_run(slug, workflow, run_id)
    return {"dispatched": True, "run_id": run_id}


def watch_run(slug: str, workflow: str, run_id: str) -> None:
    """Follow a run as it goes (its progress is the caller's to see), and
    name it when it fails."""

    watched = subprocess.run(
        ["gh", "run", "watch", run_id, "--repo", slug, "--exit-status"]
    )
    if watched.returncode == 0:
        return
    # The watch itself can fail — this machine lost its network on
    # 2026-12-28 while a run went on to succeed — so the run is asked.
    url = f"https://github.com/{slug}/actions/runs/{run_id}"
    asked = gh(
        "run",
        "view",
        run_id,
        "--repo",
        slug,
        "--json",
        "status,conclusion",
        check=False,
    )
    if asked.returncode != 0:
        raise ReleaseError(
            f"the run of {workflow} could not be followed (GitHub did not answer: "
            f"{(asked.stderr or '').strip()[-120:]}): what it stored is what counts "
            f"— build again, and look at {url}"
        )
    import json

    try:
        state = json.loads(asked.stdout or "{}")
    except json.JSONDecodeError:
        state = {}
    if state.get("conclusion") == "success":
        return
    raise ReleaseError(f"the run of {workflow} ended with a failure: {url}")


def plan(args: argparse.Namespace) -> dict[str, Any]:
    """Where each target is built, whether the store has it, and — unless the
    store was left out — everything a release of the commit will require
    (``release``: ``ready``, what blocks, what this machine could build)."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    planned = plan_of(
        repo,
        commit,
        preset=args.preset,
        bucket=None if args.without_store else build_bucket(args),
        targets=selected_targets(args),
        force=args.force,
    )
    planned["release"] = (
        None
        if planned["missing"] is None
        else preflight(
            args,
            commit,
            str(planned["version"]),
            planned["missing"],
            {
                name: state["where"]
                for name, state in planned["targets"].items()
                if not state["stored"]
            },
        )
    )
    return planned


def build_bucket(args: argparse.Namespace) -> str:
    import build_store

    return build_store.resolve_bucket(args.bucket, args.profile)


def status(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    commit = commit_of(repo, args.sha)
    report = store_report(commit, build_bucket(args))
    directory = release_dir(repo, commit)
    return {
        "commit": commit,
        "version": declared_version(repo, commit) if (repo / ".git").exists() else None,
        "store": report,
        "built_here": [
            target
            for target in TARGET_NAMES
            if (directory / target / RECORD_NAME).is_file()
        ],
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    """The driver: build the preset's local targets here, its container
    targets in the Linux container, and its machine targets on their
    machines, store them, have the build workflow build its GitHub targets
    for the same commit, and say what the store holds afterwards."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    bucket = build_bucket(args)
    planned = plan_of(
        repo,
        commit,
        preset=args.preset,
        bucket=bucket,
        targets=selected_targets(args),
    )
    todo = [name for name, state in planned["targets"].items() if not state["stored"]]
    beyond = [
        f"{name} ({planned['targets'][name]['where']})"
        for name in todo
        if not planned["targets"][name]["available"]
    ]
    if beyond:
        raise ReleaseError(
            "this command cannot build yet: "
            + ", ".join(beyond)
            + "; it can build "
            + ", ".join(AVAILABLE_ENVIRONMENTS)
        )
    here = [name for name in todo if planned["targets"][name]["where"] == "local"]
    there = [name for name in todo if planned["targets"][name]["where"] == "github"]
    inside = [name for name in todo if planned["targets"][name]["where"] == "container"]
    if there and not args.dry_run and not commit_is_on_origin(repo, commit):
        raise ReleaseError(
            f"{commit[:12]} is not on the origin, and GitHub builds "
            + ", ".join(there)
            + " from there: push the commit before building"
        )
    elsewhere = [
        name for name in todo if planned["targets"][name]["where"] == "machine"
    ]
    if args.dry_run:
        containers: dict[str, Any] = {}
        for name in here:
            print(f"{name}: would build here from {commit[:12]}")
        for name in inside:
            containers[name] = build_in_container(
                repo, commit, TARGETS[name], dry_run=True
            )
        machines: dict[str, Any] = {}
        for name in elsewhere:
            machine = machine_for_target(TARGETS[name], args)
            if machine is None:
                raise ReleaseError(
                    f"{name} is built on a machine: give --machine user@host (or "
                    f"CRYSTAL_LATTICE_{TARGETS[name].platform.upper()}_BUILD_HOST and _USER)"
                )
            machines[name] = build_on_machine(
                repo, commit, TARGETS[name], machine, dry_run=True
            )
        workflow = (
            _github_lane(args, planned, repo, commit, bucket, there)()
            if there
            else None
        )
        return {
            "commit": commit,
            "planned": planned,
            "machines": machines,
            "containers": containers,
            "workflow": workflow,
        }

    def store(targets: list[str]) -> None:
        # What an environment built goes to the store when that environment
        # is done; GitHub's targets are stored by its workflow.
        if targets:
            import build_store

            build_store.put(repo, commit, bucket=bucket, targets=targets, log=print)

    def local_lane() -> list[str]:
        # One after another: the local targets share the checkout and the caches.
        for name in here:
            build(
                build_arguments(target=name, sha=commit, repo=repo, environment="local")
            )
        store(here)
        return here

    def container_lane(name: str) -> dict[str, Any]:
        built = build_in_container(repo, commit, TARGETS[name])
        store([name])
        return built

    def machine_lane(name: str) -> dict[str, Any]:
        machine = machine_for_target(TARGETS[name], args)
        if machine is None:
            raise ReleaseError(
                f"{name} is built on a machine: give --machine user@host (or "
                f"CRYSTAL_LATTICE_{TARGETS[name].platform.upper()}_BUILD_HOST and _USER)"
            )
        built = build_on_machine(repo, commit, TARGETS[name], machine)
        store([name])
        return built

    # One environment at a time, in the order of the first releases: here,
    # in the container, on the machines, then GitHub, which is followed to
    # its end. Together (the preset's ``parallel``): at once, GitHub first,
    # since it takes the longest and nothing waits for it before building
    # elsewhere.
    lanes: list[Lane] = []
    if here:
        lanes.append(("local", local_lane))
    lanes.extend(
        (f"container:{name}", partial(container_lane, name)) for name in inside
    )
    lanes.extend((f"machine:{name}", partial(machine_lane, name)) for name in elsewhere)
    github: Lane | None = (
        ("github", _github_lane(args, planned, repo, commit, bucket, there))
        if there
        else None
    )
    together = bool(planned["preset"].get("parallel")) and not getattr(
        args, "sequential", False
    )
    ordered = (
        ([github, *lanes] if github else lanes)
        if together
        else [*lanes, *([github] if github else [])]
    )
    done = run_lanes(
        ordered, together=together, lane_dir=release_dir(repo, commit) / "lanes"
    )
    made = [*sorted(inside), *sorted(elsewhere), *here]
    return {
        "commit": commit,
        "built_here": here,
        "built_in_containers": {name: done[f"container:{name}"] for name in inside},
        "built_on_machines": {name: done[f"machine:{name}"] for name in elsewhere},
        "stored": made,
        "workflow": done.get("github"),
        "store": store_report(commit, bucket) if not args.no_wait else None,
    }


def _github_lane(
    args: argparse.Namespace,
    planned: dict[str, Any],
    repo: Path,
    commit: str,
    bucket: str,
    there: list[str],
) -> Callable[[], dict[str, Any]]:
    """The lane that starts the build workflow for the GitHub targets and,
    unless told not to, follows it to its end."""

    def start() -> dict[str, Any]:
        return dispatch(
            BUILD_WORKFLOW,
            github_repo(repo),
            commit,
            {
                "sha": commit,
                "preset": planned["preset"]["name"],
                "targets": ",".join(there),
            },
            event="workflow_dispatch",
            before=(
                []
                if args.dry_run
                else run_ids(
                    BUILD_WORKFLOW, github_repo(repo), commit, "workflow_dispatch"
                )
            ),
            dry_run=args.dry_run,
            watch=not args.no_wait,
        )

    return start


def release(args: argparse.Namespace) -> dict[str, Any]:
    """Release a commit that is completely in the store: by its tag, which
    starts the release workflow (it builds nothing). The checks are those of
    ``plan``; the ones that block stop here, with their reasons."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    bucket = build_bucket(args)
    report = store_report(commit, bucket)
    declared = declared_version(repo, commit)
    checks = preflight(args, commit, declared, missing_of(report))
    if not checks["ready"]:
        raise ReleaseError(cannot_release(commit, checks))
    stored = next(
        (
            str(state["version"])
            for state in report["targets"].values()
            if state.get("version")
        ),
        declared,
    )
    if stored != declared:
        raise ReleaseError(
            f"the archives of {commit[:12]} declare version {stored}, the commit "
            f"declares {declared}: a release tags the commit it was built from"
        )
    tag = tag_of(declared)
    slug = github_repo(repo)
    existing = remote_tag(repo, tag)
    if existing is not None:
        workflow = dispatch(
            RELEASE_WORKFLOW,
            slug,
            commit,
            {"tag": tag},
            event="workflow_dispatch",
            before=(
                []
                if args.dry_run
                else run_ids(RELEASE_WORKFLOW, slug, commit, "workflow_dispatch")
            ),
            dry_run=args.dry_run,
            watch=not args.no_wait,
        )
        return {"commit": commit, "tag": tag, "existed": True, "workflow": workflow}
    if args.dry_run:
        print(f"git tag {tag} {commit}")
        print(f"git push origin refs/tags/{tag}")
        return {"commit": commit, "tag": tag, "existed": False, "workflow": None}
    # A tag of this name may already be here, made for a rehearsal: it is
    # pushed when it names this commit, and refused when it names another.
    local = commit_of_tag(repo, tag)
    if local is None:
        git(repo, "tag", tag, commit)
    elif local != commit:
        raise ReleaseError(
            f"the local tag {tag} names another commit ({local[:12]}); remove it first"
        )
    pushed = subprocess.run(
        ["git", "-C", str(repo), "push", "origin", f"refs/tags/{tag}"],
        capture_output=True,
        text=True,
    )
    if pushed.returncode != 0:
        raise ReleaseError(f"the tag could not be pushed: {pushed.stderr.strip()}")
    run_id = wait_for_run(RELEASE_WORKFLOW, slug, commit, [], "push")
    if not args.no_wait:
        watch_run(slug, RELEASE_WORKFLOW, run_id)
    return {
        "commit": commit,
        "tag": tag,
        "existed": False,
        "workflow": {"dispatched": True, "run_id": run_id},
    }


def expected_archives(version: str) -> list[str]:
    return sorted(
        f"{ARCHIVE_PACKAGE}-v{version}-{name}{target.suffix}"
        for name, target in TARGETS.items()
    )


def expected_installers(version: str) -> list[str]:
    """The Windows installers of a release: one per Windows target."""

    return sorted(
        installer_name(version, target)
        for target in TARGETS.values()
        if target.platform == "windows"
    )


def expected_assets(version: str) -> list[str]:
    return sorted([*expected_archives(version), *expected_installers(version)])


def assets_to_send(
    tag: str, assets: Path, names: list[str], slug: str, *, dry_run: bool
) -> list[str]:
    """The files the GitHub Release does not hold with the same size yet. A
    repeated release leaves the assets it uploaded before as they are. What
    cannot be read is sent."""

    if dry_run:
        return list(names)
    shown = gh("release", "view", tag, "--repo", slug, "--json", "assets", check=False)
    if shown.returncode != 0:
        return list(names)
    try:
        held = {
            str(item["name"]): item.get("size")
            for item in json.loads(shown.stdout).get("assets", [])
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        return list(names)
    return [name for name in names if held.get(name) != (assets / name).stat().st_size]


def release_on_github(
    tag: str, assets: Path, slug: str, *, draft: bool, dry_run: bool
) -> dict[str, Any]:
    """The GitHub Release with the six archives and the two Windows
    installers, created as a draft, filled, checked, and published unless
    ``draft``."""

    expected = expected_assets(tag[len(TAG_PREFIX) :])
    held = sorted(path.name for path in assets.iterdir() if path.is_file())
    if held != expected:
        raise ReleaseError(
            f"the files at hand are {held}, not the six archives and the two "
            f"installers of the tag: {expected}"
        )
    commands: list[list[str]] = []

    def call(*args: str) -> str:
        commands.append(list(args))
        return "" if dry_run else gh(*args).stdout

    # Read-only, so a dry run may ask too.
    exists = gh("release", "view", tag, "--repo", slug, check=False).returncode == 0
    if not exists:
        call(
            "release",
            "create",
            tag,
            "--repo",
            slug,
            "--verify-tag",
            "--draft",
            "--generate-notes",
        )
    to_send = (
        expected
        if not exists
        else assets_to_send(tag, assets, expected, slug, dry_run=dry_run)
    )
    if to_send:
        call(
            "release",
            "upload",
            tag,
            *[str(assets / name) for name in to_send],
            "--repo",
            slug,
            "--clobber",
        )
    if not dry_run:
        published = sorted(
            line
            for line in gh(
                "release",
                "view",
                tag,
                "--repo",
                slug,
                "--json",
                "assets",
                "--jq",
                ".assets[].name",
            ).stdout.splitlines()
            if line
        )
        if published != expected:
            raise ReleaseError(
                f"the GitHub Release {tag} holds {published}, not the six archives "
                "and the two installers"
            )
    if not draft:
        call("release", "edit", tag, "--repo", slug, "--draft=false", "--latest")
    return {"tag": tag, "draft": draft, "commands": commands}


def downloads_command(
    source: Path,
    assets: Path,
    version: str,
    *,
    profile: str,
    environ: dict[str, str],
    keep_current: bool = False,
    current_only: bool = False,
) -> list[str]:
    """The existing publisher, run from the commit's own sources. With the
    download domain's variables in the environment (a workflow) they are
    passed; otherwise the publisher reads the profile's stack (here)."""

    command = [
        "bash",
        str(source / "deploy" / "aws-cli-downloads" / "publish-assets.sh"),
        "--version",
        version,
    ]
    if not current_only:
        command += ["--assets-dir", str(assets)]
    if keep_current:
        command.append("--keep-current")
    if current_only:
        command.append("--current-only")
    if all(environ.get(name) for name in DOWNLOAD_VARIABLES) and environ.get(
        "AWS_REGION"
    ):
        command += [
            "--region",
            environ["AWS_REGION"],
            "--bucket",
            environ[DOWNLOAD_VARIABLES[0]],
            "--prefix",
            environ[DOWNLOAD_VARIABLES[1]],
            "--base-url",
            environ[DOWNLOAD_VARIABLES[2]],
            "--distribution-id",
            environ[DOWNLOAD_VARIABLES[3]],
        ]
    else:
        command += ["--profile", profile]
    return command


def publish(args: argparse.Namespace) -> dict[str, Any]:
    """What the release workflow runs: take the commit's six archives and
    two Windows installers from the store, verify them, give them the
    GitHub Release, and publish them to the download domain. ``--draft`` stops before the release is
    published and before the domain is touched."""

    import build_store

    repo = Path(args.repo).resolve()
    if not args.tag.startswith(TAG_PREFIX):
        raise ReleaseError(f"{args.tag!r} is not a version tag ({TAG_PREFIX}...)")
    version = args.tag[len(TAG_PREFIX) :]
    commit = commit_of_tag(repo, args.tag)
    if commit is None:
        raise ReleaseError(f"{repo} has no tag {args.tag}")
    declared = declared_version(repo, commit)
    if version != declared:
        raise ReleaseError(
            f"the tag names version {version}, the commit declares {declared}"
        )
    bucket = build_bucket(args)
    report = build_store.status(commit, bucket=bucket)
    if not report["complete"]:
        raise ReleaseError(
            f"the store does not hold a complete build of {commit[:12]}: "
            + ", ".join(
                f"{name} ({state['state']})"
                for name, state in report["targets"].items()
                if state["state"] != "stored"
            )
        )
    destination = release_dir(repo, commit)
    missing = build_store.get(commit, destination, bucket=bucket)
    if missing:
        raise ReleaseError(f"not in the store: {', '.join(missing)}")
    verified = build_store.verify_fetched(destination, commit)
    if verified["version"] != version:
        raise ReleaseError(
            f"the archives in the store declare {verified['version']}, the tag {version}"
        )
    # The GitHub Release and the publisher take the files in one folder.
    assets = destination / "publish"
    shutil.rmtree(assets, ignore_errors=True)
    assets.mkdir(parents=True)
    for target in TARGET_NAMES:
        built = build_store.built_in(destination / target, commit, target)
        shutil.copyfile(built.archive, assets / built.archive.name)
        if built.installer is not None:
            shutil.copyfile(built.installer, assets / built.installer.name)
    slug = args.github_repo or github_repo(repo)
    on_github = release_on_github(
        args.tag, assets, slug, draft=args.draft, dry_run=args.dry_run
    )
    downloads: list[str] | None = None
    if not args.draft and not args.skip_downloads:
        # The installers published with the archives are the commit's own;
        # the publisher is today's.
        source = with_todays_publishers(checkout(repo, commit))
        try:
            downloads = downloads_command(
                source,
                assets,
                version,
                profile=args.profile,
                environ=dict(os.environ),
                keep_current=args.no_current,
            )
            if args.dry_run:
                print(" ".join(downloads))
                downloads = None
            else:
                published = subprocess.run(
                    downloads, env={**os.environ, "ALLOW_AWS_DEPLOY": "1"}
                )
                if published.returncode != 0:
                    raise ReleaseError(
                        f"the publisher failed with exit code {published.returncode}"
                    )
        finally:
            remove_checkout(repo, source)
    return {
        "commit": commit,
        "tag": args.tag,
        "version": version,
        "assets": str(assets),
        "github": on_github,
        "downloads": downloads,
        # None when nothing was or would be published to the domain.
        "current": (None if args.draft or args.skip_downloads else not args.no_current),
    }


def current(args: argparse.Namespace) -> dict[str, Any]:
    """Make a published version the current one: the one-line installers
    install it from now on. Nothing is built, and no archive is uploaded;
    the installers published with the marker are the released commit's own."""

    version = args.version
    tag = tag_of(version)
    repo = Path(args.repo).resolve()
    commit = commit_of_tag(repo, tag)
    if commit is None:
        raise ReleaseError(
            f"{repo} has no tag {tag}: only a released version can be made current"
        )
    where = (
        Path("<the released commit's tree>")
        if args.dry_run
        else with_todays_publishers(checkout(repo, commit))
    )
    try:
        command = downloads_command(
            where,
            where,
            version,
            profile=args.profile,
            environ=dict(os.environ),
            current_only=True,
        )
        if args.dry_run:
            print(" ".join(command))
            return {"version": version, "command": command, "made_current": False}
        published = subprocess.run(command, env={**os.environ, "ALLOW_AWS_DEPLOY": "1"})
        if published.returncode != 0:
            raise ReleaseError(
                f"the publisher failed with exit code {published.returncode}"
            )
        return {"version": version, "command": command, "made_current": True}
    finally:
        if not args.dry_run:
            remove_checkout(repo, where)


# The website's release metadata ------------------------------------------------

#: The website reads `src/content/releases/cli.yaml` from the download domain
#: when it is built; the release writes it here, from the released commit's
#: records in the store, so that no page carries a second copy of an address
#: or a digest. (Until the tool's 0.2.7 the application's release wrote it.)
SITE_RELEASES = Path("landing_page/src/content/releases")
#: The targets in the order the document always listed them: the Macs, Linux,
#: then Windows.
SITE_TARGETS = (
    "darwin-arm64",
    "darwin-amd64",
    "linux-amd64",
    "linux-arm64",
    "windows-amd64",
    "windows-arm64",
)


def quoted(value: Any) -> str:
    return json.dumps(str(value))


def release_yaml(document: dict[str, Any]) -> str:
    """The metadata as YAML a person can read and diff."""

    lines = [
        f"product: {quoted(document['product'])}",
        f"version: {quoted(document['version'])}",
    ]
    if document.get("buildNumber") is not None:
        lines.append(f"buildNumber: {int(document['buildNumber'])}")
    lines.append(f"tag: {quoted(document['tag'])}")
    unsigned = document.get("unsigned") or []
    lines.append("unsigned:" + ("" if unsigned else " []"))
    for item in unsigned:
        lines.append(f"  - {quoted(item)}")
    lines.append("files:")
    for file in document["files"]:
        lines += [
            f"  - target: {quoted(file['target'])}",
            f"    form: {quoted(file['form'])}",
            f"    kind: {quoted(file['kind'])}",
            f"    name: {quoted(file['name'])}",
            f"    url: {quoted(file['url'])}",
            f"    bytes: {int(file['bytes'])}",
            f"    sha256: {quoted(file['sha256'])}",
        ]
    return "\n".join(lines) + "\n"


def tool_document(version: str, url: str, records: dict[str, Any]) -> dict[str, Any]:
    """The website's document for a released version: its archives and its
    Windows installers, with the digests the store's records name. The build
    number is written for a version that has one beyond the first."""

    files = []
    # The archives first, as the document always listed them; then the
    # installers, from the records that name them.
    for form in ("archive", "installer"):
        for target in SITE_TARGETS:
            item = records["targets"].get(target, {}).get(form)
            if item is None:
                continue
            files.append(
                {
                    "target": target,
                    "form": form,
                    "kind": form,
                    "name": item["name"],
                    "url": f"{url}/{item['name']}",
                    "bytes": item.get("bytes") or 0,
                    "sha256": item["sha256"],
                }
            )
    document: dict[str, Any] = {
        "product": "Crystal Lattice CLI",
        "version": version,
        "tag": tag_of(version),
        "unsigned": [],
        "files": files,
    }
    build = build_number(version)
    if build > 1:
        document["buildNumber"] = build
    return document


def site(args: argparse.Namespace) -> dict[str, Any]:
    """Write the website's document for the tool: the version the download
    domain names as current, with the digests of the commit its tag names.
    ``--dry-run`` writes nothing."""

    repo = Path(args.repo).resolve()
    base = download_base_url(args).rstrip("/")
    version, why = current_version_read(base)
    if not version:
        raise ReleaseError(
            f"the download domain at {base} names no current version: {why}"
        )
    tag_commit = commit_of_tag(repo, tag_of(version))
    if tag_commit is None:
        raise ReleaseError(f"{repo} has no tag {tag_of(version)}")
    records = store_report(tag_commit, build_bucket(args))
    document = tool_document(version, base, records)
    path = Path(args.output) / "cli.yaml"
    if not args.dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(release_yaml(document), encoding="utf-8")
    return {
        "dry_run": args.dry_run,
        "written": {
            "cli": {
                "path": str(path),
                "version": document["version"],
                "buildNumber": document.get("buildNumber", 1),
                "files": len(document["files"]),
            }
        },
    }


# Machines ----------------------------------------------------------------------

#: The command's own files, laid over the commit's tree on a machine: the
#: command is today's, whatever commit it builds.
TOOLING = (
    "scripts/code_signing.py",
    "application/python/scripts/windows_installer.py",
    "application/python/scripts/release_cli.py",
    "application/python/scripts/release_base.py",
    "application/python/scripts/build_store.py",
    "application/python/scripts/build_runtime_archive.py",
    "application/python/scripts/progress.py",
    "scripts/build_container.py",
    "scripts/build_machine.py",
    "scripts/release_presets.py",
)


def machine_for_target(target: Target, args: argparse.Namespace) -> Machine | None:
    """The machine named for *target*'s system: by an option of this run,
    else by the environment, as for the application's build
    (`scripts/build_machine.py`)."""

    def option(name: str) -> object:
        return getattr(args, f"{target.platform}_{name}", None) or getattr(
            args, name, None
        )

    try:
        return machine_for_system(target.platform, option)
    except MachineError as error:
        raise ReleaseError(str(error)) from error


def machine_workspace(machine: Machine, commit: str) -> str:
    """Where the commit's tree goes on the machine: its own folder under the
    workspace, apart from whatever else the machine builds there."""

    return machine.path(f"cli-{commit[:12]}")


#: The exit status of an SSH session that failed itself (a connection that
#: timed out or was reset), not the command it ran.
SSH_FAILURE = 255
#: What an error says of a machine's answer: the lines that are not SSH's
#: own warnings.
NOISE = (
    "post-quantum",
    "store now, decrypt later",
    "may be vulnerable",
    "may need to be upgraded",
)


def said(text: str | None, width: int = 300) -> str:
    """The end of what a process wrote, without SSH's warnings."""

    lines = [
        line
        for line in (text or "").splitlines()
        if line.strip() and not any(noise in line for noise in NOISE)
    ]
    return "\n".join(lines)[-width:]


def on_machine(
    ssh: list[str], command: str, *, stdin=None, capture=False, attempts: int = 3
) -> subprocess.CompletedProcess:
    """A command on the machine over SSH. A session that fails itself (exit
    255: a connection that times out or is reset — the machine may be busy
    while other lanes build) is tried again; the command is one that may be
    repeated. The last result is returned, for the caller to look at."""

    run: subprocess.CompletedProcess = subprocess.CompletedProcess((), 1)
    for attempt in range(1, attempts + 1):
        run = subprocess.run(
            [*ssh, command],
            stdin=stdin,
            capture_output=capture,
            text=capture,
        )
        if run.returncode != SSH_FAILURE or attempt == attempts:
            return run
        time.sleep(5 * attempt)
    return run


def wait_for_machine(ssh: list[str], machine: Machine, *, seconds: int = 120) -> None:
    """Wait until the machine answers a session, for up to *seconds*.

    A machine can be unreachable for a short while with nothing wrong on it
    (2026-12-29: "No route to host" when a build started, answered a few
    minutes later, no event on either side). The other lanes take minutes to
    start, so the lane waits instead of failing; a machine that stays silent
    is reported with SSH's last words."""

    attempts = seconds // 10 + 1
    probe: subprocess.CompletedProcess = subprocess.CompletedProcess((), 1)
    for attempt in range(1, attempts + 1):
        probe = subprocess.run([*ssh, "exit 0"], capture_output=True, text=True)
        if probe.returncode == 0:
            return
        if attempt < attempts:
            time.sleep(10)
    raise ReleaseError(
        f"{machine.name} did not answer for {seconds} s: "
        + (said(probe.stderr) or f"exit {probe.returncode}")
    )


def send_tree(repo: Path, commit: str, ssh: list[str], workspace: str) -> None:
    """The commit's tree to a machine's ``workspace`` (see ``stream_tree``)."""

    unpack = f'tar -xf - -C "{workspace}"'
    stream_tree(repo, commit, lambda: [*ssh, unpack], where="the machine")


def stream_tree(
    repo: Path, commit: str, receiver: Callable[[], list[str]], *, where: str
) -> None:
    """The commit's tree as ``git archive`` writes it, then the command's own
    files (``TOOLING``, this checkout's): two streams, each unpacked where
    ``receiver()`` says. The command's files come last, so that the command
    that builds is the one that was run here, whatever commit is built."""

    archiving = subprocess.Popen(
        ["git", "-C", str(repo), "archive", "--format=tar", commit],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert archiving.stdout is not None and archiving.stderr is not None
    extracting = subprocess.Popen(
        receiver(), stdin=archiving.stdout, stderr=subprocess.PIPE
    )
    assert extracting.stderr is not None
    archiving.stdout.close()
    # Read both answers to their end before waiting: what the receiver wrote
    # is the reason of a failure (a workspace missing, a connection reset).
    received = extracting.stderr.read().decode(errors="replace")
    archived = archiving.stderr.read().decode(errors="replace")
    if extracting.wait() != 0 or archiving.wait() != 0:
        raise ReleaseError(
            f"The commit's tree could not be sent to {where}: "
            + (said(received) or said(archived) or f"exit {extracting.returncode}")
        )
    with subprocess.Popen(receiver(), stdin=subprocess.PIPE) as sending:
        stream = sending.stdin
        assert stream is not None
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for member in TOOLING:
                tar.add(ROOT / member, arcname=member, recursive=False)
        stream.close()
        if sending.wait() != 0:
            raise ReleaseError(f"The command could not be sent to {where}")


PATH_SNAPSHOT = "path-before.txt"

# The scripts the machine runs, with @@name@@ where a value goes: a
# PowerShell script is full of braces, so these are filled by replacement.
MACHINE_BUILD = "\n".join(
    [
        "$ProgressPreference = 'SilentlyContinue'",
        "Set-Location -LiteralPath '@@WORKSPACE@@'",
        # The commit's own scenarios start the archive's launcher the way
        # cmd.exe needs a space-free path for (GitHub's runners have one);
        # a profile with a space in its name does not.
        "$scratch = Join-Path (Split-Path -Parent '@@WORKSPACE@@') 'temp'",
        "New-Item -ItemType Directory -Force -Path $scratch | Out-Null",
        "$env:TEMP = $scratch; $env:TMP = $scratch",
        "# uv fetches the Python runtime; it is run through Python, so it needs no PATH.",
        "python -m pip install --quiet --disable-pip-version-check uv",
        "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }",
        "python application/python/scripts/release_cli.py build "
        "--target @@TARGET@@ --sha @@COMMIT@@ --source . --environment machine",
        "exit $LASTEXITCODE",
    ]
)

# The PowerShell installer adds its command folder to the *user's* PATH, in
# the registry, whatever scratch profile the scenario gives it. The value
# from before the build is put back afterwards, so a build leaves no trace.
PATH_RESTORE = "\n".join(
    [
        "$before = Get-Content -LiteralPath '@@SNAPSHOT@@' -Raw",
        "$after = (Get-ItemProperty -Path 'HKCU:\\Environment' -Name Path "
        "-ErrorAction SilentlyContinue).Path",
        "if ($null -eq $after) { $after = '' }",
        "if ($after -ne $before) {",
        "  $added = @($after -split ';' | Where-Object { $_ -and -not ($before -split ';' -contains $_) })",
        "  if ($before) { Set-ItemProperty -Path 'HKCU:\\Environment' -Name Path -Value $before }",
        "  else { Remove-ItemProperty -Path 'HKCU:\\Environment' -Name Path -ErrorAction SilentlyContinue }",
        "  Write-Output ('entries the installer scenario added to the user''s PATH, removed again: ' + $added.Count)",
        "}",
    ]
)


def filled(script: str, **values: str) -> str:
    for name, value in values.items():
        script = script.replace(f"@@{name}@@", value)
    return script


def build_on_machine(
    repo: Path,
    commit: str,
    target: Target,
    machine: Machine,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Build *target* of *commit* on *machine*, and bring the result back to
    be verified here: the tree travels there as one stream, the machine runs
    this same command natively, and the archive and its record travel back
    as one stream."""

    if machine.system != "windows":
        raise ReleaseError(
            f"this command builds on a Windows machine; {machine.name} is named "
            "with a Linux workspace"
        )
    ssh = ssh_command(machine)
    workspace = machine_workspace(machine, commit)
    # Where the machine keeps the results, under the commit's own folder.
    # Built in one call from the commit's folder: folding the finished
    # ``workspace`` back into ``machine.path`` put the machine's default
    # workspace in front of it a second time, and the fetch found nothing.
    results = machine.path(f"cli-{commit[:12]}", "build", "release")
    snapshot = machine.path(f"cli-{commit[:12]}", PATH_SNAPSHOT)
    script = filled(
        MACHINE_BUILD, WORKSPACE=workspace, TARGET=target.name, COMMIT=commit
    )
    restore = filled(PATH_RESTORE, SNAPSHOT=snapshot)
    if dry_run:
        print(f'ssh {machine.name}: if exist "{workspace}" rmdir /s /q …; mkdir')
        print(
            f'git archive {commit[:12]} | ssh {machine.name} tar -xf - -C "{workspace}"'
        )
        print(f'the command\'s files | ssh {machine.name} tar -xf - -C "{workspace}"')
        print(f"ssh {machine.name} powershell: {script.splitlines()[-2].strip()}")
        print(
            f'ssh {machine.name}: tar -C "{results}" -cf - {commit[:12]}/{target.name}'
        )
        return {"machine": machine.name, "workspace": workspace}
    say = print
    # A machine that is momentarily unreachable gets the time the other lanes
    # take: on 2026-12-29 the lane gave up after 15 s ("No route to host"),
    # and the machine answered a few minutes later with nothing wrong on it.
    wait_for_machine(ssh, machine)
    say(f"== preparing {workspace} on {machine.name}")
    # cmd.exe reads an `if` with the rest of its line as its body: one call each.
    # Each is looked at: a session that did not make it leaves no workspace,
    # and the tree would fail to arrive for a reason nobody saw (2026-12-29).
    for command in (
        f'if exist "{workspace}" rmdir /s /q "{workspace}"',
        f'if not exist "{workspace}" mkdir "{workspace}"',
    ):
        done = on_machine(ssh, command, capture=True)
        if done.returncode != 0:
            raise ReleaseError(
                f"the workspace could not be prepared on {machine.name}: "
                + (said(done.stderr) or said(done.stdout) or f"exit {done.returncode}")
            )
    say(f"== sending the tree of {commit[:12]} to {machine.name}")
    send_tree(repo, commit, ssh, workspace)
    taken = subprocess.run(
        [
            *ssh,
            *powershell(
                f"(Get-ItemProperty -Path 'HKCU:\\Environment' -Name Path "
                f"-ErrorAction SilentlyContinue).Path | Set-Content -LiteralPath "
                f"'{snapshot}' -NoNewline"
            ),
        ],
        capture_output=True,
        text=True,
    )
    if taken.returncode != 0:
        raise ReleaseError(
            f"the user's PATH could not be read on {machine.name}: "
            f"{taken.stderr.strip()[-300:]}"
        )
    say(
        f"== building {target.name} of {commit[:12]} on {machine.name} (this takes a while)"
    )
    try:
        built = subprocess.run([*ssh, *powershell(script)])
    finally:
        subprocess.run([*ssh, *powershell(restore)], capture_output=False)
    if built.returncode != 0:
        raise ReleaseError(
            f"the build of {target.name} on {machine.name} ended with exit code "
            f"{built.returncode}; nothing was fetched"
        )
    # The build took minutes: the machine may have gone away since, and the
    # archive it made must not be lost to a moment of that.
    wait_for_machine(ssh, machine)
    say("== fetching the archive and its record")
    streamed = subprocess.Popen(
        [*ssh, f'tar -C "{results}" -cf - {commit[:12]}/{target.name}'],
        stdout=subprocess.PIPE,
    )
    assert streamed.stdout is not None
    item = receive_result(repo, commit, target, streamed.stdout)
    streamed.stdout.close()
    if streamed.wait() != 0:
        raise ReleaseError("The result could not be fetched from the machine")
    return {"archive": str(item.archive), "record": item.record}


def receive_result(repo: Path, commit: str, target: Target, stream: Any) -> Any:
    """Unpack what the machine streams (its paths start with the commit's
    id) where this machine keeps builds, and check what came against the
    record that came with it."""

    import build_store

    # The stream names the result from the root of the results.
    root = release_dir(repo, commit).parent
    root.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            # Only plain files and folders of the stream, below the root.
            tar.extractall(root, filter="data")
    except (tarfile.TarError, OSError) as error:
        raise ReleaseError(f"The result could not be unpacked: {error}") from error
    return build_store.built_in(
        release_dir(repo, commit) / target.name, commit, target.name
    )


# The container way, for the template the other products copy: the image,
# the place the tree is copied to, the platform of each architecture, and
# the caches kept between builds (named volumes, one per architecture).
CONTAINER_IMAGE = "crystal-lattice-cli-build"
CONTAINER_DOCKERFILE = Path(__file__).resolve().parent / "linux.Dockerfile"
CONTAINER_SOURCE = "/work/src"
CONTAINER_PLATFORMS = {"arm64": "linux/arm64", "amd64": "linux/amd64"}
CONTAINER_CACHES = ("uv-python", "pip-cache")
CACHE_VOLUME = "crystal-lattice-cli"

# What the container runs: this same command, natively, with the tree that
# was copied to it (`--source .`), as on a machine.
CONTAINER_BUILD = "\n".join(
    [
        "set -eu",
        f"cd {CONTAINER_SOURCE}",
        "# The image has uv and the Python the command runs with. The runtime the",
        "# archive is built from is fetched by uv for the target, as everywhere else.",
        "python application/python/scripts/release_cli.py build "
        "--target @@TARGET@@ --sha @@COMMIT@@ --source . --environment container",
    ]
)


def build_in_container(
    repo: Path,
    commit: str,
    target: Target,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Build *target* of *commit* in the Linux container, and bring the
    result back to be verified here: the tree travels in as one stream, the
    container runs this same command natively, and the archive and its
    record travel back as one stream. The container is removed afterwards;
    only the image and the two caches stay."""

    if target.platform != "linux":
        raise ReleaseError(
            f"the container builds the Linux targets, not {target.name} "
            f"(for {target.platform})"
        )
    platform = CONTAINER_PLATFORMS[target.arch]
    image = f"{CONTAINER_IMAGE}:{target.arch}"
    script = filled(CONTAINER_BUILD, TARGET=target.name, COMMIT=commit)
    caches = [
        part
        for name in CONTAINER_CACHES
        for part in (
            "-v",
            f"{CACHE_VOLUME}-{name}-{target.arch}:"
            f"{CONTAINER_SOURCE}/build/release/{name}",
        )
    ]
    result = f"{CONTAINER_SOURCE}/build/release/{commit[:12]}"
    if dry_run:
        print(f"docker build --platform {platform} -t {image} (when it is missing)")
        print(f"git archive {commit[:12]} | docker cp - <container>:{CONTAINER_SOURCE}")
        print(f"the command's files | docker cp - <container>:{CONTAINER_SOURCE}")
        print(f"docker start: {script.splitlines()[-1].strip()}")
        print(f"docker cp <container>:{result} -")
        return {"image": image, "source": CONTAINER_SOURCE}
    try:
        docker = docker_command()
    except ContainerError as error:
        raise ReleaseError(str(error)) from error
    ensure_image(
        image,
        dockerfile=CONTAINER_DOCKERFILE,
        context=CONTAINER_DOCKERFILE.parent,
        platform=platform,
        sources=(CONTAINER_DOCKERFILE,),
        docker=docker,
    )
    say = print
    say(f"== creating a container of {image} for {target.name}")
    created = subprocess.run(
        [*docker, "create", "--platform", platform, *caches, image, "sh", "-c", script],
        capture_output=True,
        text=True,
    )
    if created.returncode != 0:
        raise ReleaseError(
            f"the container could not be created: {created.stderr.strip()[-300:]}"
        )
    container = created.stdout.strip()
    try:
        say(f"== copying the tree of {commit[:12]} into the container")
        stream_tree(
            repo,
            commit,
            lambda: [*docker, "cp", "-", f"{container}:{CONTAINER_SOURCE}"],
            where="the container",
        )
        say(
            f"== building {target.name} of {commit[:12]} in the container "
            "(this takes a while)"
        )
        subprocess.run([*docker, "start", "--attach", container])
        ended = subprocess.run(
            [*docker, "inspect", "--format", "{{.State.ExitCode}}", container],
            capture_output=True,
            text=True,
        )
        code = ended.stdout.strip() if ended.returncode == 0 else ""
        if code != "0":
            raise ReleaseError(
                f"the build of {target.name} in the container ended with exit code "
                f"{code or 'unknown'}; nothing was fetched"
            )
        say("== fetching the archive and its record")
        streamed = subprocess.Popen(
            [*docker, "cp", f"{container}:{result}", "-"],
            stdout=subprocess.PIPE,
        )
        assert streamed.stdout is not None
        item = receive_result(repo, commit, target, streamed.stdout)
        streamed.stdout.close()
        if streamed.wait() != 0:
            raise ReleaseError("The result could not be fetched from the container")
        return {"archive": str(item.archive), "record": item.record}
    finally:
        subprocess.run([*docker, "rm", "--force", container], capture_output=True)


def add_machine_options(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--machine", default=None, help="user@host[:port] of the target's machine"
    )
    command.add_argument(
        "--known-hosts", default=None, help="a file of the machine's host keys"
    )


def add_release_parsers(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    def common(command: argparse.ArgumentParser, *, sha: bool = True) -> None:
        command.add_argument("--repo", type=Path, default=ROOT)
        command.add_argument("--bucket", default=None, help="the store's bucket")
        command.add_argument(
            "--profile",
            choices=("prod", "test"),
            default="prod",
            help="whose stack names the buckets (default: prod)",
        )
        command.add_argument("--dry-run", action="store_true")
        command.add_argument(
            "--no-wait", action="store_true", help="do not watch the workflow run"
        )
        if sha:
            command.add_argument(
                "--sha", default=None, help="the commit (default: HEAD)"
            )

    status_parser = commands.add_parser(
        "status", help="what the store holds for a commit"
    )
    common(status_parser)
    status_parser.set_defaults(handler=status)

    plan_parser = commands.add_parser("plan", help="where a commit's targets are built")
    common(plan_parser)
    plan_parser.add_argument(
        "--preset", default=None, help="a preset (default: default)"
    )
    plan_parser.add_argument("--targets", default=None, help="comma-separated targets")
    plan_parser.add_argument(
        "--target",
        action="append",
        default=None,
        metavar="NAME",
        help="plan this target only (repeatable)",
    )
    plan_parser.add_argument(
        "--without-store", action="store_true", help="do not ask the store"
    )
    plan_parser.add_argument(
        "--force",
        action="store_true",
        help="list every GitHub target, stored or not (for a run that tries the archives)",
    )
    plan_parser.set_defaults(handler=plan)

    run_parser = commands.add_parser(
        "run",
        help="build a commit everywhere but GitHub, and have GitHub build the rest",
    )
    common(run_parser)
    run_parser.add_argument(
        "--preset", default=None, help="a preset (default: default)"
    )
    run_parser.add_argument("--targets", default=None, help="comma-separated targets")
    run_parser.add_argument(
        "--target",
        action="append",
        default=None,
        metavar="NAME",
        help="build this target only, in every environment (repeatable)",
    )
    run_parser.add_argument(
        "--sequential",
        action="store_true",
        help="build one environment at a time, whatever the preset says",
    )
    add_machine_options(run_parser)
    run_parser.set_defaults(handler=run)

    release_parser = commands.add_parser(
        "release", help="release a commit that is complete in the store"
    )
    common(release_parser)
    release_parser.set_defaults(handler=release)

    publish_parser = commands.add_parser(
        "publish-from-store",
        help="what the release workflow runs: from the store to the GitHub Release and the domain",
    )
    common(publish_parser, sha=False)
    publish_parser.add_argument("--tag", required=True, help="the version tag")
    publish_parser.add_argument(
        "--draft", action="store_true", help="stop before anything is published"
    )
    publish_parser.add_argument("--skip-downloads", action="store_true")
    publish_parser.add_argument(
        "--no-current",
        action="store_true",
        help="publish without making the version the current one",
    )
    publish_parser.add_argument(
        "--github-repo", default=None, help="owner/name (default: origin's)"
    )
    publish_parser.set_defaults(handler=publish)

    site_parser = commands.add_parser(
        "site", help="write the website's release document for the tool"
    )
    common(site_parser, sha=False)
    site_parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / SITE_RELEASES,
        help=f"where to write cli.yaml (default: the repository's {SITE_RELEASES})",
    )
    site_parser.set_defaults(handler=site)

    current_parser = commands.add_parser(
        "current", help="make a published version the current one"
    )
    common(current_parser, sha=False)
    current_parser.add_argument("--version", required=True, help="a released version")
    current_parser.set_defaults(handler=current)


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="release_cli.py",
        description="Build, store and release the tool's archives by commit.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add_build_parser(commands)
    add_store_parser(commands)
    add_release_parsers(commands)
    return parser


def need_environment(command: str, args: argparse.Namespace) -> None:
    """The program's release environment is loaded (nothing the process has
    is overridden); then what this command needs is required here, so a
    missing value is complained about before anything is done."""

    environment.load("cli")
    if command != "run" or args.dry_run:
        # A single ``build`` may leave a darwin archive unsigned (a build
        # without the key, for a test); a release build signs, so ``run``
        # needs the key. A dry run says what would happen without them.
        return
    repo = Path(args.repo).resolve()
    placement = load_preset(repo, args.preset).targets
    for name in selected_targets(args) or list(TARGETS):
        where = placement[name].where
        if where == "local" and TARGETS[name].platform == "darwin":
            environment.require(
                "cli", environment.APPLE, f"{name} is signed on this Mac"
            )
        if where == "machine" and not getattr(args, "machine", None):
            environment.require(
                "cli",
                environment.WINDOWS_MACHINE,
                f"{name} is built on your machine over SSH (or give --machine)",
            )


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    handler: Callable[[argparse.Namespace], Any] = args.handler
    try:
        need_environment(str(args.command), args)
        result = handler(args)
    except (ReleaseError, ReleaseEnvironmentError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(
            f"error: a command failed with exit code {error.returncode}",
            file=sys.stderr,
        )
        return 1
    # The result is one line of JSON at the end, for whatever called this.
    if isinstance(result, dict):
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
