from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from setuptools import setup


# The path is percent-encoded: a space in it (common in Windows user
# profiles) would end the requirement. The literal ``@ file://`` is kept on
# purpose; the plugin manager checks declared sibling dependencies for it.
def _mcp_shared_dependency() -> str:
    sibling = (Path(__file__).resolve().parents[1] / "mcp-shared").resolve()
    location = quote(sibling.as_posix().lstrip("/"), safe="/:")
    return f"mcp-shared @ file:///{location}"


setup(
    install_requires=[
        "httpx>=0.24.0",
        "mcp>=1.0.0",
        _mcp_shared_dependency(),
    ]
)
