#!/usr/bin/env python3
"""Build, store and release Crystal Lattice Manage by commit.

The application's part of the mechanism the tool's
``application/python/scripts/release_cli.py`` is: a form (a target in one of
its two forms) is built from a commit's sources by ``scripts/build.py``,
verified, checked on its system, and stored under the commit with a record
of all three. A version tag then releases the commit's ten forms from the
store without building, and "current" (the domain's ``latest.json``) is a
switch of its own.

    release.py build --target macos --form app-with-cli [--sha SHA]
    release.py store status
    release.py plan
    release.py run
    release.py release [--sha SHA] [--dry-run]
    release.py publish-from-store --tag crystal-lattice-manage-v0.2.5 [--draft]
    release.py current --version 0.2.5

The build runs where the preset says (``release-presets/manage/``): on this
Mac, on a machine over SSH (``build.py``'s own machine build), in the Linux
container, or on a GitHub runner. What is not the product's comes from the
tool's mechanism: the scratch checkout and the GitHub and workflow helpers,
the store's calls, the preset loader.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time
import sys
from typing import Any, Callable

PACKAGE = Path(__file__).resolve().parents[1]
REPOSITORY = PACKAGE.parents[1]
#: The publisher's planner, whose rule for what is signed is the one asked.
PLANNERS = REPOSITORY / "deploy" / "aws-manage-downloads"
TOOLING = REPOSITORY / "application" / "python" / "scripts"
ROOT_SCRIPTS = REPOSITORY / "scripts"
for folder in (TOOLING, ROOT_SCRIPTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import build_store  # noqa: E402  # after the tool's scripts
import release_cli as driver  # noqa: E402
import release_presets  # noqa: E402
from release_base import (  # noqa: E402
    ReleaseError,
    commit_on_origin as commit_is_on_origin,
    git,
    read_json,
    release_checks,
    resolve_commit,
    sha256_of,
)
from release_base import fetch_text as probe_text  # noqa: E402

PRODUCT = "crystal-lattice-manage"
PACKAGE_NAME = "desktop/crystal-lattice-manage"
TAG_PREFIX = "crystal-lattice-manage-v"
STORE_PREFIX = "crystal-lattice-manage"
BUILD_WORKFLOW = "build-crystal-lattice-manage.yml"
RELEASE_WORKFLOW = "release-crystal-lattice-manage.yml"
RECORD = "record.json"
TESTS = "tests.json"
BUCKET_VARIABLE = "MANAGE_BUILD_STORE_BUCKET"
#: The download domain's variables, as a workflow has them (the bucket and the
#: distribution are the domain's; the prefix and the address are the product's).
DOWNLOAD_VARIABLES = (
    "CLI_DOWNLOADS_BUCKET",
    "MANAGE_DOWNLOADS_PREFIX",
    "MANAGE_DOWNLOADS_BASE_URL",
    "CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID",
)
STACK_OF_PROFILE = "crystal-lattice-cli-downloads-{profile}"

TARGETS = ("macos", "windows-arm64", "windows-amd64", "linux-arm64", "linux-amd64")
FORMS = ("app", "app-with-cli")
SYSTEM_OF = {
    "macos": "macos",
    "windows-arm64": "windows",
    "windows-amd64": "windows",
    "linux-arm64": "linux",
    "linux-amd64": "linux",
}
#: Where a target is built when the preset says GitHub.
RUNNER_OF = {
    "macos": "macos-15",
    "windows-arm64": "windows-11-arm",
    "windows-amd64": "windows-latest",
    "linux-arm64": "ubuntu-24.04-arm",
    "linux-amd64": "ubuntu-latest",
}
NPM = "npm.cmd" if sys.platform == "win32" else "npm"


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------


def execute(
    command: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None
) -> None:
    """Run a step where the user sees its output; name it when it fails."""

    shown = " ".join(command)
    print(f"$ {shown}", flush=True)
    done = subprocess.run(command, cwd=cwd, env=env)
    if done.returncode != 0:
        raise ReleaseError(f"the step failed with exit code {done.returncode}: {shown}")


# ---------------------------------------------------------------------------
# The commit's sources, and what it declares
# ---------------------------------------------------------------------------


def source_of(repo: Path, commit: str, *, fresh: bool = False, place: str = "") -> Path:
    """The commit's sources. A runner's own checkout when it is that commit
    and clean (nothing changes it while the job runs); otherwise a scratch
    worktree, kept from one form to the next so that the second builds on the
    first's compiled dependencies. A working tree that can change under a
    build is never built in. ``place`` tells checkouts apart when one must
    not share another's folders (a container mounts volumes over them)."""

    if not fresh and os.environ.get("GITHUB_ACTIONS") == "true":
        head = git(repo, "rev-parse", "HEAD").strip()
        if head == commit and not git(repo, "status", "--porcelain").strip():
            return REPOSITORY
    parent = Path(os.environ.get("CRYSTAL_RELEASE_WORKTREES") or (repo / "tmp"))
    where = parent / f"release-src-{commit[:12]}{place}"
    if not fresh and head_of(where) == commit:
        return where
    parent.mkdir(parents=True, exist_ok=True)
    # Made under another name and renamed into place, under a lock: two
    # builds of one commit may start together, and the second must find the
    # checkout whole, never half made.
    with held(parent / f"{where.name}.lock"):
        if not fresh and head_of(where) == commit:
            return where
        driver.remove_checkout(repo, where)
        staging = parent / f".{where.name}.making-{os.getpid()}"
        driver.remove_checkout(repo, staging)
        try:
            git(repo, "worktree", "add", "--detach", str(staging), commit)
            staging.rename(where)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
    return where


def head_of(where: Path) -> str | None:
    """The commit a directory is a checkout of, or nothing."""

    try:
        return git(where, "rev-parse", "HEAD").strip()
    except (ReleaseError, subprocess.CalledProcessError):
        return None


@contextlib.contextmanager
def held(lock: Path):
    """Hold a lock file, waiting for whoever holds it (a build's lifetime at
    most)."""

    deadline = time.monotonic() + 1800
    while True:
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.monotonic() > deadline:
                raise ReleaseError(
                    f"{lock} has been held by another build for too long"
                )
            time.sleep(1)
    try:
        yield
    finally:
        os.close(descriptor)
        lock.unlink(missing_ok=True)


def package_of(source: Path) -> Path:
    return source / PACKAGE_NAME


def declared_version(repo: Path, commit: str) -> str:
    """The version the commit's package declares (``package.json``)."""

    shown = subprocess.run(
        ["git", "-C", str(repo), "show", f"{commit}:{PACKAGE_NAME}/package.json"],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return str(json.loads(shown.stdout)["version"])
    except (KeyError, ValueError) as error:
        raise ReleaseError(
            f"the commit {commit[:12]} declares no version in {PACKAGE_NAME}/package.json ({error})"
        ) from error


def tag_of(version: str) -> str:
    return f"{TAG_PREFIX}{version}"


def by_commit(commit: str) -> Path:
    """What was built for the commit here, form by form, with the records."""

    return PACKAGE / "build" / "release" / "by-commit" / commit[:12]


# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------


def bucket_for(args: argparse.Namespace) -> str:
    named = args.bucket or os.environ.get(BUCKET_VARIABLE)
    return build_store.resolve_bucket(named, args.profile)


def key(commit: str, *parts: str) -> str:
    return "/".join((STORE_PREFIX, commit, *parts))


def stored_record(
    bucket: str, commit: str, target: str, form: str
) -> dict[str, Any] | None:
    shown = build_store.aws(
        "s3",
        "cp",
        f"s3://{bucket}/{key(commit, target, form, RECORD)}",
        "-",
        check=False,
    )
    if shown.returncode != 0:
        return None
    try:
        return json.loads(shown.stdout)
    except ValueError as error:
        raise ReleaseError(
            f"the stored record of {target}/{form} for {commit[:12]} is not JSON"
        ) from error


def listed_keys(bucket: str, commit: str) -> set[str]:
    listing = build_store.aws(
        "s3api", "list-objects-v2", "--bucket", bucket, "--prefix", key(commit) + "/"
    )
    try:
        listed = json.loads(listing.stdout)
    except ValueError as error:
        raise ReleaseError("the store's listing is not JSON") from error
    # Nothing there yet: version 1 of the CLI answers without "Contents".
    return {item["Key"] for item in listed.get("Contents", [])}


def stored_tests(bucket: str, commit: str) -> dict[str, Any] | None:
    shown = build_store.aws(
        "s3", "cp", f"s3://{bucket}/{key(commit, TESTS)}", "-", check=False
    )
    if shown.returncode != 0:
        return None
    try:
        return json.loads(shown.stdout)
    except ValueError as error:
        raise ReleaseError(f"the stored tests of {commit[:12]} are not JSON") from error


def put_tests(commit: str, outcome: dict[str, Any], *, bucket: str) -> dict[str, Any]:
    """Record the outcome of the workflow's test job for the commit."""

    document = {"schema": 1, "commit": commit, **outcome}
    path = by_commit(commit) / TESTS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    build_store.aws(
        "s3",
        "cp",
        str(path),
        f"s3://{bucket}/{key(commit, TESTS)}",
        "--content-type",
        "application/json",
    )
    return document


def store_status(commit: str, *, bucket: str) -> dict[str, Any]:
    """What the store holds for the commit: each form's files and digests, or
    that it is missing; the workflow's tests; and whether the commit is
    complete for a release."""

    present = listed_keys(bucket, commit)
    report: dict[str, Any] = {
        "commit": commit,
        "bucket": bucket,
        "prefix": STORE_PREFIX,
        "forms": {},
        "tests": None,
        "complete": True,
        "version": None,
    }
    versions: set[str] = set()
    for target in TARGETS:
        for form in FORMS:
            record = stored_record(bucket, commit, target, form)
            name = f"{target}/{form}"
            if record is None:
                report["forms"][name] = {"state": "missing"}
                report["complete"] = False
                continue
            files = {item["name"]: item["sha256"] for item in record["files"]}
            wanted = [key(commit, target, form, name_) for name_ in files]
            wanted.append(key(commit, target, form, "manifest.json"))
            state = (
                "stored" if all(name_ in present for name_ in wanted) else "record only"
            )
            report["forms"][name] = {
                "state": state,
                "files": files,
                "environment": record.get("environment"),
                "builder": record.get("builder"),
                "checks": record.get("checks"),
            }
            if state != "stored":
                report["complete"] = False
            versions.add(str(record["version"]))
    report["tests"] = stored_tests(bucket, commit)
    if report["tests"] is None or report["tests"].get("result") != "passed":
        report["complete"] = False
    if len(versions) == 1:
        report["version"] = versions.pop()
    return report


def record_of(folder: Path, commit: str, target: str, form: str) -> dict[str, Any]:
    """The record in ``folder`` (a form's folder), checked against its files:
    the commit, the target, the form, and every file's size and digest."""

    path = folder / RECORD
    if not path.is_file():
        raise ReleaseError(
            f"nothing counts as built for {target}/{form} of {commit[:12]}: "
            f"{path} is missing (a check failed, or was not run)"
        )
    record = read_json(path)
    if (
        record.get("commit") != commit
        or record.get("target") != target
        or record.get("form") != form
    ):
        raise ReleaseError(
            f"{path} describes {record.get('target')}/{record.get('form')} of "
            f"{str(record.get('commit'))[:12]}, not {target}/{form} of {commit[:12]}"
        )
    for item in record["files"]:
        file = folder / str(item["name"])
        if not file.is_file():
            raise ReleaseError(f"the file the record describes is missing: {file}")
        if file.stat().st_size != item["bytes"] or sha256_of(file) != item["sha256"]:
            raise ReleaseError(
                f"{file.name} is not the file its record describes (size or sha256)"
            )
    return record


def forms_to_store(commit: str, targets: list[str] | None) -> list[tuple[str, str]]:
    """The forms to store: those of the targets given, or every one that
    counts as built for the commit here."""

    root = by_commit(commit)
    found = [
        (target, form)
        for target in TARGETS
        for form in FORMS
        if (root / target / form / RECORD).is_file()
    ]
    if targets is not None:
        wanted = set(targets)
        return [(target, form) for target, form in found if target in wanted]
    return found


def store_put(
    commit: str,
    *,
    bucket: str,
    targets: list[str] | None = None,
    replace: bool = False,
    dry_run: bool = False,
    log=None,
) -> dict[str, Any]:
    """Store what counts as built for the commit, the record last. A form
    that is already there with the same files is left alone; one that is
    there with other files is refused unless ``replace`` is given."""

    log = log or (lambda message: None)
    root = by_commit(commit)
    stored: dict[str, dict[str, str]] = {}
    for target, form in forms_to_store(commit, targets):
        folder = root / target / form
        record = record_of(folder, commit, target, form)
        files = {item["name"]: str(item["sha256"]) for item in record["files"]}
        earlier = None if dry_run else stored_record(bucket, commit, target, form)
        if earlier is not None:
            before = {item["name"]: str(item["sha256"]) for item in earlier["files"]}
            if before == files:
                log(f"{target}/{form}: already stored, these files")
                stored[f"{target}/{form}"] = files
                continue
            if not replace:
                raise ReleaseError(
                    f"{target}/{form} is already stored for {commit[:12]} with other "
                    "files; a rebuild replaces it with --replace"
                )
            log(f"{target}/{form}: replacing the stored form")
        if dry_run:
            log(f"{target}/{form}: would store {', '.join(files)}")
        else:
            for name in files:
                build_store.aws(
                    "s3",
                    "cp",
                    str(folder / name),
                    f"s3://{bucket}/{key(commit, target, form, name)}",
                    "--content-type",
                    "application/octet-stream",
                    "--metadata",
                    f"sha256={files[name]}",
                )
            # The publisher reads the build's manifest beside the files.
            build_store.aws(
                "s3",
                "cp",
                str(folder / "manifest.json"),
                f"s3://{bucket}/{key(commit, target, form, 'manifest.json')}",
                "--content-type",
                "application/json",
            )
            build_store.aws(
                "s3",
                "cp",
                str(folder / RECORD),
                f"s3://{bucket}/{key(commit, target, form, RECORD)}",
                "--content-type",
                "application/json",
            )
            log(f"{target}/{form}: stored {', '.join(files)}")
        stored[f"{target}/{form}"] = files
    return {"commit": commit, "bucket": bucket, "stored": stored}


def store_get(commit: str, destination: Path, *, bucket: str) -> list[str]:
    """Fetch the commit's forms and records into ``destination`` as they were
    built. Returns the forms that are not there."""

    missing: list[str] = []
    for target in TARGETS:
        for form in FORMS:
            folder = destination / target / form
            state, reason = build_store.fetch_folder(
                f"s3://{bucket}/{key(commit, target, form)}/", folder
            )
            if state == "failed":
                missing.append(f"{target}/{form} (could not be fetched: {reason})")
            elif state == "empty" or not (folder / RECORD).is_file():
                missing.append(f"{target}/{form}")
    return missing


# ---------------------------------------------------------------------------
# Building one form
# ---------------------------------------------------------------------------


def machine_options(args: argparse.Namespace) -> list[str]:
    """The options that name a machine, for ``build.py``."""

    options: list[str] = []
    for name in ("machine", "key", "known_hosts", "workspace"):
        value = getattr(args, name, None)
        if value:
            options += [f"--{name.replace('_', '-')}", value]
    return options


def check_command(
    environment: str,
    system: str,
    form: str,
    scripts: Path,
    directory: Path,
    args: argparse.Namespace,
) -> list[str]:
    """The package check of the form's system, run where the form was built:
    the wrapper on this Mac (which reaches a Windows machine itself), the
    check's own script on a runner, where the wrapper's container or machine
    is not there."""

    wrapper = scripts / "package-check.py"
    if system == "macos":
        return [sys.executable, str(wrapper), "macos", "--directory", str(directory)]
    if system == "windows":
        if environment != "github":
            options = []
            for name in ("key", "known_hosts", "workspace"):
                value = getattr(args, name, None)
                if value:
                    options += [f"--{name.replace('_', '-')}", value]
            if getattr(args, "machine", None):
                user, _, rest = args.machine.partition("@")
                host, _, port = rest.partition(":")
                options += ["--host", host, "--user", user]
                if port:
                    options += ["--port", port]
            return [
                sys.executable,
                str(wrapper),
                "windows",
                "--form",
                form,
                "--directory",
                str(directory),
                *options,
            ]
        return [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "package-checks" / "windows.ps1"),
            "-Directory",
            str(directory),
            "-Form",
            form,
        ]
    if environment != "github":
        return [
            sys.executable,
            str(wrapper),
            "linux",
            "--directory",
            str(directory),
            "--in-container",
        ]
    return ["sudo", "sh", str(scripts / "package-checks" / "linux.sh"), str(directory)]


def build(args: argparse.Namespace) -> dict[str, Any]:
    """Build one form of the commit where ``--environment`` says, verify it,
    check it on its system, and write its record. Nothing is written when a
    check fails."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    target, form = args.target, args.form
    environment = args.environment or "local"
    version = declared_version(repo, commit)
    system = SYSTEM_OF[target]
    source = source_of(
        repo,
        commit,
        fresh=args.fresh,
        place="-container" if environment == "container" else "",
    )
    package = package_of(source)
    scripts = package / "scripts"
    print(
        f"== Crystal Lattice Manage {version}: {target}, {form}, from {commit[:12]}, {environment}",
        flush=True,
    )
    if environment == "local" and not (package / "node_modules").is_dir():
        execute([NPM, "ci", "--workspace", PACKAGE_NAME], cwd=source)
    step_env = dict(os.environ)
    if environment == "local":
        # One compiled-dependency cache for every checkout of the release.
        step_env["CARGO_TARGET_DIR"] = str(PACKAGE / "build" / "cargo-target")
    command = [
        sys.executable,
        str(scripts / "build.py"),
        "build",
        "--target",
        target,
        "--form",
        form,
    ]
    if form == "app-with-cli" and args.cli_version:
        command += ["--cli-version", args.cli_version]
    if environment == "container":
        command.append("--in-container")
        if args.rebuild_image:
            command.append("--rebuild-image")
    if environment == "machine":
        command += machine_options(args)
    execute(command, cwd=package, env=step_env)
    built = package / "build" / "release" / version / target / form
    if not (built / "manifest.json").is_file():
        raise ReleaseError(f"the build left no manifest: {built}")
    execute(
        [
            sys.executable,
            str(scripts / "build.py"),
            "verify",
            "--directory",
            str(built),
        ],
        cwd=package,
    )
    execute(
        check_command(environment, system, form, scripts, built, args),
        cwd=package,
        env=step_env,
    )

    manifest = read_json(built / "manifest.json")
    files = []
    out = by_commit(commit) / target / form
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for artifact in manifest["artifacts"]:
        path = built / str(artifact["file"])
        if not path.is_file():
            continue  # the application bundle on macOS is not a published file
        shutil.copy2(path, out / path.name)
        files.append(
            {
                "name": path.name,
                "kind": artifact["kind"],
                "bytes": path.stat().st_size,
                "sha256": sha256_of(path),
            }
        )
    if not files:
        shutil.rmtree(out, ignore_errors=True)
        raise ReleaseError(f"the build of {target}/{form} made no file: {built}")
    shutil.copy2(built / "manifest.json", out / "manifest.json")
    record = {
        "schema": 1,
        "product": PRODUCT,
        "commit": commit,
        "target": target,
        "form": form,
        "version": version,
        "environment": environment,
        "builtAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "builder": {
            "platform": platform.platform(),
            "machine": (
                (
                    getattr(args, "machine", None)
                    or os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST")
                )
                if environment == "machine"
                else None
            ),
            "runner": os.environ.get("RUNNER_NAME"),
        },
        "builtOn": manifest.get("builtOn"),
        "files": files,
        "cli": (
            {
                "version": manifest["cliArchives"][0]["version"],
                "archives": manifest["cliArchives"],
            }
            if manifest.get("cliArchives")
            else None
        ),
        "checks": [
            {"name": "verify", "result": "passed"},
            {"name": f"package check ({system})", "result": "passed"},
        ],
    }
    (out / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"== recorded: {out}")
    for item in files:
        print(f"    {item['name']}  ({item['bytes']:,} bytes, {item['sha256'][:12]})")
    return {
        "commit": commit,
        "target": target,
        "form": form,
        "version": version,
        "record": record,
    }


# ---------------------------------------------------------------------------
# Planning, running, releasing
# ---------------------------------------------------------------------------


def load_preset(repo: Path, name: str | None) -> Any:
    return release_presets.load("manage", TARGETS, name=name, repo=repo)


def chosen_targets(given: str | None) -> list[str] | None:
    return [name for name in given.split(",") if name] if given else None


def missing_of(report: dict[str, Any]) -> list[str]:
    """What the store lacks for a release: the forms that are not stored,
    and the workflow's tests when they are not recorded."""

    missing = [
        f"{name} ({state['state']})"
        for name, state in report["forms"].items()
        if state["state"] != "stored"
    ]
    if report["tests"] is None:
        missing.append("the workflow's tests")
    return missing


def looked_up_base_url(profile: str, environ: dict[str, str]) -> str | None:
    """The domain of the profile as far as it can be told without the
    stack: the variable of a workflow, else the domain each profile is
    known by (the tool's command keeps the table)."""

    given = environ.get("MANAGE_DOWNLOADS_BASE_URL")
    return given or driver.DOMAIN_OF_PROFILE.get(profile)


def current_version_at(base_url: str) -> str | None:
    """The version the domain's `latest.json` names, or nothing."""

    shown = probe_text(f"{base_url}/crystal-lattice-manage/latest.json")
    if not shown or not shown.strip():
        return None
    try:
        return str(json.loads(shown)["version"])
    except (KeyError, ValueError):
        return None


def machine_for(args: argparse.Namespace, system: str) -> Any:
    """The machine named for ``system``, by an option of this run or by the
    environment, as the application's build names it; nothing when none is."""

    def option(name: str) -> object:
        return getattr(args, f"{system}_{name}", None) or getattr(args, name, None)

    return driver.machine_for_system(system, option)


def looks_ready(where: str, target: str, args: argparse.Namespace) -> str | None:
    """Nothing when this machine can build ``target`` in ``where``; a
    complaint otherwise. A quick look: the build itself says more."""

    if where == "local":
        if not shutil.which(NPM):
            return f"{NPM} is not installed here; the {target} form needs it"
        return None
    if where == "container":
        if not shutil.which("docker"):
            return "docker is not installed here; the container form needs it"
        running = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=40,
        )
        if running.returncode != 0:
            return "docker is installed here but not running"
        return None
    if where == "machine":
        machine = machine_for(args, SYSTEM_OF[target])
        if machine is None:
            return (
                f"no machine is named for {target}: give --machine user@host "
                f"(or CRYSTAL_LATTICE_{SYSTEM_OF[target].upper()}_BUILD_HOST and _USER)"
            )
        return driver.machine_answers(machine)
    return None


def preflight(
    args: argparse.Namespace,
    commit: str,
    version: str,
    missing: list[str],
    to_build: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The checks before a release of ``commit``, with this command's facts."""

    repo = Path(args.repo).resolve()
    environ = dict(os.environ)
    base = looked_up_base_url(args.profile, environ)
    return release_checks(
        version=version,
        tag=tag_of(version),
        commit=commit,
        missing=missing,
        tag_on_origin=lambda: driver.remote_tag(repo, tag_of(version)),
        base_url=base,
        # A file the version publishes, by the publisher's own naming.
        first_file="crystal-lattice-manage/"
        + published_name(version, "macos", "app", "disk-image"),
        current_version=lambda: current_version_at(base) if base else None,
        to_build=to_build,
        probe=lambda where, target: looks_ready(where, target, args),
        commit_on_origin=lambda: commit_is_on_origin(repo, commit),
    )


def plan_of(
    repo: Path,
    commit: str,
    *,
    preset: str | None,
    bucket: str | None,
    targets: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Where each target of the commit is built, and whether its forms are
    in the store. The build matrix lists the GitHub targets that are not
    stored yet, or all of them when ``force``."""

    chosen = load_preset(repo, preset)
    report = store_status(commit, bucket=bucket) if bucket else None
    planned: dict[str, Any] = {}
    for name, placement in chosen.targets.items():
        if targets is not None and name not in targets:
            continue
        states = [
            (
                report["forms"].get(f"{name}/{form}", {}).get("state") == "stored"
                if report is not None
                else False
            )
            for form in FORMS
        ]
        planned[name] = {
            "where": placement.where,
            "forms": dict(zip(FORMS, states)),
            "stored": all(states),
            "built_here": [
                form
                for form in FORMS
                if (by_commit(commit) / name / form / RECORD).is_file()
            ],
        }
    matrix = [
        {"target": name, "runner": RUNNER_OF[name]}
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
        "tests": report["tests"] if report else None,
        "complete": report["complete"] if report else None,
        "missing": missing_of(report) if report else None,
    }


def plan(args: argparse.Namespace) -> dict[str, Any]:
    """Where each target is built, whether the store has its forms, and —
    unless the store was left out — everything a release of the commit will
    require (``release``)."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    planned = plan_of(
        repo,
        commit,
        preset=args.preset,
        bucket=None if args.without_store else bucket_for(args),
        targets=chosen_targets(args.targets),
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


def status(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    report = store_status(commit, bucket=bucket_for(args))
    report["built_here"] = [
        f"{target}/{form}"
        for target in TARGETS
        for form in FORMS
        if (by_commit(commit) / target / form / RECORD).is_file()
    ]
    return report


def run(args: argparse.Namespace) -> dict[str, Any]:
    """The driver: build the preset's targets here, on their machines and in
    the container; have the build workflow build its GitHub targets for the
    same commit; and say what the store holds afterwards."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    bucket = bucket_for(args)
    planned = plan_of(
        repo,
        commit,
        preset=args.preset,
        bucket=bucket,
        targets=chosen_targets(args.targets),
    )
    todo = {
        name: [form for form, stored in state["forms"].items() if not stored]
        for name, state in planned["targets"].items()
        if not state["stored"]
    }
    on_github = [name for name in todo if planned["targets"][name]["where"] == "github"]
    if on_github and not args.dry_run and not commit_is_on_origin(repo, commit):
        raise ReleaseError(
            f"{commit[:12]} is not on the origin, and GitHub builds "
            + ", ".join(on_github)
            + " from there: push the commit before building"
        )
    there = on_github

    def build_form(name: str, form: str, where: str) -> dict[str, Any]:
        return build(
            argparse.Namespace(
                **{
                    **vars(args),
                    "target": name,
                    "form": form,
                    "sha": commit,
                    "repo": repo,
                    "environment": where,
                    "fresh": False,
                }
            )
        )

    def store(targets: list[str]) -> None:
        if targets:
            store_put(commit, bucket=bucket, targets=targets, log=print)

    def target_lane(name: str, forms: list[str], where: str) -> Callable[[], Any]:
        def work() -> list[dict[str, Any]]:
            # A target's forms one after another: they share its build folder.
            made = [build_form(name, form, where) for form in forms]
            store([name])
            return made

        return work

    def local_lane(group: list[tuple[str, list[str]]]) -> Callable[[], Any]:
        # One lane for every target built here, one after another: they share
        # the checkout, the caches and cargo's target directory.
        def work() -> list[dict[str, Any]]:
            made = [
                build_form(name, form, "local")
                for name, forms in group
                for form in forms
            ]
            store(sorted({name for name, _ in group}))
            return made

        return work

    def github_lane() -> Callable[[], Any]:
        def work() -> Any:
            return driver.dispatch(
                BUILD_WORKFLOW,
                driver.github_repo(repo),
                commit,
                {
                    "sha": commit,
                    "preset": planned["preset"]["name"],
                    "targets": ",".join(there),
                    **({"cli_version": args.cli_version} if args.cli_version else {}),
                },
                event="workflow_dispatch",
                before=(
                    []
                    if args.dry_run
                    else driver.run_ids(
                        BUILD_WORKFLOW,
                        driver.github_repo(repo),
                        commit,
                        "workflow_dispatch",
                    )
                ),
                dry_run=args.dry_run,
                watch=not args.no_wait,
            )

        return work

    if args.dry_run:
        for name, forms in todo.items():
            where = planned["targets"][name]["where"]
            if where == "github":
                continue
            print(
                f"{name}: would build {', '.join(forms)} here from {commit[:12]} ({where})"
            )
        return {
            "commit": commit,
            "planned": planned,
            "workflow": github_lane()() if there else None,
        }

    # One environment at a time, in the order of the first releases: here,
    # in the container, on the machines, then GitHub, which is followed to
    # its end. Together (the preset's ``parallel``): at once, GitHub first,
    # since it takes the longest and nothing waits for it before building
    # elsewhere.
    lanes: list[driver.Lane] = []
    local = [
        (name, forms)
        for name, forms in todo.items()
        if planned["targets"][name]["where"] == "local"
    ]
    if local:
        lanes.append(("local", local_lane(local)))
    for where in ("container", "machine"):
        lanes.extend(
            (f"{where}:{name}", target_lane(name, forms, where))
            for name, forms in todo.items()
            if planned["targets"][name]["where"] == where
        )
    github: driver.Lane | None = ("github", github_lane()) if there else None
    together = bool(planned["preset"].get("parallel")) and not getattr(
        args, "sequential", False
    )
    ordered = (
        ([github, *lanes] if github else lanes)
        if together
        else [*lanes, *([github] if github else [])]
    )
    done = driver.run_lanes(
        ordered, together=together, lane_dir=by_commit(commit) / "lanes"
    )
    built = [item for title, _ in ordered if title != "github" for item in done[title]]
    return {
        "commit": commit,
        "built": built,
        "workflow": done.get("github"),
        "store": store_status(commit, bucket=bucket) if not args.no_wait else None,
    }


def release(args: argparse.Namespace) -> dict[str, Any]:
    """Release a commit that is completely in the store: by its tag, which
    starts the release workflow (it builds nothing)."""

    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    report = store_status(commit, bucket=bucket_for(args))
    declared = declared_version(repo, commit)
    checks = preflight(args, commit, declared, missing_of(report))
    if not checks["ready"]:
        raise ReleaseError(driver.cannot_release(commit, checks))
    stored = report.get("version") or declared
    if stored != declared:
        raise ReleaseError(
            f"the forms of {commit[:12]} declare version {stored}, the commit "
            f"declares {declared}: a release tags the commit it was built from"
        )
    tag = tag_of(declared)
    slug = driver.github_repo(repo)
    # The origin decides whether the tag exists (the tool's rule): one that is
    # only local releases nothing.
    existing = driver.remote_tag(repo, tag)
    if existing is not None:
        workflow = driver.dispatch(
            RELEASE_WORKFLOW,
            slug,
            commit,
            {"tag": tag},
            event="workflow_dispatch",
            before=(
                []
                if args.dry_run
                else driver.run_ids(RELEASE_WORKFLOW, slug, commit, "workflow_dispatch")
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
    local = driver.commit_of_tag(repo, tag)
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
    run_id = driver.wait_for_run(RELEASE_WORKFLOW, slug, commit, [], "push")
    if not args.no_wait:
        driver.watch_run(slug, RELEASE_WORKFLOW, run_id)
    return {
        "commit": commit,
        "tag": tag,
        "existed": False,
        "workflow": {"dispatched": True, "run_id": run_id},
    }


# ---------------------------------------------------------------------------
# Publishing: what the release workflow runs
# ---------------------------------------------------------------------------


def stack_output(profile: str, name: str) -> str | None:
    """An output of the download domain's stack of the profile."""

    shown = build_store.aws(
        "cloudformation",
        "describe-stacks",
        "--stack-name",
        STACK_OF_PROFILE.format(profile=profile),
    )
    try:
        stacks = json.loads(shown.stdout)["Stacks"]
        return next(
            (
                item["OutputValue"]
                for item in stacks[0]["Outputs"]
                if item["OutputKey"] == name
            ),
            None,
        )
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ReleaseError(
            f"the stack of the {profile} profile names no {name} ({error})"
        ) from error


def downloads_command(
    source: Path,
    version: str,
    *,
    release_dir: Path | None,
    profile: str,
    environ: dict[str, str],
    keep_current: bool = False,
    current_only: bool = False,
    allow_unsigned: bool = False,
    source_commit: str | None = None,
    dry_run: bool = False,
) -> list[str]:
    """The application's publisher, run from the commit's own sources. With
    the download domain's variables in the environment (a workflow) they are
    passed; otherwise the publisher reads the profile's stack (here)."""

    command = [
        "bash",
        str(source / "deploy" / "aws-manage-downloads" / "publish-assets.sh"),
        "--kind",
        "manage",
        "--version",
        version,
    ]
    if current_only:
        command.append("--current-only")
    else:
        command += ["--release-dir", str(release_dir)]
    if keep_current:
        command.append("--keep-current")
    # The publisher decides what is signed as the planner does: it is told
    # what the release was allowed.
    if allow_unsigned:
        command.append("--allow-unsigned")
    # The publisher's planner writes the document the website reads: it
    # says which commit the release was built from.
    if source_commit:
        command += ["--source-commit", source_commit]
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
    if dry_run:
        command.append("--dry-run")
    return command


def base_url(profile: str, environ: dict[str, str]) -> str:
    """Where the application's files are served: the variable of a workflow,
    else the stack's output."""

    if environ.get("MANAGE_DOWNLOADS_BASE_URL"):
        return environ["MANAGE_DOWNLOADS_BASE_URL"]
    value = stack_output(profile, "ManageDownloadsBaseUrl")
    if not value:
        raise ReleaseError(
            f"the stack of the {profile} profile names no ManageDownloadsBaseUrl"
        )
    return value


SYSTEM_IN_NAME = {
    "macos": "macos-universal",
    "windows-arm64": "windows-arm64",
    "windows-amd64": "windows-x64",
    "linux-arm64": "linux-arm64",
    "linux-amd64": "linux-x64",
}


def forms_without_a_file(names: list[str], version: str) -> list[str]:
    """The forms (``target/form``) that none of the published names belongs
    to, by the publisher's scheme:
    ``crystal-lattice-manage-v<version>-<system>[-with-cli]<suffix>``."""

    uncovered = []
    for target in TARGETS:
        for form in FORMS:
            variant = "-with-cli" if form == "app-with-cli" else ""
            stem = f"{PRODUCT}-v{version}-{SYSTEM_IN_NAME[target]}{variant}"
            if not any(
                name.startswith(stem)
                and name[len(stem) :].startswith(
                    (".dmg", ".deb", ".AppImage", "-setup.exe")
                )
                for name in names
            ):
                uncovered.append(f"{target}/{form}")
    return uncovered


def release_on_github(
    tag: str, assets: Path, names: list[str], slug: str, *, draft: bool, dry_run: bool
) -> dict[str, Any]:
    """The GitHub Release with the version's files, their digests and its
    metadata: created as a draft, filled, checked, and published unless
    ``draft``."""

    # The indexes are the domain's, not the release's.
    held = sorted(
        path.name
        for path in assets.iterdir()
        if path.is_file() and path.name not in ("latest.json", "latest.txt")
    )
    if held != sorted(names):
        raise ReleaseError(
            f"the files at hand are {held}, not the release's: {sorted(names)}"
        )
    commands: list[list[str]] = []

    def call(*args: str) -> str:
        commands.append(list(args))
        return "" if dry_run else driver.gh(*args).stdout

    exists = (
        driver.gh("release", "view", tag, "--repo", slug, check=False).returncode == 0
    )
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
    # A repeated release leaves the assets it uploaded before as they are.
    to_send = (
        names
        if not exists
        else driver.assets_to_send(tag, assets, names, slug, dry_run=dry_run)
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
            for line in driver.gh(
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
        if published != sorted(names):
            raise ReleaseError(
                f"the GitHub Release {tag} holds {published}, not the release's files"
            )
    if not draft:
        call("release", "edit", tag, "--repo", slug, "--draft=false", "--latest")
    return {"tag": tag, "draft": draft, "commands": commands}


def planned(command: list[str]) -> dict[str, Any]:
    """The publisher's planner, run: its plan (the files, their digests, the
    metadata, the indexes, what is not signed)."""

    done = subprocess.run(command, cwd=REPOSITORY, capture_output=True, text=True)
    if done.returncode != 0:
        raise ReleaseError(
            f"the publisher's planner refused the release: {done.stderr.strip()[-400:]}"
        )
    try:
        return json.loads(done.stdout)
    except ValueError as error:
        raise ReleaseError("the publisher's planner wrote no plan") from error


def publish(args: argparse.Namespace) -> dict[str, Any]:
    """What the release workflow runs: take the commit's forms from the
    store, verify each against its record and with ``build.py verify``, give
    them the GitHub Release, and publish them to the download domain.
    ``--draft`` stops before the release is published and before the domain
    is touched."""

    repo = Path(args.repo).resolve()
    if not args.tag.startswith(TAG_PREFIX):
        raise ReleaseError(f"{args.tag!r} is not a version tag ({TAG_PREFIX}...)")
    version = args.tag[len(TAG_PREFIX) :]
    commit = driver.commit_of_tag(repo, args.tag)
    if commit is None:
        raise ReleaseError(f"{repo} has no tag {args.tag}")
    declared = declared_version(repo, commit)
    if version != declared:
        raise ReleaseError(
            f"the tag names version {version}, the commit declares {declared}"
        )
    bucket = bucket_for(args)
    report = store_status(commit, bucket=bucket)
    if not report["complete"]:
        raise ReleaseError(
            f"the store does not hold a complete build of {commit[:12]}: "
            + ", ".join(
                f"{name} ({state['state']})"
                for name, state in report["forms"].items()
                if state["state"] != "stored"
            )
            + ("" if report["tests"] is not None else "; the workflow's tests")
        )
    destination = PACKAGE / "build" / "release" / "by-commit" / commit[:12] / "fetched"
    shutil.rmtree(destination, ignore_errors=True)
    missing = store_get(commit, destination, bucket=bucket)
    if missing:
        raise ReleaseError(f"not in the store: {', '.join(missing)}")
    # The release directory the publisher takes: manifest and files by form.
    release_dir = destination.parent / "publish" / version
    shutil.rmtree(release_dir, ignore_errors=True)
    names: list[str] = []
    for target in TARGETS:
        for form in FORMS:
            folder = destination / target / form
            record = record_of(folder, commit, target, form)
            if record["version"] != version:
                raise ReleaseError(
                    f"{target}/{form} in the store declares {record['version']}, the tag {version}"
                )
            out = release_dir / target / form
            out.mkdir(parents=True)
            shutil.copy2(folder / "manifest.json", out / "manifest.json")
            for item in record["files"]:
                shutil.copy2(folder / item["name"], out / item["name"])
    # Verified with the command's own build.py, which is today's tooling:
    # the released commit's own may lack a fix to the verification itself
    # (the first release's called a Mac-only tool on a Linux runner).
    if not args.dry_run:
        execute(
            [
                sys.executable,
                str(PACKAGE / "scripts" / "build.py"),
                "verify",
                "--files-only",
                "--directory",
                str(release_dir),
            ],
            cwd=PACKAGE,
        )
    # The publisher's planner names the files, writes their digests and the
    # metadata, and stages everything (the indexes included).
    staging = destination.parent / "staging"
    shutil.rmtree(staging, ignore_errors=True)
    url = base_url(args.profile, dict(os.environ))
    planner = [
        sys.executable,
        str(REPOSITORY / "deploy" / "aws-manage-downloads" / "plan_release.py"),
        "--release-dir",
        str(release_dir),
        "--version",
        version,
        "--kind",
        "manage",
        "--staging",
        str(staging),
        "--base-url",
        url,
        "--require-targets",
        ",".join(TARGETS),
        "--source-commit",
        commit,
    ]
    if args.allow_unsigned:
        planner.append("--allow-unsigned")
    document = planned(planner)
    # The files with a digest are the release's; the rest are their digests
    # and the metadata.
    names = sorted(entry["name"] for entry in document["files"] if entry.get("sha256"))
    assets = sorted(entry["name"] for entry in document["files"])
    uncovered = forms_without_a_file(names, version)
    if uncovered:
        raise ReleaseError(f"no published file for: {', '.join(uncovered)}")
    slug = args.github_repo or driver.github_repo(repo)
    on_github = release_on_github(
        args.tag,
        staging,
        assets,
        slug,
        draft=args.draft or args.dry_run,
        dry_run=args.dry_run,
    )
    downloads: list[str] | None = None
    if not args.draft and not args.skip_downloads:
        # The publisher is today's; the release directory is the commit's.
        source = (
            REPOSITORY
            if args.dry_run
            else driver.with_todays_publishers(source_of(repo, commit))
        )
        downloads = downloads_command(
            source,
            version,
            release_dir=release_dir,
            profile=args.profile,
            environ=dict(os.environ),
            keep_current=args.no_current,
            allow_unsigned=args.allow_unsigned,
            source_commit=commit,
            dry_run=args.dry_run,
        )
        if args.dry_run:
            print(" ".join(downloads))
            downloads = None
        else:
            done = subprocess.run(
                downloads, env={**os.environ, "ALLOW_AWS_DEPLOY": "1"}
            )
            if done.returncode != 0:
                raise ReleaseError(
                    f"the publisher failed with exit code {done.returncode}"
                )
    return {
        "commit": commit,
        "tag": args.tag,
        "version": version,
        "release_dir": str(release_dir),
        "files": names,
        "github": on_github,
        "downloads": downloads,
        "current": (None if args.draft or args.skip_downloads else not args.no_current),
    }


def current(args: argparse.Namespace) -> dict[str, Any]:
    """Make a published version the current one: the website's ``latest.json``
    names it from now on. Nothing is built and no file is uploaded."""

    version = args.version
    repo = Path(args.repo).resolve()
    if driver.commit_of_tag(repo, tag_of(version)) is None:
        raise ReleaseError(
            f"{repo} has no tag {tag_of(version)}: only a released version can be made current"
        )
    commit = driver.commit_of_tag(repo, tag_of(version))
    source = (
        REPOSITORY
        if args.dry_run
        else driver.with_todays_publishers(source_of(repo, commit or ""))
    )
    command = downloads_command(
        source,
        version,
        release_dir=None,
        profile=args.profile,
        environ=dict(os.environ),
        current_only=True,
        dry_run=args.dry_run,
    )
    if args.dry_run:
        print(" ".join(command))
        return {"version": version, "command": command, "made_current": False}
    done = subprocess.run(command, env={**os.environ, "ALLOW_AWS_DEPLOY": "1"})
    if done.returncode != 0:
        raise ReleaseError(f"the publisher failed with exit code {done.returncode}")
    return {"version": version, "command": command, "made_current": True}


# ---------------------------------------------------------------------------
# The website's release metadata
# ---------------------------------------------------------------------------

#: The website reads `src/content/releases/<product>.yaml`; the release writes
#: them, so that no page carries a second copy of an address or a digest.
SITE_RELEASES = Path("landing_page/src/content/releases")
SUFFIX_OF_KIND = {
    "disk-image": ".dmg",
    "installer": "-setup.exe",
    "package": ".deb",
    "appimage": ".AppImage",
}
ARCHIVE_TARGETS = (
    "darwin-arm64",
    "darwin-amd64",
    "linux-amd64",
    "linux-arm64",
    "windows-amd64",
    "windows-arm64",
)


def fetch_json(url: str) -> Any:
    import urllib.request

    with urllib.request.urlopen(url, timeout=120) as response:
        return json.load(response)


def fetch_json_when_there(url: str) -> Any:
    """The JSON document the domain serves at ``url``, or None when it holds
    nothing there: a private bucket behind the domain answers a missing key
    with "forbidden". Any other failure is the failure it is."""

    import urllib.error
    import urllib.request

    try:
        return fetch_json(url)
    except urllib.error.HTTPError as error:
        if error.code in (403, 404):
            return None
        raise


def fetch_text(url: str) -> str:
    import urllib.request

    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read().decode("utf-8")


def quoted(value: Any) -> str:
    return json.dumps(str(value))


def release_yaml(document: dict[str, Any]) -> str:
    """The metadata as YAML a person can read and diff."""

    lines: list[str] = []
    for name in ("product", "version", "tag", "cliVersion", "sourceCommit"):
        if document.get(name) is not None:
            lines.append(f"{name}: {quoted(document[name])}")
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


def published_name(version: str, target: str, form: str, kind: str) -> str:
    variant = "-with-cli" if form == "app-with-cli" else ""
    return (
        f"{PRODUCT}-v{version}-{SYSTEM_IN_NAME[target]}{variant}{SUFFIX_OF_KIND[kind]}"
    )


def application_document(index: dict[str, Any]) -> dict[str, Any]:
    """The website's document for the application, from the domain's index."""

    kinds = {".dmg": "disk-image", ".deb": "package", ".AppImage": "appimage"}
    files = []
    for file in index["files"]:
        name = str(file["name"])
        kind = next(
            (kind for ending, kind in kinds.items() if name.endswith(ending)),
            "installer",
        )
        files.append(
            {
                "target": file["target"],
                "form": file["form"],
                "kind": kind,
                "name": name,
                "url": file["url"],
                "bytes": file["bytes"],
                "sha256": file["sha256"],
            }
        )
    return {
        "product": "Crystal Lattice Manage",
        "version": index["version"],
        "tag": index["tag"],
        "cliVersion": index.get("cli_version"),
        "sourceCommit": index.get("source_commit"),
        "unsigned": index.get("unsigned") or [],
        "files": files,
    }


def signature_of(path: Path, kind: str) -> str:
    """The signature state of a built file, by the publisher's rule (the
    application bundle itself is asked like an image: `codesign`)."""

    import sys as _sys

    if str(PLANNERS) not in _sys.path:
        _sys.path.insert(0, str(PLANNERS))
    import plan_release

    if kind == "application":
        if not path.is_dir():
            return "unsigned: nothing built here for it"
        return (
            plan_release.macos_signature(path)
            if __import__("platform").system() == "Darwin"
            else "unsigned: not checked, which only a Mac can"
        )
    return plan_release.signature_of(path, kind)


def application_document_from_records(commit: str, url: str) -> dict[str, Any]:
    """The same from what was built for the commit here, by the publisher's
    naming: to build the page while the publication is pending."""

    root = by_commit(commit)
    files = []
    version: str | None = None
    unsigned = []
    for target in TARGETS:
        for form in FORMS:
            folder = root / target / form
            if not (folder / RECORD).is_file():
                raise ReleaseError(
                    f"nothing is built here for {target}/{form} of {commit[:12]}"
                )
            record = read_json(folder / RECORD)
            version = str(record["version"])
            for item in record["files"]:
                files.append(
                    {
                        "target": target,
                        "form": form,
                        "kind": item["kind"],
                        "name": published_name(version, target, form, item["kind"]),
                        "url": f"{url}/{published_name(version, target, form, item['kind'])}",
                        "bytes": item["bytes"],
                        "sha256": item["sha256"],
                    }
                )
            # What is not signed is read from the files, by the publisher's
            # own rule (`plan_release.signature_of`): a Mac form built with
            # the release key is signed, and is not named here.
            for item in record["files"]:
                path = folder / item["name"]
                state = signature_of(path, item["kind"])
                if state.startswith("unsigned"):
                    reason = state.removeprefix("unsigned").lstrip(": ") or "not signed"
                    unsigned.append(f"{SYSTEM_IN_NAME[target]}: {reason}")
    return {
        "product": "Crystal Lattice Manage",
        "version": version,
        "tag": tag_of(version or ""),
        "cliVersion": read_json(root / "macos" / "app-with-cli" / RECORD)["cli"][
            "version"
        ],
        "sourceCommit": commit,
        "unsigned": sorted(set(unsigned)),
        "files": files,
    }


def tool_document(version: str, url: str, records: dict[str, Any]) -> dict[str, Any]:
    """The website's document for the tool: the current version's archives
    (their digests from the store's records of the released commit) and its
    Windows installers (the domain's index of them)."""

    files = []
    for target in ARCHIVE_TARGETS:
        archive = records["targets"][target]["archive"]
        files.append(
            {
                "target": target,
                "form": "archive",
                "kind": "archive",
                "name": archive["name"],
                "url": f"{url}/{archive['name']}",
                "bytes": archive.get("bytes") or 0,
                "sha256": archive["sha256"],
            }
        )
    # The tool's Windows installers are published by the application's
    # release (only a Windows machine builds them). Until that release has
    # come, the document lists the archives alone; the application's release
    # then writes this document again, with the installers.
    installers = fetch_json_when_there(
        f"{url}/crystal-lattice-cli-v{version}-windows-installers.json"
    )
    for file in (installers or {}).get("files", []):
        files.append(
            {
                "target": file["target"],
                "form": "installer",
                "kind": "installer",
                "name": file["name"],
                "url": file["url"],
                "bytes": file["bytes"],
                "sha256": file["sha256"],
            }
        )
    return {
        "product": "Crystal Lattice CLI",
        "version": version,
        "tag": f"crystal-lattice-cli-v{version}",
        "unsigned": [],
        "files": files,
    }


def site(args: argparse.Namespace) -> dict[str, Any]:
    """Write the website's two release documents."""

    environ = dict(os.environ)
    repo = Path(args.repo).resolve()
    manage_url = base_url(args.profile, environ).rstrip("/")
    if args.from_records:
        commit = resolve_commit(repo, args.from_records)
        application = application_document_from_records(commit, manage_url)
    else:
        application = application_document(fetch_json(f"{manage_url}/latest.json"))
    tool_url = environ.get("CLI_DOWNLOADS_BASE_URL") or stack_output(
        args.profile, "DownloadsBaseUrl"
    )
    if not tool_url:
        raise ReleaseError("the tool's download address is not known")
    tool_url = tool_url.rstrip("/")
    version = (
        fetch_text(f"{tool_url}/latest.txt")
        .strip()
        .removeprefix("crystal-lattice-cli-v")
    )
    tag_commit = driver.commit_of_tag(repo, f"crystal-lattice-cli-v{version}")
    if tag_commit is None:
        raise ReleaseError(f"{repo} has no tag crystal-lattice-cli-v{version}")
    # Both products are stored in the profile's one bucket, under their own
    # prefixes.
    records = driver.store_report(tag_commit, bucket_for(args))
    documents = {
        "manage": application,
        "cli": tool_document(version, tool_url, records),
    }
    written = {}
    for product, document in documents.items():
        path = args.output / f"{product}.yaml"
        if not args.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(release_yaml(document), encoding="utf-8")
        written[product] = {
            "path": str(path),
            "version": document["version"],
            "files": len(document["files"]),
        }
    return {"profile": args.profile, "dry_run": args.dry_run, "written": written}


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------


def common(command: argparse.ArgumentParser, *, profile: bool = True) -> None:
    command.add_argument("--repo", type=Path, default=REPOSITORY)
    command.add_argument("--bucket", default=None, help="the store's bucket")
    if profile:
        command.add_argument("--profile", choices=("test", "prod"), default="prod")


def add_store_parser(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    store = commands.add_parser("store", help="the build store")
    sub = store.add_subparsers(dest="store_command", required=True)
    put = sub.add_parser("put", help="store what counts as built for the commit")
    put.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    put.add_argument("--targets", default=None, help="comma-separated targets")
    put.add_argument("--replace", action="store_true")
    put.add_argument("--dry-run", action="store_true")
    common(put)
    put.set_defaults(function=store_put_command)
    get = sub.add_parser("get", help="fetch the commit's forms")
    get.add_argument("--sha", required=True)
    get.add_argument("--destination", type=Path, required=True)
    common(get, profile=False)
    get.set_defaults(function=store_get_command)
    status_ = sub.add_parser("status", help="what the store holds for the commit")
    status_.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    common(status_)
    status_.set_defaults(function=store_status_command)
    tests = sub.add_parser("tests", help="record the workflow's test job")
    tests.add_argument("--sha", required=True)
    tests.add_argument("--result", choices=("passed", "failed"), required=True)
    tests.add_argument("--url", default=None, help="the run's address")
    tests.add_argument("--dry-run", action="store_true")
    common(tests)
    tests.set_defaults(function=store_tests_command)


def store_put_command(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    return store_put(
        commit,
        bucket=bucket_for(args),
        targets=chosen_targets(args.targets),
        replace=args.replace,
        dry_run=args.dry_run,
        log=print,
    )


def store_get_command(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    missing = store_get(commit, Path(args.destination), bucket=bucket_for(args))
    return {"commit": commit, "destination": str(args.destination), "missing": missing}


def store_status_command(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    return store_status(resolve_commit(repo, args.sha), bucket=bucket_for(args))


def store_tests_command(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    commit = resolve_commit(repo, args.sha)
    outcome = {"result": args.result, "url": args.url, "workflow": BUILD_WORKFLOW}
    if args.dry_run:
        print(f"would record the tests of {commit[:12]} as {args.result}")
        return {"commit": commit, **outcome, "recorded": False}
    document = put_tests(commit, outcome, bucket=bucket_for(args))
    return {**document, "recorded": True}


def add_build_parser(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    build_parser = commands.add_parser("build", help="build one form of the commit")
    build_parser.add_argument("--target", choices=TARGETS, required=True)
    build_parser.add_argument("--form", choices=FORMS, required=True)
    build_parser.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    build_parser.add_argument(
        "--environment",
        choices=("local", "machine", "container", "github"),
        default=None,
        help="where this runs (default: local)",
    )
    build_parser.add_argument(
        "--cli-version",
        default=None,
        help="the tool's released version that app-with-cli carries",
    )
    build_parser.add_argument(
        "--machine", help="user@host[:port] of the target's system"
    )
    build_parser.add_argument("--key", help="the SSH private key")
    build_parser.add_argument(
        "--known-hosts", help="a file with the machine's host keys"
    )
    build_parser.add_argument(
        "--workspace", help="where the tree is placed on the machine"
    )
    build_parser.add_argument("--rebuild-image", action="store_true")
    build_parser.add_argument(
        "--fresh", action="store_true", help="a new scratch checkout"
    )
    common(build_parser, profile=False)
    build_parser.set_defaults(function=build)


def add_release_parsers(commands: argparse._SubParsersAction) -> None:  # noqa: SLF001
    targets_parser = commands.add_parser(
        "targets", help="the targets, their forms and runners"
    )
    targets_parser.set_defaults(function=print_targets)

    status_parser = commands.add_parser(
        "status", help="what is built and stored for a commit"
    )
    status_parser.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    common(status_parser)
    status_parser.set_defaults(function=status)

    plan_parser = commands.add_parser("plan", help="where a commit's targets are built")
    plan_parser.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    plan_parser.add_argument(
        "--preset", default=None, help="a preset by name (default: the product's)"
    )
    plan_parser.add_argument("--targets", default=None, help="comma-separated targets")
    plan_parser.add_argument(
        "--force", action="store_true", help="plan GitHub's targets even when stored"
    )
    plan_parser.add_argument(
        "--without-store", action="store_true", help="do not ask the store"
    )
    common(plan_parser)
    plan_parser.set_defaults(function=plan)

    run_parser = commands.add_parser(
        "run", help="build what the preset says, here and on GitHub"
    )
    run_parser.add_argument("--sha", default=None, help="the commit (default: HEAD)")
    run_parser.add_argument("--preset", default=None)
    run_parser.add_argument("--targets", default=None, help="comma-separated targets")
    run_parser.add_argument("--cli-version", default=None)
    run_parser.add_argument("--machine")
    run_parser.add_argument("--key")
    run_parser.add_argument("--known-hosts")
    run_parser.add_argument("--workspace")
    run_parser.add_argument("--rebuild-image", action="store_true")
    run_parser.add_argument("--dry-run", action="store_true")
    run_parser.add_argument(
        "--no-wait", action="store_true", help="do not follow GitHub's run"
    )
    run_parser.add_argument(
        "--sequential",
        action="store_true",
        help="build one environment at a time, whatever the preset says",
    )
    common(run_parser)
    run_parser.set_defaults(function=run)

    release_parser = commands.add_parser(
        "release", help="tag a complete commit; the tag releases"
    )
    release_parser.add_argument(
        "--sha", default=None, help="the commit (default: HEAD)"
    )
    release_parser.add_argument("--dry-run", action="store_true")
    release_parser.add_argument("--no-wait", action="store_true")
    common(release_parser)
    release_parser.set_defaults(function=release)

    publish_parser = commands.add_parser(
        "publish-from-store", help="(the workflow) release from the store"
    )
    publish_parser.add_argument("--tag", required=True, help="the version tag")
    publish_parser.add_argument(
        "--draft", action="store_true", help="stop before anything is public"
    )
    publish_parser.add_argument(
        "--no-current", action="store_true", help="leave latest.json as it is"
    )
    publish_parser.add_argument("--skip-downloads", action="store_true")
    publish_parser.add_argument(
        "--allow-unsigned", action="store_true", help="this release is not signed"
    )
    publish_parser.add_argument(
        "--github-repo", default=None, help="owner/name (default: origin)"
    )
    publish_parser.add_argument("--dry-run", action="store_true")
    common(publish_parser)
    publish_parser.set_defaults(function=publish)

    site_parser = commands.add_parser(
        "site", help="write the website's release metadata"
    )
    site_parser.add_argument(
        "--output",
        type=Path,
        default=REPOSITORY / "landing_page" / "src" / "content" / "releases",
    )
    site_parser.add_argument(
        "--from-records",
        default=None,
        help="the application's part from what was built for a commit here",
    )
    site_parser.add_argument("--dry-run", action="store_true")
    common(site_parser)
    site_parser.set_defaults(function=site)

    current_parser = commands.add_parser(
        "current", help="make a published version the current one"
    )
    current_parser.add_argument("--version", required=True, help="a released version")
    current_parser.add_argument("--dry-run", action="store_true")
    common(current_parser)
    current_parser.set_defaults(function=current)


def print_targets(args: argparse.Namespace) -> dict[str, Any]:
    return {
        name: {"forms": FORMS, "system": SYSTEM_OF[name], "runner": RUNNER_OF[name]}
        for name in TARGETS
    }


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add_build_parser(commands)
    add_store_parser(commands)
    add_release_parsers(commands)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    try:
        result = args.function(args)
    except ReleaseError as error:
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
        print(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
