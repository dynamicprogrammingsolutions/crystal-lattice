# Building and checking the packages

`scripts/build.py` builds every package of Crystal Lattice Manage with one
command, on a developer's machine and in `.github/workflows/manage-release.yml`.

```bash
python desktop/crystal-lattice-manage/scripts/build.py build --target macos --form app-with-cli
python desktop/crystal-lattice-manage/scripts/build.py build --target linux-arm64 --form app
python desktop/crystal-lattice-manage/scripts/build.py build --target windows-arm64 --form cli
python desktop/crystal-lattice-manage/scripts/build.py verify
```

From the repository root, the same three commands are `npm run manage:package -- …`,
`npm run manage:package:verify`, and `npm run manage:package:check -- …`.

## Targets and where their commands run

| Target | Runs on | Needs there |
|---|---|---|
| `macos` (one bundle for Apple silicon and Intel), `macos-arm64`, `macos-amd64` | This Mac | Node, Rust 1.93.1 with both Mac targets |
| `linux-arm64`, `linux-amd64` | A Linux container (`scripts/linux.Dockerfile`), built when missing or older than its file; natively on Linux | Docker |
| `windows-arm64`, `windows-amd64` | A Windows machine over SSH (`--windows-host`, `--windows-user`, or `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`); natively on Windows | The tools `scripts/setup-windows-build-vm.ps1` installs |

The Windows machine is driven as the service tests drive it: the tree is
sent as one stream, the same `build.py` runs there, and the result comes
back as one stream. The machine's tools are found by their places, and its
PATH is not changed.

## Forms

- `app`: the application alone.
- `app-with-cli`: the application with the released command-line archive as
  a resource. The archive is the current release for the target, from where
  the application downloads it on first run; `--cli-archive` names one, and
  `--cli-version` a released version.
- `cli`: the command-line tool alone. On Windows it is an NSIS installer
  (`scripts/cli-installer.nsi`) that carries the archive and runs
  `install.ps1` on it; it is compiled on any system with makensis. On macOS
  and Linux there is nothing to build.

## What comes out

`build/release/<version>/<target>/<form>/`: the artifacts and a
`manifest.json`. `verify` reads each artifact itself: its version,
architecture, and signature, and the digest of a carried archive. It says
what it could not read.

On macOS the disk image is made through Finder, which answers only a session
macOS lets control it. When Finder does not answer, the application bundle is
kept and the missing image is reported; `--skip-disk-image` skips the step.

## The package checks

`scripts/package-check.py` runs the real installers on each system and prints
one line per assertion:

```bash
python desktop/crystal-lattice-manage/scripts/package-check.py macos --directory <build/release/0.0.0/macos/app-with-cli>
python desktop/crystal-lattice-manage/scripts/package-check.py linux --directory <…/linux-arm64/app-with-cli>
python desktop/crystal-lattice-manage/scripts/package-check.py windows --form app-with-cli \
    --directory <…/windows-arm64/app-with-cli> --cli-directory <…/windows-arm64/cli> --host <ip> --user "<Windows user>"
```

The Mac check mounts the image, copies the application into a home of its
own, starts it for ten seconds (a window shows), and never touches the
user's own settings. The Linux check runs in the build image under a virtual
display. The Windows check installs silently, starts the application,
installs the tool, runs a workspace service from it, and removes the
application: the service must still run. `--upgrade-directory` and
`--cli-upgrade-directory` add the upgrade steps.

## Signing

No package is signed yet. With the signing variables in the environment of
the release workflow, Tauri signs and notarizes the Mac packages; Windows
signing waits for the Azure Artifact Signing account.
