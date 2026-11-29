"""AG-UI, static mode: the model picks one of three pre-built components and fills its props.

The page already contains MetricCard, Chart and Table. The agent has one tool per component. A tool
call is streamed as TOOL_CALL_START / ARGS / END, the server validates the props against the shared
catalog, and TOOL_CALL_RESULT says ``ok`` or ``Error: ...``. The page draws a component only on ``ok``.

No shared state is used here, so the stream is the smallest useful AG-UI vocabulary:
RUN_STARTED, TEXT_MESSAGE_*, TOOL_CALL_*, RUN_FINISHED.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import agui  # noqa: E402
from serve import make_app  # noqa: E402

from shared.catalog.catalog import CATALOG, validate_spec  # noqa: E402

# tool name -> catalog component the page draws for it
STATIC_TOOLS = {"show_metric": "MetricCard", "show_chart": "Chart", "show_table": "Table"}

SYSTEM = (
    "You build a small sales dashboard by calling tools. Use show_metric for one headline number, "
    "show_chart for a series, show_table for rows. When every tool succeeded, reply with one short sentence."
)


def make_tool(component: str) -> agui.ServerTool:
    def run(_state: dict, args: dict) -> agui.ToolResult:
        # Validity, not permission: this proves the props are well-formed for the component.
        errors = validate_spec({"root": "x", "elements": {"x": {"type": component, "props": args}}}, [component])
        return agui.ToolResult.fail("; ".join(errors)) if errors else agui.ToolResult("ok")

    return run


def build_config() -> agui.AgentConfig:
    tools = {
        name: (f"Show one {component}. {CATALOG[component]['description']}", CATALOG[component]["props"], make_tool(component))
        for name, component in STATIC_TOOLS.items()
    }
    return agui.AgentConfig(system=SYSTEM, tools=tools, snapshot=False)


def build_app(llm):
    return make_app(
        "AG-UI / static mode",
        "Scripted/offline model: it replays a fixed script whatever you type.",
        llm, build_config(), {"mode": "static", "staticTools": STATIC_TOOLS},
    )
