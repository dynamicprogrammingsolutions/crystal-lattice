# AWS CLI Downloads Deployment

This deployment hosts Crystal Lattice CLI release downloads on AWS using a
private S3 bucket, CloudFront Origin Access Control, ACM, and Route 53. The
same bucket, distribution, certificate, and domain also serve Crystal Lattice
Desktop from the separate `crystal-lattice-desktop` prefix; desktop-specific
publishing lives under `deploy/aws-desktop-downloads/`. Crystal Lattice
Manage, the management application, from `crystal-lattice-manage/`; its
publishing lives under `deploy/aws-manage-downloads/` (2026-12-23: the stack
needs one update for the new prefix and its outputs). The CLI's Windows
`setup.exe` installers are published with the CLI's own archives (from 0.2.8;
until 0.2.5's they were published by hand through the management
application's publisher).

It is intentionally separate from the binary build itself. Official release
archives are built by the GitHub Actions matrix in
`.github/workflows/release-crystal-lattice-cli.yml`. The scripts here provision
the download endpoint, upload domain-specific installers, configure GitHub
publishing credentials, promote existing GitHub Release assets, and smoke-test
the public download URL.

## Domains

Testing profile default:

```text
https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli
```

Production profile default:

```text
https://download.crystallattice.dev/crystal-lattice-cli
```

The scripts keep the host and path prefix configurable so the cutover from the
testing domain to production does not require rewriting release scripts.

## What The Stack Creates

- One private S3 bucket for CLI release assets.
- One private S3 bucket for the build store, which no distribution serves
  (see "Build Store").
- S3 public access blocks and bucket-owner-enforced object ownership.
- CloudFront Origin Access Control for the S3 origin.
- One ACM certificate in `us-east-1`.
- DNS validation records for the ACM certificate.
- One CloudFront distribution for the download domain.
- Route 53 `A` and `AAAA` alias records for the download domain.
- Short cache policy for `install.sh`, `install.ps1`, `latest.txt`, and `website-release.yaml`.
- Long cache policy for immutable versioned `.tar.gz` and `.zip` archives.
- Long cache behavior for versioned desktop `.dmg`, `.sha256`, and `.json`
  files under the desktop prefix.
- Conservative security response headers.

The public URL layout is:

```text
<base-url>/install.sh
<base-url>/install.ps1
<base-url>/latest.txt
<base-url>/crystal-lattice-python-runtime-v<version>-linux-amd64.tar.gz
<base-url>/crystal-lattice-python-runtime-v<version>-linux-arm64.tar.gz
<base-url>/crystal-lattice-python-runtime-v<version>-darwin-amd64.tar.gz
<base-url>/crystal-lattice-python-runtime-v<version>-darwin-arm64.tar.gz
<base-url>/crystal-lattice-python-runtime-v<version>-windows-amd64.zip
<base-url>/crystal-lattice-python-runtime-v<version>-windows-arm64.zip
<base-url>/website-release.yaml
```

`website-release.yaml` is the website's document of the tool's current
release, written by the tool's release (`release_cli.py site`) from the
released commit's records and published by its workflow, and fetched by
the website's build (`landing_page/scripts/fetch-releases.mjs`),
so that no release commits to the repository. Unlike a released file it is
overwritten by every release, and cached for a minute.
`publish-website-release.sh` publishes it and says whether it changed.

Crystal Lattice Manage uses:

```text
https://download.crystallattice.dev/crystal-lattice-manage/
```

with `latest.json` as its index, cached for a minute like `latest.txt`; its
versioned `.dmg`, `.exe`, `.deb`, `.AppImage`, `.sha256` and `.json` files are
cached for a year. See `deploy/aws-manage-downloads/README.md`.

Desktop uses:

```text
https://download.crystallattice.dev/crystal-lattice-desktop/
```

## Prerequisites

- AWS CLI configured locally.
- GitHub CLI authenticated locally for `gh` commands.
- Permission to create S3 buckets, CloudFront distributions, CloudFront
  policies, ACM certificates, IAM roles, and Route 53 records.
- Deploy in `us-east-1`; CloudFront certificates must be in `us-east-1`.
- `ALLOW_AWS_DEPLOY=1` for commands that create, update, upload, or delete AWS
  resources.

Confirm the testing hosted zone:

```bash
aws route53 list-hosted-zones-by-name \
  --dns-name dynamicprogrammingsolutions.com. \
  --query "HostedZones[?Name=='dynamicprogrammingsolutions.com.' && Config.PrivateZone==\`false\`].[Id,Name]" \
  --output table
```

Confirm the production hosted zone:

```bash
aws route53 list-hosted-zones-by-name \
  --dns-name crystallattice.dev. \
  --query "HostedZones[?Name=='crystallattice.dev.' && Config.PrivateZone==\`false\`].[Id,Name]" \
  --output table
```

## Test Infrastructure

Create or update the testing download infrastructure and upload the
testing-domain installers:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/up.sh \
  --profile test \
  --stack-name crystal-lattice-cli-downloads-test \
  --region us-east-1 \
  --hosted-zone-name dynamicprogrammingsolutions.com \
  --download-domain download.crystallattice.dev.dynamicprogrammingsolutions.com \
  --bucket-name-prefix crystal-lattice-cli-downloads-test \
  --prefix crystal-lattice-cli
```

`up.sh` provisions infrastructure and uploads `install.sh` and `install.ps1`.
It does not build release archives. The GitHub Actions matrix builds official
platform archives.

Print stack outputs:

```bash
deploy/aws-cli-downloads/outputs.sh --profile test
```

Upload or refresh only the installers:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/upload-installer.sh --profile test
```

Optionally bootstrap `latest.txt` while testing:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/upload-installer.sh \
  --profile test \
  --latest-version 0.2.7
```

Inspect the generated installers without uploading:

```bash
deploy/aws-cli-downloads/upload-installer.sh \
  --profile test \
  --base-url https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli \
  --print

deploy/aws-cli-downloads/upload-installer.sh \
  --profile test \
  --base-url https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli \
  --print-powershell
```

## Production Infrastructure

Create or update the production download infrastructure:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/up.sh \
  --profile prod \
  --stack-name crystal-lattice-cli-downloads-prod \
  --region us-east-1 \
  --hosted-zone-name crystallattice.dev \
  --download-domain download.crystallattice.dev \
  --bucket-name-prefix crystal-lattice-cli-downloads-prod \
  --prefix crystal-lattice-cli
```

## GitHub Actions Setup

The release workflow uses GitHub Actions OIDC. Do not create long-lived AWS
access keys for this path.

After the testing download stack exists, create or update the AWS OIDC role:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/create-github-oidc-role.sh \
  --profile test \
  --github-owner dynamicprogrammingsolutions \
  --github-repo crystal-lattice \
  --github-branch main
```

The role trusts release tags matching:

```text
refs/tags/crystal-lattice-cli-v*
```

It also trusts the `cli-release` GitHub environment and one branch for workflow
testing, defaulting to `main`. The GitHub configuration script restricts the
environment to tags matching `crystal-lattice-cli-v*`; this restriction is
required because environment-scoped OIDC tokens use an environment subject
instead of the tag ref subject.

Preview GitHub variable/secret updates:

```bash
deploy/aws-cli-downloads/configure-github-actions-vars.sh \
  --profile test \
  --repo dynamicprogrammingsolutions/crystal-lattice \
  --dry-run
```

Apply GitHub variable/secret updates:

```bash
deploy/aws-cli-downloads/configure-github-actions-vars.sh \
  --profile test \
  --repo dynamicprogrammingsolutions/crystal-lattice
```

The script sets:

```text
AWS_REGION
CLI_DOWNLOADS_BUCKET
CLI_DOWNLOADS_PREFIX
CLI_DOWNLOADS_BASE_URL
CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID
CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME
DESKTOP_DOWNLOADS_PREFIX
DESKTOP_DOWNLOADS_BASE_URL
```

It also creates or updates the `cli-release` environment and requires its only
deployment branch policy to be:

```text
type: tag
name: crystal-lattice-cli-v*
```

For production, run the same commands with `--profile prod` after the
production stack exists.

## Manual Asset Publish

Publish already-built local release assets to the testing domain:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/publish-assets.sh \
  --profile test \
  --assets-dir dist/crystal-lattice-python-runtime \
  --version 0.2.7
```

This validates all six expected archives and the two Windows installers
(`crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`, built with
the archives on the Windows hosts), uploads both generated one-line
installers, writes `latest.txt`, uploads the archives and the installers,
and invalidates CloudFront. `--current-only` reads the archives only:
`latest.txt` names no installer.

## Build Store

The stack also creates a second private bucket, the build store, that no
distribution serves. What was built from a commit is kept there, by commit,
until it is released or for thirty days (a lifecycle rule removes it):

```text
s3://<build-store-bucket>/crystal-lattice-cli/<commit>/<target>/<archive>
s3://<build-store-bucket>/crystal-lattice-cli/<commit>/<target>/record.json
s3://<build-store-bucket>/crystal-lattice-cli/<commit>/tests.json
```

- `record.json` is written by the release command after the target's
  scenarios passed where the archive was built: digest, size, environment,
  time, and the scenarios.
- `tests.json` is written by the build workflow once the commit's tests
  passed.

The role GitHub Actions assumes may get and put objects under that prefix
and list it; it never deletes from the store (the lifecycle rule does). The
bucket's name is the stack's `BuildStoreBucket` output, and
`configure-github-actions-vars.sh` gives it to the workflows as the
`CLI_BUILD_STORE_BUCKET` repository variable. After updating a download stack
that had no store, run `create-github-oidc-role.sh` and
`configure-github-actions-vars.sh` for that profile too, or the workflows
cannot store.

The release command reads and writes the store with the same credentials
(`application/python/scripts/release_cli.py store`). Where the repository
variable is not set, it reads the bucket's name from the profile's stack.

## Release Orchestration

A build is of a commit, and a release builds nothing.

- `build-crystal-lattice-cli.yml` starts on demand only: `npm run cli:release:build`
  starts it for the commit, or it is started by hand. Nothing builds on a
  push. It tests the commit, builds the targets that the release preset
  gives to GitHub and that are not in the build store yet, and stores each
  archive with its record (a Windows target's `setup.exe` beside it, from
  0.2.8).
- `release-crystal-lattice-cli.yml` runs on a version tag, and by hand for a
  tag that already exists. It requires the tagged commit's six archives,
  two Windows installers and test record in the store, checks every digest
  and that the tag's version is the one the commit declares, creates the
  GitHub Release with the six archives and the two installers, publishes
  them and both one-line installers to the download domain through
  `publish-assets.sh`, and verifies the public downloads (the smoke with
  `--installers` expects the `setup.exe` files too).

The procedure, the release presets (`release-presets/`), and the command that
drives a build and a release from a machine (`release_cli.py run`,
`release_cli.py release`) are described in
`application/python/docs/development/cli-distribution.md`.

"Current" is its own switch. The domain's `latest.txt` is what the one-line
installers install. A release normally makes its version current; the release
workflow's manual run has `current` for that, `publish-assets.sh` has
`--keep-current` (publish without becoming current), and a version that is
already published is made current later with `publish-assets.sh
--current-only --version V` or `release_cli.py current --version V`.

The `cli-release` environment admits the version tags and the branch the
release command lives on (`main`), and nothing else: a tag that already exists
is released by hand from that branch. It had a required reviewer until 2026-12-27; it has none now, so a release does not pause: pushing the tag is the deliberate act.

Dry-run a release:

```bash
deploy/aws-cli-downloads/release.sh \
  --profile test \
  --version 0.2.7 \
  --dry-run
```

Create and push the release tag, then watch GitHub Actions:

```bash
deploy/aws-cli-downloads/release.sh \
  --profile test \
  --version 0.2.7 \
  --push-tag \
  --watch
```

This older script has no npm script any more: a release is made by commit
through the root scripts `npm run cli:release:plan`, `cli:release:build`,
`cli:release:publish` and `cli:release:verify`. The procedure lives in
`application/python/docs/development/releases.md`.

The script validates the local version and tag, pushes the tag, and watches
the release workflow that the tag starts. That workflow builds nothing: the
commit must be complete in the build store first.
Each phase is printed as a numbered step (`[n/total]`) with indented detail
lines, including the executed commands and per-variable configuration checks;
run-discovery heartbeats go to stderr.

One protected `cli-release` job creates or updates the GitHub Release and
publishes, so GitHub Release write authority stays out of the build jobs. The
build workflow's manual run with `run_agent_access` builds and tests without
storing or releasing anything.

The selected `--profile` must match the repository variables configured with
`configure-github-actions-vars.sh`. The release script refuses to create a tag
when the selected stack outputs and GitHub variables differ. It also requires:

- a clean `main` worktree whose `HEAD` exactly matches remote `origin/main`;
- the `CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME` GitHub secret to exist;
- a new local and remote release tag.

With `--watch`, the script finds the tag-triggered workflow by release commit
SHA, watches that specific run with failure propagation, and prints the GitHub
Release URL. If a tag-triggered job fails, fix configuration and rerun failed
jobs when the tag commit itself is valid. Do not move or delete a published tag
without an explicit release-recovery decision.

## Promote Existing GitHub Release

Promote an existing GitHub Release to the testing domain:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/promote-github-release.sh \
  --profile test \
  --version 0.2.7 \
  --repo dynamicprogrammingsolutions/crystal-lattice
```

Promote the same GitHub Release to production:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/promote-github-release.sh \
  --profile prod \
  --version 0.2.7 \
  --repo dynamicprogrammingsolutions/crystal-lattice
```

Use promotion when the artifacts already exist and only the download domain or
`latest.txt` target needs to change.

For `0.1.0`, the original GitHub Release used older asset names and cannot be
promoted with `promote-github-release.sh`. If you validated artifacts from a
workflow-dispatch run instead, download those artifacts and publish the local
asset directory:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/publish-assets.sh \
  --profile prod \
  --assets-dir /path/to/release-assets \
  --version 0.1.0
```

Preview promotion without downloading assets or mutating AWS:

```bash
deploy/aws-cli-downloads/promote-github-release.sh \
  --profile test \
  --version 0.2.7 \
  --repo dynamicprogrammingsolutions/crystal-lattice \
  --dry-run
```

The dry run prints the GitHub download and publish commands. Real promotion
downloads and validates all six current runtime archives before changing
`latest.txt`.

## Smoke Testing

Smoke-test the testing download URL:

```bash
deploy/aws-cli-downloads/smoke.sh --profile test
```

Smoke-test a specific URL/version:

```bash
deploy/aws-cli-downloads/smoke.sh \
  --base-url https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli \
  --version 0.2.7
```

On macOS and Linux, the smoke script also runs the installer into temporary
paths and verifies:

```bash
crystal-lattice --help
crystal-lattice --runtime-layout-json
```

On Windows x64 or ARM64, use the native PowerShell installer:

```powershell
irm https://download.crystallattice.dev/crystal-lattice-cli/install.ps1 | iex
```

The native release workflow verifies that command shape, per-user PATH
behavior, and command discovery from PowerShell and a fresh `cmd.exe`.

Windows x64 can additionally run the shell installer from Git
Bash/MSYS/Cygwin. It detects `MINGW*`, `MSYS*`, and `CYGWIN*` from `uname -s`,
downloads the `windows-amd64` `.zip` archive, and writes both a Bash command
and a `.cmd` command that call the bundled
`Scripts/crystal-lattice.cmd` launcher.

For a normal installation, `install.sh` selects an existing suitable writable
directory already on PATH. It prefers an existing bundled-Python installation,
then `~/.local/bin` and `~/bin`. The download smoke supplies `BIN_DIR`
explicitly to keep post-publication checks isolated; direct default-selection
coverage runs in the native release workflow.

Skip installer execution and only check URLs/content:

```bash
deploy/aws-cli-downloads/smoke.sh --profile test --skip-install
```

## Test To Production Cutover

Recommended cutover:

1. Deploy/update the testing stack.
2. Configure GitHub variables/secrets for testing.
3. Run or promote a release to the testing domain.
4. Run `deploy/aws-cli-downloads/smoke.sh --profile test`.
5. Deploy/update the production stack.
6. Configure GitHub variables/secrets for production.
7. Promote the same GitHub Release to production, or publish the validated
   workflow artifacts with `publish-assets.sh` if the GitHub Release assets do
   not use the current `crystal-lattice-python-runtime-v<version>-...` names.
8. Run `deploy/aws-cli-downloads/smoke.sh --profile prod`.
9. Update the default download base in
   `application/python/scripts/install.sh` and
   `application/python/scripts/install.ps1` if production is now canonical.
10. Update `README.md` and `application/python/README.md` install commands.
11. Create a follow-up release so the published source installer default is
   canonical.

Pinned install examples should set `VERSION` for the `bash` process:

```bash
curl -fsSL https://download.crystallattice.dev/crystal-lattice-cli/install.sh | \
  VERSION=0.2.7 \
  bash
```

Override the base URL without changing the installer default:

```bash
curl -fsSL https://download.crystallattice.dev/crystal-lattice-cli/install.sh | \
  CRYSTAL_LATTICE_DOWNLOAD_BASE_URL=https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli \
  bash
```

PowerShell accepts the same release and download-base overrides through the
process environment:

```powershell
$env:VERSION = "0.2.7"
$env:CRYSTAL_LATTICE_DOWNLOAD_BASE_URL = "https://download.crystallattice.dev/crystal-lattice-cli"
try {
  irm "$env:CRYSTAL_LATTICE_DOWNLOAD_BASE_URL/install.ps1" | iex
} finally {
  Remove-Item Env:VERSION -ErrorAction SilentlyContinue
  Remove-Item Env:CRYSTAL_LATTICE_DOWNLOAD_BASE_URL -ErrorAction SilentlyContinue
}
```

## Teardown

Delete the testing stack and empty its bucket first:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/down.sh --profile test
```

Delete production only when intentionally retiring the endpoint:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-cli-downloads/down.sh --profile prod
```
