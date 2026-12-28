#!/usr/bin/env python3
"""Build the packages of Crystal Lattice Manage from one machine.

    python desktop/crystal-lattice-manage/scripts/build.py build --target macos --form app
    python desktop/crystal-lattice-manage/scripts/build.py build --target windows-arm64 --form app-with-cli
    python desktop/crystal-lattice-manage/scripts/build.py build --target linux-amd64 --form app \
        --machine ubuntu@<host>
    python desktop/crystal-lattice-manage/scripts/build.py verify

Targets and where their commands run
------------------------------------
`macos` (one bundle for Apple silicon and Intel), `macos-arm64` and
`macos-amd64` run on a Mac. `linux-arm64` and `linux-amd64` run natively on
Linux; on another Linux machine reached over SSH when one is named
(`--machine user@host`, or `CRYSTAL_LATTICE_LINUX_BUILD_HOST` and `_USER`),
which is how a cloud machine builds; and otherwise in a Linux container
(`scripts/linux.Dockerfile`). `windows-arm64` and `windows-amd64` run on a
Windows machine reached over SSH when this machine is not Windows
(`--machine user@host`, or `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`;
`scripts/setup-windows-build-vm.ps1` installs its tools), and natively on
Windows. A machine builds its own architecture: a package of another
architecture is cross-compiled from there, which is not verified.

The toolchain is the same in every environment because each reads it from
the same two files of the package: `src-tauri/rust-toolchain.toml` for Rust
and `.node-version` for Node.js.

Forms
-----
`app` is the application alone. `app-with-cli` is the application with one
released command-line archive as a resource, which the first run installs
without a download. `cli` is the command-line tool alone: an installer that
wraps the released archive on Windows; on macOS and Linux nothing is built,
because the script installers install the released archive as before.

The command-line archive that an `app-with-cli` build pins is the current
release for the target, downloaded from where the application downloads it on
first run, or one given with `--cli-archive`. A release pins what it built.

Results go to `desktop/crystal-lattice-manage/build/release/<version>/`, one
directory per target and form, with a manifest that `verify` checks: each
artifact is present, has the right version and architecture, and is signed
when the build signed it; a pinned archive is the released one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import plistlib
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

# One way to reach a build machine and one way to reach a Linux container,
# shared with the tool's release command.
REPOSITORY_SCRIPTS = str(Path(__file__).resolve().parents[3] / "scripts")
if REPOSITORY_SCRIPTS not in sys.path:
    sys.path.insert(0, REPOSITORY_SCRIPTS)

from build_container import (  # noqa: E402
    ensure_image as ensure_container_image,
)
from build_container import (  # noqa: E402
    source_digest as container_source_digest,
)
from build_machine import (  # noqa: E402
    SSH_OPTIONS,  # noqa: F401  # the tests read it here
    SYSTEMS,
    Machine,
    MachineError,
    default_workspace,  # noqa: F401  # the tests read it here
    machine_for_system,
    powershell,
    ssh_command,
)
from code_signing import (  # noqa: E402
    SigningError,
    is_stapled,
    notarize,
    release_key,
    sign,
    signing_identity,
    staple,
)

PACKAGE = Path(__file__).resolve().parents[1]
REPOSITORY = PACKAGE.parents[1]
CLI_BUILD = PACKAGE / "build" / "cli"


def staging(target: Target) -> Path:
    """Where a target's pinned archive waits; one folder per target, so that
    two builds never clear each other's files."""
    return CLI_BUILD / target.name


# Not under `dist/`: the frontend build empties that on every run.
RELEASES = PACKAGE / "build" / "release"
DOWNLOAD_BASE_URL = "https://download.crystallattice.dev/crystal-lattice-cli"
ARCHIVE_PACKAGE = "crystal-lattice-python-runtime"
PRODUCT = "Crystal Lattice Manage"
BINARY = "crystal-lattice-manage"
IMAGE = "crystal-lattice-manage-build"


class BuildError(Exception):
    """A step failed; the message says what."""


@dataclass(frozen=True)
class Target:
    name: str
    #: What Rust calls the compilation target.
    rust: str
    #: The command-line archives the application can install there.
    archives: tuple[str, ...]
    #: The system the build's commands run on.
    host: str
    #: For Linux in a container: the platform Docker names it by.
    docker: str | None = None


TARGETS = {
    target.name: target
    for target in (
        Target(
            "macos",
            "universal-apple-darwin",
            ("darwin-arm64", "darwin-amd64"),
            "darwin",
        ),
        Target("macos-arm64", "aarch64-apple-darwin", ("darwin-arm64",), "darwin"),
        Target("macos-amd64", "x86_64-apple-darwin", ("darwin-amd64",), "darwin"),
        Target("windows-arm64", "aarch64-pc-windows-msvc", ("windows-arm64",), "win32"),
        Target("windows-amd64", "x86_64-pc-windows-msvc", ("windows-amd64",), "win32"),
        Target(
            "linux-arm64",
            "aarch64-unknown-linux-gnu",
            ("linux-arm64",),
            "linux",
            "linux/arm64",
        ),
        Target(
            "linux-amd64",
            "x86_64-unknown-linux-gnu",
            ("linux-amd64",),
            "linux",
            "linux/amd64",
        ),
    )
}
FORMS = ("app", "cli", "app-with-cli")

PE_MACHINES = {0xAA64: "aarch64", 0x8664: "x86_64", 0x14C: "x86"}
ELF_MACHINES = {183: "aarch64", 62: "x86_64"}


def say(message: str) -> None:
    print(message, flush=True)


def package_version() -> str:
    return json.loads((PACKAGE / "package.json").read_text())["version"]


def pinned_node_version() -> str:
    """The Node.js version every environment builds with, from `.node-version`."""
    version = (PACKAGE / ".node-version").read_text().strip()
    if not version:
        raise BuildError(".node-version names no version")
    return version


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


#: On Windows npm's command is a `.cmd` file, which a process starts by that name.
NPM = "npm.cmd" if sys.platform == "win32" else "npm"


def tauri_command() -> list[str]:
    """The Tauri CLI through its package's script, the same on every system.

    (`npx --no-install tauri` did not find the command on Windows, where the
    package is installed at the repository's root.)
    """
    for base in (PACKAGE, REPOSITORY):
        script = base / "node_modules" / "@tauri-apps" / "cli" / "tauri.js"
        if script.is_file():
            return ["node", str(script)]
    raise BuildError(
        "The Tauri CLI is not installed: run `npm ci` in the repository first"
    )


def run(argv: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> str:
    """Run a command where its output can be seen, and fail with it."""
    say(f"    {' '.join(argv[:6])}{' …' if len(argv) > 6 else ''}")
    completed = subprocess.run(
        argv,
        cwd=cwd,
        env={**os.environ, **(env or {})},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if completed.stdout:
        print(completed_stdout_tail(completed.stdout), end="", flush=True)
    if completed.returncode != 0:
        raise BuildError(f"{' '.join(argv[:3])} exited with {completed.returncode}")
    return completed.stdout


def completed_stdout_tail(text: str, lines: int = 25) -> str:
    kept = text.rstrip("\n").split("\n")[-lines:]
    return "\n".join(kept) + "\n"


def capture(argv: list[str], *, cwd: Path | None = None) -> str:
    completed = subprocess.run(
        argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    if completed.returncode != 0:
        raise BuildError(
            f"{' '.join(argv)} exited with {completed.returncode}: {completed.stderr.strip()}"
        )
    return completed.stdout


# ---------------------------------------------------------------------------
# The command-line archive that is pinned
# ---------------------------------------------------------------------------


def extension_for(archive_target: str) -> str:
    return ".zip" if archive_target.startswith("windows-") else ".tar.gz"


def archive_name(version: str, archive_target: str) -> str:
    return (
        f"{ARCHIVE_PACKAGE}-v{version}-{archive_target}{extension_for(archive_target)}"
    )


def fetch(url: str, destination: Path) -> Path:
    """Download with curl, which uses the certificate store of its system.

    (A Python of its own, such as the python.org build on a Mac, has no
    certificates unless they were installed for it.)
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    say(f"    downloading {url}")
    run(
        [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--retry",
            "3",
            "--output",
            str(partial),
            url,
        ],
        cwd=REPOSITORY,
    )
    partial.replace(destination)
    return destination


def released_version() -> str:
    """The version the download domain names as current."""
    with tempfile.TemporaryDirectory() as folder:
        tag = (
            fetch(f"{DOWNLOAD_BASE_URL}/latest.txt", Path(folder) / "latest.txt")
            .read_text()
            .strip()
        )
    version = tag.removeprefix("crystal-lattice-cli-v").lstrip("v")
    if not version:
        raise BuildError(f"The download domain named no version: {tag!r}")
    return version


def download(version: str, archive_target: str) -> Path:
    name = archive_name(version, archive_target)
    url = f"{DOWNLOAD_BASE_URL}/{name}"
    destination = fetch(url, CLI_STAGING / name)
    if destination.stat().st_size < 1_000_000:
        raise BuildError(
            f"{url} is too small to be the archive ({destination.stat().st_size} bytes)"
        )
    return destination


def version_of_archive(name: str, archive_target: str) -> str:
    """The version in an archive's name; the name must be a released one."""
    stem = ARCHIVE_PACKAGE + "-v"
    suffix = f"-{archive_target}{extension_for(archive_target)}"
    if not (
        name.startswith(stem)
        and name.endswith(suffix)
        and len(name) > len(stem) + len(suffix)
    ):
        raise BuildError(f"{name} is not a released archive for {archive_target}")
    return name[len(stem) : -len(suffix)]


def pin_archives(
    target: Target, given: str | None, released: str | None = None
) -> list[dict[str, str]]:
    """Place the archive(s) the application will carry in the target's folder."""
    global CLI_STAGING
    CLI_STAGING = staging(target)
    if given and len(target.archives) > 1:
        raise BuildError(
            "A bundle for two architectures takes the released archives; --cli-archive is for one"
        )
    if given:
        # A given archive is relative to the package, so that the same option
        # means the same file on the machine, in the container, and over SSH.
        path = Path(given).expanduser()
        if not path.is_absolute():
            path = PACKAGE / path
        path = path.resolve()
        if path.parent != CLI_STAGING.resolve():
            shutil.rmtree(CLI_STAGING, ignore_errors=True)
            CLI_STAGING.mkdir(parents=True)
            shutil.copy2(path, CLI_STAGING / path.name)
        return [
            {
                "file": path.name,
                "target": target.archives[0],
                "version": version_of_archive(path.name, target.archives[0]),
                "sha256": sha256(CLI_STAGING / path.name),
                "source": str(path),
            }
        ]
    shutil.rmtree(CLI_STAGING, ignore_errors=True)
    CLI_STAGING.mkdir(parents=True)
    # A bundle for two architectures carries both released archives; the
    # application picks the one of the architecture it runs as.
    version = released or released_version()
    pinned = []
    for archive_target in target.archives:
        placed = download(version, archive_target)
        source = f"{DOWNLOAD_BASE_URL}/{placed.name}"
        pinned.append(
            {
                "file": placed.name,
                "target": archive_target,
                "version": version,
                "sha256": sha256(placed),
                "source": source,
            }
        )
    return pinned


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------


def config_for(target: Target, form: str, version: str) -> str:
    config: dict[str, object] = {"version": version}
    if form == "app-with-cli":
        config["bundle"] = {"resources": {f"../build/cli/{target.name}/": "cli/"}}
    return json.dumps(config)


def signing_environment(
    target: Target, environ: Mapping[str, str] | None = None
) -> dict[str, str]:
    """What Tauri needs to sign and notarize a macOS bundle, from the
    release's key (`scripts/code_signing.py` names the variables); empty
    for any other target, and when the key is not named — the bundle is
    then unsigned, and the release says so.

    The identity is `APPLE_SIGNING_IDENTITY` when it is given, else the
    keychain's "Developer ID Application" identity. A runner whose keychain
    has no such certificate also needs `APPLE_CERTIFICATE` and
    `APPLE_CERTIFICATE_PASSWORD`; those pass through as they are.
    """

    if target.host != "darwin":
        return {}
    environ = os.environ if environ is None else environ
    try:
        key = release_key(environ)
        if not key:
            return {}
        identity = signing_identity(environ)
    except SigningError as error:
        raise BuildError(str(error)) from error
    assert identity is not None
    return {
        "APPLE_API_KEY": key["key_id"],
        "APPLE_API_ISSUER": key["issuer_id"],
        "APPLE_API_KEY_PATH": key["key_path"],
        "APPLE_SIGNING_IDENTITY": identity,
    }


def build_here(
    target: Target, form: str, version: str, *, disk_image: bool = True
) -> None:
    """Build on this machine, which is the target's system.

    On macOS the disk image is made after the application bundle. Its layout
    is written through Finder, which answers only a session macOS lets
    control it; when Finder does not answer, the application bundle is kept
    and the missing disk image is reported.
    """
    env = {}
    if form == "app-with-cli":
        # One value per build preset (Q-9b): on when the tool comes with it.
        env["CRYSTAL_LATTICE_MANAGE_START_AT_SIGN_IN"] = "on"
    if target.host == "linux":
        # The AppImage tools mount images otherwise, which a container cannot.
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
    env.update(signing_environment(target))
    signing = env.get("APPLE_SIGNING_IDENTITY")
    if signing:
        say(
            "    The bundle is signed with the Developer ID identity and notarized "
            "with the release key; notarization waits for Apple (several minutes)."
        )
        # The disk image is made below from the stapled application, not by
        # the bundler, which staples nothing and does not notarize an image.
        disk_image = False
    run([NPM, "run", "build"], cwd=PACKAGE, env=env)
    command = [
        *tauri_command(),
        "build",
        "--target",
        target.rust,
        "--config",
        config_for(target, form, version),
    ]
    if not disk_image:
        command.extend(["--bundles", "app"])
    if target.host == "linux":
        # Two steps: the AppImage is made by an x86_64 program that an
        # emulated container may refuse to run, and its failure must not take
        # the Debian package with it.
        run([*command, "--bundles", "deb"], cwd=PACKAGE, env=env)
        try:
            run([*command, "--bundles", "appimage"], cwd=PACKAGE, env=env)
        except BuildError:
            say("")
            say(
                "    The AppImage was not built: its tool did not run here (an emulated container"
            )
            say(
                "    can refuse an x86_64 AppImage). A Debian package was built. On an x86_64 Linux"
            )
            say("    machine, or on a Linux runner, the AppImage builds the same way.")
    else:
        try:
            run(command, cwd=PACKAGE, env=env)
        except BuildError:
            application_built = target.host == "darwin" and any(
                path.suffix == ".app"
                for path in (bundle_directory(target) / "macos").glob("*.app")
            )
            if not application_built:
                raise
            say("")
            say("    The disk image was not built: Finder did not answer the bundler.")
            say(
                "    From a session macOS lets control Finder, or on a release runner, the step passes."
            )
            say(
                "    The application bundle is built; the disk image is missing from this build."
            )
    if signing:
        finish_macos_release(
            target,
            version,
            identity=str(signing),
            key={
                "key_id": env["APPLE_API_KEY"],
                "issuer_id": env["APPLE_API_ISSUER"],
                "key_path": env["APPLE_API_KEY_PATH"],
            },
        )
    for leftover in (bundle_directory(target) / "macos").glob("rw.*.dmg"):
        leftover.unlink()


def finish_macos_release(
    target: Target, version: str, *, identity: str, key: Mapping[str, str]
) -> Path:
    """What the bundler leaves out on macOS (it notarizes the application
    it signed, but staples nothing and does not notarize a disk image): the
    application's staple, and the disk image — made here from the stapled
    application, signed, notarized and stapled itself. Returns the image."""

    application = bundle_directory(target) / "macos" / f"{PRODUCT}.app"
    try:
        if not is_stapled(application):
            staple(application)
        image = disk_image_of(application, f"{PRODUCT}_{version}_universal.dmg")
        sign(image, identity, executable=False)
        notarize(image, key)
        staple(image)
    except SigningError as error:
        raise BuildError(str(error)) from error
    say(f"    notarized and stapled: {application.name}; {image.name}")
    return image


def disk_image_of(application: Path, name: str) -> Path:
    """A compressed disk image holding the application and a link to
    `/Applications`, made without Finder: a layout written through Finder
    needs a session macOS lets control it."""

    staging = application.parent / "image-staging"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    shutil.copytree(application, staging / application.name, symlinks=True)
    (staging / "Applications").symlink_to("/Applications")
    image = application.parent.parent / "dmg" / name
    image.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "hdiutil",
            "create",
            "-quiet",
            "-volname",
            PRODUCT,
            "-srcfolder",
            str(staging),
            "-ov",
            "-format",
            "UDZO",
            str(image),
        ],
        cwd=PACKAGE,
    )
    shutil.rmtree(staging, ignore_errors=True)
    return image


def bundle_directory(target: Target) -> Path:
    # Cargo's target directory: `CARGO_TARGET_DIR` where it is set (a build by
    # commit keeps one for all of its checkouts), as cargo itself reads it.
    root = (
        Path(os.environ["CARGO_TARGET_DIR"])
        if os.environ.get("CARGO_TARGET_DIR")
        else PACKAGE / "src-tauri" / "target"
    )
    return root / target.rust / "release" / "bundle"


def bundles_of(folder: Path, suffix: str, version: str) -> list[Path]:
    """What a build of ``version`` left in ``folder``: its files carry the
    version in their names; the application bundle (a directory) does not.
    A target directory that is kept from one build to the next may hold the
    files of another version, which are not this build's."""

    return sorted(
        path
        for path in folder.glob(f"*{suffix}")
        if path.is_dir() or (path.is_file() and f"_{version}_" in path.name)
    )


def collect(
    target: Target, form: str, version: str, pinned: list[dict[str, str]]
) -> Path:
    """Copy what the build made to the release directory, with a manifest."""
    source = bundle_directory(target)
    # (folder, suffix, kind, required)
    wanted = {
        "darwin": (
            ("macos", ".app", "application", True),
            ("dmg", ".dmg", "disk-image", False),
        ),
        "win32": (("nsis", "-setup.exe", "installer", True),),
        "linux": (
            ("deb", ".deb", "package", True),
            ("appimage", ".AppImage", "appimage", False),
        ),
    }[target.host]
    copied: list[dict[str, object]] = []
    out = RELEASES / version / target.name / form
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for folder, suffix, kind, required in wanted:
        matches = bundles_of(source / folder, suffix, version)
        if not matches and required:
            raise BuildError(
                f"The build made nothing like *{suffix} in {source / folder}"
            )
        for path in matches:
            destination = out / path.name
            if path.is_dir():
                shutil.copytree(path, destination, symlinks=True)
            else:
                shutil.copy2(path, destination)
            entry = {
                "file": path.name,
                "kind": kind,
                "bytes": destination.stat().st_size if destination.is_file() else None,
                "sha256": sha256(destination) if destination.is_file() else None,
            }
            if (
                target.host == "darwin"
                and sys.platform == "darwin"
                and kind in ("application", "disk-image")
            ):
                # Stated where it can be checked: the publisher reads it where
                # it cannot (its runner is Linux), instead of saying "not
                # checked" of a notarized image (the index of 0.2.6 did).
                entry["signature"] = macos_signature(destination)
            copied.append(entry)
    manifest = {
        "product": PRODUCT,
        "version": version,
        "target": target.name,
        "form": form,
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "builtOn": platform.platform(),
        "artifacts": copied,
        "cliArchives": pinned,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return out


def build(args: argparse.Namespace) -> int:
    target = TARGETS[args.target]
    here = {"darwin": "darwin", "win32": "win32", "linux": "linux"}[sys.platform]
    version = args.version or package_version()
    say(f"== {PRODUCT} {version}: {target.name}, {args.form}")

    if args.form == "cli":
        if target.host != "win32":
            say(
                "Nothing to build: the command-line tool alone is installed by the script installers, from the released archive."
            )
            say(
                f"    {DOWNLOAD_BASE_URL}/{archive_name(released_version(), target.archives[0])}"
            )
            return 0
        return build_cli_installer(target, args, version)

    if target.host != here:
        return build_elsewhere(target, args, version)

    pinned = (
        pin_archives(target, args.cli_archive, args.cli_version)
        if args.form == "app-with-cli"
        else []
    )
    for archive in pinned:
        say(f"    pinned {archive['file']} ({archive['version']})")
    build_here(target, args.form, version, disk_image=not args.skip_disk_image)
    out = collect(target, args.form, version, pinned)
    say(f"== done: {out}")
    for artifact in sorted(p.name for p in out.iterdir()):
        say(f"    {artifact}")
    return 0


#: What the image is built from: the Dockerfile and the package list it reads.
IMAGE_SOURCES = ("linux.Dockerfile", "linux-packages.txt")


def image_source_digest() -> str:
    """What the image is built from (`scripts/build_container.py`)."""

    return container_source_digest(
        *(PACKAGE / "scripts" / name for name in IMAGE_SOURCES)
    )


def ensure_image(arch: str, docker: str | None, rebuild: bool = False) -> str:
    """The Linux build image for one architecture, built when it is missing or
    older than its Dockerfile (`scripts/build_container.py`, shared with the
    tool's release command)."""

    tag = f"{IMAGE}:{arch}"
    return ensure_container_image(
        tag,
        dockerfile=PACKAGE / "scripts" / "linux.Dockerfile",
        context=PACKAGE,
        platform=str(docker),  # type: ignore[arg-type]
        sources=[PACKAGE / "scripts" / name for name in IMAGE_SOURCES],
        rebuild=rebuild,
        run=lambda argv: run(list(argv), cwd=REPOSITORY),
        log=say,
    )


def build_in_container(target: Target, args: argparse.Namespace, version: str) -> int:
    """Build a Linux target in a container of `scripts/linux.Dockerfile`."""
    arch = target.docker.split("/")[1]  # type: ignore[union-attr]
    tag = ensure_image(arch, target.docker, args.rebuild_image)  # type: ignore[arg-type]
    pinned = (
        pin_archives(target, args.cli_archive, args.cli_version)
        if args.form == "app-with-cli"
        else []
    )
    archive_option = (
        ["--cli-archive", f"build/cli/{target.name}/{pinned[0]['file']}"]
        if pinned
        else []
    )
    relative = PACKAGE.relative_to(REPOSITORY)
    # The repository is mounted; what belongs to one system alone (the npm
    # tree, Rust's target and download directories) lives in named volumes.
    volumes = [
        "-v",
        f"{REPOSITORY}:/src",
        "-v",
        f"clm-node-root-{arch}:/src/node_modules",
        "-v",
        f"clm-node-{arch}:/src/{relative / 'node_modules'}",
        "-v",
        f"clm-target-{arch}:/src/{relative / 'src-tauri' / 'target'}",
        "-v",
        f"clm-cargo-{arch}:/cargo",
        # The toolchain stays where the image put it; only the downloads are kept.
        "-e",
        "CARGO_HOME=/cargo",
    ]
    inside = [
        "python3",
        f"{relative / 'scripts' / 'build.py'}",
        "build",
        "--target",
        target.name,
        "--form",
        args.form,
        "--version",
        version,
        *archive_option,
    ]
    return subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--platform",
            target.docker,
            *volumes,
            "-w",
            "/src",
            tag,  # type: ignore[list-item]
            "sh",
            "-c",
            f"npm ci --workspace {relative} && {' '.join(inside)}",
        ],
        cwd=REPOSITORY,
    ).returncode


SYNC_EXCLUDED = {"node_modules", "target", "dist", ".DS_Store", "__pycache__"}


def machine_for(target: Target, args: argparse.Namespace) -> Machine | None:
    """The machine given for a run of *target*, or None when there is none.

    An option of this run wins over the environment of the target's system
    (`CRYSTAL_LATTICE_WINDOWS_BUILD_HOST`, `_USER`, `_PORT`, `_KEY`,
    `_WORKSPACE`, or the same with `LINUX`), which wins over
    `CRYSTAL_LATTICE_BUILD_MACHINE`, a `user@host[:port]` for any system.
    `--machine` is the same in an option. The rule itself is `build_machine`'s.
    """
    system = SYSTEMS[target.host]

    def option(name: str) -> object:
        return getattr(args, f"{system}_{name}", None) or getattr(args, name, None)

    try:
        return machine_for_system(system, option)
    except MachineError as error:
        raise BuildError(str(error)) from error


#: What a build needs from outside the package: the workspace's manifest and
#: lock file (npm reads them), the shared helpers of the repository's scripts
#: (reaching a machine, reaching a container), and the tool's script
#: installer, which the tool's installer of the `cli` form wraps.
OUTSIDE_PACKAGE = (
    Path("package.json"),
    Path("package-lock.json"),
    Path("scripts/build_machine.py"),
    Path("scripts/build_container.py"),
    Path("scripts/code_signing.py"),
    Path("application/python/scripts/install.ps1"),
)


def sync_members(target: Target) -> list[Path]:
    """What a build needs of this tree, each path relative to the repository."""
    members: list[Path] = []
    for directory, subdirectories, files in os.walk(PACKAGE):
        here = Path(directory)
        # Directories of one system alone are not entered at all.
        subdirectories[:] = sorted(
            name
            for name in subdirectories
            if name not in SYNC_EXCLUDED
            and not (here / name).is_symlink()
            and not (here == PACKAGE and name == "build")
        )
        if here == PACKAGE:
            # Of `build/`, only the pinned archives travel.
            for archive in sorted(staging(target).glob("*")):
                if archive.is_file():
                    members.append(archive.relative_to(REPOSITORY))
        for name in sorted(files):
            path = here / name
            if not path.is_symlink() and name != ".DS_Store":
                members.append(path.relative_to(REPOSITORY))
    return members + [path for path in OUTSIDE_PACKAGE if (REPOSITORY / path).is_file()]


def sync_tarball(ssh: list[str], workspace: str, target: Target) -> None:
    """Stream what a build needs of this tree to the machine."""
    with subprocess.Popen(
        [*ssh, f'tar -xf - -C "{workspace}"'], stdin=subprocess.PIPE
    ) as sending:
        stream = sending.stdin
        assert stream is not None
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for member in sync_members(target):
                tar.add(REPOSITORY / member, arcname=str(member), recursive=False)
        stream.close()
        if sending.wait() != 0:
            raise BuildError("The tree could not be sent to the machine")


def windows_script(
    target: Target,
    args: argparse.Namespace,
    version: str,
    machine: Machine,
    inside: list[str],
) -> str:
    """What the Windows machine runs.

    `scripts/setup-windows-build-vm.ps1` installs the machine's tools; their
    places are known here and set for the session's PATH alone.
    """
    # The C++ tools of Visual Studio are found through their developer
    # environment (the linker is not on the PATH of a plain session).
    developer_environment = (
        "$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\\Installer\\vswhere.exe'; "
        "$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Workload.VCTools -property installationPath; "
        "if (-not $vs) { Write-Output 'The Visual Studio C++ tools were not found'; exit 1 }; "
        "$lines = & cmd /c ('call \"' + $vs + '\\VC\\Auxiliary\\Build\\vcvarsall.bat\" "
        + ("arm64" if target.archives[0] == "windows-arm64" else "x64")
        + " >nul 2>&1 && set'); "
        "foreach ($line in $lines) { if ($line -match '^([^=]+)=(.*)$') { Set-Item -Path ('env:' + $matches[1]) -Value $matches[2] } }; "
    )
    # Node.js is where the setup script put it, for the machine's own
    # architecture: in the profile of this account, or where
    # CRYSTAL_LATTICE_BUILD_TOOLS and CARGO_HOME name (a cloud machine, set
    # up by its system account, builds as another account). Python is
    # installed for every account. LLVM: a C library compiled with a
    # dependency (`ring`) looks for clang when it does not find the MSVC
    # compiler the way it expects on an ARM64 host; the CI images have clang
    # too.
    return (
        "$ProgressPreference = 'SilentlyContinue'; "
        "$nodeArch = if ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture"
        " -eq 'Arm64') { 'arm64' } else { 'x64' }; "
        "$tools = if ($env:CRYSTAL_LATTICE_BUILD_TOOLS) { $env:CRYSTAL_LATTICE_BUILD_TOOLS }"
        " else { Join-Path $env:USERPROFILE 'tools' }; "
        + f'$node = "$tools\\node-v{pinned_node_version()}-win-$nodeArch"; '
        + "$cargo = if ($env:CARGO_HOME) { $env:CARGO_HOME }"
        " else { Join-Path $env:USERPROFILE '.cargo' }; "
        + '$python = Get-ChildItem -Directory "$env:ProgramFiles\\Python3*" -ErrorAction SilentlyContinue'
        " | Sort-Object Name -Descending | Select-Object -First 1; "
        + '$env:PATH = "$cargo\\bin;$node;$env:ProgramFiles\\LLVM\\bin;" + $env:PATH; '
        + 'if ($python) { $env:PATH = "$($python.FullName);$($python.FullName)\\Scripts;" + $env:PATH }; '
        + developer_environment
        + f"Set-Location {machine.workspace}; "
        + f"npm ci --workspace {PACKAGE.relative_to(REPOSITORY)}; "
        + "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; "
        + " ".join(inside)
    )


def linux_script(machine: Machine, inside: list[str]) -> str:
    """What the Linux machine runs, read from its standard input."""
    missing = "is not installed here: scripts/setup-linux-build-machine.sh installs what a build needs"
    return "\n".join(
        [
            "set -eu",
            "# Where the setup script put the tools; what is on the PATH serves too.",
            'export PATH="$HOME/.cargo/bin:/opt/node/bin:$PATH"',
            f'cd "{machine.workspace}"',
            f'command -v npm >/dev/null || {{ echo "Node.js {missing}" >&2; exit 1; }}',
            f'command -v cargo >/dev/null || {{ echo "Rust {missing}" >&2; exit 1; }}',
            f"npm ci --workspace {PACKAGE.relative_to(REPOSITORY)}",
            " ".join(inside),
        ]
    )


def inside_command(
    target: Target, form: str, version: str, archive_option: list[str]
) -> list[str]:
    """What the machine's own `build.py` is told; the same on every system."""
    windows = target.host == "win32"
    script = f"{PACKAGE.relative_to(REPOSITORY).as_posix()}\\scripts\\build.py"
    return [
        "python" if windows else "python3",
        script if windows else script.replace("\\", "/"),
        "build",
        "--target",
        target.name,
        "--form",
        form,
        "--version",
        version,
        *archive_option,
    ]


def build_on_machine(
    target: Target, args: argparse.Namespace, version: str, machine: Machine
) -> int:
    """Build on another machine of the target's system, reached over SSH.

    The tree travels there as one stream, the machine runs this same
    `build.py` natively, and the result travels back as one stream, to be
    verified here.
    """
    ssh = ssh_command(machine)
    relative = PACKAGE.relative_to(REPOSITORY)
    pinned = (
        pin_archives(target, args.cli_archive, args.cli_version)
        if args.form == "app-with-cli"
        else []
    )
    # Relative to the package, as on the other systems; the script there
    # resolves it against the package.
    archive_option = (
        ["--cli-archive", f"build/cli/{target.name}/{pinned[0]['file']}"]
        if pinned
        else []
    )
    inside = inside_command(target, args.form, version, archive_option)
    windows = target.host == "win32"
    say(f"== sending the tree to {machine.user}@{machine.host}")
    make_directory = (
        f'if not exist "{machine.workspace}" mkdir "{machine.workspace}"'
        if windows
        else f'mkdir -p "{machine.workspace}"'
    )
    subprocess.run([*ssh, make_directory], capture_output=True)
    sync_tarball(ssh, machine.workspace, target)
    say(f"== building on {machine.user}@{machine.host} (this takes a while)")
    if windows:
        # The command travels encoded: the shell of the machine would eat quotes.
        result = subprocess.run(
            [*ssh, *powershell(windows_script(target, args, version, machine, inside))]
        )
    else:
        result = subprocess.run(
            [*ssh, "bash -s"], input=linux_script(machine, inside), text=True
        )
    if result.returncode != 0:
        return result.returncode
    # What was built comes back as one stream, to be verified here.
    if windows:
        results = f"{machine.workspace}\\{relative}\\build\\release"
        stream_command = (
            f'tar -C "{results}" -cf - "{version}/{target.name}/{args.form}"'
        )
        unpack = ["tar", "-xf", "-", "-C", str(RELEASES)]
    else:
        results = f"{machine.workspace}/{relative}/build/release"
        stream_command = (
            f'tar -C "{results}" -czf - "{version}/{target.name}/{args.form}"'
        )
        unpack = ["tar", "-xzf", "-", "-C", str(RELEASES)]
    local = RELEASES / version / target.name / args.form
    say("== fetching the result")
    shutil.rmtree(local, ignore_errors=True)
    local.parent.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen([*ssh, stream_command], stdout=subprocess.PIPE) as sending:
        stream = sending.stdout
        assert stream is not None
        # The stream names the result from the root of the results.
        RELEASES.mkdir(parents=True, exist_ok=True)
        received = subprocess.run(unpack, stdin=stream)
        sending.wait()
        if received.returncode != 0 or sending.returncode != 0:
            raise BuildError("The result could not be fetched from the machine")
    return verify(argparse.Namespace(directory=str(local)))


def build_elsewhere(target: Target, args: argparse.Namespace, version: str) -> int:
    machine = machine_for(target, args)
    if target.host == "linux" and (args.in_container or machine is None):
        return build_in_container(target, args, version)
    if machine is None:
        system = SYSTEMS[target.host]
        setup = {
            "windows": "scripts/setup-windows-build-vm.ps1",
            "linux": "scripts/setup-linux-build-machine.sh",
        }[system]
        raise BuildError(
            f"A {target.name} package is built on a {system.capitalize()} machine: give --machine user@host "
            f"(or CRYSTAL_LATTICE_{system.upper()}_BUILD_HOST and _USER); {setup} installs its tools"
        )
    return build_on_machine(target, args, version, machine)


def find_makensis() -> str:
    """The NSIS compiler: on the PATH, or where the bundler keeps its copy."""
    candidates = [
        shutil.which("makensis"),
        os.path.expandvars(r"%LOCALAPPDATA%\tauri\NSIS\makensis.exe"),
        str(Path.home() / "Library" / "Caches" / "tauri" / "NSIS" / "makensis"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise BuildError(
        "makensis (NSIS) is not installed: `brew install makensis` on macOS, "
        "`choco install nsis` on Windows, `apt install nsis` on Linux"
    )


def build_cli_installer(
    target: Target, args: argparse.Namespace, version: str | None
) -> int:
    """The installer of the command-line tool alone: the released archive and
    the script installer in one Windows installer. Its version is the tool's."""
    pinned = pin_archives(target, args.cli_archive, args.cli_version)
    archive = staging(target) / pinned[0]["file"]
    cli_version = pinned[0]["version"]
    arch = target.archives[0].removeprefix("windows-")
    out = RELEASES / cli_version / target.name / "cli"
    out.mkdir(parents=True, exist_ok=True)
    installer = out / f"Crystal Lattice CLI_{cli_version}_{arch}-setup.exe"
    say(f"== Crystal Lattice CLI {cli_version}: the installer alone, {target.name}")
    # Options with a dash (on macOS a slash is a path), and the defines
    # before the script, as makensis reads them.
    defines = {
        "VERSION": cli_version,
        "ARCH": arch,
        "ARCHIVE": str(archive),
        "ARCHIVE_NAME": archive.name,
        "STEM": archive.name.removesuffix(".zip"),
        # The installed directory's name: the archive's without the package's
        # prefix, as the installer script names it.
        "FOLDER": archive.name.removesuffix(".zip")[len(ARCHIVE_PACKAGE) + 1 :],
        "ICON": str(PACKAGE / "src-tauri" / "icons" / "icon.ico"),
        "INSTALL_PS1": str(
            REPOSITORY / "application" / "python" / "scripts" / "install.ps1"
        ),
        "UNINSTALL_PS1": str(PACKAGE / "scripts" / "uninstall-cli.ps1"),
        "RUNNER_PS1": str(PACKAGE / "scripts" / "run-script-with-log.ps1"),
        "OUTPUT": str(installer),
    }
    run(
        [
            find_makensis(),
            "-V2",
            *(f"-D{name}={value}" for name, value in defines.items()),
            str(PACKAGE / "scripts" / "cli-installer.nsi"),
        ],
        cwd=PACKAGE,
    )
    del version
    manifest = {
        "product": "Crystal Lattice CLI",
        "version": cli_version,
        "target": target.name,
        "form": "cli",
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "builtOn": platform.platform(),
        "artifacts": [
            {
                "file": installer.name,
                "kind": "installer",
                "bytes": installer.stat().st_size,
                "sha256": sha256(installer),
            }
        ],
        "cliArchives": pinned,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    say(f"== done: {installer} ({installer.stat().st_size / 1_048_576:.1f} MB)")
    return 0


# ---------------------------------------------------------------------------
# Verification: the artifacts as they are
# ---------------------------------------------------------------------------


def pe_machine(path: Path) -> tuple[str, bool]:
    """The architecture of a Windows program, and whether it carries a signature."""
    with path.open("rb") as handle:
        header = handle.read(4096)
        if header[:2] != b"MZ":
            raise BuildError(f"{path.name} is not a Windows program")
        pe_offset = struct.unpack_from("<I", header, 0x3C)[0]
        handle.seek(pe_offset)
        pe = handle.read(4096)
        if pe[:4] != b"PE\0\0":
            raise BuildError(f"{path.name} has no PE header")
        machine = struct.unpack_from("<H", pe, 4)[0]
        optional = pe[24:]
        magic = struct.unpack_from("<H", optional, 0)[0]
        directories = optional[112:] if magic == 0x20B else optional[96:]
        certificate_offset, certificate_size = struct.unpack_from(
            "<II", directories, 4 * 8
        )
    return PE_MACHINES.get(machine, hex(machine)), certificate_size > 0


def elf_machine(path: Path) -> str:
    with path.open("rb") as handle:
        header = handle.read(20)
    if header[:4] != b"\x7fELF":
        raise BuildError(f"{path.name} is not a Linux program")
    return ELF_MACHINES.get(struct.unpack_from("<H", header, 18)[0], "unknown")


def deb_fields(path: Path) -> dict[str, str]:
    """The control fields of a .deb, read without dpkg."""
    with path.open("rb") as handle:
        magic = handle.read(8)
        if magic != b"!<arch>\n":
            raise BuildError(f"{path.name} is not an ar archive")
        while True:
            header = handle.read(60)
            if len(header) < 60:
                raise BuildError(f"{path.name} has no control member")
            name = header[:16].decode().strip().rstrip("/")
            size = int(header[48:58].decode().strip())
            if name.startswith("control.tar"):
                with tarfile.open(fileobj=handle, mode="r|*") as tar:
                    for member in tar:
                        if member.name.removeprefix("./") == "control":
                            text = tar.extractfile(member).read().decode()  # type: ignore[union-attr]
                            fields = {}
                            for line in text.splitlines():
                                if ":" in line and not line.startswith(" "):
                                    key, value = line.split(":", 1)
                                    fields[key.strip()] = value.strip()
                            return fields
            handle.seek(size + (size % 2), 1)


def deb_members(path: Path) -> list[tarfile.TarInfo]:
    with path.open("rb") as handle:
        handle.read(8)
        while True:
            header = handle.read(60)
            if len(header) < 60:
                return []
            name = header[:16].decode().strip().rstrip("/")
            size = int(header[48:58].decode().strip())
            if name.startswith("data.tar"):
                with tarfile.open(fileobj=handle, mode="r|*") as tar:
                    return list(tar)
            handle.seek(size + (size % 2), 1)


def deb_file(path: Path, member: tarfile.TarInfo) -> bytes | None:
    with path.open("rb") as handle:
        handle.read(8)
        while True:
            header = handle.read(60)
            if len(header) < 60:
                return None
            name = header[:16].decode().strip().rstrip("/")
            size = int(header[48:58].decode().strip())
            if name.startswith("data.tar"):
                with tarfile.open(fileobj=handle, mode="r|*") as tar:
                    for candidate in tar:
                        if candidate.name == member.name:
                            extracted = tar.extractfile(candidate)
                            return extracted.read() if extracted else None
            handle.seek(size + (size % 2), 1)
    return None


def macos_architectures(binary: Path) -> str:
    return capture(["lipo", "-archs", str(binary)]).strip()


def macos_signature(path: Path) -> str:
    detail = subprocess.run(
        ["codesign", "-dv", str(path)], capture_output=True, text=True
    )
    if "not signed" in detail.stderr:
        return "not signed"
    if "Signature=adhoc" in detail.stderr:
        return "ad-hoc signature: it runs here, and is not signed for distribution"
    if (
        subprocess.run(
            ["codesign", "--verify", "--strict", str(path)], capture_output=True
        ).returncode
        != 0
    ):
        return "signature invalid"
    identity = next(
        (line for line in detail.stderr.splitlines() if line.startswith("Authority=")),
        "",
    )
    # A disk image is assessed as something to open, not as a program
    # (asked as a program, Gatekeeper rejects every image, signed or not).
    command = ["spctl", "--assess", "-v"]
    if path.suffix == ".dmg":
        command[2:2] = ["-t", "open", "--context", "context:primary-signature"]
    else:
        command[2:2] = ["--type", "execute"]
    assessed = subprocess.run([*command, str(path)], capture_output=True, text=True)
    gatekeeper = (
        "Gatekeeper accepts it"
        if assessed.returncode == 0
        else "Gatekeeper does not accept it (not notarized)"
    )
    return f"signed{(' by ' + identity.split('=', 1)[1]) if identity else ''}; {gatekeeper}"


def describe(
    artifact: dict[str, object], directory: Path, platform_host: str
) -> list[str]:
    """What an artifact is, read from the artifact itself. The checks that
    need one system's tools are made only on that system, and named as
    skipped elsewhere: a release is verified wherever it is published."""
    path = directory / str(artifact["file"])
    kind = str(artifact["kind"])
    notes: list[str] = []
    if kind == "application":
        contents = path / "Contents"
        with (contents / "Info.plist").open("rb") as handle:
            info = plistlib.load(handle)
        notes.append(
            f"version {info.get('CFBundleShortVersionString')}, identifier {info.get('CFBundleIdentifier')}"
        )
        if sys.platform == "darwin":
            notes.append(
                f"architectures {macos_architectures(contents / 'MacOS' / BINARY)}"
            )
            notes.append(macos_signature(path))
        else:
            notes.append(
                "architectures and signature not checked here: they need a Mac"
            )
    elif kind == "disk-image":
        if sys.platform == "darwin":
            notes.append(macos_signature(path))
            stapled = subprocess.run(
                ["xcrun", "stapler", "validate", str(path)],
                capture_output=True,
                text=True,
            )
            notes.append("stapled" if stapled.returncode == 0 else "not stapled")
        else:
            notes.append("signature and stapling not checked here: they need a Mac")
    elif kind == "installer":
        machine, signed = pe_machine(path)
        if "windows" in str(artifact.get("target", "")) or "-setup.exe" in path.name:
            # An NSIS installer starts with NSIS's own 32-bit program; the
            # application inside has the target's architecture, which the
            # package check reads on that system.
            notes.append(
                f"NSIS starter program ({machine}); the application inside is read by the package check on Windows"
            )
        else:
            notes.append(f"architecture {machine}")
        notes.append("carries a signature" if signed else "not signed")
    elif kind == "program":
        machine, signed = pe_machine(path)
        notes.append(f"architecture {machine}")
        notes.append("carries a signature" if signed else "not signed")
    elif kind == "appimage":
        notes.append(f"architecture {elf_machine(path)}")
        notes.append("not signed (Linux packages carry no signature)")
    elif kind == "package":
        fields = deb_fields(path)
        notes.append(
            f"version {fields.get('Version')}, architecture {fields.get('Architecture')}"
        )
        notes.append("not signed (Linux packages carry no signature)")
    del platform_host
    return notes


def pinned_archive_digest(
    directory: Path, artifact: dict[str, object], archive: dict[str, str]
) -> str:
    """The digest of a pinned archive inside an artifact, or why it was not read."""
    kind = str(artifact["file"])
    inside: Path | None = None
    if kind.endswith(".app"):
        inside = directory / kind / "Contents" / "Resources" / "cli" / archive["file"]
        if inside.is_file():
            return sha256(inside)
    if kind.endswith(".deb"):
        members = [
            m
            for m in deb_members(directory / kind)
            if m.name.endswith("/cli/" + archive["file"])
        ]
        if members:
            data = deb_file(directory / kind, members[0])
            if data is not None:
                return hashlib.sha256(data).hexdigest()
    return ""


def verify(args: argparse.Namespace) -> int:
    if sys.platform != "darwin":
        say(
            "Verification of every artifact runs on a Mac, which can read each system's format; on other systems it is partial."
        )
    roots = [Path(args.directory)] if args.directory else sorted(RELEASES.glob("*/*/*"))
    manifests = sorted(path for path in roots if path.name == "manifest.json") + sorted(
        path for root in roots if root.is_dir() for path in root.rglob("manifest.json")
    )
    if not manifests:
        say(f"No manifest found under {args.directory or RELEASES}")
        return 1
    failures = 0
    for manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text())
        directory = manifest_path.parent
        say(
            f"== {manifest['product']} {manifest['version']}, {manifest['target']}, {manifest['form']}"
        )
        for artifact in manifest["artifacts"]:
            path = directory / artifact["file"]
            if not path.exists():
                if args.files_only and not artifact.get("sha256"):
                    # A release keeps the files. The bundle itself was read by
                    # the package check of its system when it was built.
                    say(f"    not here  {artifact['file']} (a release keeps its files)")
                    continue
                say(f"    MISSING  {artifact['file']}")
                failures += 1
                continue
            if (
                artifact.get("sha256")
                and path.is_file()
                and sha256(path) != artifact["sha256"]
            ):
                say(f"    CHANGED  {artifact['file']}")
                failures += 1
                continue
            size = (
                f"{artifact['bytes'] / 1_048_576:.1f} MB"
                if artifact.get("bytes")
                else "directory"
            )
            say(f"    {artifact['kind']:12} {artifact['file']}  ({size})")
            for note in describe(artifact, directory, manifest.get("builtOn", "")):
                say(f"               {note}")
            for archive in manifest.get("cliArchives", []):
                if artifact["kind"] in {"application", "package"}:
                    digest = pinned_archive_digest(directory, artifact, archive)
                    if digest == archive["sha256"]:
                        say(
                            f"               carries {archive['file']}, identical to {archive['source']}"
                        )
                    else:
                        say(
                            f"               carries {archive['file']}? NOT VERIFIED inside {artifact['file']}"
                        )
            for archive in manifest.get("cliArchives", []):
                if artifact["kind"] in {"disk-image", "installer", "appimage"}:
                    say(
                        f"               carries {archive['file']} (read by the package check on that system)"
                    )
    say("== verified" if not failures else f"== {failures} failure(s)")
    return 1 if failures else 0


def make_parser() -> argparse.ArgumentParser:
    """The options of the command, as the command reads them."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build", help="build one target in one form")
    build_parser.add_argument("--target", choices=sorted(TARGETS), required=True)
    build_parser.add_argument("--form", choices=FORMS, required=True)
    build_parser.add_argument(
        "--cli-archive",
        help="a command-line archive to carry, instead of the released one",
    )
    build_parser.add_argument(
        "--cli-version",
        help="the released command-line version to carry (default: the current release)",
    )
    build_parser.add_argument(
        "--version", help="the version in the artifacts (default: the package's)"
    )
    build_parser.add_argument(
        "--machine",
        help="a machine of the target's system, user@host[:port], that builds there",
    )
    build_parser.add_argument("--key", help="the SSH private key")
    build_parser.add_argument(
        "--known-hosts",
        help="a file with the machine's host keys, for a machine whose keys are new each time",
    )
    build_parser.add_argument(
        "--workspace",
        help="where the tree is placed on the machine (default: a folder of its own)",
    )
    # For each system that is not this one, its machine can be named by these
    # options or by CRYSTAL_LATTICE_<SYSTEM>_BUILD_<NAME>; `machine_for` reads
    # the environment itself, so that an option always wins.
    for system in ("windows", "linux"):
        build_parser.add_argument(f"--{system}-host")
        build_parser.add_argument(f"--{system}-user")
        build_parser.add_argument(f"--{system}-port")
        build_parser.add_argument(f"--{system}-key")
        build_parser.add_argument(f"--{system}-workspace")
    build_parser.add_argument(
        "--in-container",
        action="store_true",
        help="build a Linux target in the local container even when a Linux machine is named",
    )
    build_parser.add_argument(
        "--rebuild-image",
        action="store_true",
        help="build the Linux container image again",
    )
    build_parser.add_argument(
        "--skip-disk-image",
        action="store_true",
        help="on macOS, build the application and not the disk image",
    )
    build_parser.set_defaults(function=build)
    verify_parser = commands.add_parser("verify", help="check the built artifacts")
    verify_parser.add_argument(
        "--directory",
        help="one release directory (default: every one under build/release)",
    )
    verify_parser.add_argument(
        "--files-only",
        action="store_true",
        help="a release directory: only the files are expected here, not a build's bundle",
    )
    verify_parser.set_defaults(function=verify)
    return parser


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    try:
        return args.function(args)
    except BuildError as error:
        say(f"error: {error}")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BuildError as failure:
        say(f"error: {failure}")
        sys.exit(1)
