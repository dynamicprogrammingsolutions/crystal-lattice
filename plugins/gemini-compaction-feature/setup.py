from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from setuptools import setup


# The path is percent-encoded: a space in it (common in Windows user
# profiles) would end the requirement. The literal ``@ file://`` is kept on
# purpose; the plugin manager checks declared sibling dependencies for it.
def _app_dependency() -> str:
    sibling = (Path(__file__).resolve().parents[1] / "gemini-compaction-app").resolve()
    location = quote(sibling.as_posix().lstrip("/"), safe="/:")
    return f"gemini-compaction-app @ file:///{location}"


setup(install_requires=[_app_dependency()])