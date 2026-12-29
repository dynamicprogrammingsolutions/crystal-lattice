# CLI distribution implementation and verification

This page maps the current `crystal-lattice-cli` distribution implementation.
The [CLI distribution verification specification](specifications/cli-distribution/index.md)
defines the intended verification contract; this page does not redefine it.

## Distribution forms

The application package has two deliberately separate distribution forms.

| Distribution | Current role | Plugin behavior |
|---|---|---|
| Bundled-Python runtime archive | Shipped general CLI for installation and desktop/local use | Ships a normal Python runtime and built-in plugin sources. Default-config plugins are preinstalled; other supported plugins can install dynamically. |
| Optimized PyInstaller bundle | Config-specific frozen runtime produced from the full package or maintainer builder | Freezes selected plugins and rejects arbitrary dynamic plugin installation. |

The public installer consumes bundled-Python archives named
`crystal-lattice-python-runtime-v<version>-<platform>-<arch>`. Optimized
archives use a different layout, builder, and test suite.

## Current build and installation path

`scripts/build_crystal_lattice_python_runtime_package.py` stages:

- a Python runtime;
- Core and application source-shaped trees;
- application documentation used by local runtime guidance;
- built-in plugin sources;
- runtime and preinstalled-plugin manifests;
- Unix and Windows launchers;
- the inputs needed to produce a later optimized bundle.

With dependency installation enabled, the builder installs Core, the
application, and the default config's local plugin closure into the packaged
Python. `preinstalled-plugins.json` lets runtime plugin resolution import that
closure without copying it into user state.

Intel macOS archives also contain `pip-constraints.txt`, which pins
`cryptography==48.0.1`, the last release with an upstream universal Intel/ARM
macOS wheel. Build-time dependency installation and later dynamic plugin
installation both use that constraint. This prevents a source-built
`cryptography` extension from recording the build runner's Homebrew OpenSSL
paths in an otherwise relocatable archive.

`application/python/scripts/install.sh` and
`application/python/scripts/install.ps1` are the user-facing installation
authorities. Each downloads or accepts a matching local archive, extracts it
into a temporary staging directory, replaces the versioned target under the
install root, creates the installed command using platform-native PATH
behavior, and verifies `--runtime-layout-json` and `--help`.

The installed command is a small forwarding script that invokes the archive
launcher from its final versioned directory. The Bash installer creates a
POSIX forwarding command and, on Windows, a `.cmd` command. The PowerShell
installer creates a `.cmd` command and manages the fallback per-user PATH
entry without requiring administrator rights or profile edits.

The principal local maintainer entry points are:

```bash
npm run build:cli:archive
npm run install:cli:archive
```

Direct scripts back these npm commands. The bundled-Python build creates a
temporary host build venv and provisions an `uv`-managed Python 3.11 runtime
by default. The optimized PyInstaller build uses its own temporary build venv.
Neither installs or upgrades packages in the repository environment that
launched the command.

The remaining local entry points follow the same scoped naming convention:

```bash
npm run build:cli:optimized
npm run install:cli:dev
```

Set `CRYSTAL_PYTHON_RUNTIME` to build deliberately from another runtime
directory. `CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE` lets the public installer
or either archive-based smoke use an existing matching archive. The same
archive override makes `npm run install:cli:archive` skip its default build
step and install that archive directly.

Without `BIN_DIR`, the public installer selects an existing writable directory
already on PATH. It prefers a valid previous bundled-Python command,
`~/.local/bin`, and `~/bin`, then another suitable PATH directory. Installation
stops before replacing runtime state when no suitable directory exists.

## User-owned state

Archives and optimized bundles do not own mutable user data. The active config
directory owns configuration support files and the plugin installation cache.
Sessions, authentication state, and logs also remain outside the installed
runtime.

For the generated local config, these paths normally live under the
workspace's `.crystal/` directory. Replacing an installed runtime must not
replace that user state.

## Startup and credentials

The command can create and boot its default configuration without provider API
keys, optional web-search keys, or cloud credentials. Missing credential
placeholders in the generated default config resolve to empty strings and
appear as `env_missing` configuration warnings with the variable and config
path. Those warnings are not themselves among the plugin, mixin, merge, or
variant failures that stop application construction.

This does not make every missing environment placeholder safe. If an empty
resolved value makes a plugin path or another structural setting invalid, the
corresponding validator can still report its own fatal error.

Users do not need to export shell variables before launching the CLI. The
command supplies `.env` values to config resolution in this order:

1. `.env` beside the active config.
2. `./.crystal/.env`.
3. `~/.crystal/.env`.
4. The standard `.env` discovered from the working directory or its parents.

An already exported process value takes precedence over all `.env` files.
Earlier files in the list take precedence over later files. Loading these
files does not mutate the process environment.

API-backed model and tool operations still require the credentials expected by
the selected service. The default config can start and list those agents
before their credentials are configured. Request authentication and direct
environment reads remain owned by the selected provider or tool.

## Distribution smoke scenarios

The original implementation work used numbered levels as shorthand for adding
source installation, archive construction, and public installation
transformations. Maintained commands and documentation use descriptive names.

Run each scenario independently from the repository root:

```bash
npm run test:cli:source-install
npm run test:cli:archive
npm run test:cli:default-install
npm run test:cli:powershell-install
npm run test:cli:agent-access
```

The source-installation smoke creates a fresh venv, installs only editable Core
and application packages without development extras, and boots the generated
source command. The default config's `path:` plugins install into a fresh
config-owned plugin cache. This scenario requires package-index network access
and normally takes several minutes.

The extracted-archive smoke builds or accepts a bundled-Python archive, unpacks
it without installer code, and executes its archive launcher directly. It
checks:

- required archive paths and manifests;
- launcher `--runtime-layout-json` behavior and runtime overrides;
- linked-library portability on macOS, recursively covering the packaged
  interpreter, extension modules, and dynamic libraries;
- credential-free default-config boot and the complete configured agent set;
- use of the preinstalled default-plugin closure;
- dynamic installation of packaged `generic-callback-app`, which must not be
  listed in `preinstalled-plugins.json`.

The default-installer smoke independently serves the checked-in public
installer, `latest.txt`, and archive from a loopback download endpoint. It runs
the normal `curl ... | bash` workflow without path, version, or command-name
overrides, replaces stale installation state, resolves `crystal-lattice` by
name through PATH, and boots it. It independently installs the same
non-preinstalled plugin into a different fresh cache.

The PowerShell-installer smoke independently serves `install.ps1`,
`latest.txt`, and the Windows archive. It runs the public
`irm .../install.ps1 | iex` shape, verifies command discovery in the installer
PowerShell process and a fresh `cmd.exe`, boots the default configuration, and
installs the designated non-preinstalled plugin into another fresh cache.

Each source/archive/installer smoke also runs a credential-free deterministic
headless probe. It sends one task through the actual `crystal-lattice run`
entry point and another through that runtime's packaged interpreter and
`open_runtime`, then verifies the full compiled access section and isolated
persisted sessions. Installer scenarios first prove command-name discovery,
then invoke the exact installed Bash or `.cmd` launcher for the headless probe
so a same-named command later on PATH cannot supply false evidence.

`test:cli:agent-access` is the separately gated real-provider scenario. It
runs once per native target against the extracted archive, uses production
shell/write tools to invoke both the CLI and SDK routes, and requires the
corresponding deterministic worker sessions. The OpenRouter key is removed
from the model-controlled process environment before any tool call.

Set
`CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE` to reuse a matching prebuilt archive
for the direct archive or either installer scenario.

The direct archive, Bash installer, and PowerShell installer scenarios may
share that immutable archive, but they use different extraction, home,
workspace, config, plugin-cache, pip-cache, installation, and command
directories. No scenario invokes another.

All ordinary probes isolate the workspace, `HOME`, `USERPROFILE`, config
files, plugin cache, and pip cache. Environment names are derived from
placeholders in the exact default-derived config under test. They supply no
dummy credentials and contact no external model or tool service.

On POSIX, cleanup owns the command's process group. On Windows, `.cmd`
launchers run in a dedicated process group with a `CTRL_BREAK_EVENT` attempt
and `taskkill /T /F` fallback. Every path verifies that the server port closes.

## Building and releasing by commit

A build is of a commit, never of a version label, and a release builds
nothing. `application/python/scripts/release_cli.py` is one command for
every environment; GitHub's runners, this machine, and a build machine all
call the same subcommands.

The procedure for a person — the three commands, what each prints, the
rehearsal, and the failures met — is [Releasing the tool](releases.md).

| Subcommand | What it does |
| --- | --- |
| `build --target T [--sha S]` | Checks the commit's sources out into a scratch worktree, fetches the target's Python runtime with `uv`, builds the archive with the package builder, runs the target's scenarios with the runtime's own interpreter, and writes `record.json` beside the archive: digest, size, environment, time, and the scenarios. A failed or skipped scenario leaves no record, so the archive cannot count. |
| `store put`, `store get`, `store status`, `store tests` | The build store: a private bucket, one per download profile, where each commit's archives and records are kept under its id until released or for thirty days. |
| `plan --preset P --sha S` | Where each target is built, and whether it is already stored. |
| `run --preset P --sha S` | The driver: builds the preset's local targets here, its machine targets on their machines, starts the build workflow for its GitHub targets, and reports the store. |
| `release --sha S` | For a commit that is complete in the store: tags it, or uses its tag, and starts the release workflow. |
| `publish-from-store --tag T` | What the release workflow runs: fetches the commit's archives from the store, verifies them, gives them the GitHub Release, and publishes to the download domain with `publish-assets.sh`. `--draft` stops before anything is published, and
`--no-current` publishes without making the version the current one. |
| `current --version V` | Makes a published version the current one: the
one-line installers install it from now on. Nothing is built or uploaded. |

The scenarios a target runs where it was built are the same as before: the
extracted-archive smoke everywhere; the Bash installer on macOS and Linux and
on Windows x64; the PowerShell installer on Windows.

Where each target is built is the release preset's to say (`release-presets/`;
`default.json` unless a name is given). The tool's default builds the Mac
targets on the machine the release is driven from, the Intel one under
Rosetta, Windows ARM64 on its machine over SSH, and the other three on
GitHub's runners. A build machine is named as for the management application's
build (`--machine user@host`, or `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and
`_USER`, which `~/.config/crystal-lattice/cli-release.env` includes from
`windows-build.env`; `scripts/release_environment.py`); its address never
enters the repository. `--target NAME` (repeatable) builds only those
targets, in every environment.

Two workflows replace the one that built on a tag:

- `build-crystal-lattice-cli.yml`: started by hand only — `npm run cli:release:build`
  starts it for the commit — it tests the commit and builds the preset's GitHub targets that are not
  stored yet, each on the runner the target table names (Linux AMD64/ARM64,
  macOS AMD64/ARM64, Windows AMD64/ARM64, each native); then it records that
  the commit's tests passed. It publishes nothing. Nothing builds on a push.
- `release-crystal-lattice-cli.yml`: a version tag, or a manual run for a tag
  that already exists, requires the tagged commit's six archives, its two Windows installers and test
  record in the store, checks every digest and that the tag's version is the
  one the commit declares, creates the GitHub Release, publishes to the
  download domain, verifies the public downloads, and publishes the
  website's two release documents to the download domain, where the
  website's build fetches them. Nothing is committed to the repository for
  the website (Q-74-1).

A release tags the commit it was built from: the archive carries the version
its commit declares, so the tag's version must equal it.

"Current" is its own switch. The domain's `latest.txt` is what the one-line
installers install, and a release makes its version current unless told not
to (`--no-current`, or the release workflow's manual run with `current`
off); `current` makes an already published version current later.

No release run makes a real model call: the gate depends on nothing outside
GitHub and AWS (decided 2026-12-23). The real agent-access scenario runs when
the build workflow's manual run selects `run_agent_access`: it rebuilds the
preset's GitHub targets, stored or not, and stores nothing. For a target built
elsewhere, run `npm run test:cli:agent-access` there with
`CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE` set to the archive.
Public pull-request jobs do not receive or run the provider credential.

Existing deeper optimized-bundle tests target the separate PyInstaller layout
and remain manually gated.

## Progress output

Application-owned Python entry points share a small progress helper under
`application/python/scripts/`. Long operations print numbered phases using
the same visible convention as `release:cli`:

```text
[1/4] Creating a clean source-installation environment
[2/4] Installing Core and the CLI from source
      $ python -m pip install ...
```

Human-readable dependency, build, and installation subprocesses inherit the
terminal's output streams, so their logs are visible immediately. Short
machine-readable checks remain captured for parsing.

Boot output continues going to a dedicated server log to avoid blocking on an
unread pipe during dynamic plugin installation. Before waiting, each smoke
prints that log path and periodically reports how long readiness is still
pending. Timeout and early-exit failures include a bounded log tail.

The public `install.sh` and `install.ps1` files are published as standalone
files, so each carries its own small progress helpers instead of importing or
sourcing repository-only code.

## Script ownership

Application-only CLI build/install wrappers, release-version maintenance,
distribution-smoke scenarios, and their focused helpers live under
`application/python/scripts/`. They are maintainer entry points, not importable
application package code, and the bundled-Python package builder excludes this
directory plus generated application `cache/` directories from the staged
application tree.

The root `scripts/` directory retains repository-wide utilities and these
cross-runtime packaging primitives:

- `build_cloud_runtime_plugin_bundle.py`
- `build_crystal_lattice_binary.py`
- `build_crystal_lattice_python_runtime_package.py`
- `build_plugin_packaging_support.py`
- `prepare_cloud_runtime_build_context.py`

Cloud-orchestrator source bundles consume this group, and the runtime package
explicitly copies the subset it needs into its own root `scripts/` directory.
That shipped internal layout remains separate from package maintainer script
placement.

## Maintainer entry points

- Runtime package builder:
  `scripts/build_crystal_lattice_python_runtime_package.py`
- Managed runtime/build orchestrator:
  `application/python/scripts/build_runtime_archive.py`
- Runtime archive smoke:
  `application/python/scripts/smoke_runtime_archive.py`
- Public default-installer smoke:
  `application/python/scripts/smoke_default_install.py`
- Public PowerShell-installer smoke:
  `application/python/scripts/smoke_powershell_install.py`
- Source-installation smoke:
  `application/python/scripts/smoke_source_install.py`
- Deterministic CLI/SDK helper:
  `application/python/scripts/headless_access_smoke.py`
- Real model-mediated CLI/SDK smoke:
  `application/python/scripts/smoke_agent_access.py`
- Distribution smoke runner:
  `application/python/scripts/run_distribution_smoke.py`
- Shared config and boot probe:
  `application/python/scripts/boot_smoke.py`
- Shared progress helper: `application/python/scripts/progress.py`
- Public Bash installer: `application/python/scripts/install.sh`
- Public PowerShell installer: `application/python/scripts/install.ps1`
- Local current-archive installer entry point:
  `application/python/scripts/install_current_archive.py`
- Local editable-development installer:
  `application/python/scripts/install_dev.py`
- Isolated optimized-build orchestrator:
  `application/python/scripts/build_optimized_archive.py`
- Release command (build by commit, store, plan, run, release, publish):
  `application/python/scripts/release_cli.py`, with `release_base.py` and
  `build_store.py`
- Release presets: `release-presets/`, read by `scripts/release_presets.py`
- Build machines: `scripts/build_machine.py`
- Build workflow: `.github/workflows/build-crystal-lattice-cli.yml`
- Release workflow: `.github/workflows/release-crystal-lattice-cli.yml`
- Focused helper/script tests: `application/python/tests/test_cli_distribution_*.py`
