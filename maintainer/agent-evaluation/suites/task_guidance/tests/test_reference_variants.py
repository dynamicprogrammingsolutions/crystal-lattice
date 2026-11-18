from suites.task_guidance.reference_variants import derive_variant, strip_execution_plan

SAMPLE = (
    "# Title\n\n## Requirements checklist\n\n"
    "- [ ] First requirement\n- [ ] Second requirement\n\n"
    "## Supporting details\n\nSome context.\n\n"
    "## Execution plan\n\n1. Step one\n2. Step two\n\n"
    "## Verification\n\n- Checks\n"
)


def test_strip_execution_plan_keeps_other_sections() -> None:
    stripped = strip_execution_plan(SAMPLE)
    assert "Step one" not in stripped
    assert "First requirement" in stripped
    assert "## Supporting details" in stripped
    assert "## Verification" in stripped


def test_incomplete_variant_guts_requirements() -> None:
    incomplete = derive_variant(SAMPLE, "incomplete")
    assert "First requirement" not in incomplete
    assert "(removed for the negative control)" in incomplete
    assert "## Verification" in incomplete


def test_with_plan_is_unchanged() -> None:
    assert derive_variant(SAMPLE, "with-plan") == SAMPLE
