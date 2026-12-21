# Release lifecycle for the three shells

Give the Web app, the Electron desktop app, and the VS Code extension a
complete release lifecycle that follows the repository's existing
conventions: verify, build a reviewable candidate, review, then publish in a
separate reviewed step.

## Requirements checklist

- [ ] The Web app has a versioned release with verification, candidate build,
  review, and publication through the approved delivery path (Q3), runnable
  from repository scripts and VS Code tasks.
- [ ] The Electron app produces signed installers, notarized where the
  platform requires it, for the approved platform matrix (Q1), built as a
  reviewable candidate and published in a separate reviewed step to the
  download CDN with public-download verification.
- [ ] The VS Code extension produces a packaged VSIX built as a reviewable
  candidate and published as approved (Q6).
- [ ] One Crystal Lattice UI version is carried by all three artifacts, with
  a bump script and a tag convention consistent with existing releases.
- [ ] Each shell's artifact is verified from the artifact itself before
  publication, by automated checks where practical and by named manual
  checks otherwise, and publication requires human-confirmed acceptance.
- [ ] Continuous integration verifies the new packages and shells on every
  change (unit and component tests, typecheck, lint, and production builds).
- [ ] `docs/development/releases.md` and package-owned release documentation
  describe the current release paths accurately.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`,
`tasks/20261211-crystal-lattice-web-ui/020-electron-shell.md`,
`tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md`,
`tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md`

## Supporting details

### Existing release pattern

- **Fact:** `.github/workflows/desktop-release.yml` is the two-stage
  precedent. A manual build run verifies, signs, notarizes, and uploads a
  candidate artifact (seven-day retention). A second manual run with
  `publish_download=true` and `candidate_run_id` checks that run's name,
  path, event, branch, status, and conclusion, downloads its artifact without
  rebuilding, verifies it again, assumes an AWS OIDC role, publishes, and
  checks the public download.
- **Fact:** Desktop downloads are published by
  `deploy/aws-desktop-downloads/publish-assets.sh` and checked by its
  `smoke.sh` under
  `https://download.crystallattice.dev/crystal-lattice-desktop`, on the S3
  bucket and CloudFront distribution that `deploy/aws-cli-downloads` owns.
  Adding a download prefix requires updating the production stacks, the OIDC
  role grants, and the GitHub variables (documented in
  `deploy/aws-desktop-downloads/README.md`).
- **Fact:** The desktop workflow uses `APPLE_TEAM_ID`, a read-only match
  repository for the signing certificate, a temporary keychain, and a
  Developer ID Application identity. It pins actions by commit hash, checks
  out with `persist-credentials: false`, and uses a release concurrency
  group. `scripts/check_github_actions_security.py` validates workflow
  security boundaries.
- **Fact:** `.github/workflows/public-ci.yml` runs repository checks, Python
  unit tests, the workspace frontend package tests (`npm ci`, per-package
  `test`), and the landing and documentation builds.
- **Fact:** Static sites deploy on push to `main` through
  `.github/workflows/deploy-static-sites.yml` and `deploy/aws-static-sites`.
  That is automatic deployment, not a candidate-then-publish release.
- **Fact:** The CLI version is bumped by
  `application/python/scripts/bump_version.py`; its release tag is
  `crystal-lattice-cli-v<version>`. The desktop workflow passes its version
  literally.

### Constraints

- The React Native macOS desktop application keeps its current release path
  until it is retired (Q7). The Electron artifacts must not overwrite its
  published files.
- Infrastructure changes in the production AWS and GitHub settings are
  performed by a person; the plan lists them as human-run steps.

## Execution plan

Status: Approved, in part

Approved by the user on 2026-12-20 for the Electron and the VS Code parts:
the shared steps (verification entry points, continuous integration, the
version source and the bump script), the Electron and the VS Code workflows,
the security check of workflows, and the publication of those two after
human acceptance. The Web part waits until `040` is complete: its workflow,
and its publication.

The recheck of the same day found the plan in step with what exists: the VS
Code package already builds a VSIX and verifies it from the installed VSIX;
the Electron app has a packaged build; both were exercised on 2026-12-19 and
2026-12-20. `Q1` and `Q6` are resolved by the first step, as before.

### Design

**One workflow per shell, each two-stage.** Three workflows mirror
`desktop-release.yml`: `web-app-release.yml`, `desktop-electron-release.yml`,
and `vscode-extension-release.yml`. Each has a build job that verifies and
uploads a candidate artifact, and a publish job that validates the candidate
run, downloads its artifact without rebuilding, verifies it again, and
publishes. A single combined workflow was considered and declined: the shells
need different runners and signing setups, and the precedent's run-validation
logic is written per workflow path.

**Verification lane.** A single local verification entry point per shell
(typecheck, lint, unit and component tests, production build) is what the
build jobs run and what the VS Code "Verify locally" tasks call.
`public-ci.yml` gains the new packages' tests and production builds.

**Web app.** Candidate: the static bundle with a manifest of file hashes.
The candidate job serves the built bundle locally and runs the real-browser
core-loop check against a harness-started server. Publish: upload the
candidate to the Q3 delivery target, invalidate the cache, and verify that
the public origin serves exactly the candidate's hashes.

**Electron.** Candidate: on a macOS runner, restore the signing certificate
from the same read-only match repository and temporary-keychain approach,
build and sign with the packaging tool, notarize, staple, write release
metadata and a notarization record, verify the candidate with a script, and
upload it. The 020 end-to-end test runs against the signed candidate. Publish:
reuse the download CDN mechanism under a new prefix. Windows signing, if Q1
includes Windows, needs a signing service decision (see open questions).

**VS Code.** Candidate: package the VSIX with the extension packaging tool,
record its hash, and install it into a VS Code test instance to confirm it
loads. Publish: per Q6.

**Versioning.** A single UI release version held in one maintained place,
bumped by a script, written into all three artifacts and their metadata. Tag:
`crystal-lattice-ui-v<version>`. The CLI keeps its own version and tag.

**Human-run infrastructure prerequisites** (listed in the release docs):
download-prefix stack and OIDC role updates for the Electron artifacts, the
static-site stack for the Web app if Q3 chooses the CDN, notarization
credentials (reuse), and a marketplace token if Q6 chooses the Marketplace.

### Steps

- [ ] Resolve Q1 and Q6 and confirm the versioning and naming decisions.
- [ ] Add the shared verification entry points and wire the new packages into
  `public-ci.yml`.
- [ ] Add the version source, bump script, and tag convention.
- [ ] Add the Web app release workflow (candidate and publish) and its
  scripts and VS Code tasks.
- [ ] Add the Electron release workflow (sign, notarize, verify, candidate;
  publish and smoke) and its scripts and VS Code tasks.
- [ ] Add the VS Code release workflow (package, verify, candidate; publish)
  and its scripts and VS Code tasks.
- [ ] Run the security check for workflows and run each workflow's candidate
  stage.
- [ ] Perform the human-run infrastructure steps.
- [ ] Publish one release per shell after human acceptance, and verify the
  public results.
- [ ] Update release documentation (root quick reference and package-owned
  pages) and record the release requirements and state in the web UI
  specification's platform sections.

### Implementation decisions and open questions

- **Q1 (from the parent):** platform matrix. Windows adds a code-signing
  decision (a signing service or certificate); unsigned Windows installers
  trigger SmartScreen warnings.
- **Q6 (from the parent):** marketplace versus VSIX on the download CDN. The
  marketplace needs a publisher identity, which also fixes the VS Code login
  redirect URI.
- **Workflow structure (confirm):** three two-stage workflows.
- **Web release gating (confirm):** candidate-then-publish (recommended, as
  requested) instead of automatic deployment on push.
- **Version and tag (confirm):** one UI version and `crystal-lattice-ui-v…`.
- **Electron download location (confirm):** a separate CDN prefix (proposed
  `crystal-lattice-desktop-electron`) and distinct file names until the
  React Native desktop app is retired.
- **Electron identity (confirm):** application bundle identifier and product
  name for signing and notarization.
- **Exclusions (confirm):** no automatic updates in the first release.

### Documentation

- Updated: `docs/development/releases.md` (current release paths table and a
  section per shell with the command and VS Code task tables).
- New: release pages under each shell's `docs/development/` (the Electron one
  covering signing, notarization, and failure recovery; the Web one covering
  delivery and rollback; the VS Code one covering packaging and publication).
- Updated: `.vscode/tasks.json` entries are documented by the release quick
  reference.
- Updated: `deploy/aws-desktop-downloads/README.md` (or a sibling page) for
  the new download prefix.
- Updated, the web UI specification:
  `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`
  (release requirements for each shell in its platform sections, with
  completion state). Release lifecycles are specific to this UI's shells, so
  the portable specification is not changed.

### Task checklist

- [ ] Q1 and Q6 resolved; naming and versioning confirmed
- [ ] Verification entry points and CI wiring in place
- [ ] Version source and bump script in place
- [ ] Web app release workflow in place
- [ ] Electron release workflow in place
- [ ] VS Code release workflow in place
- [ ] Security check and candidate runs completed
- [ ] Human-run infrastructure steps completed
- [ ] One release published per shell after acceptance
- [ ] Release documentation updated

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Web app release lifecycle | A candidate run produces a hashed bundle artifact and passes the built-bundle core-loop check; a publish run releases that exact artifact; the public origin serves the candidate's hashes; repository scripts and VS Code tasks are documented and run as written |
| Electron signed release lifecycle | A candidate run produces a signed and notarized installer whose signature and staple verify; the 020 end-to-end test passes against the signed artifact; a publish run releases that artifact; the public download smoke passes; a person installs the published build and completes the core loop |
| VS Code release lifecycle | A candidate run produces a VSIX that installs into a VS Code test instance; a publish run releases that exact VSIX per Q6; a person installs the published extension and completes the core loop |
| One version across artifacts | The published Web bundle, Electron metadata, and VSIX manifest carry the same version and the release tag matches |
| Artifact verification and human acceptance | Each workflow's verify steps run on the downloaded candidate; release documentation states the acceptance step; completion notes record the human confirmation per shell |
| Continuous integration | `public-ci.yml` runs the new packages' tests, typecheck, lint, and production builds on a change |
| Release documentation | Human review of the release pages; documented commands run as written |

### Additional implementation verification

- Confirm the new workflows pass `scripts/check_github_actions_security.py`.
- Confirm the existing React Native desktop download remains unchanged after
  an Electron publication.
