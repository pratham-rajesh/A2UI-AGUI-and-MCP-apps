"""AG-UI, declarative mode: the model describes a layout, the page draws it from shared state.

The UI is data in ``state.ui``: a flat element map checked against the shared catalog. The model
never says "draw". It changes state, and AG-UI delivers the change:

* ``render_ui(spec)``            validate, authorize action names, then stream the spec in as one
                                 STATE_DELTA (JSON Patch) per element
* ``update_element(id, props)``  one small STATE_DELTA that replaces one element's props

``state.ui`` comes back from the browser on every run, so it is untrusted input too: each change
re-validates the whole resulting spec before anything is sent.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import agui  # noqa: E402
from serve import make_app  # noqa: E402

from shared.catalog.catalog import catalog_prompt, check_actions, validate_spec  # noqa: E402

ALLOWED_ACTIONS = {"refresh_sales", "show_week"}  # the server's list; a spec cannot add to it

# catalog_prompt() is written for a JSON reply; keep only its catalog lines.
SYSTEM = "\n".join(
    [
        "You manage a sales dashboard. Call render_ui with a spec {root, elements:{id:{type,props,children}}} to build it, "
        "and update_element to change one element. Buttons may only name these actions: " + ", ".join(sorted(ALLOWED_ACTIONS)) + ".",
        *catalog_prompt().splitlines()[1:-1],
        "When the tools succeed, reply with one short sentence.",
    ]
)


def problems(spec) -> list[str]:
    """Two separate questions: is the spec well-formed, and does it only name permitted actions?"""
    errors = validate_spec(spec)
    return errors or check_actions(spec, ALLOWED_ACTIONS)


def render_ui(state: dict, args: dict) -> agui.ToolResult:
    spec = args.get("spec")
    errors = problems(spec)
    if errors:
        return agui.ToolResult.fail("; ".join(errors))
    if "ui" in state:
        return agui.ToolResult("ok: replaced the dashboard", patch=[{"op": "replace", "path": "/ui", "value": spec}])
    return agui.ToolResult(f"ok: {len(spec['elements'])} elements", patch=agui.spec_patch(spec), one_delta_per_op=True)


def update_element(state: dict, args: dict) -> agui.ToolResult:
    eid, props = args.get("id"), args.get("props")
    ui = state.get("ui")
    if not isinstance(ui, dict) or not isinstance(ui.get("elements"), dict) or eid not in ui["elements"]:
        return agui.ToolResult.fail(f"there is no element {eid!r} to update; call render_ui first")
    candidate = copy.deepcopy(ui)
    candidate["elements"][eid] = {**candidate["elements"][eid], "props": props}
    errors = problems(candidate)
    if errors:
        return agui.ToolResult.fail("; ".join(errors))
    return agui.ToolResult("ok", patch=[{"op": "replace", "path": f"/ui/elements/{agui.pointer(eid)}/props", "value": props}])


def build_config() -> agui.AgentConfig:
    tools = {
        "render_ui": ("Create or replace the dashboard.", {"type": "object", "properties": {"spec": {"type": "object"}}, "required": ["spec"]}, render_ui),
        "update_element": (
            "Replace the props of one existing element.",
            {"type": "object", "properties": {"id": {"type": "string"}, "props": {"type": "object"}}, "required": ["id", "props"]},
            update_element,
        ),
    }
    return agui.AgentConfig(system=SYSTEM, tools=tools, allowed_actions=set(ALLOWED_ACTIONS))


def build_app(llm):
    return make_app(
        "AG-UI / declarative mode",
        "Scripted/offline model: it replays a fixed script whatever you type.",
        llm, build_config(), {"mode": "declarative"},
    )
