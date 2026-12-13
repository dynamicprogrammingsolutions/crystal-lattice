"""Render instruction text using the same public helper as the Bash tool."""

from typing import TYPE_CHECKING

from claude_tools.instructions import bash_instruction_values, render_template

if TYPE_CHECKING:
    CONFIG = {}

SYSTEM_MESSAGE_VALUE = render_template(
    str(CONFIG.get("tool_usage_template", "")),
    bash_instruction_values(CONFIG),
)
