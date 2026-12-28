"""The publisher's planner (`deploy/aws-manage-downloads/plan_release.py`):
what it says of a signature where it cannot check one."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "plan_release", ROOT / "deploy" / "aws-manage-downloads" / "plan_release.py"
)
plan_release = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(plan_release)


def test_elsewhere_the_build_s_statement_stands_in_for_the_mac_s_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The release workflow runs on Linux, where nothing can read a Mac
    image's signature: the index of 0.2.6 declared a notarized image
    "unsigned: not checked, which only a Mac can" (2026-12-28). The
    statement the build wrote into the manifest, on the Mac that made the
    image, is read in its place."""

    image = tmp_path / "Crystal Lattice Manage_0.2.6_universal.dmg"
    image.write_bytes(b"image")
    monkeypatch.setattr(plan_release.platform, "system", lambda: "Linux")
    assert plan_release.signature_of(image, "disk-image") == (
        "unsigned: not checked, which only a Mac can"
    )
    assert plan_release.signature_of(image, "disk-image", None).startswith("unsigned")
    stated = "signed by Developer ID Application: X; Gatekeeper accepts it"
    assert plan_release.signature_of(image, "disk-image", stated) == stated
    assert plan_release.signature_of(image, "disk-image", "not signed") == (
        "unsigned: not signed"
    )
    # On a Mac the file itself is asked, whatever a manifest says.
    monkeypatch.setattr(plan_release.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(plan_release, "macos_signature", lambda path: "signed")
    assert plan_release.signature_of(image, "disk-image", "not signed") == "signed"
    # A Windows installer is read wherever the planner runs.
    monkeypatch.setattr(plan_release, "windows_signature", lambda path: "signed")
    assert plan_release.signature_of(image, "installer") == "signed"


@pytest.mark.skipif(
    sys.platform != "darwin", reason="the statement is written on a Mac"
)
def test_the_manifest_of_a_mac_form_states_each_file_s_signature(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = ROOT / "desktop" / "crystal-lattice-manage" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import build

    target = build.TARGETS["macos"]
    bundle = tmp_path / "bundle"
    application = bundle / "macos" / "Crystal Lattice Manage.app"
    application.mkdir(parents=True)
    image = bundle / "dmg" / "Crystal Lattice Manage_0.2.6_universal.dmg"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"image")
    monkeypatch.setattr(build, "bundle_directory", lambda target: bundle)
    monkeypatch.setattr(build, "RELEASES", tmp_path / "releases")
    monkeypatch.setattr(build, "PACKAGE", tmp_path / "package")
    monkeypatch.setattr(
        build,
        "macos_signature",
        lambda path: (
            "signed; Gatekeeper accepts it" if path.suffix == ".dmg" else "not signed"
        ),
    )
    out = build.collect(target, "app", "0.2.6", [])
    manifest = (out / "manifest.json").read_text()
    import json

    artifacts = {item["kind"]: item for item in json.loads(manifest)["artifacts"]}
    assert artifacts["disk-image"]["signature"] == "signed; Gatekeeper accepts it"
    assert artifacts["application"]["signature"] == "not signed"
