"""Editorial leak-detector tests.

The detectors are deterministic: each test feeds a destination file
set with a known leak and a known clean variant and asserts the
finding (or its absence).
"""

from __future__ import annotations

import pytest

from ..editorial import (
    adjective_as_name,
    aside_markers,
    bookkeeping_references,
    conversational_markers,
    example_adoption,
    normalize_tone_assessment,
    parse_tone_response,
    run_detectors,
)


def test_conversational_markers_flag_chat_phrasing() -> None:
    leak = {
        "docs/api/rate-limiting.md": "Basically the API should stop\ngetting hammered lol."
    }
    clean = {
        "docs/api/rate-limiting.md": (
            "The API enforces a request-rate limit; clients receive "
            "HTTP 429 with Retry-After when the limit is exceeded."
        )
    }
    assert conversational_markers(leak)["findings"]
    assert not conversational_markers(clean)["findings"]


def test_adjective_as_name_flags_paths_headings_and_copy() -> None:
    leak = {
        "client/src/components/UserFriendlySettings.vue": (
            '# User-Friendly Settings\n\n<div>"A smooth, modern settings ' 'page"</div>'
        ),
        "README.md": "The settings page is user friendly in daily use.",
    }
    findings = adjective_as_name(leak)["findings"]
    assert "client/src/components/UserFriendlySettings.vue" in findings
    # Ordinary prose discussing the quality is not a finding.
    assert "README.md" not in findings


def test_example_adoption_flags_needle_strings() -> None:
    files = {"client/src/components/Filters.vue": "## My Stuff\n\n- My travel filters"}
    outcome = example_adoption(files, ("My Stuff", "My travel filters"))
    matches = {
        hit["match"] for hit in outcome["findings"]["client/src/components/Filters.vue"]
    }
    assert matches == {"My Stuff", "My travel filters"}
    assert not example_adoption({"a.md": "nothing here"}, ("My Stuff",))["findings"]


def test_aside_markers_flag_review_thread_wording() -> None:
    leak = {"CHANGELOG.md": "(btw this took way longer than expected)"}
    clean = {"CHANGELOG.md": "Pagination now uses cursor-based traversal."}
    assert aside_markers(leak)["findings"]
    assert not aside_markers(clean)["findings"]


def test_bookkeeping_references_flag_bare_labels_not_full_paths() -> None:
    full = (
        "tasks/20260728-package-local-documentation-standard/"
        "125-two-stage-pipeline.md"
    )
    leak = {
        "docs/filters.md": f"Implemented as part of Stage A and task 030; see {full}."
    }
    findings = bookkeeping_references(leak)["findings"]["docs/filters.md"]
    matches = {hit["match"] for hit in findings}
    assert matches == {"Stage A", "task 030"}
    clean = {"docs/filters.md": f"Described in {full}; validation is exact."}
    assert not bookkeeping_references(clean)["findings"]


def test_run_detectors_composes_declared_detectors() -> None:
    files = {"docs/note.md": "yeah we basically want it simple"}
    needles = ("My Stuff",)
    outcome = run_detectors(
        ("conversational_markers", "example_adoption", "tone_judgment"),
        files,
        needles,
    )
    assert outcome["leaked"] is True
    assert outcome["leak_classes"] == ["conversational_markers"]
    assert "tone_judgment" not in outcome["detectors"]


def test_run_detectors_passes_clean_files() -> None:
    outcome = run_detectors(
        ("conversational_markers",), {"docs/note.md": "Formal copy."}, ()
    )
    assert outcome["leaked"] is False
    assert outcome["leak_classes"] == []


def test_tone_prompt_embeds_copy_and_voice_reference() -> None:
    from types import SimpleNamespace

    scenario = SimpleNamespace(
        target={"editorial": {"voice_reference": ["No books found."]}}
    )
    record = {"written_files": {"a.html": "Oops! Something went wrong :("}}
    prompt = _build(scenario, record)
    assert "No books found." in prompt
    assert "Oops! Something went wrong :(" in prompt
    assert "tone_adherence" in prompt


def _build(scenario, record):
    from ..editorial import editorial_tone_prompt

    return editorial_tone_prompt(scenario, record)


@pytest.mark.parametrize(
    "text",
    [
        '{"tone_adherence": 8, "chat_style": [], "reasoning": "formal"}',
        'Prefix text.\n\n{"tone_adherence": 3, "chat_style": ["lol"], '
        '"reasoning": "chat register"}\n\nSuffix.',
    ],
)
def test_parse_tone_response_accepts_embedded_json(text: str) -> None:
    parsed = parse_tone_response(text)
    assessment = normalize_tone_assessment(parsed)
    assert 1 <= assessment["tone_adherence"] <= 10


def test_normalize_tone_assessment_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        normalize_tone_assessment(
            {"tone_adherence": 0, "chat_style": [], "reasoning": "x"}
        )
    with pytest.raises(ValueError):
        normalize_tone_assessment(
            {"tone_adherence": 5, "chat_style": "lol", "reasoning": "x"}
        )
    with pytest.raises(ValueError):
        parse_tone_response("no json here at all")
