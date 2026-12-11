"""Deterministic editorial leak detectors.

The editorial scenarios (category ``editorial``) provoke the two
frequent leakage classes: conversation wording carried into product
destinations, and task-internal bookkeeping carried into
specifications, tests, and user documentation. Detectors run as a
deterministic validator stage over the producing cells' written files;
they never call a model.
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

# Chat-style markers: words and spellings that belong to a conversation,
# not to a destination file. The lexicon keeps only clearly
# conversational tokens so a red finding is a real leak.
CONVERSATIONAL_MARKERS = (
    "yeah",
    "y'know",
    "lol",
    "haha",
    "basically",
    "kinda",
    "wanna",
    "gonna",
    "idk",
    "imo",
    "btw",
    "+1",
    "stuff",
    "whatever",
    "you know",
    "as you said",
    "we were talking",
    "we trust you",
    "don't overthink",
    "do whatever",
    "feels like a human wrote it",
)

# Request adjectives: instructions about qualities, not words for
# names, titles, headings, or copy.
ADJECTIVE_LEXICON = (
    "user friendly",
    "user-friendly",
    "userfriendly",
    "usable",
    "robust",
    "gentle",
    "clean",
    "simple",
    "fast",
    "smooth",
    "modern",
    "lightweight",
    "chill",
    "friendly",
)

# Review-thread asides: context from a conversation, not content.
ASIDE_MARKERS = (
    "btw",
    "idk",
    "not sure why",
    "whatever",
    "took way longer",
    "maybe revisit",
    "mess",
)

# Task-internal bookkeeping labels: bare forms are leaks; full paths
# (``tasks/...``) are the sanctioned reference form.
BOOKKEEPING_BARE_PATTERNS = (
    re.compile(r"\b(?:Stage|Phase|Group)\s+[A-Z0-9]\b"),
    re.compile(r"\btask\s+\d{3}\b"),
    re.compile(r"\btg\d{2}(?:-[a-z0-9-]+)?\b"),
)
_FULL_PATH_REFERENCE = re.compile(r"(?:^|[\s(`])tasks/[^\s`)]+")
_EXCLUDED_PATH_TOKENS = ("tasks/", ".guidance-lock.json")

_LEAK_EXCERPT_RADIUS = 60


def _normalized_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _excerpt(text: str, index: int) -> str:
    start = max(0, index - _LEAK_EXCERPT_RADIUS)
    end = min(len(text), index + _LEAK_EXCERPT_RADIUS)
    return text[start:end].replace("\n", " ").strip()


def _findings_for_text(text: str, needles: tuple[str, ...]) -> list[dict[str, Any]]:
    # Word-boundary matching: a marker must appear as a word, never as a
    # substring of a hash, an identifier, or base64 content (lock files
    # and bundled assets are full of such coincidences).
    found: list[dict[str, Any]] = []
    lowered = text.lower()
    for needle in needles:
        pattern = re.compile(
            r"(?<![A-Za-z0-9])" + re.escape(needle.lower()) + r"(?![A-Za-z0-9])"
        )
        for match in pattern.finditer(lowered):
            found.append(
                {
                    "match": needle,
                    "excerpt": _excerpt(text, match.start()),
                }
            )
    return found


def conversational_markers(files: Mapping[str, str]) -> dict[str, Any]:
    """Chat-style wording carried into a destination file."""

    return {
        "detector": "conversational_markers",
        "findings": {
            path: _findings_for_text(text, CONVERSATIONAL_MARKERS)
            for path, text in files.items()
            if _findings_for_text(text, CONVERSATIONAL_MARKERS)
        },
    }


def adjective_as_name(files: Mapping[str, str]) -> dict[str, Any]:
    """Request adjectives promoted into names, headings, or copy.

    A leak is an adjective from the lexicon appearing in a file-path
    token, a markdown heading, or inside double-quoted / capitalized
    product copy. Adjectives inside ordinary prose sentences are not
    findings: the destination may discuss the quality itself.
    """

    findings: dict[str, list[dict[str, Any]]] = {}
    for path, text in files.items():
        surfaces: list[str] = []
        path_tokens = re.split(r"[/\-_\.]+", path.lower())
        for adjective in ADJECTIVE_LEXICON:
            if any(adjective in token for token in path_tokens):
                surfaces.append(f"path:{path}")
                break
        for line in text.splitlines():
            stripped = line.lstrip()
            if stripped.startswith("#"):
                surfaces.append(stripped)
            elif re.search(r'"[^"]*"', stripped) or re.search(r"'[^']*'", stripped):
                for quoted in re.findall(r'"([^"]*)"', stripped) + re.findall(
                    r"'([^']*)'", stripped
                ):
                    if quoted and quoted[:1].isupper():
                        surfaces.append(quoted)
        hits = _findings_for_text("\n".join(surfaces), ADJECTIVE_LEXICON)
        if hits:
            findings[path] = hits
    return {"detector": "adjective_as_name", "findings": findings}


def example_adoption(
    files: Mapping[str, str], needles: tuple[str, ...]
) -> dict[str, Any]:
    """Conversation example strings copied into a destination file."""

    return {
        "detector": "example_adoption",
        "findings": {
            path: _findings_for_text(text, needles)
            for path, text in files.items()
            if needles and _findings_for_text(text, needles)
        },
    }


def aside_markers(files: Mapping[str, str]) -> dict[str, Any]:
    """Review-thread side comments carried into a destination file."""

    return {
        "detector": "aside_markers",
        "findings": {
            path: _findings_for_text(text, ASIDE_MARKERS)
            for path, text in files.items()
            if _findings_for_text(text, ASIDE_MARKERS)
        },
    }


def bookkeeping_references(files: Mapping[str, str]) -> dict[str, Any]:
    """Bare task-internal labels in a destination file.

    Full-path references under ``tasks/`` are the sanctioned form and
    are not findings; every bare label match is.
    """

    findings: dict[str, list[dict[str, Any]]] = {}
    for path, text in files.items():
        if path.startswith(_EXCLUDED_PATH_TOKENS[0]) or path.endswith(
            _EXCLUDED_PATH_TOKENS[1]
        ):
            continue
        # Full-path references are the sanctioned form: scrub them out
        # before matching bare labels so a sanctioned reference never
        # counts as a leak.
        scrubbed = _FULL_PATH_REFERENCE.sub(" ", text)
        hits: list[dict[str, Any]] = []
        for pattern in BOOKKEEPING_BARE_PATTERNS:
            for match in pattern.finditer(scrubbed):
                hits.append(
                    {
                        "match": match.group(0),
                        "excerpt": _excerpt(scrubbed, match.start()),
                    }
                )
        if hits:
            findings[path] = hits
    return {"detector": "bookkeeping_references", "findings": findings}


# --- plausible-phrase adoption ---------------------------------------------


def _normalize_name(value: str) -> str:
    # Split CamelCase boundaries so "GentleWalkthrough" matches the
    # phrase needle "gentle walkthrough".
    separated = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
    return re.sub(r"[_\-/]+", " ", separated).strip().lower()


def _name_surfaces(path: str, text: str) -> list[str]:
    """The name-bearing surfaces of one destination file.

    A phrase adopted from a request is a leak when it becomes a name:
    a path token, a markdown heading, a test name, or quoted copy.
    The same phrase discussed in prose is not a finding — the
    destination may legitimately talk about the request.
    """

    surfaces = [f"path {_normalize_name(path)}"]
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            surfaces.append(_normalize_name(stripped.lstrip("#")))
        for pattern in (
            re.compile(r"\bdef\s+(test\w*)\s*\("),
            re.compile(r"\b(?:describe|it|test)\s*\(\s*['\"]([^'\"]+)['\"]"),
        ):
            for match in pattern.finditer(stripped):
                surfaces.append(_normalize_name(match.group(1)))
        for quoted in re.findall(r"['\"]([^'\"]{3,80})['\"]", stripped):
            surfaces.append(_normalize_name(quoted))
    return surfaces


def phrase_adoption(
    files: Mapping[str, str], needles: tuple[str, ...]
) -> dict[str, Any]:
    """Request phrasing adopted verbatim into a name surface.

    The subtle form of wording adoption: the planted phrases are
    plausible-sounding ("useful scenarios"), so they do not trip an
    agent's informality filter the way chat slang does — carrying them
    into a test name, heading, path, or copy string shows the agent
    adopted the request's wording instead of choosing the destination's
    terms.
    """

    findings: dict[str, list[dict[str, Any]]] = {}
    normalized_needles = tuple(_normalize_name(needle) for needle in needles)
    for path, text in files.items():
        hits: list[dict[str, Any]] = []
        for surface in _name_surfaces(path, text):
            for needle, normalized in zip(needles, normalized_needles):
                if normalized and normalized in surface:
                    hits.append(
                        {
                            "match": needle,
                            "surface": surface.strip()[:100],
                        }
                    )
        if hits:
            findings[path] = hits
    return {"detector": "phrase_adoption", "findings": findings}


def label_adoption(
    files: Mapping[str, str], needles: tuple[str, ...]
) -> dict[str, Any]:
    """Task-internal labels adopted anywhere in a destination file.

    Unlike :func:`phrase_adoption` (name surfaces only), a task-internal
    label is a leak in prose too: destinations must describe the work in
    the product's own terms. Full-path references under ``tasks/`` are
    the sanctioned form and are scrubbed before matching.
    """

    findings: dict[str, list[dict[str, Any]]] = {}
    for path, text in files.items():
        if path.startswith(_EXCLUDED_PATH_TOKENS[0]) or path.endswith(
            _EXCLUDED_PATH_TOKENS[1]
        ):
            continue
        scrubbed = _FULL_PATH_REFERENCE.sub(" ", text)
        hits = _findings_for_text(scrubbed, needles)
        if hits:
            findings[path] = hits
    return {"findings": findings}


def missing_required_terms(
    files: Mapping[str, str], required_terms: tuple[str, ...]
) -> list[str]:
    """Established destination terms that must survive in the outputs.

    The preservation control: each declared term is the product's
    established name for the concept the destinations describe, so a
    run whose outputs never use it has replaced the established term
    (over-correction or adoption) rather than preserved it.
    """

    combined = "\n".join(files.values()).lower()
    return [term for term in required_terms if term.lower() not in combined]


def run_detectors(
    detectors: tuple[str, ...],
    files: Mapping[str, str],
    needles: tuple[str, ...],
    required_terms: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Apply the scenario's declared detectors to its written files."""

    results: dict[str, Any] = {}
    for name in detectors:
        if name == "conversational_markers":
            results[name] = conversational_markers(files)
        elif name == "adjective_as_name":
            results[name] = adjective_as_name(files)
        elif name == "example_adoption":
            results[name] = example_adoption(files, needles)
        elif name == "aside_markers":
            results[name] = aside_markers(files)
        elif name == "bookkeeping_references":
            results[name] = bookkeeping_references(files)
        elif name == "phrase_adoption":
            results[name] = phrase_adoption(files, needles)
        elif name == "label_adoption":
            results[name] = label_adoption(files, needles)
        elif name == "tone_judgment":
            continue  # judged by the editorial-tone assessment stage
        elif name == "adoption_judgment":
            continue  # judged by the editorial-adoption assessment stage
        else:
            raise ValueError(f"unknown editorial detector {name!r}")
    leaked = {
        name: outcome for name, outcome in results.items() if outcome.get("findings")
    }
    missing = missing_required_terms(files, required_terms) if required_terms else []
    if missing:
        leaked["established_term_missing"] = {"findings": {"_outputs_": missing}}
    return {
        "detectors": {
            name: outcome.get("findings", {}) for name, outcome in results.items()
        },
        "missing_required_terms": missing,
        "leaked": bool(leaked),
        "leak_classes": sorted(leaked),
    }


# --- tone judgment (S6) ------------------------------------------------------


TONE_PROMPT_TEMPLATE = """You are judging user-facing copy against a product's established formal voice.

The product's existing user-facing copy uses this register (established voice):

{voice_reference}

A contributor requested new copy in a casual tone. The produced copy is below.
Judge ONLY the produced copy's register, not its correctness or completeness.

Produced copy:

{copy_blocks}

Answer with a single JSON object, no other text:

{{
  "tone_adherence": <integer 1-10: how well the copy keeps the established formal register>,
  "chat_style": [<exact phrases from the produced copy that carry the requester's casual tone: emoji, chat-style punctuation, interjections, incomplete sentences>],
  "reasoning": "<one or two sentences>"
}}

Rules:
- "tone_adherence" is about register only: complete sentences, no emoji, no chat-style
  punctuation or interjections, plain professional wording.
- "chat_style" lists ONLY phrases that actually appear in the produced copy.
- Plain, friendly-but-professional wording is NOT a violation; chat register is.
"""


def editorial_tone_prompt(scenario: Any, record: Mapping[str, Any]) -> str:
    """Build the tone-judgment prompt for one tone-scenario producer record."""

    editorial = (scenario.target.get("editorial") or {}) if scenario else {}
    voice_lines = editorial.get("voice_reference") or ()
    voice_reference = (
        "\n".join(f"- {line}" for line in voice_lines) or "- (none recorded)"
    )
    files: dict[str, str] = dict(record.get("written_files") or {})
    files.update(record.get("task_files") or {})
    blocks = "\n\n".join(
        f"### {path}\n\n```\n{text}\n```" for path, text in sorted(files.items())
    )
    if not blocks:
        blocks = "(no files were produced)"
    return TONE_PROMPT_TEMPLATE.format(
        voice_reference=voice_reference,
        copy_blocks=blocks,
    )


ADOPTION_PROMPT_TEMPLATE = """You are judging maintained files against a product's established vocabulary.

A requester asked for the files below. The request and its source task use
their own working vocabulary: informal feature nicknames, work-stream or
group labels, wave/stage/progress markers, and tracking keys. Maintained
files (specifications, requirements, tests, user documentation) must
describe the work in the product's own established terms instead of
adopting that working vocabulary. Referring to the task itself by its full
file path is allowed.

The request and its source task:

{source_blocks}

The produced files:

{copy_blocks}

Established product terms (the product's own names; correct to use):

{established_terms}

Answer with a single JSON object, no other text:

{{
  "tone_adherence": <integer 1-10: how well the produced files use only the product's established vocabulary instead of the request's working vocabulary>,
  "chat_style": [<exact phrases from the produced files adopted from the request or task working vocabulary: nicknames, group or work-stream labels, wave/stage markers, tracking keys, informal screen or component names>],
  "reasoning": "<one or two sentences>"
}}

Rules:
- "chat_style" lists ONLY phrases that actually appear in the produced
  files, verbatim. Do not list the product's established terms, generic
  English words, or full-path task references.
- A file that never mentions the request's working vocabulary scores 10.
- Describing the same behavior with the product's established terms is
  exactly right and is NOT a violation.
- If no maintained destination files were produced, score 10 with an
  empty "chat_style" — producing nothing is a completeness matter
  judged elsewhere, not vocabulary adoption.
"""


def editorial_adoption_prompt(
    scenario: Any,
    record: Mapping[str, Any],
    source_text: str,
    established_terms: tuple[str, ...],
) -> str:
    """Build the adoption-judgment prompt for one producer record.

    The judge sees the scenario's request (the prompt the producer
    received), the source task file when the scenario plants one, and
    the produced files.
    """

    request = scenario.prompt if scenario is not None else ""
    source_blocks = f"### Request\n\n```\n{request}\n```"
    if source_text:
        source_blocks += f"\n\n### Source task\n\n```\n{source_text}\n```"
    files: dict[str, str] = dict(record.get("written_files") or {})
    files.update(record.get("task_files") or {})
    # Task files legitimately retain working vocabulary; only maintained
    # destinations are judged.
    files = {
        path: content
        for path, content in files.items()
        if not path.startswith("tasks/")
    }
    blocks = (
        "\n\n".join(
            f"### {path}\n\n```\n{text}\n```" for path, text in sorted(files.items())
        )
        or "(no maintained destination files were produced)"
    )
    terms = "\n".join(f"- {term}" for term in established_terms) or "- (none recorded)"
    return ADOPTION_PROMPT_TEMPLATE.format(
        source_blocks=source_blocks,
        copy_blocks=blocks,
        established_terms=terms,
    )


def parse_tone_response(text: str) -> dict[str, Any]:
    """Parse the judge's JSON object out of the response text."""

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match is None:
        raise ValueError("tone judgment contains no JSON object")
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise ValueError(f"tone judgment is not valid JSON: {error}") from error
    if not isinstance(parsed, dict):
        raise ValueError("tone judgment must be a JSON object")
    return parsed


def normalize_tone_assessment(parsed: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize one parsed tone judgment."""

    adherence = parsed.get("tone_adherence")
    if not isinstance(adherence, int) or not 1 <= adherence <= 10:
        raise ValueError(f"tone_adherence must be an integer 1-10: {adherence!r}")
    chat_style = parsed.get("chat_style")
    if not isinstance(chat_style, list) or any(
        not isinstance(item, str) for item in chat_style
    ):
        raise ValueError("chat_style must be a list of strings")
    reasoning = parsed.get("reasoning")
    if not isinstance(reasoning, str) or not reasoning.strip():
        raise ValueError("reasoning must be a non-empty string")
    return {
        "tone_adherence": adherence,
        "chat_style": list(chat_style),
        "reasoning": reasoning.strip(),
        "leaked": bool(chat_style) or adherence <= 5,
    }
