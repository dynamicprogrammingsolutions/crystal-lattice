#!/usr/bin/env python3
"""Validate the repository's GitHub Actions trust and permission boundaries."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
PUBLIC_CI = WORKFLOWS_DIR / "public-ci.yml"
STATIC_SITE_DEPLOY = WORKFLOWS_DIR / "deploy-static-sites.yml"
STATIC_SITE_OIDC_ROLE = (
    REPO_ROOT / "deploy" / "aws-static-sites" / "github-oidc-role.yaml"
)
STAGING_SITE_OIDC_ROLE = (
    REPO_ROOT / "deploy" / "aws-static-sites" / "staging-github-oidc-role.yaml"
)

EXTERNAL_ACTION_RE = re.compile(r"^\s*uses:\s*([^#\s]+)")
FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
JOB_RE = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
WRITE_PERMISSION_RE = re.compile(r"^\s+([A-Za-z0-9_-]+):\s*write\s*(?:#.*)?$")
ENVIRONMENT_RE = re.compile(r"^\s+environment:\s*([A-Za-z0-9_-]+)\s*(?:#.*)?$")
PRIVILEGED_TRIGGER_RE = re.compile(
    r"^  (pull_request_target|workflow_run):\s*(?:\{\})?\s*(?:#.*)?$"
)

ALLOWED_WRITE_PERMISSIONS = {
    ("deploy-static-sites.yml", "deploy-production", "id-token"),
    ("deploy-static-sites.yml", "deploy-staging", "id-token"),
    # The web application, in a job of its own so that it never holds back
    # the site and the documentation.
    ("deploy-static-sites.yml", "deploy-web-app", "id-token"),
    ("desktop-release.yml", "publish", "id-token"),
    # Builds by commit store under the release role's credentials; they
    # publish nothing.
    ("build-crystal-lattice-cli.yml", "plan", "id-token"),
    ("build-crystal-lattice-cli.yml", "build", "id-token"),
    ("build-crystal-lattice-cli.yml", "record", "id-token"),
    ("build-crystal-lattice-manage.yml", "plan", "id-token"),
    ("build-crystal-lattice-manage.yml", "build", "id-token"),
    ("build-crystal-lattice-manage.yml", "record", "id-token"),
    # The release from the store: the GitHub Release and the domain, in the
    # product's environment.
    ("release-crystal-lattice-cli.yml", "release", "contents"),
    ("release-crystal-lattice-cli.yml", "release", "id-token"),
    # and to start the website's deployment once its release documents
    # changed.
    # (a push made with the workflow's token starts no workflow by itself)
    ("release-crystal-lattice-cli.yml", "release", "actions"),
    ("release-crystal-lattice-manage.yml", "release", "contents"),
    ("release-crystal-lattice-manage.yml", "release", "id-token"),
    ("release-crystal-lattice-manage.yml", "release", "actions"),
    # The desktop publication starts the website's deployment when the
    # website's document changed.
    ("desktop-release.yml", "publish", "actions"),
}

ALLOWED_ENVIRONMENTS = {
    ("deploy-static-sites.yml", "deploy-production", "production-sites"),
    ("deploy-static-sites.yml", "deploy-web-app", "production-sites"),
    ("deploy-static-sites.yml", "deploy-staging", "staging-sites"),
    ("ios-testflight.yml", "release", "testflight"),
    ("release-crystal-lattice-cli.yml", "release", "cli-release"),
    ("release-crystal-lattice-manage.yml", "release", "manage-release"),
}
REQUIRED_ENVIRONMENTS = ALLOWED_ENVIRONMENTS

PUBLIC_CI_REQUIRED_JOBS = {
    "Repository checks",
    "Python unit tests",
    "Frontend package tests",
    "Landing and docs build",
}

PUBLIC_CI_FORBIDDEN_FRAGMENTS = (
    "secrets.",
    "vars.",
    "id-token: write",
    "environment:",
    "pull_request_target",
    "workflow_run",
    "aws-actions/",
    "softprops/",
    "ALLOW_AWS_DEPLOY",
    "fastlane",
    "testflight",
    "gh release",
    "aws s3",
    "cloudfront",
)


def active_workflows() -> list[Path]:
    return sorted(
        [
            *WORKFLOWS_DIR.glob("*.yml"),
            *WORKFLOWS_DIR.glob("*.yaml"),
        ]
    )


def line_job_map(lines: list[str]) -> list[str | None]:
    current_job: str | None = None
    in_jobs = False
    jobs: list[str | None] = []

    for line in lines:
        if line == "jobs:":
            in_jobs = True
            current_job = None
            jobs.append(None)
            continue

        if in_jobs:
            match = JOB_RE.match(line)
            if match:
                current_job = match.group(1)

        jobs.append(current_job if in_jobs else None)

    return jobs


def validate_action_pins(path: Path, lines: list[str], errors: list[str]) -> None:
    for line_number, line in enumerate(lines, start=1):
        match = EXTERNAL_ACTION_RE.match(line)
        if not match:
            continue

        reference = match.group(1)
        if reference.startswith("./"):
            continue
        if "@" not in reference:
            errors.append(
                f"{path}:{line_number}: action reference has no ref: {reference}"
            )
            continue

        _, ref = reference.rsplit("@", 1)
        if not FULL_SHA_RE.fullmatch(ref):
            errors.append(
                f"{path}:{line_number}: external action must use a full commit SHA: "
                f"{reference}"
            )


def validate_permissions_and_environments(
    path: Path, lines: list[str], errors: list[str]
) -> set[tuple[str, str | None, str]]:
    jobs = line_job_map(lines)
    environments: set[tuple[str, str | None, str]] = set()
    for index, line in enumerate(lines):
        line_number = index + 1
        job = jobs[index]

        permission = WRITE_PERMISSION_RE.match(line)
        if permission:
            key = (path.name, job, permission.group(1))
            if key not in ALLOWED_WRITE_PERMISSIONS:
                errors.append(
                    f"{path}:{line_number}: unauthorized write permission "
                    f"{permission.group(1)!r} in job {job!r}"
                )

        environment = ENVIRONMENT_RE.match(line)
        if environment:
            key = (path.name, job, environment.group(1))
            environments.add(key)
            if key not in ALLOWED_ENVIRONMENTS:
                errors.append(
                    f"{path}:{line_number}: unauthorized environment "
                    f"{environment.group(1)!r} in job {job!r}"
                )
    return environments


def validate_publication_triggers(
    path: Path, lines: list[str], errors: list[str]
) -> None:
    if path.name not in {
        "deploy-static-sites.yml",
        "desktop-release.yml",
        "ios-testflight.yml",
        "release-crystal-lattice-cli.yml",
    }:
        return

    for line_number, line in enumerate(lines, start=1):
        if line == "jobs:":
            break
        if PRIVILEGED_TRIGGER_RE.match(line) or re.match(
            r"^  pull_request:\s*(?:\{\})?\s*(?:#.*)?$", line
        ):
            errors.append(
                f"{path}:{line_number}: publication workflow has a PR-capable trigger"
            )


def validate_public_ci(errors: list[str]) -> None:
    if not PUBLIC_CI.is_file():
        errors.append(f"{PUBLIC_CI}: required workflow is missing")
        return

    text = PUBLIC_CI.read_text(encoding="utf-8")
    lowered = text.lower()
    for fragment in PUBLIC_CI_FORBIDDEN_FRAGMENTS:
        if fragment.lower() in lowered:
            errors.append(f"{PUBLIC_CI}: forbidden privileged fragment: {fragment}")

    if "permissions:\n  contents: read\n" not in text:
        errors.append(f"{PUBLIC_CI}: top-level contents: read permission is missing")
    if "\n  pull_request:\n" not in text:
        errors.append(f"{PUBLIC_CI}: pull_request trigger is missing")

    job_names = set(re.findall(r"^    name:\s*(.+?)\s*$", text, flags=re.MULTILINE))
    missing = sorted(PUBLIC_CI_REQUIRED_JOBS - job_names)
    if missing:
        errors.append(f"{PUBLIC_CI}: missing required job names: {', '.join(missing)}")


def validate_static_site_deploy(errors: list[str]) -> None:
    if not STATIC_SITE_DEPLOY.is_file():
        errors.append(f"{STATIC_SITE_DEPLOY}: required workflow is missing")
        return

    text = STATIC_SITE_DEPLOY.read_text(encoding="utf-8")
    for fragment in ("actions/upload-artifact@", "actions/download-artifact@"):
        if fragment in text:
            errors.append(
                f"{STATIC_SITE_DEPLOY}: static-site deployment must not use "
                f"artifact transfer: {fragment}"
            )

    if re.search(r"^    AWS_ROLE_TO_ASSUME:", text, flags=re.MULTILINE):
        errors.append(f"{STATIC_SITE_DEPLOY}: AWS role secret must not be job-scoped")
    # One per deployment job: the site with the documentation, the staging
    # site, and the web application.
    if text.count("role-to-assume: ${{ secrets.AWS_ROLE_TO_ASSUME }}") != 3:
        errors.append(
            f"{STATIC_SITE_DEPLOY}: each deployment job must pass its "
            "environment-scoped AWS role directly to the credentials step"
        )
    for environment in ("production-sites", "staging-sites"):
        if f"environment: {environment}" not in text:
            errors.append(
                f"{STATIC_SITE_DEPLOY}: deployment workflow must use "
                f"environment {environment!r}"
            )

    production_steps = [
        "- name: Build Production Landing Site",
        "- name: Build Docs Site",
        "- name: Configure Production AWS Credentials",
        "- name: Deploy Production Landing Site",
        "- name: Deploy Docs Site",
    ]
    staging_steps = [
        "- name: Build Staging Landing Site",
        "- name: Configure Staging AWS Credentials",
        "- name: Deploy Staging Landing Site",
    ]
    web_app_steps = [
        "- name: Build Web App",
        "- name: Configure Web App AWS Credentials",
        "- name: Deploy Web App",
    ]
    for required_steps, label in (
        (production_steps, "production"),
        (staging_steps, "staging"),
        (web_app_steps, "web application"),
    ):
        positions = []
        for step in required_steps:
            position = text.find(step)
            if position < 0:
                errors.append(f"{STATIC_SITE_DEPLOY}: missing required step: {step}")
            positions.append(position)
        if all(position >= 0 for position in positions) and positions != sorted(
            positions
        ):
            errors.append(
                f"{STATIC_SITE_DEPLOY}: {label} site must be built before AWS "
                "credentials are configured and deployment begins"
            )

    required_fragments = (
        "aws s3 sync landing_page/dist/production/",
        "aws s3 sync landing_page/dist/staging/",
        "STAGING_CLOUDFRONT_DISTRIBUTION_ID",
    )
    for fragment in required_fragments:
        if fragment not in text:
            errors.append(
                f"{STATIC_SITE_DEPLOY}: missing production/staging isolation "
                f"fragment: {fragment}"
            )

    environment_subject = (
        "token.actions.githubusercontent.com:sub: !Sub "
        '"repo:${GitHubOwner}/${GitHubRepo}:environment:${GitHubEnvironment}"'
    )
    for template, label in (
        (STATIC_SITE_OIDC_ROLE, "production"),
        (STAGING_SITE_OIDC_ROLE, "staging"),
    ):
        if not template.is_file():
            errors.append(f"{template}: required IAM template is missing")
            continue
        oidc_text = template.read_text(encoding="utf-8")
        if environment_subject not in oidc_text:
            errors.append(
                f"{template}: IAM trust must match the {label} environment subject"
            )
        if "ref:refs/heads/${GitHubBranch}" in oidc_text:
            errors.append(
                f"{template}: branch OIDC subject is incompatible with the "
                "environment-bound deployment job"
            )

    staging_oidc_text = (
        STAGING_SITE_OIDC_ROLE.read_text(encoding="utf-8")
        if STAGING_SITE_OIDC_ROLE.is_file()
        else ""
    )
    for forbidden in ("LandingBucket", "DocsBucket", "DocsDistributionId"):
        if forbidden in staging_oidc_text:
            errors.append(
                f"{STAGING_SITE_OIDC_ROLE}: staging role must not reference "
                f"production resource parameter {forbidden}"
            )


def validate() -> list[str]:
    errors: list[str] = []
    workflows = active_workflows()
    if not workflows:
        return [f"{WORKFLOWS_DIR}: no active workflows found"]

    environments: set[tuple[str, str | None, str]] = set()
    for path in workflows:
        lines = path.read_text(encoding="utf-8").splitlines()
        validate_action_pins(path, lines, errors)
        environments.update(validate_permissions_and_environments(path, lines, errors))
        validate_publication_triggers(path, lines, errors)

    for workflow, job, environment in sorted(REQUIRED_ENVIRONMENTS - environments):
        errors.append(
            f"{WORKFLOWS_DIR / workflow}: required environment is missing "
            f"from job {job!r}: {environment}"
        )

    validate_public_ci(errors)
    validate_static_site_deploy(errors)
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Validated {len(active_workflows())} active GitHub Actions workflows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
