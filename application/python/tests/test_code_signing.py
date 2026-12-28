"""Signing the code a product ships on macOS (`scripts/code_signing.py`).

Apple's notarization service refuses a bundle for one unsigned library in
it, and unpacks an archive the bundle carries to look inside: on
2026-12-28, three Tcl libraries in the tool's amd64 runtime archive refused
Crystal Lattice Manage's application with the tool. So the code inside such
archives is signed before they are made, and only what is not signed for
distribution already.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import code_signing  # type: ignore[import-not-found]  # noqa: E402

THIN_64 = bytes((0xCF, 0xFA, 0xED, 0xFE))
UNIVERSAL = bytes((0xCA, 0xFE, 0xBA, 0xBF))

#: A made-up `codesign`: asked to describe a file, it says the files named
#: in $UNSIGNED are not signed and every other one is signed for
#: distribution; asked to sign, it records the command.
FAKE_CODESIGN = """#!/usr/bin/env bash
set -uo pipefail
describing=false
for arg in "$@"; do [ "$arg" = "-dv" ] && describing=true; done
if $describing; then
  file="${!#}"
  if grep -qxF "$file" "$UNSIGNED" 2>/dev/null; then
    echo "code object is not signed at all" >&2
    exit 1
  fi
  echo "Authority=Developer ID Application: Example (TEAM)" >&2
  echo "Timestamp=28 Dec 2026 at 18:00:00" >&2
  exit 0
fi
echo "$*" >>"$SIGNED"
echo "home: $HOME" >>"$SIGNED"
exit 0
"""


@pytest.fixture
def fake_codesign(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "codesign"
    tool.write_text(FAKE_CODESIGN, encoding="utf-8")
    tool.chmod(0o755)
    signed = tmp_path / "signed.log"
    unsigned = tmp_path / "unsigned"
    unsigned.write_text("", encoding="utf-8")
    monkeypatch.setenv("UNSIGNED", str(unsigned))
    monkeypatch.setenv("SIGNED", str(signed))
    return {"signed": signed, "unsigned": unsigned, "tool": tool}


def write(path: Path, magic: bytes, *, executable: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(magic + b"\0" * 60)
    path.chmod(0o755 if executable else 0o644)
    return path


def runtime(tmp_path: Path) -> Path:
    """A package that looks like the tool's: an interpreter, a library that
    comes unsigned, a C extension that comes signed, and files that are not
    code at all."""
    package = tmp_path / "package"
    write(package / "python/bin/python3.11", UNIVERSAL, executable=True)
    write(package / "python/lib/libtcl9.0.1.dylib", THIN_64)
    write(package / "python/lib/lib-dynload/_ssl.cpython-311-darwin.so", UNIVERSAL)
    write(package / "python/lib/libpython3.11.dylib", UNIVERSAL)
    (package / "python/lib/README").write_text("not code\n", encoding="utf-8")
    (package / "plugins/openai").mkdir(parents=True)
    (package / "plugins/openai/pyproject.toml").write_text(
        "[project]\n", encoding="utf-8"
    )
    # A link to code is not code of its own: it is signed where it points.
    (package / "python/bin/python3").symlink_to(package / "python/bin/python3.11")
    return package


def test_code_is_recognized_by_its_bytes_whatever_its_name(tmp_path: Path) -> None:
    package = runtime(tmp_path)
    names = [
        path.relative_to(package).as_posix()
        for path in code_signing.mach_o_files(package)
    ]
    assert names == [
        "python/bin/python3.11",
        "python/lib/lib-dynload/_ssl.cpython-311-darwin.so",
        "python/lib/libpython3.11.dylib",
        "python/lib/libtcl9.0.1.dylib",
    ]
    assert not code_signing.is_mach_o(package / "python/bin/python3")
    assert not code_signing.is_mach_o(package / "python/lib/README")


def test_a_mach_o_file_on_a_non_mac_platform_is_still_recognized(
    tmp_path: Path,
) -> None:
    # The recognition reads bytes, not the platform: a Linux runner can
    # see what a Mac would sign.
    assert code_signing.is_mach_o(write(tmp_path / "x.dylib", THIN_64))


def test_the_key_is_read_from_the_three_variables_or_is_not_there(
    tmp_path: Path,
) -> None:
    assert code_signing.release_key({}) == {}
    key = tmp_path / "AuthKey_TESTKEY.p8"
    key.write_bytes(b"key")
    environ = {
        "CRYSTAL_APPLE_KEY_ID": " TESTKEY ",
        "CRYSTAL_APPLE_ISSUER_ID": "issuer",
        "CRYSTAL_APPLE_KEY_PATH": str(key),
    }
    assert code_signing.release_key(environ) == {
        "key_id": "TESTKEY",
        "issuer_id": "issuer",
        "key_path": str(key),
    }
    with pytest.raises(
        code_signing.SigningError, match="missing: CRYSTAL_APPLE_ISSUER_ID"
    ):
        code_signing.release_key({"CRYSTAL_APPLE_KEY_ID": "TESTKEY"})
    with pytest.raises(code_signing.SigningError, match="names no file"):
        code_signing.release_key(
            {
                "CRYSTAL_APPLE_KEY_ID": "K",
                "CRYSTAL_APPLE_ISSUER_ID": "I",
                "CRYSTAL_APPLE_KEY_PATH": str(tmp_path / "none.p8"),
            }
        )


def test_no_identity_without_the_key_and_the_named_one_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(code_signing, "developer_id_identity", lambda: "B" * 40)
    assert code_signing.signing_identity({}) is None
    named = {
        "CRYSTAL_APPLE_KEY_ID": "K",
        "CRYSTAL_APPLE_ISSUER_ID": "I",
        "CRYSTAL_APPLE_KEY_PATH": __file__,
    }
    assert (
        code_signing.signing_identity({**named, "APPLE_SIGNING_IDENTITY": "Named"})
        == "Named"
    )
    assert code_signing.signing_identity(named) == "B" * 40
    monkeypatch.setattr(code_signing, "developer_id_identity", lambda: None)
    with pytest.raises(code_signing.SigningError, match="APPLE_SIGNING_IDENTITY"):
        code_signing.signing_identity(named)


@pytest.mark.skipif(sys.platform != "darwin", reason="code is signed on macOS")
def test_what_is_not_signed_for_distribution_is_signed_and_the_rest_is_left(
    tmp_path: Path, fake_codesign: dict[str, Path]
) -> None:
    package = runtime(tmp_path)
    # The interpreter and its libraries come signed by their publisher; the
    # Tcl library does not, as in the tool's amd64 archive.
    fake_codesign["unsigned"].write_text(
        str(package / "python/lib/libtcl9.0.1.dylib") + "\n", encoding="utf-8"
    )
    lines: list[str] = []
    counts = code_signing.sign_runtime_binaries(
        package, "A" * 40, codesign=(str(fake_codesign["tool"]),), log=lines.append
    )
    assert counts == {"signed": 1, "left": 3}
    assert lines == [
        "signed 1 of 4 code files for distribution (3 were signed already)"
    ]
    logged = fake_codesign["signed"].read_text().splitlines()
    command = logged[0]
    # Without a home given, the signing call runs in the process's own home.
    assert logged[1:] == [f"home: {Path.home()}"]
    assert command.startswith("--force --timestamp --sign " + "A" * 40)
    assert "--keychain" not in command
    assert "--options" not in command
    assert command.endswith(str(package / "python/lib/libtcl9.0.1.dylib"))


@pytest.mark.skipif(sys.platform != "darwin", reason="code is signed on macOS")
def test_an_executable_is_signed_with_the_hardened_runtime_and_the_entitlements_an_interpreter_needs(
    tmp_path: Path, fake_codesign: dict[str, Path]
) -> None:
    package = runtime(tmp_path)
    executable = package / "python/bin/python3.11"
    fake_codesign["unsigned"].write_text(str(executable) + "\n", encoding="utf-8")
    code_signing.sign_runtime_binaries(
        package, "A" * 40, codesign=(str(fake_codesign["tool"]),), log=lambda line: None
    )
    words = fake_codesign["signed"].read_text().split()
    assert "--options" in words and words[words.index("--options") + 1] == "runtime"
    assert "--timestamp" in words
    # The entitlements were written for the signing and are gone with it;
    # what they say is the module's own text.
    assert Path(words[words.index("--entitlements") + 1]).name == "runtime.plist"
    for key in (
        "com.apple.security.cs.allow-dyld-environment-variables",
        "com.apple.security.cs.allow-unsigned-executable-memory",
        "com.apple.security.cs.disable-library-validation",
    ):
        assert key in code_signing.EXECUTABLE_ENTITLEMENTS
    assert os.access(executable, os.X_OK)


def test_a_signing_that_fails_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refusing(argv: list[str], **kwargs: object) -> object:
        return type(
            "Refused",
            (),
            {"returncode": 1, "stderr": "a resource was dear\n", "stdout": ""},
        )()

    monkeypatch.setattr(code_signing.subprocess, "run", refusing)
    with pytest.raises(
        code_signing.SigningError,
        match="libx.dylib could not be signed: a resource was dear",
    ):
        code_signing.sign(
            tmp_path / "libx.dylib", "A" * 40, executable=False, codesign=("codesign",)
        )


def test_the_identity_is_read_from_the_keychain_s_listing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listing = (
        "Valid identities for development and distribution\n"
        "  1) " + "B" * 40 + ' "Apple Distribution: Example (TEAM)"\n'
        "  2) " + "C" * 40 + ' "Developer ID Application: Example (TEAM)"\n'
        "  3) " + "D" * 40 + ' "Developer ID Application: Older (TEAM)"\n'
        "     3 valid identities found\n"
    )
    monkeypatch.setattr(code_signing.sys, "platform", "darwin")
    monkeypatch.setattr(
        code_signing.subprocess,
        "run",
        lambda *a, **k: type("Shown", (), {"stdout": listing})(),
    )
    assert code_signing.developer_id_identity() == "C" * 40
    monkeypatch.setattr(
        code_signing.subprocess,
        "run",
        lambda *a, **k: type(
            "Shown", (), {"stdout": '  1) X "Apple Development: Example"\n'}
        )(),
    )
    assert code_signing.developer_id_identity() is None
    monkeypatch.setattr(code_signing.sys, "platform", "linux")
    assert code_signing.developer_id_identity() is None


#: A made-up `xcrun`: `notarytool submit` answers with the JSON named in
#: $ANSWER (and writes its arguments to $CALLS); `notarytool log` prints the
#: issues JSON; `stapler` fails for a file named in $UNSTAPLABLE.
FAKE_XCRUN = """#!/usr/bin/env bash
set -uo pipefail
echo "$*" >>"$CALLS"
case "$1 $2" in
  "notarytool submit") cat "$ANSWER"; exit 0 ;;
  "notarytool log") printf '%s' '{"issues": [{"message": "The binary is not signed.", "path": "App.app/Contents/Resources/cli/x.tar.gz/x/python/lib/libtcl.dylib"}]}'; exit 0 ;;
  "stapler staple") exit 0 ;;
  "stapler validate") exit 0 ;;
esac
exit 1
"""


@pytest.fixture
def fake_xcrun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "xcrun"
    tool.write_text(FAKE_XCRUN, encoding="utf-8")
    tool.chmod(0o755)
    calls = tmp_path / "calls.log"
    answer = tmp_path / "answer.json"
    monkeypatch.setenv("CALLS", str(calls))
    monkeypatch.setenv("ANSWER", str(answer))
    return {"tool": tool, "calls": calls, "answer": answer}


KEY = {
    "key_id": "TESTKEY",
    "issuer_id": "issuer",
    "key_path": "/keys/AuthKey_TESTKEY.p8",
}


def test_an_accepted_submission_is_returned_and_a_refusal_names_the_issues(
    tmp_path: Path, fake_xcrun: dict[str, Path]
) -> None:
    thing = tmp_path / "Crystal Lattice Manage_0.2.6_universal.dmg"
    thing.write_bytes(b"image")
    fake_xcrun["answer"].write_text(
        '{"id": "submission-1", "status": "Accepted"}', encoding="utf-8"
    )
    answer = code_signing.notarize(thing, KEY, xcrun=(str(fake_xcrun["tool"]),))
    assert answer["status"] == "Accepted"
    (submitted,) = fake_xcrun["calls"].read_text().splitlines()
    for part in (
        "notarytool submit",
        "--key /keys/AuthKey_TESTKEY.p8",
        "--key-id TESTKEY",
        "--issuer issuer",
        "--wait",
    ):
        assert part in submitted

    fake_xcrun["calls"].write_text("", encoding="utf-8")
    fake_xcrun["answer"].write_text(
        '{"id": "submission-2", "status": "Invalid"}', encoding="utf-8"
    )
    with pytest.raises(
        code_signing.SigningError,
        match=r"Apple did not notarize .*\.dmg: Invalid — The binary is not signed\. \(….*libtcl\.dylib\)",
    ):
        code_signing.notarize(thing, KEY, xcrun=(str(fake_xcrun["tool"]),))
    # The issues were read from the service's log of the submission.
    assert any(
        "notarytool log submission-2" in line
        for line in fake_xcrun["calls"].read_text().splitlines()
    )


def test_stapling_is_asked_for_and_a_failure_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    thing = tmp_path / "x.app"
    thing.mkdir()
    asked: list[list[str]] = []

    def answering(argv: list[str], **kwargs: object) -> object:
        asked.append(list(argv))
        return type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(code_signing.subprocess, "run", answering)
    code_signing.staple(thing)
    assert asked[-1][-3:] == ["stapler", "staple", str(thing)]
    assert code_signing.is_stapled(thing)
    assert asked[-1][-3:] == ["stapler", "validate", str(thing)]

    def failing(argv: list[str], **kwargs: object) -> object:
        return type(
            "Failed",
            (),
            {
                "returncode": 65,
                "stdout": "",
                "stderr": "The staple and validate action failed! Error 65.",
            },
        )()

    monkeypatch.setattr(code_signing.subprocess, "run", failing)
    with pytest.raises(
        code_signing.SigningError, match="x.app could not be stapled: .*Error 65"
    ):
        code_signing.staple(thing)


@pytest.mark.skipif(sys.platform != "darwin", reason="code is signed on macOS")
def test_a_build_that_isolates_its_home_signs_with_the_user_s_own(
    tmp_path: Path, fake_codesign: dict[str, Path]
) -> None:
    """The tool's build gives the packager a home of its own; under it
    codesign finds no identity, even with the keychain named ("no identity
    found", 2026-12-28). The signing calls get the user's home back."""

    package = runtime(tmp_path)
    library = package / "python/lib/libtcl9.0.1.dylib"
    fake_codesign["unsigned"].write_text(str(library) + "\n", encoding="utf-8")
    code_signing.sign_runtime_binaries(
        package,
        "A" * 40,
        codesign=(str(fake_codesign["tool"]),),
        log=lambda line: None,
        home=tmp_path / "the-user",
    )
    lines = fake_codesign["signed"].read_text().splitlines()
    assert [line for line in lines if line.startswith("home: ")] == [
        f"home: {tmp_path / 'the-user'}"
    ]
    assert not any("--keychain" in line for line in lines)


#: A made-up `xcrun`: `notarytool submit` answers with the JSON named in
#: $ANSWER (and writes its arguments to $CALLS); `notarytool log` prints the
#: issues JSON; `stapler` fails for a file named in $UNSTAPLABLE.
FAKE_XCRUN = """#!/usr/bin/env bash
set -uo pipefail
echo "$*" >>"$CALLS"
case "$1 $2" in
  "notarytool submit") cat "$ANSWER"; exit 0 ;;
  "notarytool log") printf '%s' '{"issues": [{"message": "The binary is not signed.", "path": "App.app/Contents/Resources/cli/x.tar.gz/x/python/lib/libtcl.dylib"}]}'; exit 0 ;;
  "stapler staple") exit 0 ;;
  "stapler validate") exit 0 ;;
esac
exit 1
"""


@pytest.fixture
def fake_xcrun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "xcrun"
    tool.write_text(FAKE_XCRUN, encoding="utf-8")
    tool.chmod(0o755)
    calls = tmp_path / "calls.log"
    answer = tmp_path / "answer.json"
    monkeypatch.setenv("CALLS", str(calls))
    monkeypatch.setenv("ANSWER", str(answer))
    return {"tool": tool, "calls": calls, "answer": answer}


KEY = {
    "key_id": "TESTKEY",
    "issuer_id": "issuer",
    "key_path": "/keys/AuthKey_TESTKEY.p8",
}


def test_an_accepted_submission_is_returned_and_a_refusal_names_the_issues(
    tmp_path: Path, fake_xcrun: dict[str, Path]
) -> None:
    thing = tmp_path / "Crystal Lattice Manage_0.2.6_universal.dmg"
    thing.write_bytes(b"image")
    fake_xcrun["answer"].write_text(
        '{"id": "submission-1", "status": "Accepted"}', encoding="utf-8"
    )
    answer = code_signing.notarize(thing, KEY, xcrun=(str(fake_xcrun["tool"]),))
    assert answer["status"] == "Accepted"
    (submitted,) = fake_xcrun["calls"].read_text().splitlines()
    for part in (
        "notarytool submit",
        "--key /keys/AuthKey_TESTKEY.p8",
        "--key-id TESTKEY",
        "--issuer issuer",
        "--wait",
    ):
        assert part in submitted

    fake_xcrun["calls"].write_text("", encoding="utf-8")
    fake_xcrun["answer"].write_text(
        '{"id": "submission-2", "status": "Invalid"}', encoding="utf-8"
    )
    with pytest.raises(
        code_signing.SigningError,
        match=r"Apple did not notarize .*\.dmg: Invalid — The binary is not signed\. \(….*libtcl\.dylib\)",
    ):
        code_signing.notarize(thing, KEY, xcrun=(str(fake_xcrun["tool"]),))
    # The issues were read from the service's log of the submission.
    assert any(
        "notarytool log submission-2" in line
        for line in fake_xcrun["calls"].read_text().splitlines()
    )


def test_stapling_is_asked_for_and_a_failure_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    thing = tmp_path / "x.app"
    thing.mkdir()
    asked: list[list[str]] = []

    def answering(argv: list[str], **kwargs: object) -> object:
        asked.append(list(argv))
        return type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(code_signing.subprocess, "run", answering)
    code_signing.staple(thing)
    assert asked[-1][-3:] == ["stapler", "staple", str(thing)]
    assert code_signing.is_stapled(thing)
    assert asked[-1][-3:] == ["stapler", "validate", str(thing)]

    def failing(argv: list[str], **kwargs: object) -> object:
        return type(
            "Failed",
            (),
            {
                "returncode": 65,
                "stdout": "",
                "stderr": "The staple and validate action failed! Error 65.",
            },
        )()

    monkeypatch.setattr(code_signing.subprocess, "run", failing)
    with pytest.raises(
        code_signing.SigningError, match="x.app could not be stapled: .*Error 65"
    ):
        code_signing.staple(thing)
