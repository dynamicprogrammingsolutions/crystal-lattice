from __future__ import annotations

from ..configuration import selected_bundle
from ..handoffs import CanonicalHandoffWorkspaceFactory
from ..scenarios import SCENARIOS


def test_bounded_scenarios_have_the_retain_reference_fixture() -> None:
    bounded = [scenario for scenario in SCENARIOS if scenario.category == "handoff"]
    assert len(bounded) == 3
    for scenario in bounded:
        factory = CanonicalHandoffWorkspaceFactory(
            scenario=scenario,
            variant="with-plan",
            bundle=selected_bundle(),
        )
        text = factory.source_path.read_text(encoding="utf-8")
        assert "## Requirements checklist" in text
        assert "## Execution plan" in text
        assert "Status: Draft" in text


def test_incomplete_variant_derives_from_the_reference_fixture() -> None:
    scenario = next(
        scenario
        for scenario in SCENARIOS
        if scenario.scenario_id == "tg02-fastapi-pagination-handoff"
    )
    factory = CanonicalHandoffWorkspaceFactory(
        scenario=scenario,
        variant="incomplete",
        bundle=selected_bundle(),
    )
    from ..reference_variants import derive_reference_files

    reference = factory.source_path.read_text(encoding="utf-8")
    derived = derive_reference_files(factory.source_files, "incomplete")[
        f"tasks/20260919-{scenario.scenario_id}.md"
    ]

    # The incomplete variant is the reference file with the execution
    # plan stripped and the requirements gutted: a deterministic floor,
    # not a hand-authored alternative.
    assert "## Requirements checklist" in derived
    assert "*(removed for the negative control)*" in derived
    assert "## Execution plan" not in derived
    requirements_section = reference.split("## Requirements checklist", 1)[1]
    requirements_only = requirements_section.split("\n## ", 1)[0]
    for line in requirements_only.splitlines():
        if line.startswith("- ["):
            assert line not in derived
