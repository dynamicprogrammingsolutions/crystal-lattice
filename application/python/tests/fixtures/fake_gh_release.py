#!/usr/bin/env python3
"""A stand-in for the GitHub CLI's release and workflow commands.

Used by tests through a ``bin/gh`` that runs this file. Its state is the
JSON file ``$FAKE_GH_STATE``:

    {"releases": {"<tag>": {"draft": true, "assets": ["<name>"]}},
     "runs": [{"databaseId": "1", "workflow": "...", "event": "...",
               "commit": "...", "inputs": {...}}]}

Every call is appended to ``$FAKE_GH_LOG`` as one JSON line.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys


def main(argv: list[str]) -> int:
    state_path = Path(os.environ["FAKE_GH_STATE"])
    state = (
        json.loads(state_path.read_text())
        if state_path.exists()
        else {
            "releases": {},
            "runs": [],
        }
    )
    log = os.environ.get("FAKE_GH_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")

    def save() -> None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state), encoding="utf-8")

    def value(flag: str) -> str | None:
        return argv[argv.index(flag) + 1] if flag in argv else None

    args = [part for part in argv if not part.startswith("-")]
    kind, rest = args[0], args[1:]
    if kind == "release":
        action, tag = rest[0], rest[1]
        if action == "view":
            release = state["releases"].get(tag)
            if release is None:
                print("release not found", file=sys.stderr)
                return 1
            if "--json" in argv and "assets" in argv:
                for name in release["assets"]:
                    print(name)
            return 0
        if action == "create":
            state["releases"][tag] = {"draft": True, "assets": []}
            save()
            return 0
        if action == "upload":
            release = state["releases"].setdefault(tag, {"draft": True, "assets": []})
            for path in rest[2:]:
                if Path(path).is_file():
                    name = Path(path).name
                    if name not in release["assets"]:
                        release["assets"].append(name)
            save()
            return 0
        if action == "edit":
            release = state["releases"].get(tag)
            if release is None:
                return 1
            if "--draft=false" in argv:
                release["draft"] = False
            save()
            return 0
        return 252
    if kind == "workflow" and rest[0] == "run":
        workflow, ref = rest[1], value("--ref")
        inputs = {}
        for index, part in enumerate(argv):
            if part == "-f":
                name, _, given = argv[index + 1].partition("=")
                inputs[name] = given
        # As on GitHub: a run started by hand has the head of the branch it
        # was started from as its commit, whatever the inputs name.
        run = {
            "databaseId": str(len(state["runs"]) + 1),
            "workflow": workflow,
            "ref": ref,
            "branch": ref,
            "event": "workflow_dispatch",
            "commit": "the head of " + str(ref),
            "inputs": inputs,
        }
        state["runs"].append(run)
        save()
        return 0
    if kind == "run" and rest[0] == "list":
        workflow = value("--workflow")
        commit = value("--commit")
        branch = value("--branch")
        for run in state["runs"]:
            if run["workflow"] != workflow:
                continue
            if commit is not None and run.get("commit") != commit:
                continue
            if branch is not None and run.get("branch") != branch:
                continue
            print(run["databaseId"])
        return 0
    if kind == "run" and rest[0] == "watch":
        return 0
    print(f"the fake GitHub CLI does not know: {' '.join(argv)}", file=sys.stderr)
    return 252


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
