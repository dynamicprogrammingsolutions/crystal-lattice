from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from setuptools import setup


# The path is percent-encoded: a space in it (common in Windows user
# profiles) would end the requirement. The literal ``@ file://`` is kept on
# purpose; the plugin manager checks declared sibling dependencies for it.
def _shared_dependency() -> str:
    sibling = (Path(__file__).resolve().parents[1] / "tool-compat-shared").resolve()
    location = quote(sibling.as_posix().lstrip("/"), safe="/:")
    return f"tool-compat-shared @ file:///{location}"


def _web_fetch_shared_dependency() -> str:
    sibling = (Path(__file__).resolve().parents[1] / "web-fetch-shared").resolve()
    location = quote(sibling.as_posix().lstrip("/"), safe="/:")
    return f"web-fetch-shared @ file:///{location}"


def _mcp_shared_dependency() -> str:
    sibling = (Path(__file__).resolve().parents[1] / "mcp-shared").resolve()
    location = quote(sibling.as_posix().lstrip("/"), safe="/:")
    return f"mcp-shared @ file:///{location}"


setup(
    install_requires=[
        _shared_dependency(),
        _web_fetch_shared_dependency(),
        _mcp_shared_dependency(),
    ]
)
