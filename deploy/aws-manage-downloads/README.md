# Crystal Lattice Manage downloads

Publication of the management application ([Crystal Lattice
Manage](../../desktop/crystal-lattice-manage)) and of the command-line tool's
Windows installers to the shared download domain, which
[`deploy/aws-cli-downloads`](../aws-cli-downloads/README.md) runs:
one bucket, one CloudFront distribution, one domain, a prefix per product.

| Product                                                   | Prefix                                                             | Index                          |
| --------------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------ |
| The command-line tool's archives and install scripts      | `crystal-lattice-cli/`                                             | `latest.txt` (the release tag) |
| Crystal Lattice Desktop                                   | `crystal-lattice-desktop/`                                         | `latest.txt`                   |
| Crystal Lattice Manage, and the tool's Windows installers | `crystal-lattice-manage/` (the installers: `crystal-lattice-cli/`) | `latest.json`                  |

Production is `https://download.crystallattice.dev`; the testing profile is
`https://download.crystallattice.dev.dynamicprogrammingsolutions.com`.

## What is published

Files are named after the version, the system and the form, so that a file
never changes under its name:

```text
crystal-lattice-manage-v0.2.7-macos-universal.dmg
crystal-lattice-manage-v0.2.7-macos-universal-with-cli.dmg
crystal-lattice-manage-v0.2.7-windows-arm64-setup.exe
crystal-lattice-manage-v0.2.7-windows-arm64-with-cli-setup.exe
crystal-lattice-manage-v0.2.7-windows-x64-setup.exe
crystal-lattice-manage-v0.2.7-windows-x64-with-cli-setup.exe
crystal-lattice-manage-v0.2.7-linux-arm64.deb
crystal-lattice-manage-v0.2.7-linux-arm64.AppImage
crystal-lattice-manage-v0.2.7-linux-x64.deb
crystal-lattice-manage-v0.2.7-linux-x64.AppImage
crystal-lattice-manage-v0.2.7-macos-universal.dmg.sha256          (one per file)
crystal-lattice-manage-v0.2.7-metadata.json
latest.txt
latest.json
```

With `-with-cli` the application ships the command-line tool inside its
installer; without it, the application installs or finds the tool on first
run. `latest.json` is what a website reads: the version, the tag, the version
of the tool the forms bundle, the commit the release was built from, what is
not signed, and every file with its size, its digest and its link:

```json
{
  "product": "crystal-lattice-manage",
  "version": "0.2.7",
  "tag": "crystal-lattice-manage-v0.2.7",
  "cli_version": "0.2.5",
  "files": [
    {
      "name": "crystal-lattice-manage-v0.2.7-windows-arm64-setup.exe",
      "target": "windows-arm64",
      "form": "app",
      "bytes": 95900000,
      "sha256": "…",
      "url": "https://download.crystallattice.dev/crystal-lattice-manage/crystal-lattice-manage-v0.2.7-windows-arm64-setup.exe"
    }
  ]
}
```

The tool's Windows installers, which only a Windows machine builds, are
published next to the tool's archives:

```text
crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe
crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-x64-setup.exe
crystal-lattice-cli/crystal-lattice-cli-v0.2.5-windows-installers.json
```

They are not named in the tool's own `latest.txt` or in its release metadata:
those belong to the workflow that builds the tool's archives.

## Before the first publication

The download stack of each profile needs the application's prefix once
(2026-12-23: the parameter `ManageDownloadPrefix`, its cache behaviors and
its outputs), and the GitHub role the permission to write it:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/up.sh --profile test
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/create-github-oidc-role.sh --profile test
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/configure-github-actions-vars.sh --profile test
```

and the same with `--profile prod`. `up.sh` is a change of the live
distribution: rehearse it on the testing profile.

## Publishing from the machine that built (option C)

The release is what `build.py` left in `desktop/crystal-lattice-manage/build/release/<version>/`
on each machine that built a target, gathered into one directory:

```text
build/release/0.2.5/
  macos/app/            manifest.json and the files it names
  macos/app-with-cli/
  windows-arm64/app/    …
  windows-amd64/cli/    the tool's installers (the form cli)
```

Then, with a version that every manifest names:

```bash
# Looks first: verifies, stages, prints every command, sends nothing.
deploy/aws-manage-downloads/publish-assets.sh \
  --release-dir desktop/crystal-lattice-manage/build/release/0.2.5 \
  --version 0.2.5 --kind manage --profile test --dry-run

ALLOW_AWS_DEPLOY=1 deploy/aws-manage-downloads/publish-assets.sh \
  --release-dir desktop/crystal-lattice-manage/build/release/0.2.5 \
  --version 0.2.5 --kind manage --profile test \
  --source-commit "$(git rev-parse HEAD)" --allow-unsigned

deploy/aws-manage-downloads/smoke.sh --profile test --version 0.2.5
```

The same with `--profile prod` publishes. `--allow-unsigned` is needed only
while the installers are not signed; the metadata and the index say so. The
Mac image's signature is read with `codesign` and Gatekeeper, which exist
only on a Mac: the planner checks it there, and elsewhere takes the
statement its manifest carries, written by the build on the Mac that made
the image; a manifest without one is "not checked, which only a Mac can",
and is named unsigned.

The tool's Windows installers are published from the same directory with
`--kind cli`, which reads the form `cli` of `windows-arm64` and
`windows-amd64` and writes to the tool's prefix.

**Not built by any release today.** The releases by commit build the forms
`app` and `app-with-cli`; the form `cli` — the tool's archive wrapped by
the tool's installer script into a `setup.exe` — is built by hand
(`build.py build --target windows-arm64 --form cli`), and the installers of
0.2.5 were published that way. Where the form belongs is an open question
(Q-75-1 in `tasks/20261224-release-builds-by-commit.md`); until it is
settled, the website's tool document lists the archives and no installers.

What the publisher refuses:

- a file that differs from its manifest, by size or digest;
- a target with one form only (the application is published with and
  without the tool together), or a required target that is missing;
- a release that is not signed, unless `--allow-unsigned` says so;
- to overwrite a file that is published under the same name with other
  bytes: a version does not change on the download domain; publish under
  another version. A file published with the same bytes is left as it is,
  so a publication that stopped halfway can be repeated.

The files are uploaded before the indexes, so that the index never names a
file that is not there yet. Everything published is invalidated in
CloudFront; versioned files are cached for a year, the indexes for a minute.

## Leaving "current" alone

`latest.json` and `latest.txt` are a switch of their own. With
`--keep-current` the publisher uploads the version's files without touching
them. With `--current-only` it sets them for a version that is already
published, and reads nothing from a release directory. The application's
command uses both: `release.py publish-from-store --no-current` leaves the switch, and
`release.py current --version <version>` sets it.

## Publishing from GitHub Actions

`release-crystal-lattice-manage.yml` publishes from the build store, in the
`manage-release` environment, through
`desktop/crystal-lattice-manage/scripts/release.py publish-from-store`; the environment's branch policies admit only `main` and the version tags, and nothing pauses for a review. What that needs from the domain is in
place:

- the role of `deploy/aws-cli-downloads/github-oidc-role.yaml` may write the
  application's prefix (the parameter `ManageDownloadsPrefix`);
- the repository's variables `MANAGE_DOWNLOADS_PREFIX` and
  `MANAGE_DOWNLOADS_BASE_URL` name it (set by
  `deploy/aws-cli-downloads/configure-github-actions-vars.sh --profile prod`,
  which also writes the other profiles' values: it is not run for the
  testing profile on the production repository).

The job is the release workflow's (`.github/workflows/release-crystal-lattice-manage.yml`):
`desktop/crystal-lattice-manage/scripts/release.py publish-from-store` takes
the tagged commit's forms from the build store, verifies each against its
record, and runs `publish-assets.sh` with `--bucket`, `--distribution-id`
and `--base-url` taken from the variables; then `smoke.sh` checks the public
downloads, and the website's two release documents are written from what
the domains serve and published to the download domain as
`website-release.yaml` under each product's prefix, where the website's
build fetches them (`deploy/aws-cli-downloads/publish-website-release.sh`).
The forms are built by
`.github/workflows/build-crystal-lattice-manage.yml`, which starts on demand
only (`npm run manage:release:build`), never on a push.

## Files

| File                | What it does                                                                                                                                                                                                       |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `plan_release.py`   | Verifies a release directory against its manifests, checks signatures where the system can, names the files, writes the digests, the metadata and the indexes to a staging directory, and prints the plan. No AWS. |
| `publish-assets.sh` | Runs the planner, refuses to overwrite, uploads (indexes last), invalidates. `--dry-run` prints the commands.                                                                                                      |
| `smoke.sh`          | Reads the index or the metadata from the domain and checks every file by size, or by size and digest. No credentials.                                                                                              |
| `tests/offline.sh`  | The publisher with a made-up release and a made-up `aws`: 36 checks, no network.                                                                                                                                   |

```bash
deploy/aws-manage-downloads/tests/offline.sh
```
