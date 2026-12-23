# Package managers

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On:
- tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md
  (signed installers; any application packages)
- tasks/20261218-first-run-install-and-start/040-pypi-publication.md
  (pipx and uv only)

Make the CLI installable and keep it current through Scoop, a Homebrew tap,
winget, the AUR, and pipx or uv, with a release process that updates each
channel and a check that installs from it.

The Scoop bucket and the Homebrew tap for the CLI use the released archives
and can start before the dependencies are ready.

## Requirements checklist

- [ ] **PKG-101 — Scoop.** The CLI installs and updates on Windows x64 and
      ARM64 from a Scoop bucket maintained by the project.
- [ ] **PKG-102 — Homebrew.** The CLI installs and upgrades on macOS (Intel
      and Apple silicon) and on Linux (x64 and ARM64) from a Homebrew tap
      maintained by the project.
- [ ] **PKG-103 — winget.** The CLI installs, upgrades, and uninstalls on
      Windows x64 and ARM64 through winget.
- [ ] **PKG-104 — AUR.** The CLI installs and updates on Linux x64 and ARM64
      from the Arch User Repository.
- [ ] **PKG-105 — pipx and uv.** After PyPI publication, `pipx install` and
      `uv tool install` give a working `crystal-lattice` command with the
      default configuration.
- [ ] **PKG-106 — Release automation and verification.** Each published
      channel is updated by the release process, and a check installs from
      the channel on a clean system and runs the installed command.

## Open requirement questions

- **Q-30-1 — Application packages.** Do these channels also carry the
  management application, or the CLI only? The request names the CLI.
- **Q-30-2 — winget identity.** Winget needs a Microsoft CLA signed by the
  submitting GitHub account and a publisher identity whose domain matches the
  download domain. Both are one-time actions by the maintainer. Who submits,
  and under which publisher name?
- **Q-30-3 — Winget installer type.** A signed installer, or the existing ZIP
  as a "portable" package? The second needs no installer but may not pass
  validation either; neither was tested.
- **Q-5** (parent task) Linux package format, if the application is carried.

## Decisions recorded

- **D-5** Windows code signing uses Azure Artifact Signing. winget depends on
  it.
- **D-7** PyPI is in scope; pipx and uv are therefore channels.
- **D-9** Acceptance belongs to this subtask; it updates the documentation it
  owns.

## Not in scope

Listed for the record, with the reason each is not pursued now.

| Channel | Reason |
|---|---|
| `homebrew/cask` | Notability gate of 75 stars or 30 forks or 30 watchers (225 or 90 or 90 for a self-submission); the repository had 0 on 2026-12-16. Command-line-only open source "normally belongs in `homebrew/core` as a formula built from source" |
| Scoop Extras bucket | Review and contribution rules; a project bucket needs none |
| Chocolatey community repository | Human moderation of every version |
| Snap, Flatpak | Sandboxes work against shell tools and dynamic plugin installation |
| Microsoft Store | MSIX packaging conflicts with registering Task Scheduler tasks |

These can become scope later. They are not requirements.

## Supporting details

### Facts: channels

- **F-1 — Scoop.** A manifest is JSON with `version`, `architecture` blocks
  (including `arm64`), `url`, `hash`, `extract_dir` for archives, and `bin`
  for shims (executables or scripts). The released ZIP has
  `Scripts\crystal-lattice.cmd` at its root. A project bucket needs no
  review.
- **F-2 — Homebrew.** A tap formula can install a prebuilt archive under
  `libexec` and symlink the command into `bin`; this is a common pattern and
  needs no review. Whether Homebrew applies Gatekeeper quarantine to such a
  formula was not tested.
- **F-3 — winget.** A pull request per version to `microsoft/winget-pkgs`
  with a multi-file manifest, one version per request, HTTPS URLs, and
  SHA256. ARM64 installers are supported. Validation runs manifest, URL, and
  installation checks. Unsigned installers appear to fail the installation
  check: the Vim maintainer reports it for nightly builds (winget-pkgs issue
  503588, open since 2026-12-11, unanswered). A ZIP with nested installer
  type `portable` exists in the manifest schema.
- **F-4 — Download domain.** The installers and archives are served from
  `https://download.crystallattice.dev/crystal-lattice-cli` with a
  `latest.txt`, published by `.github/workflows/release-crystal-lattice-cli.yml`
  through `deploy/aws-cli-downloads/publish-assets.sh`.

### Constraints to preserve

- C-5 of the parent task: user state stays outside installed directories.
  A package-manager install must not own `.crystal` state.
- C-6 of the parent task: the website lists a channel only after its release
  process and verification exist.
- Packages come from the immutable release archives. Channels should not
  build their own binaries.

### Documentation owned by this subtask

`application/python/docs/installation.md` (the method table),
`installation-macos-linux.md`, `installation-windows.md`, the distribution
sections of `application/python/README.md`, and `docs/development/releases.md`.
