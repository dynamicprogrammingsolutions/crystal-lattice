"""Edit the server arguments a service was installed with.

``crystal-lattice service reinstall`` changes how a workspace can be reached
without touching anything else it was installed with. The arguments are kept
as they were recorded; an option that is not named by the request stays,
including ones the management application does not show.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

NETWORK_HOST = "0.0.0.0"

# Options that belong to the bridge; all go when the bridge goes.
BRIDGE_VALUE_OPTIONS = (
    "--bridge-url",
    "--bridge-display-name",
    "--bridge-location",
    "--bridge-local-http-base",
    "--bridge-http-base",
    "--bridge-server-id",
)
BRIDGE_FLAGS = (
    "--enable-bridge",
    "--bridge-exit-on-superseded",
    "--bridge-local-guard",
    "--bridge-takeover-local",
)
BONJOUR_VALUE_OPTIONS = ("--bonjour-port", "--bonjour-service-name")

# Options recorded as ``--name value``; removing one removes its value too.
VALUE_OPTIONS = frozenset(
    (*BRIDGE_VALUE_OPTIONS, *BONJOUR_VALUE_OPTIONS, "--host", "--port")
)


class ReinstallError(ValueError):
    """The requested changes contradict each other or the recorded options."""


def has(arguments: Iterable[str], name: str) -> bool:
    """Whether *name* is recorded, as two words or as ``--name=value``."""
    return any(
        argument == name or argument.startswith(name + "=") for argument in arguments
    )


def value_of(arguments: Iterable[str], name: str) -> str | None:
    """The value of ``--name value`` or ``--name=value``; the last one wins."""
    found: str | None = None
    items = list(arguments)
    for index, argument in enumerate(items):
        if argument == name and index + 1 < len(items):
            found = items[index + 1]
        elif argument.startswith(name + "=") and len(argument) > len(name) + 1:
            found = argument.split("=", 1)[1]
    return found


def set_option(arguments: Iterable[str], name: str, value: str) -> list[str]:
    """Set *name* to *value* where it is recorded, or at the end."""
    items = list(arguments)
    result: list[str] = []
    done = False
    index = 0
    while index < len(items):
        argument = items[index]
        if argument == name and index + 1 < len(items):
            if not done:
                result.extend([name, value])
                done = True
            index += 2
            continue
        if argument.startswith(name + "="):
            if not done:
                result.append(f"{name}={value}")
                done = True
            index += 1
            continue
        result.append(argument)
        index += 1
    if not done:
        result.extend([name, value])
    return result


def remove_options(arguments: Iterable[str], names: Iterable[str]) -> list[str]:
    """Remove each named option with its value, and each named bare flag."""
    gone = set(names)
    items = list(arguments)
    result: list[str] = []
    index = 0
    while index < len(items):
        argument = items[index]
        if argument in gone:
            # An option recorded as two words takes its value with it; a
            # bare flag has none.
            index += 2 if argument in VALUE_OPTIONS and index + 1 < len(items) else 1
            continue
        if "=" in argument and argument.split("=", 1)[0] in gone:
            index += 1
            continue
        result.append(argument)
        index += 1
    return result


def set_flag(arguments: Iterable[str], name: str, present: bool) -> list[str]:
    items = remove_options(list(arguments), [name])
    return [*items, name] if present else items


@dataclass(frozen=True)
class ReinstallChanges:
    """What one reinstall may change; ``None`` leaves a thing as it is.

    An empty string for a name or for the bridge address clears it, so the
    workspace's own name, or the configured address, is used again.
    """

    network: bool | None = None
    bonjour: bool | None = None
    bridge: bool | None = None
    bonjour_service_name: str | None = None
    bridge_display_name: str | None = None
    bridge_url: str | None = None
    port: int | None = None

    def requested(self) -> list[str]:
        """The names of the changes that were asked for."""
        return [
            name
            for name in (
                "network",
                "bonjour",
                "bridge",
                "bonjour_service_name",
                "bridge_display_name",
                "bridge_url",
                "port",
            )
            if getattr(self, name) is not None
        ]


def _set_name(arguments: list[str], option: str, value: str) -> list[str]:
    if value == "":
        return remove_options(arguments, [option])
    return set_option(arguments, option, value)


def apply_changes(arguments: Iterable[str], changes: ReinstallChanges) -> list[str]:
    """Return *arguments* with *changes* applied; raise for a contradiction."""
    items = list(arguments)
    advertising = has(items, "--enable-bonjour") and changes.bonjour is not False
    if changes.network is False and advertising:
        raise ReinstallError(
            "this service advertises itself on this network, which needs the "
            "network; pass --no-bonjour as well, or leave the network on"
        )
    if changes.bonjour is False:
        items = remove_options(items, ["--enable-bonjour", *BONJOUR_VALUE_OPTIONS])
    if changes.bridge is False:
        items = remove_options(items, [*BRIDGE_FLAGS, *BRIDGE_VALUE_OPTIONS])
    if changes.network is True:
        items = set_option(items, "--host", NETWORK_HOST)
    elif changes.network is False:
        items = remove_options(items, ["--host"])
    if changes.bonjour is True:
        items = set_flag(items, "--enable-bonjour", True)
    if changes.bridge is True:
        items = set_flag(items, "--enable-bridge", True)
    if changes.bonjour_service_name is not None:
        items = _set_name(items, "--bonjour-service-name", changes.bonjour_service_name)
    if changes.bridge_display_name is not None:
        items = _set_name(items, "--bridge-display-name", changes.bridge_display_name)
    if changes.bridge_url is not None:
        items = _set_name(items, "--bridge-url", changes.bridge_url)
    if changes.port is not None:
        items = set_option(items, "--port", str(changes.port))
    return items


__all__ = [
    "BRIDGE_FLAGS",
    "BRIDGE_VALUE_OPTIONS",
    "NETWORK_HOST",
    "VALUE_OPTIONS",
    "ReinstallChanges",
    "ReinstallError",
    "apply_changes",
    "has",
    "remove_options",
    "set_flag",
    "set_option",
    "value_of",
]
