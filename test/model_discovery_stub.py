"""Shared pytest fixture: answer provider model discovery without a request.

Loading a real configuration creates provider plugins, and several code
paths (creating a session, resolving an effective config) discover the
provider's models to apply ``$variants`` rules. With a real provider that is
an HTTP request. A quick test that only needs the rest of the flow gets the
same result as an offline run, an empty catalog, without sending anything.

Tests opt in explicitly:

    @pytest.mark.usefixtures("offline_model_discovery")

Suites make the fixture available by importing it in their ``conftest.py``:

    from model_discovery_stub import offline_model_discovery  # noqa: F401
"""

from __future__ import annotations

from typing import Any, Iterator

import pytest


@pytest.fixture
def offline_model_discovery(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Every model discovery in this test returns an empty catalog."""
    from agent_core.model_cache import ModelDiscoveryCache

    def no_models(self: ModelDiscoveryCache, key: Any, compute: Any) -> list:
        return []

    monkeypatch.setattr(ModelDiscoveryCache, "get_or_compute", no_models)
    yield
