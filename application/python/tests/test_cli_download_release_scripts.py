import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RELEASE_SCRIPT = ROOT / "deploy" / "aws-cli-downloads" / "release.sh"
PROMOTE_SCRIPT = ROOT / "deploy" / "aws-cli-downloads" / "promote-github-release.sh"
PUBLISH_ASSETS_SCRIPT = ROOT / "deploy" / "aws-cli-downloads" / "publish-assets.sh"
TASKS_JSON = ROOT / ".vscode" / "tasks.json"
RELEASE_WORKFLOW = ROOT / ".github" / "workflows" / "release-crystal-lattice-cli.yml"
BUILD_WORKFLOW = ROOT / ".github" / "workflows" / "build-crystal-lattice-cli.yml"
PUBLIC_CI_WORKFLOW = ROOT / ".github" / "workflows" / "public-ci.yml"
OIDC_TEMPLATE = ROOT / "deploy" / "aws-cli-downloads" / "github-oidc-role.yaml"
CONFIGURE_GITHUB_SCRIPT = (
    ROOT / "deploy" / "aws-cli-downloads" / "configure-github-actions-vars.sh"
)
UPLOAD_INSTALLER_SCRIPT = ROOT / "deploy" / "aws-cli-downloads" / "upload-installer.sh"
COMMON_SCRIPT = ROOT / "deploy" / "aws-cli-downloads" / "lib" / "common.sh"
BUMP_SCRIPT = ROOT / "application" / "python" / "scripts" / "bump_version.py"
POWERSHELL_INSTALLER = ROOT / "application" / "python" / "scripts" / "install.ps1"
PACKAGE_JSON = ROOT / "package.json"
RELEASE_SHA = "a" * 40


def _write_executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _write_test_repo(tmp_path: Path, version: str = "9.8.7") -> Path:
    repo = tmp_path / "repo"
    pyproject = repo / "application" / "python" / "pyproject.toml"
    pyproject.parent.mkdir(parents=True)
    pyproject.write_text(
        f'[project]\nname = "crystal-lattice-cli"\nversion = "{version}"\n'
        f"[tool.crystal-lattice]\nversion = \"{version}\"\nbuild = 1\n",
        encoding="utf-8",
    )
    return repo


def _write_fake_release_commands(tmp_path: Path) -> tuple[Path, Path]:
    fake_bin = tmp_path / "fake-bin"
    command_log = tmp_path / "commands.log"
    fake_bin.mkdir()

    _write_executable(
        fake_bin / "git",
        f"""#!/usr/bin/env sh
printf 'git %s\\n' "$*" >> "{command_log}"
case "$1:$2" in
  status:--porcelain)
    [ "${{FAKE_GIT_DIRTY:-0}}" = "1" ] && printf '%s\\n' ' M dirty.txt'
    ;;
  branch:--show-current)
    printf '%s\\n' "${{FAKE_GIT_BRANCH:-main}}"
    ;;
  rev-parse:HEAD)
    printf '%s\\n' "{RELEASE_SHA}"
    ;;
  rev-parse:*)
    if [ "${{FAKE_LOCAL_TAG_EXISTS:-0}}" = "1" ]; then
      printf '%s\\n' "{RELEASE_SHA}"
    else
      exit 1
    fi
    ;;
  ls-remote:origin)
    printf '%s\\t%s\\n' "{RELEASE_SHA}" 'refs/heads/main'
    ;;
  ls-remote:*)
    if [ "${{FAKE_REMOTE_TAG_EXISTS:-0}}" = "1" ]; then
      printf '%s\\t%s\\n' "{RELEASE_SHA}" 'refs/tags/crystal-lattice-cli-v9.8.7'
    else
      exit 2
    fi
    ;;
  tag:*|push:*)
    ;;
  *)
    exit 1
    ;;
esac
""",
    )

    _write_executable(
        fake_bin / "aws",
        f"""#!/usr/bin/env sh
printf 'aws %s\\n' "$*" >> "{command_log}"
case "$*" in
  *"OutputKey=='DownloadsBucket'"*)
    printf '%s\\n' 'crystal-lattice-cli-downloads-test-874087778966'
    ;;
  *"OutputKey=='DownloadsPrefix'"*)
    printf '%s\\n' 'crystal-lattice-cli'
    ;;
  *"OutputKey=='DownloadsBaseUrl'"*)
    printf '%s\\n' 'https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli'
    ;;
  *"OutputKey=='DownloadsCloudFrontDistributionId'"*)
    printf '%s\\n' 'E2SBEYDBKC4Y7A'
    ;;
  *)
    printf '%s\\n' '{{}}'
    ;;
esac
""",
    )

    _write_executable(
        fake_bin / "gh",
        f"""#!/usr/bin/env sh
printf 'gh %s\\n' "$*" >> "{command_log}"
case "$1:$2" in
  variable:list)
    case "$*" in
      *AWS_REGION*) printf '%s\\n' 'us-east-1' ;;
      *CLI_DOWNLOADS_BUCKET*)
        if [ "${{FAKE_GH_PROFILE:-test}}" = "test" ]; then
          printf '%s\\n' 'crystal-lattice-cli-downloads-test-874087778966'
        else
          printf '%s\\n' 'crystal-lattice-cli-downloads-prod-874087778966'
        fi
        ;;
      *CLI_DOWNLOADS_PREFIX*) printf '%s\\n' 'crystal-lattice-cli' ;;
      *CLI_DOWNLOADS_BASE_URL*)
        if [ "${{FAKE_GH_PROFILE:-test}}" = "test" ]; then
          printf '%s\\n' 'https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli'
        else
          printf '%s\\n' 'https://download.crystallattice.dev/crystal-lattice-cli'
        fi
        ;;
      *CLI_DOWNLOADS_CLOUDFRONT_DISTRIBUTION_ID*)
        if [ "${{FAKE_GH_PROFILE:-test}}" = "test" ]; then
          printf '%s\\n' 'E2SBEYDBKC4Y7A'
        else
          printf '%s\\n' 'EJ5QPW5TUT5U9'
        fi
        ;;
    esac
    ;;
  secret:list)
    if [ "${{FAKE_GH_SECRET:-present}}" = "present" ]; then
      printf '%s\\n' 'CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME'
    fi
    ;;
  run:list)
    printf '%s\\n' '4242'
    ;;
  run:watch)
    [ "$3" = "4242" ] || exit 9
    if [ "${{FAKE_GH_WATCH_FAILURE:-0}}" = "1" ]; then
      exit 8
    fi
    ;;
  release:view)
    printf '%s\\n' 'https://github.example/releases/9.8.7'
    ;;
  *)
    exit 1
    ;;
esac
""",
    )
    return fake_bin, command_log


def _release_env(tmp_path: Path, *, github_profile: str = "test") -> dict[str, str]:
    repo = _write_test_repo(tmp_path)
    fake_bin, command_log = _write_fake_release_commands(tmp_path)
    # release.sh resolves ``python`` through PATH (read_project_version), so pin
    # the test runner's real interpreter directory first. Without this, pyenv
    # shim users fail with "pyenv: python: command not found" because the script
    # runs from a temporary cwd outside any .python-version scope.
    runner_bin = Path(sys.executable).parent
    return {
        **os.environ,
        "PATH": f"{runner_bin}{os.pathsep}{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "REPO_ROOT": str(repo),
        "FAKE_GH_PROFILE": github_profile,
        "COMMAND_LOG": str(command_log),
        "CLI_RELEASE_RUN_DISCOVERY_ATTEMPTS": "1",
        "CLI_RELEASE_RUN_DISCOVERY_INTERVAL_SECONDS": "0",
    }


def test_release_script_dry_run_prints_tag_and_watch_commands(tmp_path: Path) -> None:
    env = _release_env(tmp_path)

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--push-tag",
            "--watch",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "[1/6] Resolving release version" in result.stdout
    assert "version=9.8.7 tag=crystal-lattice-cli-v9.8.7" in result.stdout
    assert "[6/6] Watching GitHub Actions release workflow" in result.stdout
    assert "tag pushed;" not in result.stdout
    assert f"git tag crystal-lattice-cli-v9.8.7 {RELEASE_SHA}" in result.stdout
    assert "gh run watch <run-id>" in result.stdout
    assert "gh release view crystal-lattice-cli-v9.8.7" in result.stdout


def test_release_script_rejects_profile_variable_mismatch(tmp_path: Path) -> None:
    env = _release_env(tmp_path, github_profile="prod")

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "does not match profile test" in result.stderr
    assert "configure-github-actions-vars.sh" in result.stderr


def test_release_script_rejects_dirty_worktree(tmp_path: Path) -> None:
    env = {**_release_env(tmp_path), "FAKE_GIT_DIRTY": "1"}

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "Git worktree is dirty" in result.stderr


def test_release_script_rejects_missing_oidc_secret(tmp_path: Path) -> None:
    env = {**_release_env(tmp_path), "FAKE_GH_SECRET": "missing"}

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME is not configured" in result.stderr


def test_release_script_rejects_existing_local_tag(tmp_path: Path) -> None:
    env = {**_release_env(tmp_path), "FAKE_LOCAL_TAG_EXISTS": "1"}

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "Tag already exists locally" in result.stderr


def test_release_script_rejects_existing_remote_tag(tmp_path: Path) -> None:
    env = {**_release_env(tmp_path), "FAKE_REMOTE_TAG_EXISTS": "1"}

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "Tag already exists on origin" in result.stderr


def test_release_script_watches_discovered_run_and_prints_release_url(
    tmp_path: Path,
) -> None:
    env = _release_env(tmp_path)
    command_log = Path(env["COMMAND_LOG"])

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--push-tag",
            "--watch",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Release workflow run ID: 4242" in result.stdout
    assert "GitHub Release: https://github.example/releases/9.8.7" in result.stdout
    commands = command_log.read_text(encoding="utf-8")
    assert "gh run watch 4242" in commands
    assert "--exit-status" in commands
    assert f"git tag crystal-lattice-cli-v9.8.7 {RELEASE_SHA}" in commands
    assert "git push origin crystal-lattice-cli-v9.8.7" in commands


def test_release_script_prints_step_progress(tmp_path: Path) -> None:
    env = _release_env(tmp_path)

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--push-tag",
            "--watch",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    stdout = result.stdout
    assert "[1/6] Resolving release version" in stdout
    assert "version=9.8.7 tag=crystal-lattice-cli-v9.8.7" in stdout
    assert "[2/6] Checking git release state" in stdout
    assert "worktree clean" in stdout
    assert (
        "tag crystal-lattice-cli-v9.8.7 is new (not present locally or on origin)"
        in stdout
    )
    assert "[3/6] Validating release commit" in stdout
    assert f"HEAD {RELEASE_SHA} matches origin/main" in stdout
    assert "[4/6] Validating GitHub download configuration (profile test)" in stdout
    assert "stack crystal-lattice-cli-downloads-test: found" in stdout
    assert "AWS_REGION: ok" in stdout
    assert "CLI_DOWNLOADS_BUCKET: ok" in stdout
    assert "secret CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME: present" in stdout
    assert "download base URL: " in stdout
    assert "[5/6] Creating and pushing release tag" in stdout
    assert f"$ git tag crystal-lattice-cli-v9.8.7 {RELEASE_SHA}" in stdout
    assert "$ git push origin crystal-lattice-cli-v9.8.7" in stdout
    assert "tag pushed; release-crystal-lattice-cli.yml workflow triggered" in stdout
    assert "[6/6] Watching GitHub Actions release workflow" in stdout
    assert "Next step: verify the download endpoint" in stdout
    # Run discovery heartbeats go to stderr because stdout is captured.
    assert "waiting for the tag-triggered run to appear (attempt 1/1)" in result.stderr


def test_release_script_propagates_watched_run_failure(tmp_path: Path) -> None:
    env = {**_release_env(tmp_path), "FAKE_GH_WATCH_FAILURE": "1"}

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
            "--push-tag",
            "--watch",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 8
    assert "Release workflow run ID: 4242" in result.stdout
    assert "GitHub Release:" not in result.stdout


def test_release_script_without_push_tag_validates_and_skips_tag(
    tmp_path: Path,
) -> None:
    """Gate mode: full validation without creating or pushing the tag.

    This is the older script's gate mode (it has no npm script any more).
    ``--skip-tests``
    keeps the test fast; the local gate's real execution path is the same
    ``run_or_print`` branch the push-tag tests exercise.
    """
    env = _release_env(tmp_path)
    command_log = Path(env["COMMAND_LOG"])

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--skip-tests",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    stdout = result.stdout
    assert "[4/4] Validating GitHub download configuration (profile test)" in stdout
    assert "secret CLI_DOWNLOADS_AWS_ROLE_TO_ASSUME: present" in stdout
    assert (
        "Tag not pushed. Pass --push-tag to create and push crystal-lattice-cli-v9.8.7."
        in stdout
    )
    # Nothing was triggered, so the post-publish smoke hint must not print.
    assert "Next step: verify the download endpoint" not in stdout
    commands = command_log.read_text(encoding="utf-8")
    assert "git tag crystal-lattice-cli-v9.8.7" not in commands
    assert "git push origin crystal-lattice-cli-v9.8.7" not in commands


def test_promote_script_dry_run_does_not_require_downloaded_assets(
    tmp_path: Path,
) -> None:
    repo = _write_test_repo(tmp_path)
    assets_dir = tmp_path / "assets"
    env = {**os.environ, "REPO_ROOT": str(repo)}

    result = subprocess.run(
        [
            "bash",
            str(PROMOTE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--keep-assets-dir",
            str(assets_dir),
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "gh release download crystal-lattice-cli-v9.8.7" in result.stdout
    assert "publish-assets.sh" in result.stdout
    assert "Promotion dry run completed" in result.stdout
    assert not list(assets_dir.iterdir())


def test_the_builds_reach_the_release_through_the_store_not_artifacts() -> None:
    release_workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    build_workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")

    # The build workflow stores each archive with its record; the release
    # workflow takes the commit's archives from the store.
    assert "release_cli.py store put" in build_workflow
    # The repository's tests are not run by a build: a push runs them (the
    # user, 2026-12-29); the build checks what it builds, each target's
    # scenarios.
    assert "store tests" not in build_workflow
    assert "pytest" not in build_workflow and "name: Test" not in build_workflow
    assert "needs: test" not in build_workflow
    assert "release_cli.py publish-from-store" in release_workflow
    assert "CLI_BUILD_STORE_BUCKET" in build_workflow
    assert "CLI_BUILD_STORE_BUCKET" in release_workflow
    for workflow in (build_workflow, release_workflow):
        assert "actions/upload-artifact@" not in workflow
        assert "actions/download-artifact@" not in workflow
        assert "retention-days" not in workflow
    # A build is started by hand only, never by a push or a tag; a release
    # by a tag or by hand, for a tag that exists.
    assert "push:" not in build_workflow and "branches:" not in build_workflow
    assert "workflow_dispatch:" in build_workflow
    assert "tags:" not in build_workflow
    # The release ends by publishing the website's release document to the
    # download domain and starting the website's deployment when it changed:
    # the website names what the domain serves, and nothing is committed (the
    # main branch takes changes through a pull request with an approval,
    # which a workflow cannot give itself; Q-74-1). The document is the
    # tool's own to write, from the released commit's records (the
    # application's release wrote it until the tool's 0.2.7).
    assert "release_cli.py site" in release_workflow
    assert "release.py site" not in release_workflow
    assert "deploy/aws-cli-downloads/publish-website-release.sh" in release_workflow
    assert '"landing_page/src/content/releases/cli.yaml"' in release_workflow
    assert "releases/manage.yaml" not in release_workflow
    assert "MANAGE_DOWNLOADS_BASE_URL" not in release_workflow
    assert "gh workflow run deploy-static-sites.yml --ref" in release_workflow
    assert "gh pr create" not in release_workflow
    assert "HEAD:refs/heads/" not in release_workflow
    assert "pull-requests: write" not in release_workflow
    assert "actions: write" in release_workflow
    assert "crystal-lattice-cli-v*" not in build_workflow
    assert 'tags:\n      - "crystal-lattice-cli-v*"' in release_workflow
    assert "workflow_dispatch" in release_workflow
    assert "environment: cli-release" in release_workflow
    assert release_workflow.count("environment: cli-release") == 1
    assert release_workflow.count("contents: write") == 1
    assert "contents: write" not in build_workflow
    assert "id-token: write" in build_workflow


def test_the_build_command_runs_the_scenarios_and_the_model_access_one_is_on_demand() -> (
    None
):
    release_workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    build_workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")

    # The release command builds one target and runs that target's
    # scenarios where it was built; the workflows call it.
    assert "release_cli.py build" in build_workflow
    assert "run_distribution_smoke.py" not in build_workflow
    assert "run_distribution_smoke.py" not in release_workflow
    assert "npm run test:cli:archive" not in build_workflow
    assert "npm run test:cli:default-install" not in build_workflow
    assert "npm run test:cli:powershell-install" not in build_workflow
    for workflow in (release_workflow, build_workflow):
        assert "scripts/build_crystal_lattice_python_runtime_package.py" not in workflow
        assert "id: locate_archive" not in workflow

    # A release makes no real model call: the scenario is a manual run's
    # alone (decided 2026-12-23), and such a run stores nothing.
    assert build_workflow.count("npm run test:cli:agent-access") == 1
    assert "if: ${{ inputs.run_agent_access == true }}" in build_workflow
    assert build_workflow.index("npm run install:venv") < build_workflow.index(
        "npm run test:cli:agent-access"
    )
    assert "if: ${{ inputs.run_agent_access != true }}" in build_workflow
    assert "OPENROUTER_API_KEY is required for real agent access" in build_workflow
    assert "RUN_CRYSTAL_LATTICE_OPENROUTER_ACCESS_E2E" in build_workflow
    assert "OPENROUTER_API_KEY" not in release_workflow
    # A manual run can rehearse: the draft release from the store, no domain.
    # A release started by a tag has no inputs, and still verifies and
    # updates the website: the options condition the steps only by hand.
    assert (
        "if: ${{ github.event_name != 'workflow_dispatch' || "
        "(inputs.draft != true && inputs.current != false) }}" in release_workflow
    )
    assert "if: ${{ inputs.draft != true && inputs.current != false }}" not in (
        release_workflow
    )
    # "Current" is its own switch: a manual run can publish without it.
    assert 'if [ "${{ inputs.current }}" = "false" ]' in release_workflow
    assert "draft+=(--no-current)" in release_workflow
    assert release_workflow.index("draft+=(--draft)") < release_workflow.index(
        "release_cli.py publish-from-store"
    )
    assert (
        "startsWith(github.ref, 'refs/tags/crystal-lattice-cli-v') || inputs.run_agent_access"
        not in build_workflow
    )


def test_the_build_workflow_builds_the_preset_targets_on_their_runners() -> None:
    build_workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")

    # The matrix comes from the plan: the preset's GitHub targets that are
    # not stored yet, each with the runner the target table names.
    assert "matrix: ${{ fromJSON(needs.plan.outputs.matrix) }}" in build_workflow
    assert "runs-on: ${{ matrix.runner }}" in build_workflow
    assert "release_cli.py plan" in build_workflow
    # The commit may be an older one given by hand: the plan reads its tree.
    plan_job = build_workflow[
        build_workflow.index("  plan:") : build_workflow.index("  build:")
    ]
    assert "fetch-depth: 0" in plan_job
    assert "if: needs.plan.outputs.empty != 'true'" in build_workflow
    assert "release-presets" in build_workflow
    assert "fail-fast: false" in build_workflow
    # Kept from the workflow that built on a tag, for the target it was for.
    assert "name: Prepare Windows ARM64 OpenSSL" in build_workflow
    assert "if: matrix.target == 'windows-arm64'" in build_workflow
    assert "openssl:$triplet" in build_workflow
    assert '"OPENSSL_STATIC=1"' in build_workflow
    build_job = build_workflow[build_workflow.index("  build:") :]
    assert build_job.count("name: Enable Git long paths") == 1
    assert "if: runner.os == 'Windows'" in build_job
    assert "git config --global core.longpaths true" in build_job
    assert build_job.index("name: Enable Git long paths") < build_job.index(
        "name: Check out the command"
    )
    # The commit's sources are checked out by the command, on a short path.
    assert "fetch-depth: 0" in build_job
    assert "CRYSTAL_RELEASE_WORKTREES: ${{ runner.temp }}" in build_job
    # The `runner` context exists for a step, not for a job: GitHub refuses
    # a job-level `env` that reads it (run 51852462017).
    assert build_job.index(
        "CRYSTAL_RELEASE_WORKTREES: ${{ runner.temp }}"
    ) > build_job.index("name: Build the archive and run its scenarios")
    for job in (build_job, plan_job):
        steps_at = job.index("    steps:")
        assert "runner." not in job[:steps_at]
    assert build_job.index("release_cli.py build") < build_job.index(
        "release_cli.py store put"
    )


def test_every_native_target_names_the_runner_that_builds_it_natively() -> None:
    sys.path.insert(0, str(ROOT / "application" / "python" / "scripts"))
    import release_base

    for target, runner in (
        ("linux-amd64", "ubuntu-latest"),
        ("linux-arm64", "ubuntu-24.04-arm"),
        ("darwin-amd64", "macos-15-intel"),
        ("darwin-arm64", "macos-15"),
        ("windows-amd64", "windows-latest"),
        ("windows-arm64", "windows-11-arm"),
    ):
        assert release_base.TARGETS[target].runner == runner


def test_release_workflow_verifies_public_downloads_after_publication() -> None:
    workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")

    assert "name: Verify published downloads" in workflow
    assert "Checking CDN publication (attempt ${attempt}/20)" in workflow
    assert workflow.count("deploy/aws-cli-downloads/smoke.sh") == 2
    assert "--skip-install" in workflow
    assert workflow.index("name: Release from the build store") < workflow.index(
        "name: Verify published downloads"
    )


def test_installer_upload_uses_package_owned_public_installer() -> None:
    upload_script = UPLOAD_INSTALLER_SCRIPT.read_text(encoding="utf-8")

    assert '$REPO_ROOT/application/python/scripts/install.sh"' in upload_script
    assert '$REPO_ROOT/application/python/scripts/install.ps1"' in upload_script
    assert '$REPO_ROOT/scripts/install.sh"' not in upload_script
    assert "install.ps1" in upload_script


def test_installer_generation_rewrites_both_public_base_urls() -> None:
    base_url = "https://downloads.example.test/crystal-lattice-cli"
    bash_result = subprocess.run(
        [
            "bash",
            str(UPLOAD_INSTALLER_SCRIPT),
            "--base-url",
            base_url,
            "--print",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    powershell_result = subprocess.run(
        [
            "bash",
            str(UPLOAD_INSTALLER_SCRIPT),
            "--base-url",
            base_url,
            "--print-powershell",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert bash_result.returncode == 0, bash_result.stderr
    assert powershell_result.returncode == 0, powershell_result.stderr
    assert f'DEFAULT_DOWNLOAD_BASE_URL="{base_url}"' in bash_result.stdout
    assert f'$DefaultDownloadBaseUrl = "{base_url}"' in powershell_result.stdout
    assert POWERSHELL_INSTALLER.read_text(encoding="utf-8") != powershell_result.stdout


def test_installer_upload_dry_run_includes_both_installers() -> None:
    base_url = "https://downloads.example.test/crystal-lattice-cli"
    result = subprocess.run(
        [
            "bash",
            str(UPLOAD_INSTALLER_SCRIPT),
            "--region",
            "us-east-1",
            "--bucket",
            "example-bucket",
            "--prefix",
            "crystal-lattice-cli",
            "--base-url",
            base_url,
            "--distribution-id",
            "EXAMPLE",
            "--dry-run",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "s3 cp" in result.stdout
    assert "install.sh" in result.stdout
    assert "install.ps1" in result.stdout
    assert "cloudfront create-invalidation" in result.stdout


def test_release_archive_list_contains_all_six_native_targets() -> None:
    result = subprocess.run(
        [
            "bash",
            "-c",
            f'source "{COMMON_SCRIPT}"; archive_names_for_version 9.8.7',
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "crystal-lattice-python-runtime-v9.8.7-darwin-amd64.tar.gz",
        "crystal-lattice-python-runtime-v9.8.7-darwin-arm64.tar.gz",
        "crystal-lattice-python-runtime-v9.8.7-linux-amd64.tar.gz",
        "crystal-lattice-python-runtime-v9.8.7-linux-arm64.tar.gz",
        "crystal-lattice-python-runtime-v9.8.7-windows-amd64.zip",
        "crystal-lattice-python-runtime-v9.8.7-windows-arm64.zip",
    ]


def test_publish_assets_dry_run_requires_and_uploads_the_archives_and_installers(
    tmp_path: Path,
) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    archive_names = _archive_names("9.8.7")
    for name in archive_names:
        (assets / name).touch()
    # Without its installer a version is not published.
    short = _publish_dry_run(assets, "9.8.7")
    assert short.returncode == 1, short.stdout
    assert "Missing release asset" in short.stderr and "setup.exe" in short.stderr
    for name in _installer_names("9.8.7"):
        (assets / name).touch()
    archive_names += _installer_names("9.8.7")

    result = subprocess.run(
        [
            "bash",
            str(PUBLISH_ASSETS_SCRIPT),
            "--assets-dir",
            str(assets),
            "--version",
            "9.8.7",
            "--region",
            "us-east-1",
            "--bucket",
            "example-bucket",
            "--prefix",
            "crystal-lattice-cli",
            "--base-url",
            "https://downloads.example.test/crystal-lattice-cli",
            "--distribution-id",
            "EXAMPLE",
            "--dry-run",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    for name in archive_names:
        assert name in result.stdout
    assert "install.sh" in result.stdout
    assert "install.ps1" in result.stdout


def test_publishing_without_making_current_leaves_latest_alone(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    for name in [*_archive_names("9.8.7"), *_installer_names("9.8.7")]:
        (assets / name).touch()

    result = _publish_dry_run(assets, "9.8.7", "--keep-current")

    assert result.returncode == 0, result.stderr
    assert "without making it current" in result.stdout
    uploads = [line for line in result.stdout.splitlines() if " s3 cp " in line]
    assert not any("latest.txt" in line for line in uploads)
    assert "--latest-version" not in result.stdout
    # The archives, the setup.exe installers and both script installers
    # still go out.
    assert sum("crystal-lattice-python-runtime" in line for line in uploads) == 6
    assert sum("-setup.exe " in line for line in uploads) == 2
    assert any("crystal-lattice-cli/install.sh " in line for line in uploads)
    assert any("crystal-lattice-cli/install.ps1 " in line for line in uploads)
    # Six archives, two setup.exe installers, two script installers.
    assert len(uploads) == 10


def test_making_a_published_version_current_uploads_no_archive(tmp_path: Path) -> None:
    result = _publish_dry_run(tmp_path / "no-such-directory", "9.8.7", "--current-only")

    assert result.returncode == 0, result.stderr
    assert "Made Crystal Lattice CLI 9.8.7 current" in result.stdout
    # The six archives are checked for, not uploaded.
    assert result.stdout.count("s3api head-object") == 6
    uploads = [line for line in result.stdout.splitlines() if " s3 cp " in line]
    assert not any("crystal-lattice-python-runtime" in line for line in uploads)
    # Written by the installers' upload and by the publisher itself.
    assert sum("latest.txt" in line for line in uploads) == 2


def _archive_names(version: str) -> list[str]:
    return [
        f"crystal-lattice-python-runtime-v{version}-darwin-amd64.tar.gz",
        f"crystal-lattice-python-runtime-v{version}-darwin-arm64.tar.gz",
        f"crystal-lattice-python-runtime-v{version}-linux-amd64.tar.gz",
        f"crystal-lattice-python-runtime-v{version}-linux-arm64.tar.gz",
        f"crystal-lattice-python-runtime-v{version}-windows-amd64.zip",
        f"crystal-lattice-python-runtime-v{version}-windows-arm64.zip",
    ]


def _installer_names(version: str) -> list[str]:
    """The tool's Windows installers, built with its archives from 0.2.8 (as
    the first ones were named, in 0.2.5: x64 for the amd64 target)."""

    return [
        f"crystal-lattice-cli-v{version}-windows-arm64-setup.exe",
        f"crystal-lattice-cli-v{version}-windows-x64-setup.exe",
    ]


def test_the_publication_names_the_archives_and_the_windows_installers() -> None:
    """Both the one-line PowerShell installer and the setup.exe are offered,
    and both made when the tool is released (the user, 2026-12-29): the
    publication puts the six archives and the two installers; `latest.txt`
    names the archives only."""

    def names(function: str) -> list[str]:
        result = subprocess.run(
            ["bash", "-c", f'source "{COMMON_SCRIPT}"; {function} 9.8.7'],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout.splitlines()

    assert names("installer_names_for_version") == _installer_names("9.8.7")
    assert names("release_names_for_version") == [
        *_archive_names("9.8.7"),
        *_installer_names("9.8.7"),
    ]


def _publish_dry_run(
    assets: Path, version: str, *options: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "bash",
            str(PUBLISH_ASSETS_SCRIPT),
            "--assets-dir",
            str(assets),
            "--version",
            version,
            "--region",
            "us-east-1",
            "--bucket",
            "example-bucket",
            "--prefix",
            "crystal-lattice-cli",
            "--base-url",
            "https://downloads.example.test/crystal-lattice-cli",
            "--distribution-id",
            "EXAMPLE",
            "--dry-run",
            *options,
        ],
        text=True,
        capture_output=True,
        check=False,
    )


def test_release_script_install_line_avoids_plugin_packages(tmp_path: Path) -> None:
    env = _release_env(tmp_path)

    result = subprocess.run(
        [
            "bash",
            str(RELEASE_SCRIPT),
            "--profile",
            "test",
            "--version",
            "9.8.7",
            "--dry-run",
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    install_lines = [
        line for line in result.stdout.splitlines() if "pip install" in line
    ]
    assert install_lines == [
        "DRY RUN: python -m pip install -e core/python\\[dev\\] "
        "-e application/python\\[dev\\]"
    ]
    assert (
        "DRY RUN: pytest application/python/tests/test_anthropic_auth_terminal_lifecycle.py "
        "-q -m integration" in result.stdout
    )


def test_release_workflows_install_only_core_and_application() -> None:
    release_workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    build_workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")
    public_ci_workflow = PUBLIC_CI_WORKFLOW.read_text(encoding="utf-8")

    for workflow in (release_workflow, build_workflow, public_ci_workflow):
        assert '-e "plugins/openai_responses[dev]"' not in workflow
        assert "plugins/tool-compat-shared" not in workflow
        assert "plugins/mcp-shared" not in workflow
        assert "plugins/web-fetch-shared" not in workflow

    # The repository's tests run on a push (the public CI), not in a build
    # or a release (the user, 2026-12-29): the three runs the build's test
    # job once made are the public CI's.
    assert (
        "pytest application/python/tests/test_anthropic_auth_terminal_lifecycle.py "
        "-q -m integration" in public_ci_workflow
    )
    for workflow in (release_workflow, build_workflow):
        assert "pytest" not in workflow

    # Test setup installs no plugin package or SDK. Local auth integration
    # resolves the real plugin and its dependencies through the normal loader.
    assert "openai" not in release_workflow
    assert "openai" not in build_workflow
    assert "core/python[dev]" not in build_workflow
    assert (
        "python -m pip install \\\n"
        '            -e "core/python[dev]" \\\n'
        '            -e "application/python[dev]"\n' in public_ci_workflow
    )


def test_release_oidc_configuration_restricts_environment_to_release_tags() -> None:
    template = OIDC_TEMPLATE.read_text(encoding="utf-8")
    configure_script = CONFIGURE_GITHUB_SCRIPT.read_text(encoding="utf-8")

    assert "environment:${GitHubEnvironment}" in template
    assert 'GITHUB_ENVIRONMENT="cli-release"' in configure_script
    assert 'GITHUB_TAG_PATTERN="crystal-lattice-cli-v*"' in configure_script
    assert '"tag|$GITHUB_TAG_PATTERN"' in configure_script
    # A tag that already exists is released by hand from the command's
    # branch, which the release environment admits too, and nothing else.
    assert 'GITHUB_BRANCH="main"' in configure_script
    assert '"branch|$GITHUB_BRANCH"' in configure_script
    assert 'for policy in "tag|$GITHUB_TAG_PATTERN" "branch|$GITHUB_BRANCH"' in (
        configure_script
    )


def _write_bump_repo(tmp_path: Path, version: str = "9.8.7") -> Path:
    repo = tmp_path / "bump-repo"
    pyproject = repo / "application" / "python" / "pyproject.toml"
    pyproject.parent.mkdir(parents=True)
    # The release is declared once, as the pair in [tool.crystal-lattice];
    # [project] version is the Python spelling generated from it (a first
    # build spells the same X.Y.Z).
    pyproject.write_text(
        f'[project]\nname = "crystal-lattice-cli"\nversion = "{version}"\n'
        f'[project.scripts]\ncrystal-lattice = "agent_terminal_app.__main__:main"\n\n'
        f'[tool.crystal-lattice]\nversion = "{version}"\nbuild = 1\n',
        encoding="utf-8",
    )
    # The core status line deliberately shares the CLI version string so the
    # agent-core line guard is exercised on every bump.
    (repo / "README.md").write_text(
        f"- Core package: `agent-core` {version}\n"
        f"- Terminal CLI package: `crystal-lattice-cli` {version} "
        "(`crystal-lattice` command)\n",
        encoding="utf-8",
    )
    app_readme = repo / "application" / "python" / "README.md"
    app_readme.write_text(
        f"curl -fsSL https://example.invalid/install.sh | VERSION={version} bash\n"
        f"crystal-lattice-python-runtime-v{version}-darwin-arm64.tar.gz\n"
        f"crystal-lattice-python-runtime-v{version}0-linux-amd64.tar.gz\n"
        f"v1{version}-unrelated.tar.gz\n",
        encoding="utf-8",
    )
    installation_docs = repo / "application" / "python" / "docs"
    installation_docs.mkdir(parents=True)
    (installation_docs / "installation-macos-linux.md").write_text(
        f"VERSION={version} bash\n",
        encoding="utf-8",
    )
    (installation_docs / "installation-windows.md").write_text(
        f'$env:VERSION = "{version}"\n',
        encoding="utf-8",
    )
    (installation_docs / "installation-manual.md").write_text(
        f"runtime-v{version}-linux-amd64\n",
        encoding="utf-8",
    )
    deploy_readme = repo / "deploy" / "aws-cli-downloads" / "README.md"
    deploy_readme.parent.mkdir(parents=True, exist_ok=True)
    deploy_readme.write_text(
        f"deploy/aws-cli-downloads/release.sh --version {version}\n",
        encoding="utf-8",
    )
    return repo


def _run_bump_script(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BUMP_SCRIPT), "--repo-root", str(repo), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_bump_script_updates_pyproject_and_doc_references(tmp_path: Path) -> None:
    repo = _write_bump_repo(tmp_path)

    result = _run_bump_script(repo)

    assert result.returncode == 0, result.stderr
    assert "9.8.7 -> 9.8.8" in result.stdout
    pyproject = (repo / "application" / "python" / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert 'version = "9.8.8"' in pyproject
    # The Python spelling follows the pair: a first build spells X.Y.Z.
    assert 'version = "9.8.8"\n[project.scripts]' in pyproject
    assert "build = 1" in pyproject

    root_readme = (repo / "README.md").read_text(encoding="utf-8")
    assert "- Terminal CLI package: `crystal-lattice-cli` 9.8.8" in root_readme
    # The independent agent-core version line is never rewritten.
    assert "- Core package: `agent-core` 9.8.7" in root_readme

    app_readme = (repo / "application" / "python" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "VERSION=9.8.8 bash" in app_readme
    assert "crystal-lattice-python-runtime-v9.8.8-darwin-arm64.tar.gz" in app_readme
    # Digit-guarded neighbors stay untouched.
    assert "crystal-lattice-python-runtime-v9.8.70-linux-amd64.tar.gz" in app_readme
    assert "v19.8.7-unrelated.tar.gz" in app_readme

    macos_linux = (
        repo / "application" / "python" / "docs" / "installation-macos-linux.md"
    ).read_text(encoding="utf-8")
    assert "VERSION=9.8.8 bash" in macos_linux

    windows = (
        repo / "application" / "python" / "docs" / "installation-windows.md"
    ).read_text(encoding="utf-8")
    assert '$env:VERSION = "9.8.8"' in windows

    manual = (
        repo / "application" / "python" / "docs" / "installation-manual.md"
    ).read_text(encoding="utf-8")
    assert "runtime-v9.8.8-linux-amd64" in manual

    deploy_readme = (repo / "deploy" / "aws-cli-downloads" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "--version 9.8.8" in deploy_readme


def test_bump_script_supports_minor_and_major_segments(tmp_path: Path) -> None:
    repo = _write_bump_repo(tmp_path)

    minor = _run_bump_script(repo, "--bump", "minor")
    assert minor.returncode == 0, minor.stderr
    assert "9.8.7 -> 9.9.0" in minor.stdout

    major = _run_bump_script(repo, "--bump", "major")
    assert major.returncode == 0, major.stderr
    assert "9.9.0 -> 10.0.0" in major.stdout
    pyproject = (repo / "application" / "python" / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert 'version = "10.0.0"' in pyproject


def test_a_build_bump_raises_the_build_and_leaves_the_version_and_the_docs_alone(
    tmp_path: Path,
) -> None:
    """``--bump build``: 9.8.7 -> 9.8.7-2 -> 9.8.7-3; the documentation, which
    names versions without their builds, is not touched (RBC-128). The pair
    keeps its version and its build rises; Python's spelling follows
    (RBC-134)."""

    repo = _write_bump_repo(tmp_path)
    before = (repo / "README.md").read_text(encoding="utf-8")

    second = _run_bump_script(repo, "--bump", "build")
    assert second.returncode == 0, second.stderr
    assert "9.8.7 -> 9.8.7-2 (Python 9.8.7.post2)" in second.stdout
    assert "README.md" not in second.stdout

    third = _run_bump_script(repo, "--bump", "build")
    assert third.returncode == 0, third.stderr
    assert "9.8.7-2 -> 9.8.7-3" in third.stdout

    pyproject = (repo / "application" / "python" / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert '[tool.crystal-lattice]\nversion = "9.8.7"\nbuild = 3' in pyproject
    assert (
        '[project]\nname = "crystal-lattice-cli"\nversion = "9.8.7.post3"' in pyproject
    )
    assert "9.8.7-3" not in pyproject
    assert (repo / "README.md").read_text(encoding="utf-8") == before


def test_a_version_bump_drops_the_build_and_names_the_documented_version(
    tmp_path: Path,
) -> None:
    """From 9.8.7 build 3 a version bump makes 9.8.8 build 1, and the
    documentation's 9.8.7 — not 9.8.7-3 — is what it replaces; a build
    written after a version in a document keeps its version."""

    repo = _write_bump_repo(tmp_path)
    pyproject = repo / "application" / "python" / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text(encoding="utf-8")
        .replace("build = 1", "build = 3")
        .replace(
            '[project]\nname = "crystal-lattice-cli"\nversion = "9.8.7"',
            '[project]\nname = "crystal-lattice-cli"\nversion = "9.8.7.post3"',
        ),
        encoding="utf-8",
    )
    manual = repo / "application" / "python" / "docs" / "installation-manual.md"
    manual.write_text(
        manual.read_text(encoding="utf-8")
        + "\nAn older build: runtime-v9.8.7-2-linux-amd64.tar.gz\n",
        encoding="utf-8",
    )

    result = _run_bump_script(repo)

    assert result.returncode == 0, result.stderr
    assert "9.8.7-3 -> 9.8.8" in result.stdout
    text = pyproject.read_text(encoding="utf-8")
    assert 'version = "9.8.8"\nbuild = 1' in text
    assert 'version = "9.8.8"\n[project.scripts]' in text
    assert "crystal-lattice-python-runtime-v9.8.8-darwin-arm64.tar.gz" in (
        repo / "application" / "python" / "README.md"
    ).read_text(encoding="utf-8")
    text = manual.read_text(encoding="utf-8")
    assert "runtime-v9.8.8-linux-amd64" in text
    assert "runtime-v9.8.7-2-linux-amd64.tar.gz" in text


def test_bump_script_rejects_a_pyproject_without_a_declared_release(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "empty-repo"
    pyproject = repo / "application" / "python" / "pyproject.toml"
    pyproject.parent.mkdir(parents=True)
    pyproject.write_text('[project]\nname = "crystal-lattice-cli"\n', encoding="utf-8")

    result = _run_bump_script(repo)

    assert result.returncode != 0
    assert "declares no release" in result.stderr


def test_root_package_json_exposes_the_release_commands_of_both_products() -> None:
    """One family per product at the root: three steps and a switch, each one
    command of the product's release command, and a task for each step. The
    scripts of the superseded path are gone."""
    scripts = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))["scripts"]
    commands = {
        "cli": "application/python/scripts/release_cli.py",
        "manage": "desktop/crystal-lattice-manage/scripts/release.py",
    }
    steps = {"plan": "plan", "build": "run", "publish": "release", "current": "current"}
    for product, command in commands.items():
        for step, verb in steps.items():
            name = f"{product}:release:{step}"
            assert scripts[name] == (
                f"python scripts/repo_run.py python {command} {verb}"
            ), name
    assert (
        scripts["cli:release:version"]
        == "python application/python/scripts/bump_version.py"
    )
    # A product declares its version in one place and bumps it with one
    # script (D-73-3).
    assert (
        scripts["manage:release:version"]
        == "python desktop/crystal-lattice-manage/scripts/bump_version.py"
    )
    assert scripts["desktop:release:version"] == (
        "python desktop/crystal-lattice-control-desktop-rn/scripts/bump_version.py"
    )
    for gone in (
        "release:cli",
        "release:cli:plan",
        "release:cli:gate",
        "release:cli:publish",
        "release:cli:smoke",
        "release:cli:version:bump-patch",
    ):
        assert gone not in scripts, gone

    tasks = {
        task["label"]: task
        for task in json.loads(TASKS_JSON.read_text(encoding="utf-8"))["tasks"]
    }
    assert tasks["Release: Manage: Bump Patch Version"]["script"] == (
        "manage:release:version"
    )
    assert tasks["Release: Desktop: Bump Patch Version"]["script"] == (
        "desktop:release:version"
    )
    for product, title in (("cli", "CLI"), ("manage", "Manage")):
        for step, name in (
            ("plan", "Plan"),
            ("build", "Build"),
            ("publish", "Publish"),
        ):
            task = tasks[f"Release: {title}: {name}"]
            assert (
                task["type"] == "npm" and task["script"] == f"{product}:release:{step}"
            )


#: A made-up AWS CLI for the publisher: objects exist when a file says so and
#: hold the bytes a test stored, and every send is logged.
FAKE_AWS = """#!/usr/bin/env bash
set -uo pipefail
args=("$@")
command=""
for arg in "${args[@]}"; do
  case "$arg" in head-object|cp|create-invalidation) command="$arg" ;;
  esac
done
case "$command" in
  head-object)
    object=""
    for ((i = 0; i < ${#args[@]}; i++)); do
      [ "${args[$i]}" = "--key" ] && object="${args[$((i + 1))]}"
    done
    if grep -qxF "$object" "$FAKE_EXISTING" 2>/dev/null; then
      case " ${args[*]} " in
        *" --query ContentLength "*)
          [ -f "$FAKE_STORE/$object" ] && printf '%s\\n' "$(wc -c <"$FAKE_STORE/$object" | tr -d '[:space:]')"
          ;;
      esac
      exit 0
    fi
    echo "An error occurred (404) when calling the HeadObject operation: Not Found" >&2
    exit 254
    ;;
  cp)
    destination=""
    for arg in "${args[@]}"; do case "$arg" in s3://*) destination="$arg" ;; esac; done
    if [ "${args[$((${#args[@]} - 1))]}" = "-" ]; then
      echo "fetch ${destination#s3://example-bucket/}" >>"$FAKE_LOG"
      cat "$FAKE_STORE/${destination#s3://example-bucket/}" 2>/dev/null
      exit 0
    fi
    echo "cp ${destination#s3://example-bucket/}" >>"$FAKE_LOG"
    exit 0
    ;;
  create-invalidation)
    echo "invalidation $*" >>"$FAKE_LOG"
    ;;
  *)
    echo "the made-up aws does not know: $*" >&2
    exit 1
    ;;
esac
"""


def test_the_publisher_repeats_a_publication_and_refuses_other_bytes(
    tmp_path: Path,
) -> None:
    """A version is immutable: an archive that is published with the same
    bytes is left as it is, so a publication that stopped can be repeated;
    one published with other bytes stops the publication."""

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    aws = fake_bin / "aws"
    aws.write_text(FAKE_AWS, encoding="utf-8")
    aws.chmod(0o755)
    log = tmp_path / "aws.log"
    existing = tmp_path / "existing"
    store = tmp_path / "store"
    assets = tmp_path / "assets"
    assets.mkdir()
    names = [*_archive_names("9.8.7"), *_installer_names("9.8.7")]
    for index, name in enumerate(names):
        (assets / name).write_bytes(f"archive {index}\n".encode())
    first = f"crystal-lattice-cli/{names[0]}"
    stored = store / first
    stored.parent.mkdir(parents=True)
    stored.write_bytes((assets / names[0]).read_bytes())
    existing.write_text(first + "\n", encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "USERPROFILE": str(tmp_path / "home"),
        "AWS_REGION": "us-east-1",
        "AWS_PAGER": "",
        "ALLOW_AWS_DEPLOY": "1",
        "FAKE_LOG": str(log),
        "FAKE_EXISTING": str(existing),
        "FAKE_STORE": str(store),
    }

    def publish() -> subprocess.CompletedProcess[str]:
        log.write_text("", encoding="utf-8")
        return subprocess.run(
            [
                "bash",
                str(PUBLISH_ASSETS_SCRIPT),
                "--assets-dir",
                str(assets),
                "--version",
                "9.8.7",
                "--region",
                "us-east-1",
                "--bucket",
                "example-bucket",
                "--prefix",
                "crystal-lattice-cli",
                "--base-url",
                "https://downloads.example.test/crystal-lattice-cli",
                "--distribution-id",
                "EXAMPLE",
                "--skip-installer",
            ],
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )

    repeated = publish()
    assert repeated.returncode == 0, repeated.stderr + repeated.stdout
    lines = log.read_text(encoding="utf-8").splitlines()
    assert f"fetch {first}" in lines, lines
    assert f"cp {first}" not in lines, lines
    assert f"cp crystal-lattice-cli/{names[1]}" in lines, lines
    assert "cp crystal-lattice-cli/latest.txt" in lines, lines

    stored.write_bytes(b"other bytes than the release holds\n")
    refused = publish()
    assert refused.returncode == 1
    assert "Refusing to overwrite a published object" in refused.stderr
    assert "published with other bytes" in refused.stderr
    assert "cp " not in log.read_text(encoding="utf-8")


WEBSITE_RELEASE_SCRIPT = (
    ROOT / "deploy" / "aws-cli-downloads" / "publish-website-release.sh"
)


def test_the_website_s_release_document_is_published_to_the_domain(
    tmp_path: Path,
) -> None:
    """The website names what the download domain serves: the release
    publishes its document there, and the website's build fetches it. Nothing
    goes to the repository, whose main branch takes changes through a pull
    request with an approval (Q-74-1: the user chose the domain, 2026-12-28)."""

    import http.server
    import threading

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    aws = fake_bin / "aws"
    aws.write_text(FAKE_AWS, encoding="utf-8")
    aws.chmod(0o755)
    log = tmp_path / "aws.log"
    document = tmp_path / "cli.yaml"
    document.write_text(
        'product: "Crystal Lattice CLI"\nversion: "9.8.7"\n', encoding="utf-8"
    )
    env = {
        **os.environ,
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "USERPROFILE": str(tmp_path / "home"),
        "AWS_REGION": "us-east-1",
        "AWS_PAGER": "",
        "FAKE_LOG": str(log),
        "FAKE_EXISTING": str(tmp_path / "none"),
        "FAKE_STORE": str(tmp_path / "store"),
    }

    def publish(
        base_url: str, allowed: bool = True
    ) -> subprocess.CompletedProcess[str]:
        log.write_text("", encoding="utf-8")
        return subprocess.run(
            [
                "bash",
                str(WEBSITE_RELEASE_SCRIPT),
                "--bucket",
                "example-bucket",
                "--distribution-id",
                "DISTEXAMPLE",
                "--base-url",
                base_url,
                str(document),
            ],
            env={**env, **({"ALLOW_AWS_DEPLOY": "1"} if allowed else {})},
            text=True,
            capture_output=True,
            timeout=120,
        )

    refused = publish("https://download.example/crystal-lattice-cli", allowed=False)
    assert refused.returncode == 2, "publishing is gated like every deployment"
    assert log.read_text() == "", "nothing was sent"

    # Nothing answers at this port: the domain served nothing before.
    first = publish("http://127.0.0.1:9/crystal-lattice-cli")
    assert first.returncode == 0, first.stderr
    assert first.stdout.strip().splitlines()[-1] == "changed"
    sent = log.read_text().splitlines()
    assert "cp crystal-lattice-cli/website-release.yaml" in sent, sent
    assert any(
        line.startswith("invalidation ")
        and "/crystal-lattice-cli/website-release.yaml" in line
        for line in sent
    ), sent

    # A domain that already serves these bytes: "same", and still published.
    served: dict[str, bytes] = {}

    class Domain(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802  # the name is http.server's
            body = served[self.path]
            self.send_response(200)
            self.send_header("Content-Type", "text/yaml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Domain)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        served["/crystal-lattice-cli/website-release.yaml"] = document.read_bytes()
        again = publish(f"http://127.0.0.1:{server.server_port}/crystal-lattice-cli")
    finally:
        server.shutdown()
    assert again.returncode == 0, again.stderr
    assert again.stdout.strip().splitlines()[-1] == "same"


def test_the_desktop_workflow_takes_its_version_from_the_lane_and_publishes_the_website_s_document() -> (
    None
):
    """The desktop release workflow named 0.9.0 four times (the staged
    files' names, the publication, the smoke), so the version the lane
    declared once was repeated — and wrong from the day the desktop app took
    the other products' number. It reads the lane's version and the verified
    candidate's now, publishes the website's document with the download, and
    starts the website's deployment when it changed (2026-12-29)."""

    workflow = (ROOT / ".github" / "workflows" / "desktop-release.yml").read_text()
    assert "0.9.0" not in workflow
    assert (
        "DEFAULT_MARKETING_VERSION" in workflow
    )  # the one place, read where the candidate is staged
    assert "release-candidate/release-metadata.json" in workflow
    assert workflow.count("${{ steps.candidate.outputs.version }}") == 2
    publish = workflow[workflow.index("\n  publish:\n") :]
    job = publish[: publish.index("\n  ", publish.index("steps:"))]
    assert "actions: write" in job
    assert "if: steps.publish.outputs.website_changed == 'true'" in workflow
    assert "gh workflow run deploy-static-sites.yml --ref main" in workflow
    # The verdict is read from the publisher's own line.
    assert "s/^The website's desktop document: //p" in workflow


# --- What a workflow's steps may name ------------------------------------------------

MANAGE_RELEASE_WORKFLOW = (
    ROOT / ".github" / "workflows" / "release-crystal-lattice-manage.yml"
)
MANAGE_BUILD_WORKFLOW = (
    ROOT / ".github" / "workflows" / "build-crystal-lattice-manage.yml"
)
RELEASE_WORKFLOWS = (
    RELEASE_WORKFLOW,
    BUILD_WORKFLOW,
    MANAGE_RELEASE_WORKFLOW,
    MANAGE_BUILD_WORKFLOW,
)
#: What the runner and the actions set for a step, beyond the workflow's
#: own `env`: families by prefix, and names whole.
RUNNER_FAMILIES = ("GITHUB_", "RUNNER_", "AWS_", "ACTIONS_")
RUNNER_NAMES = frozenset(
    (
        "ImageOS",
        "ImageVersion",
        "pythonLocation",
        "Python_ROOT_DIR",
        "Python2_ROOT_DIR",
        "Python3_ROOT_DIR",
        "PKG_CONFIG_PATH",
        "LD_LIBRARY_PATH",
        "AGENT_TOOLSDIRECTORY",
        "DEBIAN_FRONTEND",
        "CI",
        "PATH",
        "HOME",
        "PWD",
        "SHELL",
        "USER",
        "TEMP",
        "TMP",
        "BASH_SOURCE",
        "BASH_VERSION",
        "FUNCNAME",
        "LINENO",
        "RANDOM",
        "UID",
        "PPID",
        "SECONDS",
        "IFS",
        "OPTIND",
        "OPTARG",
    )
)
VARIABLE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")


def _variables_nothing_sets(workflow: Path) -> list[str]:
    """For each step that runs a shell script, the variables it names that
    nothing sets: not the step, its job, the workflow, the runner or an
    action, and not the script itself. A step on a Windows runner without
    `shell` is PowerShell's, where `$name` is PowerShell's own."""

    import yaml

    document = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    whole = set((document.get("env") or {}).keys())
    findings: list[str] = []
    for job_name, job in document.get("jobs", {}).items():
        job_env = whole | set((job.get("env") or {}).keys())
        on_windows = "windows" in str(job.get("runs-on", ""))
        for step in job.get("steps", []):
            run = step.get("run")
            if not run:
                continue
            shell = step.get("shell") or ("pwsh" if on_windows else "bash")
            if any(part in shell for part in ("pwsh", "powershell", "cmd")):
                continue
            text = re.sub(r"\$\{\{.*?\}\}", "", run, flags=re.S)
            script_sets = set(
                re.findall(
                    r"^\s*(?:export\s+|local\s+|readonly\s+)?([A-Za-z_][A-Za-z0-9_]*)=",
                    text,
                    flags=re.M,
                )
            )
            script_sets |= set(
                re.findall(r"\b(?:for|read)\s+([A-Za-z_][A-Za-z0-9_]*)\b", text)
            )
            given = job_env | set((step.get("env") or {}).keys()) | script_sets
            for named in sorted(
                {(m.group(1) or m.group(2)) for m in VARIABLE.finditer(text)}
            ):
                if named in given or named in RUNNER_NAMES:
                    continue
                if named.startswith(RUNNER_FAMILIES):
                    continue
                findings.append(f"{job_name} / {step.get('name', '?')}: ${named}")
    return findings


def test_a_workflow_step_names_no_variable_that_nothing_sets() -> None:
    """Both release workflows passed the website's publisher a
    ``$cli_BASE_URL`` and a ``$manage_BASE_URL`` that nothing sets: the
    publisher saw no base URL and no file, and stopped (2026-12-29, run
    52691481960, after two releases had already published everything else).
    A variable a step names is set by the step, its job, the workflow, the
    runner or an action, or the step does not run as written."""

    for workflow in RELEASE_WORKFLOWS:
        assert _variables_nothing_sets(workflow) == [], workflow.name
