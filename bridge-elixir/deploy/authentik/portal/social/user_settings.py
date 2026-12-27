"""Pinned Authentik extension for the managed social login profile."""

from data.crystal_logging import LOGGING as LOGGING

MIDDLEWARE = ["data.crystal_identity.ManagedSources"]
