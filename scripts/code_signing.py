"""Signing the code a product ships on macOS, shared by the products.

Three things are needed wherever a macOS bundle or archive is built:

* where the identity comes from: the release's three variables name the
  App Store Connect key both macOS applications notarize with, and the
  keychain holds the "Developer ID Application" identity (locally in the
  login keychain; on a runner through Tauri's or fastlane's own import);
* which files are code: a Mach-O file is recognized by its first bytes,
  whatever its name (a Python runtime keeps its C extensions in `.so`
  files, and Tcl and Tk in `.dylib` files);
* how each file is signed: with a secure timestamp, and with the hardened
  runtime when it is an executable. Apple's notarization service refuses
  a bundle for one unsigned library in it, and it unpacks an archive a
  bundle carries to look inside (found on 2026-12-28: three Tcl libraries
  in the tool's amd64 runtime archive).

This module is imported by the tool's release command and by Crystal
Lattice Manage's build; both send it where they build.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from typing import Any
from pathlib import Path

#: The three variables that name the App Store Connect key. Locally, a file
#: such as `~/.config/crystal-lattice/apple-release.env` exports them.
APPLE_KEY_VARIABLES = (
    "CRYSTAL_APPLE_KEY_ID",
    "CRYSTAL_APPLE_ISSUER_ID",
    "CRYSTAL_APPLE_KEY_PATH",
)

#: The first four bytes of every Mach-O file: 32-bit and 64-bit, thin and
#: universal, in both byte orders.
MACH_O_MAGICS = frozenset(
    bytes(value)
    for value in (
        (0xFE, 0xED, 0xFA, 0xCE),  # thin, 32-bit
        (0xFE, 0xED, 0xFA, 0xCF),  # thin, 64-bit
        (0xCE, 0xFA, 0xED, 0xFE),  # thin, 32-bit, swapped
        (0xCF, 0xFA, 0xED, 0xFE),  # thin, 64-bit, swapped
        (0xCA, 0xFE, 0xBA, 0xBE),  # universal
        (0xBE, 0xBA, 0xFE, 0xCA),  # universal, swapped
        (0xCA, 0xFE, 0xBA, 0xBF),  # universal, 64-bit
    )
)

#: What an executable that is not the application itself may still do under
#: the hardened runtime: the Python runtime loads C extensions and changes
#: its own memory the way interpreters do, and follows `DYLD_*` and
#: `PYTHON*` variables as the command-line tool's users expect.
EXECUTABLE_ENTITLEMENTS = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" \
"http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>com.apple.security.cs.allow-dyld-environment-variables</key>
  <true/>
  <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
  <true/>
  <key>com.apple.security.cs.disable-library-validation</key>
  <true/>
</dict>
</plist>
"""


class SigningError(RuntimeError):
    """Signing was asked for and cannot be done as asked."""


def signing_environment(home: Path | None) -> dict[str, str] | None:
    """The environment for a signing call: the process's own, with the
    user's home in place of an isolated one when ``home`` is given."""

    if home is None:
        return None
    environment = dict(os.environ)
    environment["HOME"] = str(home)
    environment["USERPROFILE"] = str(home)
    return environment


def release_key(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The release's App Store Connect key: its ID, its issuer, and the path
    of its file. Empty when no variable names it (the product is then not
    notarized, and its release says so); a key named by some of the three
    variables only is an error, as is a file that is not there."""

    environ = os.environ if environ is None else environ
    given = {name: environ.get(name, "").strip() for name in APPLE_KEY_VARIABLES}
    if not any(given.values()):
        return {}
    missing = [name for name, value in given.items() if not value]
    if missing:
        raise SigningError(
            "signing needs all three of "
            + ", ".join(APPLE_KEY_VARIABLES)
            + "; missing: "
            + ", ".join(missing)
        )
    key = Path(given["CRYSTAL_APPLE_KEY_PATH"]).expanduser()
    if not key.is_file():
        raise SigningError(f"CRYSTAL_APPLE_KEY_PATH names no file: {key}")
    return {
        "key_id": given["CRYSTAL_APPLE_KEY_ID"],
        "issuer_id": given["CRYSTAL_APPLE_ISSUER_ID"],
        "key_path": str(key),
    }


def developer_id_identity() -> str | None:
    """The SHA-1 of the first "Developer ID Application" identity in the
    keychain, or None when there is none."""

    if sys.platform != "darwin":
        return None
    listed = subprocess.run(
        ["security", "find-identity", "-v", "-p", "codesigning"],
        capture_output=True,
        text=True,
    )
    for line in listed.stdout.splitlines():
        found = re.match(r'\s*\d+\) ([0-9A-F]{40}) "Developer ID Application:', line)
        if found:
            return found.group(1)
    return None


def signing_identity(environ: Mapping[str, str] | None = None) -> str | None:
    """The identity to sign with: `APPLE_SIGNING_IDENTITY` when it is given,
    else the keychain's "Developer ID Application" identity, and only when
    the release's key is named — without the key nothing is signed, and the
    product's release says that it is not notarized."""

    environ = os.environ if environ is None else environ
    if not release_key(environ):
        return None
    named = environ.get("APPLE_SIGNING_IDENTITY", "").strip()
    if named:
        return named
    identity = developer_id_identity()
    if identity is None:
        raise SigningError(
            'the keychain has no "Developer ID Application" identity: install the '
            "certificate, or give APPLE_SIGNING_IDENTITY (and, where the keychain "
            "does not hold the certificate, APPLE_CERTIFICATE and "
            "APPLE_CERTIFICATE_PASSWORD as Tauri reads them)"
        )
    return identity


def is_mach_o(path: Path) -> bool:
    """Whether a file is code, read from its first bytes; links are not
    followed (a framework's or a Python runtime's links point at a file
    that is signed once)."""

    if path.is_symlink() or not path.is_file():
        return False
    with open(path, "rb") as handle:
        return handle.read(4) in MACH_O_MAGICS


def mach_o_files(folder: Path) -> list[Path]:
    """Every Mach-O file under ``folder``, in a stable order."""

    return sorted(path for path in folder.rglob("*") if is_mach_o(path))


def has_distribution_signature(path: Path, *, codesign=("codesign",)) -> bool:
    """Whether ``path`` is already signed for distribution: by a Developer
    ID identity, with a secure timestamp. Apple's notarization wants both,
    and a signature of another kind (ad-hoc, or without a timestamp) does
    not do."""

    shown = subprocess.run(
        [*codesign, "-dv", "--verbose=2", str(path)], capture_output=True, text=True
    )
    text = shown.stderr
    return "Authority=Developer ID Application" in text and "Timestamp=" in text


def sign(
    path: Path,
    identity: str,
    *,
    executable: bool,
    entitlements: Path | None = None,
    home: Path | None = None,
    codesign=("codesign",),
) -> None:
    """Sign one file: with a secure timestamp always, with the hardened
    runtime when it is an executable. ``home`` is the user's own home for a
    process whose home is not it: a build that isolates ``HOME`` finds no
    keychain under it, and `codesign` does not find the identity there even
    with the keychain named."""

    command = [
        *codesign,
        "--force",
        "--timestamp",
        "--sign",
        identity,
    ]
    if executable:
        command.append("--options")
        command.append("runtime")
        if entitlements is not None:
            command.extend(["--entitlements", str(entitlements)])
    command.append(str(path))
    signed = subprocess.run(
        command, capture_output=True, text=True, env=signing_environment(home)
    )
    if signed.returncode != 0:
        raise SigningError(
            f"{path.name} could not be signed: {signed.stderr.strip() or signed.stdout.strip()}"
        )


def sign_runtime_binaries(
    folder: Path,
    identity: str,
    *,
    codesign=("codesign",),
    log: Callable[[str], None] = print,
    home: Path | None = None,
) -> dict[str, int]:
    """Sign the code under ``folder`` that is not yet signed for
    distribution, in place: what a product carries inside a bundle or an
    archive on macOS. Code that is signed properly is left as it is (the
    Python runtime's own binaries come signed by their publisher). An
    executable is signed with the hardened runtime and the entitlements an
    interpreter needs; a library with a timestamp only. Returns how many
    files were signed and how many were left alone."""

    if sys.platform != "darwin":
        raise SigningError("code is signed on macOS; this is not macOS")
    import tempfile

    counts = {"signed": 0, "left": 0}
    files = mach_o_files(folder)
    if not files:
        return counts
    with tempfile.TemporaryDirectory(prefix="crystal-signing-") as temporary:
        entitlements = Path(temporary) / "runtime.plist"
        entitlements.write_text(EXECUTABLE_ENTITLEMENTS, encoding="utf-8")
        for path in files:
            if has_distribution_signature(path, codesign=codesign):
                counts["left"] += 1
                continue
            sign(
                path,
                identity,
                executable=os.access(path, os.X_OK),
                entitlements=entitlements,
                home=home,
                codesign=codesign,
            )
            counts["signed"] += 1
    log(
        f"signed {counts['signed']} of {len(files)} code files for distribution "
        f"({counts['left']} were signed already)"
    )
    return counts


def notarize(
    path: Path,
    key: Mapping[str, str],
    *,
    xcrun=("xcrun",),
    timeout: int = 900,
    attempts: int = 3,
    pause: int = 20,
) -> dict[str, Any]:
    """Give ``path`` to Apple's notarization service and wait for the
    verdict. "Accepted" returns the service's answer; a refusal is an error
    that names the issues the service found, so that it is read where the
    build happens and not in a log elsewhere.

    A submission can stall without the service ever listing it (2026-12-28:
    an upload that held no connection for half an hour); such an attempt —
    no answer within ``timeout`` — is made again, up to ``attempts`` times.
    A verdict is never asked for twice."""

    import json

    last = "no answer"
    for attempt in range(1, attempts + 1):
        try:
            submitted = subprocess.run(
                [
                    *xcrun,
                    "notarytool",
                    "submit",
                    str(path),
                    "--key",
                    key["key_path"],
                    "--key-id",
                    key["key_id"],
                    "--issuer",
                    key["issuer_id"],
                    "--wait",
                    "--output-format",
                    "json",
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            last = f"no answer in {timeout // 60} minutes"
            if attempt < attempts:
                time.sleep(pause)
            continue
        try:
            answer: dict[str, Any] = json.loads(submitted.stdout or "{}")
        except json.JSONDecodeError:
            answer = {}
        status = answer.get("status")
        if submitted.returncode == 0 and status == "Accepted":
            return answer
        if status:
            # The service's own verdict, or a submission it refused: final.
            issues: list[str] = []
            if answer.get("id"):
                issues = notarization_issues(answer["id"], key, xcrun=xcrun)
            detail = "; ".join(issues[:3]) or ""
            raise SigningError(
                f"Apple did not notarize {path.name}: {status}"
                + (f" — {detail}" if detail else "")
            )
        last = (submitted.stderr or submitted.stdout).strip()[-200:] or "no answer"
        if attempt < attempts:
            time.sleep(pause)
    raise SigningError(
        f"Apple did not notarize {path.name}: the submission did not complete "
        f"in {attempts} attempts ({last})"
    )


def notarization_issues(
    submission: str, key: Mapping[str, str], *, xcrun=("xcrun",)
) -> list[str]:
    """What the service found wrong with a submission: its messages, each
    with the file it is about."""

    import json

    log = subprocess.run(
        [
            *xcrun,
            "notarytool",
            "log",
            submission,
            "--key",
            key["key_path"],
            "--key-id",
            key["key_id"],
            "--issuer",
            key["issuer_id"],
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    try:
        answer = json.loads(log.stdout or "{}")
    except json.JSONDecodeError:
        return []
    found = []
    for issue in answer.get("issues", [])[:20]:
        where = str(issue.get("path", ""))
        message = str(issue.get("message", ""))
        found.append(f"{message} (…{where[-60:]})" if where else message)
    return found


def staple(path: Path, *, xcrun=("xcrun",)) -> None:
    """Attach the notarization ticket to ``path``: without it, Gatekeeper
    must ask Apple every time it assesses the file, and says "rejected"
    where it cannot reach Apple."""

    stapled = subprocess.run(
        [*xcrun, "stapler", "staple", str(path)], capture_output=True, text=True
    )
    if stapled.returncode != 0:
        last = (stapled.stderr or stapled.stdout).strip().splitlines()[-1:]
        raise SigningError(
            f"{path.name} could not be stapled: {last[0] if last else 'no answer'}"
        )


def is_stapled(path: Path, *, xcrun=("xcrun",)) -> bool:
    checked = subprocess.run(
        [*xcrun, "stapler", "validate", str(path)], capture_output=True, text=True
    )
    return checked.returncode == 0
