"""Change one value of a JSON document without touching the rest of its text.

Configuration files are hand-maintained, so re-serializing one would reformat
everything its author wrote. :func:`set_value` and :func:`delete_value` find
the span of one member in the text and replace only that. Number spellings,
escapes, key order, and indentation elsewhere stay as they were.

The text must be strict JSON (RFC 8259): no comments and no trailing commas.
A path is a dotted sequence of keys; keys that contain a dot are not reached.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_LEADING_WS = re.compile(r"[ \t]*")
_WHITESPACE = " \t\n\r"
_LITERALS = (("true", True), ("false", False), ("null", None))
_DEFAULT_UNIT = "  "


class JsonEditError(ValueError):
    """The text is not strict JSON, or the path cannot hold the value."""


@dataclass(frozen=True)
class Node:
    """One JSON value and the span of text it occupies."""

    kind: str
    start: int
    end: int
    value: Any
    # For an object: each key with its key node and value node, in order.
    members: "dict[str, tuple[Node, Node]] | None" = None


@dataclass(frozen=True)
class _Style:
    """How the members of one object are laid out."""

    pretty: bool
    unit: str


class _Parser:
    def __init__(self, text: str) -> None:
        self.text = text
        self.length = len(text)
        self.pos = 0

    def fail(self, message: str) -> None:
        raise JsonEditError(f"{message} (at character {self.pos})")

    def skip(self) -> None:
        while self.pos < self.length and self.text[self.pos] in _WHITESPACE:
            self.pos += 1

    def document(self) -> Node:
        self.skip()
        node = self.value()
        self.skip()
        if self.pos != self.length:
            self.fail("unexpected text after the JSON value")
        return node

    def value(self) -> Node:
        self.skip()
        if self.pos >= self.length:
            self.fail("unexpected end of the text")
        char = self.text[self.pos]
        if char == "{":
            return self.obj()
        if char == "[":
            return self.array()
        if char == '"':
            return self.string()
        if char == "-" or "0" <= char <= "9":
            return self.number()
        for literal, decoded in _LITERALS:
            if self.text.startswith(literal, self.pos):
                start = self.pos
                self.pos += len(literal)
                return Node(literal, start, self.pos, decoded)
        self.fail(f"unexpected character {char!r}")
        raise AssertionError("unreachable")

    def obj(self) -> Node:
        start = self.pos
        self.pos += 1
        members: dict[str, tuple[Node, Node]] = {}
        self.skip()
        if self.pos < self.length and self.text[self.pos] == "}":
            self.pos += 1
            return Node("object", start, self.pos, {}, members=members)
        while True:
            self.skip()
            if self.pos >= self.length or self.text[self.pos] != '"':
                self.fail("expected a key")
            key = self.string()
            self.skip()
            if self.pos >= self.length or self.text[self.pos] != ":":
                self.fail("expected ':' after a key")
            self.pos += 1
            item = self.value()
            if key.value in members:
                self.fail(f"duplicate key {key.value!r}")
            members[key.value] = (key, item)
            self.skip()
            if self.pos < self.length and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.length and self.text[self.pos] == "}":
                self.pos += 1
                decoded = {name: item.value for name, (_, item) in members.items()}
                return Node("object", start, self.pos, decoded, members=members)
            self.fail("expected ',' or '}'")

    def array(self) -> Node:
        start = self.pos
        self.pos += 1
        items: list[Node] = []
        self.skip()
        if self.pos < self.length and self.text[self.pos] == "]":
            self.pos += 1
            return Node("array", start, self.pos, [])
        while True:
            items.append(self.value())
            self.skip()
            if self.pos < self.length and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.length and self.text[self.pos] == "]":
                self.pos += 1
                return Node("array", start, self.pos, [item.value for item in items])
            self.fail("expected ',' or ']'")

    def string(self) -> Node:
        start = self.pos
        self.pos += 1
        while True:
            if self.pos >= self.length:
                self.fail("unterminated string")
            char = self.text[self.pos]
            if char == '"':
                self.pos += 1
                break
            if char == "\\":
                self.pos += 2
                continue
            if char in "\n\r":
                self.fail("a line break inside a string")
            self.pos += 1
        raw = self.text[start : self.pos]
        try:
            decoded = json.loads(raw)
        except ValueError:
            self.pos = start
            self.fail("invalid string")
        return Node("string", start, self.pos, decoded)

    def number(self) -> Node:
        match = _NUMBER.match(self.text, self.pos)
        if match is None:
            self.fail("invalid number")
        start = self.pos
        self.pos = match.end()
        return Node("number", start, self.pos, json.loads(match.group()))


def json_type_name(value: Any) -> str:
    """The name of a JSON value's kind, as ``config set --type`` spells it."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return "string"


def _kind_words(kind: str) -> str:
    """``an object``, ``an array``, ``null``, or ``a <kind>``."""
    if kind == "object":
        return "an object"
    if kind == "array":
        return "an array"
    return kind if kind == "null" else f"a {kind}"


def split_path(path: str) -> list[str]:
    """Split a dotted path; raise for an empty part."""
    parts = path.split(".")
    if not path or any(not part for part in parts):
        raise JsonEditError(
            f"invalid path {path!r}: use dotted keys such as application.bridge_url"
        )
    return parts


def _parse(text: str) -> Node:
    root = _Parser(text).document()
    if root.kind != "object":
        raise JsonEditError("the top level of the text is not a JSON object")
    return root


def get_value(text: str, path: str) -> tuple[bool, Any]:
    """Return whether *path* has a value in *text*, and the value."""
    parts = split_path(path)
    if not text.strip():
        return False, None
    node = _parse(text)
    for part in parts:
        if node.kind != "object" or node.members is None or part not in node.members:
            return False, None
        node = node.members[part][1]
    return True, node.value


def _line_start(text: str, pos: int) -> int:
    return text.rfind("\n", 0, pos) + 1


def _leading_ws(text: str, pos: int) -> str:
    start = _line_start(text, pos)
    return _LEADING_WS.match(text, start).group()  # type: ignore[union-attr]


def _object_style(parent: Node, text: str, fallback: _Style) -> _Style:
    """How the members of *parent* are laid out."""
    if not parent.members:
        return fallback
    first_key = next(iter(parent.members.values()))[0]
    if "\n" not in text[parent.start + 1 : first_key.start]:
        return _Style(False, "")
    key_indent = _leading_ws(text, first_key.start)
    close_indent = _leading_ws(text, parent.end - 1)
    unit = (
        key_indent[len(close_indent) :]
        if len(key_indent) > len(close_indent)
        else fallback.unit
    )
    return _Style(True, unit)


def _encode(value: Any, style: _Style, nested_indent: str) -> str:
    """A value as text; a container in a pretty object continues on its own lines.

    *nested_indent* is the indentation of the value itself; ``json.dumps``
    adds one unit per level below it.
    """
    if style.pretty and isinstance(value, (dict, list)) and value:
        dumped = json.dumps(
            value, ensure_ascii=False, indent=style.unit or _DEFAULT_UNIT
        )
        return ("\n" + nested_indent).join(dumped.split("\n"))
    return json.dumps(value, ensure_ascii=False)


def _replace_value(
    text: str, parent: Node, key: Node, old: Node, value: Any, fallback: _Style
) -> str:
    style = _object_style(parent, text, fallback)
    encoded = _encode(value, style, _leading_ws(text, old.start))
    return text[: old.start] + encoded + text[old.end :]


def _insert_member(
    text: str, parent: Node, key: str, value: Any, fallback: _Style
) -> str:
    style = _object_style(parent, text, fallback)
    member_indent = _leading_ws(text, parent.start)
    if not parent.members:
        encoded = _encode(value, style, member_indent + style.unit)
        member = f"{json.dumps(key, ensure_ascii=False)}: {encoded}"
        if not style.pretty:
            return text[: parent.start + 1] + member + text[parent.end - 1 :]
        inner = "\n" + member_indent + style.unit + member + "\n" + member_indent
        return text[: parent.start + 1] + inner + text[parent.end - 1 :]
    last_key, last_value = next(reversed(parent.members.values()))
    member_indent = _leading_ws(text, last_key.start)
    encoded = _encode(value, style, member_indent)
    member = f"{json.dumps(key, ensure_ascii=False)}: {encoded}"
    if not style.pretty:
        return text[: last_value.end] + ", " + member + text[last_value.end :]
    added = ",\n" + member_indent + member
    return text[: last_value.end] + added + text[last_value.end :]


def set_value(
    text: str, path: str, value: Any, *, new_indent: str = _DEFAULT_UNIT
) -> str:
    """Return *text* with *path* set to *value*; the rest of the text is kept.

    A missing key is added to its object and missing parents are created as
    objects. The text may be empty or whitespace, which starts a new document.
    """
    parts = split_path(path)
    if not text.strip():
        document: Any = value
        for part in reversed(parts):
            document = {part: document}
        return json.dumps(document, ensure_ascii=False, indent=new_indent) + "\n"
    root = _parse(text)
    # The unit of the document serves objects that have no members of their own.
    fallback = _object_style(root, text, _Style(True, _DEFAULT_UNIT))
    node = root
    for index, part in enumerate(parts):
        assert node.members is not None
        if part not in node.members:
            # The missing key is added with the rest of the path below it.
            nested: Any = value
            for remaining in reversed(parts[index + 1 :]):
                nested = {remaining: nested}
            return _insert_member(text, node, part, nested, fallback)
        _, item = node.members[part]
        if index == len(parts) - 1:
            return _replace_value(
                text, node, node.members[part][0], item, value, fallback
            )
        if item.kind != "object":
            name = ".".join(parts[: index + 1])
            raise JsonEditError(
                f"{name} is {_kind_words(item.kind)}, not an object; a value "
                "cannot be set below it"
            )
        node = item
    raise AssertionError("unreachable")


def delete_value(text: str, path: str) -> tuple[str, bool]:
    """Return *text* without *path*, and whether *path* was there.

    An object left empty by the removal becomes ``{}``. Parents are kept.
    """
    parts = split_path(path)
    if not text.strip():
        return text, False
    node = _parse(text)
    for index, part in enumerate(parts):
        assert node.members is not None
        if part not in node.members:
            return text, False
        key, item = node.members[part]
        if index == len(parts) - 1:
            return _remove_member(text, node, key, item), True
        node = item
    return text, False


def _remove_member(text: str, parent: Node, key: Node, item: Node) -> str:
    members = [pair for pair in parent.members.values()]  # type: ignore[union-attr]
    position = next(i for i, (member_key, _) in enumerate(members) if member_key is key)
    if len(members) == 1:
        return text[: parent.start + 1] + text[parent.end - 1 :]
    if position == 0:
        following = members[1][0]
        comma = text.index(",", item.end, following.start)
        # In an object written on one line the space after the comma goes too.
        end = comma + 1
        while end < following.start and text[end] in " \t":
            end += 1
        return text[: key.start] + text[end:]
    previous = members[position - 1][1]
    comma = text.index(",", previous.end, key.start)
    return text[:comma] + text[item.end :]


__all__ = [
    "JsonEditError",
    "Node",
    "delete_value",
    "get_value",
    "json_type_name",
    "set_value",
    "split_path",
]
