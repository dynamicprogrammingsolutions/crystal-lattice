#!/usr/bin/env python3
"""The build store: what was built from a commit, kept by commit.

A private S3 bucket, one per download profile. Under
``crystal-lattice-cli/`` each commit has a prefix with its targets'
archives and records, and the result of the workflow's test job:

    crystal-lattice-cli/<commit>/<target>/<archive>
    crystal-lattice-cli/<commit>/<target>/record.json
    crystal-lattice-cli/<commit>/tests.json

What is not released is removed by the bucket's lifecycle rule. Nothing in
the store is public.

The bucket is named by an explicit value, else by the variable
``CLI_BUILD_STORE_BUCKET`` (how a workflow gets it), else read from the
download domain's stack of the profile (how this machine gets it).
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import time
import tempfile
from typing import Any, Iterable, Sequence

from release_base import (
    RECORD_NAME,
    TARGETS,
    ReleaseError,
    read_json,
    release_dir,
    sha256_of,
)

STORE_PREFIX = "crystal-lattice-cli"
TESTS_NAME = "tests.json"
BUCKET_VARIABLE = "CLI_BUILD_STORE_BUCKET"
STACK_OF_PROFILE = "crystal-lattice-cli-downloads-{profile}"
STACK_OUTPUT = "BuildStoreBucket"
DEFAULT_REGION = "us-east-1"


def aws(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """The AWS CLI in the region of the download stacks: ``AWS_REGION`` (a
    workflow sets it with its credentials), else the region the deploy
    scripts use by default. Works with the CLI's versions 1 and 2 (a
    workflow installs version 1 with pip)."""

    region = os.environ.get("AWS_REGION", DEFAULT_REGION)
    command = ["aws", "--region", region, "--output", "json", *args]
    try:
        return subprocess.run(command, check=check, capture_output=True, text=True)
    except FileNotFoundError:
        raise ReleaseError(
            "the AWS CLI is required for the build store: https://aws.amazon.com/cli/"
        ) from None
    except subprocess.CalledProcessError as error:
        lines = [line for line in (error.stderr or "").splitlines() if line.strip()]
        raise ReleaseError(
            f"the AWS CLI failed ({' '.join(args[:2])}, exit code "
            f"{error.returncode}): {lines[-1] if lines else 'no message'}"
        ) from None


def stack_bucket(profile: str) -> str:
    result = aws(
        "cloudformation",
        "describe-stacks",
        "--stack-name",
        STACK_OF_PROFILE.format(profile=profile),
        check=False,
    )
    if result.returncode != 0:
        raise ReleaseError(
            f"the stack of the {profile} profile cannot be read "
            f"({result.stderr.strip().splitlines()[-1] if result.stderr.strip() else result.returncode})"
        )
    try:
        outputs = json.loads(result.stdout)["Stacks"][0]["Outputs"]
    except (ValueError, KeyError, IndexError) as error:
        raise ReleaseError(
            f"the stack of the {profile} profile does not describe itself"
        ) from error
    for output in outputs:
        if output.get("OutputKey") == STACK_OUTPUT:
            return str(output["OutputValue"])
    raise ReleaseError(
        f"the stack of the {profile} profile has no {STACK_OUTPUT} output: "
        "update it (deploy/aws-cli-downloads/up.sh)"
    )


def resolve_bucket(
    given: str | None, profile: str, environ: dict[str, str] | None = None
) -> str:
    if given:
        return given
    environ = os.environ if environ is None else environ
    if environ.get(BUCKET_VARIABLE):
        return environ[BUCKET_VARIABLE]
    return stack_bucket(profile)


def key(commit: str, *parts: str) -> str:
    return "/".join((STORE_PREFIX, commit, *parts))


def uri(bucket: str, *parts: str) -> str:
    return f"s3://{bucket}/{key(*parts)}"


@dataclass(frozen=True)
class Built:
    target: str
    archive: Path
    record: dict[str, Any]
    #: A Windows target's `setup.exe`, when the record names one.
    installer: Path | None = None

    @property
    def sha256(self) -> str:
        return str(self.record["archive"]["sha256"])


def built_in(folder: Path, commit: str, target: str) -> Built:
    """What was built for ``target`` of ``commit`` in ``folder`` (the
    target's own folder), checked against its record: an archive without a
    record, or not the one the record describes, cannot count."""

    record_path = folder / RECORD_NAME
    if not record_path.is_file():
        raise ReleaseError(
            f"nothing counts as built for {target} of {commit[:12]}: "
            f"{record_path} is missing (a scenario failed, or was skipped)"
        )
    record = read_json(record_path)
    if record.get("commit") != commit or record.get("target") != target:
        raise ReleaseError(
            f"{record_path} describes {record.get('target')} of "
            f"{str(record.get('commit'))[:12]}, not {target} of {commit[:12]}"
        )
    archive = folder / str(record["archive"]["name"])
    if not archive.is_file():
        raise ReleaseError(f"the archive the record describes is missing: {archive}")
    digest = sha256_of(archive)
    if digest != record["archive"]["sha256"]:
        raise ReleaseError(
            f"{archive.name} is not the archive its record describes "
            f"(sha256 {digest[:12]}..., the record says "
            f"{str(record['archive']['sha256'])[:12]}...)"
        )
    installer = None
    named = record.get("installer")
    if named:
        installer = folder / str(named["name"])
        if not installer.is_file():
            raise ReleaseError(
                f"the installer the record describes is missing: {installer}"
            )
        digest = sha256_of(installer)
        if digest != named["sha256"]:
            raise ReleaseError(
                f"{installer.name} is not the installer its record describes "
                f"(sha256 {digest[:12]}..., the record says {str(named['sha256'])[:12]}...)"
            )
    return Built(target=target, archive=archive, record=record, installer=installer)


def built(repo: Path, commit: str, target: str) -> Built:
    return built_in(release_dir(repo, commit) / target, commit, target)


def targets_to_store(
    repo: Path, commit: str, targets: Iterable[str] | None
) -> list[str]:
    """The targets to store, in the table's order: those given, or every
    one that counts as built for ``commit``."""

    if targets is not None:
        wanted = set(targets)
        return [target for target in TARGETS if target in wanted]
    directory = release_dir(repo, commit)
    if not directory.is_dir():
        return []
    return [
        target for target in TARGETS if (directory / target / RECORD_NAME).is_file()
    ]


def stored_record(bucket: str, commit: str, target: str) -> dict[str, Any] | None:
    result = aws("s3", "cp", uri(bucket, commit, target, RECORD_NAME), "-", check=False)
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise ReleaseError(
            f"the stored record of {target} for {commit[:12]} is not JSON"
        ) from error


def upload(
    bucket: str, commit: str, *parts: str, path: Path, content_type: str
) -> None:
    aws(
        "s3",
        "cp",
        str(path),
        uri(bucket, commit, *parts),
        "--content-type",
        content_type,
        "--metadata",
        f"sha256={sha256_of(path)}",
    )


def put(
    repo: Path,
    commit: str,
    *,
    bucket: str,
    targets: Iterable[str] | None = None,
    replace: bool = False,
    dry_run: bool = False,
    log=None,
) -> dict[str, Any]:
    """Store what counts as built for ``commit``: each target's archive,
    its installer when it has one, and its record. An archive that is
    already there with the same digest is left alone; one that is there
    with another digest is refused unless ``replace`` is given."""

    log = log or (lambda message: None)
    stored: dict[str, str] = {}
    for target in targets_to_store(repo, commit, targets):
        item = built(repo, commit, target)
        earlier = None if dry_run else stored_record(bucket, commit, target)
        if earlier is not None:
            earlier_digest = str(earlier.get("archive", {}).get("sha256"))
            earlier_installer = str((earlier.get("installer") or {}).get("sha256"))
            same_installer = (item.installer is None) or (
                earlier_installer == str(item.record.get("installer", {}).get("sha256"))
            )
            if earlier_digest == item.sha256 and same_installer:
                log(f"{target}: already stored, this digest")
                stored[target] = item.sha256
                continue
            if not replace:
                raise ReleaseError(
                    f"{target} is already stored for {commit[:12]} with "
                    f"another digest ({earlier_digest[:12]}...); a rebuild "
                    "replaces it with --replace"
                )
            log(f"{target}: replacing the stored archive")
        if dry_run:
            log(f"{target}: would store {item.archive.name} ({item.sha256[:12]}...)")
        else:
            upload(
                bucket,
                commit,
                target,
                item.archive.name,
                path=item.archive,
                content_type="application/octet-stream",
            )
            if item.installer is not None:
                upload(
                    bucket,
                    commit,
                    target,
                    item.installer.name,
                    path=item.installer,
                    content_type="application/vnd.microsoft.portable-executable",
                )
            upload(
                bucket,
                commit,
                target,
                RECORD_NAME,
                path=item.archive.parent / RECORD_NAME,
                content_type="application/json",
            )
            made = item.archive.name + (
                f" and {item.installer.name}" if item.installer is not None else ""
            )
            log(f"{target}: stored {made} ({item.sha256[:12]}...)")
        stored[target] = item.sha256
    return {"commit": commit, "bucket": bucket, "stored": stored}


#: A copy from the store fails now and then for no reason the store gives (a
#: connection that drops); it is tried again before it counts as a failure.
FETCH_ATTEMPTS = 3


def fetch_folder(source: str, folder: Path) -> tuple[str, str]:
    """Copy a folder of the store into ``folder``. Returns ``("fetched", "")``
    when it is there, ``("empty", "")`` when the store holds nothing there
    (the CLI copies nothing and says nothing), and ``("failed", reason)`` when
    the copy could not be made after ``FETCH_ATTEMPTS`` tries."""

    folder.mkdir(parents=True, exist_ok=True)
    reason = ""
    for attempt in range(FETCH_ATTEMPTS):
        result = aws(
            "s3", "cp", "--recursive", source, str(folder.resolve()) + "/", check=False
        )
        if result.returncode == 0:
            return ("fetched", "") if any(folder.iterdir()) else ("empty", "")
        lines = [line for line in (result.stderr or "").splitlines() if line.strip()]
        reason = lines[-1].strip() if lines else f"exit code {result.returncode}"
        if attempt + 1 < FETCH_ATTEMPTS:
            time.sleep(2 * (attempt + 1))
    return ("failed", reason)


def get(
    commit: str,
    destination: Path,
    *,
    bucket: str,
    targets: Sequence[str] = tuple(TARGETS),
) -> list[str]:
    """Fetch the archives and records of ``commit`` into ``destination``
    as the build wrote them. Returns the targets that are not there, each
    with the reason when the store has it but it could not be fetched."""

    destination.mkdir(parents=True, exist_ok=True)
    missing: list[str] = []
    for target in targets:
        state, reason = fetch_folder(
            uri(bucket, commit, target) + "/", destination / target
        )
        if state == "empty":
            missing.append(target)
        elif state == "failed":
            missing.append(f"{target} (could not be fetched: {reason})")
    return missing


def tests_of(bucket: str, commit: str) -> dict[str, Any] | None:
    result = aws("s3", "cp", uri(bucket, commit, TESTS_NAME), "-", check=False)
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise ReleaseError(
            f"the stored test result of {commit[:12]} is not JSON"
        ) from error


def put_tests(
    commit: str,
    outcome: dict[str, Any],
    *,
    bucket: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Record the outcome of the workflow's test job for ``commit``."""

    document = {"schema": 1, "commit": commit, **outcome}
    if dry_run:
        print("would record the tests of " f"{commit[:12]} as {document.get('result')}")
        return document
    with tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    ) as handle:
        json.dump(document, handle)
        path = handle.name
    try:
        aws(
            "s3",
            "cp",
            path,
            uri(bucket, commit, TESTS_NAME),
            "--content-type",
            "application/json",
        )
    finally:
        os.unlink(path)
    return document


def status(
    commit: str, *, bucket: str, targets: Sequence[str] = tuple(TARGETS)
) -> dict[str, Any]:
    """What the store holds for ``commit``: each target's archive and
    digest (and its installer, for a Windows target), or that it is
    missing; whether the workflow's tests are recorded; and whether the
    commit is complete for a release."""

    listing = aws(
        "s3api",
        "list-objects-v2",
        "--bucket",
        bucket,
        "--prefix",
        key(commit) + "/",
    )
    try:
        listed = json.loads(listing.stdout)
    except ValueError as error:
        raise ReleaseError("the store's listing is not JSON") from error
    # Nothing there yet: version 1 of the CLI answers without "Contents".
    present = {item["Key"] for item in listed.get("Contents", [])}
    report: dict[str, Any] = {
        "commit": commit,
        "bucket": bucket,
        "targets": {},
        "tests": None,
        "complete": True,
    }
    for target in targets:
        record = stored_record(bucket, commit, target)
        if record is None:
            report["targets"][target] = {"state": "missing"}
            report["complete"] = False
            continue
        archive_key = key(commit, target, str(record["archive"]["name"]))
        installer = record.get("installer")
        installer_key = (
            key(commit, target, str(installer["name"])) if installer else None
        )
        if archive_key not in present:
            state = "record only"
        elif installer_key is not None and installer_key not in present:
            state = "archive only"
        elif (
            installer is None
            and target in TARGETS
            and TARGETS[target].platform == "windows"
        ):
            # Built before the installers were the tool's own (0.2.8).
            state = "stored without its installer"
        else:
            state = "stored"
        report["targets"][target] = {
            "state": state,
            "archive": record["archive"],
            **({"installer": installer} if installer else {}),
            "builder": record.get("builder"),
            "version": record.get("version"),
        }
        if state != "stored":
            report["complete"] = False
    report["tests"] = tests_of(bucket, commit)
    if report["tests"] is None or report["tests"].get("result") != "passed":
        report["complete"] = False
    return report


def verify_fetched(
    root: Path, commit: str, targets: Sequence[str] = tuple(TARGETS)
) -> dict[str, Any]:
    """That what was fetched under ``root`` (``<target>/`` folders) is
    what the records describe: every target, every digest. Raises naming
    the first problem."""

    versions: set[str] = set()
    for target in targets:
        item = built_in(root / target, commit, target)
        versions.add(str(item.record["version"]))
    if len(versions) != 1:
        raise ReleaseError(
            "the archives of the commit declare different versions: "
            + ", ".join(sorted(versions))
        )
    return {"version": versions.pop(), "targets": list(targets)}
