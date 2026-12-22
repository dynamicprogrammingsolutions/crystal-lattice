#!/usr/bin/env python3
"""Build the packages of Crystal Lattice Manage from one machine.

    python desktop/crystal-lattice-manage/scripts/build.py build --target macos --form app
    python desktop/crystal-lattice-manage/scripts/build.py build --target windows-arm64 --form app-with-cli
    python desktop/crystal-lattice-manage/scripts/build.py build --target linux-amd64 --form cli
    python desktop/crystal-lattice-manage/scripts/build.py verify

Targets and where their commands run
------------------------------------
`macos` (one bundle for Apple silicon and Intel), `macos-arm64` and
`macos-amd64` run on a Mac. `linux-arm64` and `linux-amd64` run in a Linux
container when the machine is not Linux (`build/linux.Dockerfile`), and
natively on Linux. `windows-arm64` and `windows-amd64` run on a Windows
machine reached over SSH when this machine is not Windows (see
`setup-windows-build-vm.ps1` for its tools), and natively on Windows.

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
import base64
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
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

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
TOOLCHAIN = "1.93.1"
NODE_VERSION = "20.19.5"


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
RUST_VERSION = TOOLCHAIN

PE_MACHINES = {0xAA64: "aarch64", 0x8664: "x86_64", 0x14C: "x86"}
ELF_MACHINES = {183: "aarch64", 62: "x86_64"}


def say(message: str) -> None:
    print(message, flush=True)


def package_version() -> str:
    return json.loads((PACKAGE / "package.json").read_text())["version"]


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


def released_version() -> str:
    """The version the download domain names as current."""
    with urllib.request.urlopen(
        f"{DOWNLOAD_BASE_URL}/latest.txt", timeout=60
    ) as response:
        tag = response.read().decode().strip()
    version = tag.removeprefix("crystal-lattice-cli-v").lstrip("v")
    if not version:
        raise BuildError(f"The download domain named no version: {tag!r}")
    return version


def download(version: str, archive_target: str) -> Path:
    name = archive_name(version, archive_target)
    destination = CLI_STAGING / name
    url = f"{DOWNLOAD_BASE_URL}/{name}"
    partial = destination.with_name(destination.name + ".part")
    say(f"    downloading {url}")
    with urllib.request.urlopen(url, timeout=600) as response, partial.open(
        "wb"
    ) as handle:
        shutil.copyfileobj(response, handle)
    if partial.stat().st_size < 1_000_000:
        raise BuildError(
            f"{url} is too small to be the archive ({partial.stat().st_size} bytes)"
        )
    partial.replace(destination)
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
    for leftover in (bundle_directory(target) / "macos").glob("rw.*.dmg"):
        leftover.unlink()


def bundle_directory(target: Target) -> Path:
    return PACKAGE / "src-tauri" / "target" / target.rust / "release" / "bundle"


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
        matches = sorted(
            path
            for path in (source / folder).glob(f"*{suffix}")
            if path.is_dir() or path.is_file()
        )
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
            copied.append(
                {
                    "file": path.name,
                    "kind": kind,
                    "bytes": (
                        destination.stat().st_size if destination.is_file() else None
                    ),
                    "sha256": sha256(destination) if destination.is_file() else None,
                }
            )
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


def image_exists(tag: str) -> bool:
    """Whether the image exists and was built from the Dockerfile as it is."""
    dockerfile = PACKAGE / "scripts" / "linux.Dockerfile"
    wanted = hashlib.sha256(dockerfile.read_bytes()).hexdigest()[:16]
    inspect = subprocess.run(
        [
            "docker",
            "image",
            "inspect",
            tag,
            "--format",
            '{{index .Config.Labels "io.crystallattice.dockerfile"}}',
        ],
        capture_output=True,
        text=True,
    )
    return inspect.returncode == 0 and inspect.stdout.strip() == wanted


def ensure_image(arch: str, docker: str | None, rebuild: bool = False) -> str:
    """The Linux build image for one architecture, built when it is missing or
    older than its Dockerfile."""
    tag = f"{IMAGE}:{arch}"
    if rebuild or not image_exists(tag):
        dockerfile = PACKAGE / "scripts" / "linux.Dockerfile"
        say(f"== building the image {tag}")
        run(
            [
                "docker",
                "build",
                "--platform",
                str(docker),
                "-t",
                tag,
                "--label",
                f"io.crystallattice.dockerfile={hashlib.sha256(dockerfile.read_bytes()).hexdigest()[:16]}",
                "-f",
                str(dockerfile),
                str(PACKAGE),
            ],
            cwd=REPOSITORY,
        )
    return tag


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
SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]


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


def ssh_command(args: argparse.Namespace) -> list[str]:
    command = ["ssh", *SSH_OPTIONS]
    if args.windows_port:
        command += ["-p", str(args.windows_port)]
    if args.windows_key:
        command += ["-i", str(Path(args.windows_key).expanduser())]
    return command + [f"{args.windows_user}@{args.windows_host}"]


def sync_tarball(ssh: list[str], workspace: str, target: Target) -> None:
    """Stream what a build needs of this tree to the Windows machine."""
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
    members += [Path("package.json"), Path("package-lock.json")]
    with subprocess.Popen(
        [*ssh, f'tar -xf - -C "{workspace}"'], stdin=subprocess.PIPE
    ) as sending:
        sending_stdin = sending.stdin
        assert sending_stdin is not None
        with tarfile.open(fileobj=sending_stdin, mode="w|") as tar:
            for member in members:
                tar.add(REPOSITORY / member, arcname=str(member), recursive=False)
        sending_stdin.close()
        if sending.wait() != 0:
            raise BuildError("The tree could not be sent to the Windows machine")


def build_on_windows(target: Target, args: argparse.Namespace, version: str) -> int:
    """Build a Windows target on a Windows machine reached over SSH.

    `scripts/setup-windows-build-vm.ps1` installs the machine's tools; their
    places are known here and set for the session's PATH alone.
    """
    if not (args.windows_host and args.windows_user):
        raise BuildError(
            "A Windows target is built on a Windows machine: give --windows-host and --windows-user "
            "(or CRYSTAL_LATTICE_WINDOWS_BUILD_HOST and _USER); scripts/setup-windows-build-vm.ps1 installs its tools"
        )
    ssh = ssh_command(args)
    workspace = args.windows_workspace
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
    say(f"== sending the tree to {args.windows_user}@{args.windows_host}")
    subprocess.run(
        [*ssh, f'if not exist "{workspace}" mkdir "{workspace}"'], capture_output=True
    )
    sync_tarball(ssh, workspace, target)
    node = f"$env:USERPROFILE\\tools\\node-v{NODE_VERSION}-win-arm64"
    # LLVM: a C library compiled with a dependency (`ring`) looks for clang
    # when it does not find the MSVC compiler the way it expects on an ARM64
    # host; the CI images have clang too.
    llvm = "$env:ProgramFiles\\LLVM\\bin"
    inside = [
        "python",
        f"{relative.as_posix()}\\scripts\\build.py",
        "build",
        "--target",
        target.name,
        "--form",
        args.form,
        "--version",
        version,
        *archive_option,
    ]
    # The C++ tools of Visual Studio are found through their developer
    # environment (the linker is not on the PATH of a plain session).
    developer_environment = (
        "$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\\Installer\\vswhere.exe'; "
        "$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Workload.VCTools -property installationPath; "
        "if (-not $vs) { Write-Output 'The Visual Studio C++ tools were not found'; exit 1 }; "
        "$lines = & cmd /c ('call \"' + $vs + '\VC\Auxiliary\Build\vcvarsall.bat\" arm64 >nul 2>&1 && set'); "
        "foreach ($line in $lines) { if ($line -match '^([^=]+)=(.*)$') { Set-Item -Path ('env:' + $matches[1]) -Value $matches[2] } }; "
    )
    script = (
        "$ProgressPreference = 'SilentlyContinue'; "
        + developer_environment
        + f'$env:PATH = "$env:USERPROFILE\\.cargo\\bin;{node};{llvm};" + $env:PATH; '
        f"Set-Location {workspace}; "
        f"npm ci --workspace {relative}; "
        "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; " + " ".join(inside)
    )
    say(f"== building on {args.windows_user}@{args.windows_host} (this takes a while)")
    # The command travels encoded: the shell of the machine would eat quotes.
    result = subprocess.run([*ssh, *powershell(script)])
    if result.returncode != 0:
        return result.returncode
    # What was built comes back as one stream, to be verified here.
    remote = f"{workspace}\\{relative}\\build\\release"
    local = RELEASES / version / target.name / args.form
    say("== fetching the result")
    shutil.rmtree(local, ignore_errors=True)
    local.parent.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(
        [*ssh, f'tar -C "{remote}" -cf - "{version}/{target.name}/{args.form}"'],
        stdout=subprocess.PIPE,
    ) as sending:
        stream = sending.stdout
        assert stream is not None
        # The stream names the result from the root of the results.
        RELEASES.mkdir(parents=True, exist_ok=True)
        received = subprocess.run(
            ["tar", "-xf", "-", "-C", str(RELEASES)], stdin=stream
        )
        sending.wait()
        if received.returncode != 0 or sending.returncode != 0:
            raise BuildError("The result could not be fetched from the Windows machine")
    return verify(argparse.Namespace(directory=str(local)))


def build_elsewhere(target: Target, args: argparse.Namespace, version: str) -> int:
    if target.host == "linux":
        return build_in_container(target, args, version)
    if target.host == "win32":
        return build_on_windows(target, args, version)
    raise BuildError(f"Building {target.name} from this machine is not supported")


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
    assessed = subprocess.run(
        ["spctl", "--assess", "--type", "execute", "-v", str(path)],
        capture_output=True,
        text=True,
    )
    gatekeeper = (
        "Gatekeeper accepts it"
        if assessed.returncode == 0
        else "Gatekeeper does not accept it (not notarized)"
    )
    return f"signed{(' by ' + identity.split('=', 1)[1]) if identity else ''}; {gatekeeper}"


def describe(
    artifact: dict[str, object], directory: Path, platform_host: str
) -> list[str]:
    """What an artifact is, read from the artifact itself."""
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
        notes.append(
            f"architectures {macos_architectures(contents / 'MacOS' / BINARY)}"
        )
        notes.append(macos_signature(path))
    elif kind == "disk-image":
        notes.append(macos_signature(path))
        stapled = subprocess.run(
            ["xcrun", "stapler", "validate", str(path)], capture_output=True, text=True
        )
        notes.append("stapled" if stapled.returncode == 0 else "not stapled")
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


def main() -> int:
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
        "--windows-host", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_HOST")
    )
    build_parser.add_argument(
        "--windows-user", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_USER")
    )
    build_parser.add_argument(
        "--windows-port", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_PORT")
    )
    build_parser.add_argument(
        "--windows-key", default=os.environ.get("CRYSTAL_LATTICE_WINDOWS_BUILD_KEY")
    )
    build_parser.add_argument(
        "--windows-workspace",
        default=os.environ.get(
            "CRYSTAL_LATTICE_WINDOWS_BUILD_WORKSPACE", r"C:\crystal-lattice-build"
        ),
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
    verify_parser.set_defaults(function=verify)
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
