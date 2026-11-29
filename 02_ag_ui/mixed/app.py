"""AG-UI, mixed mode: catalog components from shared state, one generated region, one client tool.

Three things share one page and one event stream:

* ``state.ui``: catalog elements plus exactly one ``GeneratedView`` (model HTML, sandboxed)
* ``confirm_order``: a *client* tool. The page declares it, the model calls it, the run ends,
  the page asks the user, and the answer comes back as a tool message on the next run
* ``record_order``: a server tool that changes state. The model may ask for it at any time; it
  runs only when the message that started this run is the user's confirmation of that exact order
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import agui  # noqa: E402
from serve import make_app  # noqa: E402

from shared.catalog.catalog import ALL_TYPES, catalog_prompt, check_actions, validate_spec  # noqa: E402
from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

ALLOWED_ACTIONS = {"price_pick"}
MAX_HTML = 20_000

CONFIRM_TOOL = {
    "name": "confirm_order",
    "description": "Ask the user, in the page, to confirm an order before it is recorded.",
    "parameters": {
        "type": "object",
        "properties": {"item": {"type": "string"}, "price": {"type": "number"}},
        "required": ["item", "price"],
    },
}

SYSTEM = "\n".join(
    [
        "You run a lemonade order page. Call render_ui with a spec {root, elements:{id:{type,props,children}}}. "
        "Include exactly one GeneratedView for the interactive part; it reports with: " + FRAME_SDK_JS +
        " The only action accepted is 'price_pick' with payload {price}.",
        *catalog_prompt(ALL_TYPES).splitlines()[1:-1],
        "Before record_order, always call confirm_order and wait for the user's answer.",
    ]
)

NEEDS_CONFIRMATION = "record_order needs the user's confirmation first; call confirm_order"


def render_ui(state: dict, args: dict) -> agui.ToolResult:
    spec = args.get("spec")
    errors = validate_spec(spec, ALL_TYPES) or check_actions(spec, ALLOWED_ACTIONS)
    if not errors:
        generated = [e for e in spec["elements"].values() if e["type"] == "GeneratedView"]
        if len(generated) != 1:
            errors = [f"a mixed page needs exactly one GeneratedView, found {len(generated)}"]
        elif len(generated[0]["props"]["html"]) > MAX_HTML:
            errors = [f"GeneratedView html is over {MAX_HTML} characters"]
    if errors:
        return agui.ToolResult.fail("; ".join(errors))
    patch = [] if "orders" in state else [{"op": "add", "path": "/orders", "value": []}]
    if "ui" in state:
        patch.append({"op": "replace", "path": "/ui", "value": spec})
    else:
        patch += agui.spec_patch(spec)
    return agui.ToolResult(f"ok: {len(spec['elements'])} elements", patch=patch, one_delta_per_op=True)


def update_element(state: dict, args: dict) -> agui.ToolResult:
    eid, props = args.get("id"), args.get("props")
    elements = (state.get("ui") or {}).get("elements", {})
    if eid not in elements:
        return agui.ToolResult.fail(f"there is no element {eid!r} to update")
    if elements[eid].get("type") == "GeneratedView":
        return agui.ToolResult.fail("the generated region can only be set by render_ui")
    candidate = {**state["ui"], "elements": {**elements, eid: {**elements[eid], "props": props}}}
    errors = validate_spec(candidate, ALL_TYPES) or check_actions(candidate, ALLOWED_ACTIONS)
    if errors:
        return agui.ToolResult.fail("; ".join(errors))
    return agui.ToolResult("ok", patch=[{"op": "replace", "path": f"/ui/elements/{agui.pointer(eid)}/props", "value": props}])


def confirmed_order(inp: agui.RunAgentInput) -> tuple[dict | None, str]:
    """The order the user confirmed in the message that started this run, or (None, why not)."""
    last = inp.messages[-1] if inp.messages else None
    if last is None or last.role != "tool":
        return None, NEEDS_CONFIRMATION
    asked = next(
        (c for m in inp.messages if m.role == "assistant" for c in (m.tool_calls or []) if c.id == last.tool_call_id),
        None,
    )
    if asked is None or asked.function.name != CONFIRM_TOOL["name"]:
        return None, NEEDS_CONFIRMATION
    try:
        order, answer = json.loads(asked.function.arguments), json.loads(last.content)
        if answer.get("confirmed") is not True:
            return None, "the user did not confirm this order"
        return {"item": order["item"], "price": order["price"]}, ""
    except (ValueError, TypeError, KeyError, AttributeError):
        return None, "the confirmation could not be read"


def build_config(inp: agui.RunAgentInput) -> agui.AgentConfig:
    """Built per request, because record_order has to look at this request's history."""
    spent = False  # one confirmation records one order

    def record_order(state: dict, args: dict) -> agui.ToolResult:
        nonlocal spent
        order, why = confirmed_order(inp)
        if order is None:
            return agui.ToolResult.fail(why)
        if spent:
            return agui.ToolResult.fail("that confirmation has already been used")
        if {"item": args.get("item"), "price": args.get("price")} != order:
            return agui.ToolResult.fail(f"this does not match what the user confirmed: {json.dumps(order)}")
        spent = True
        patch = [] if "orders" in state else [{"op": "add", "path": "/orders", "value": []}]
        return agui.ToolResult("ok: order recorded", patch=patch + [{"op": "add", "path": "/orders/-", "value": order}])

    tools = {
        "render_ui": ("Create the page.", {"type": "object", "properties": {"spec": {"type": "object"}}, "required": ["spec"]}, render_ui),
        "update_element": (
            "Replace the props of one catalog element.",
            {"type": "object", "properties": {"id": {"type": "string"}, "props": {"type": "object"}}, "required": ["id", "props"]},
            update_element,
        ),
        "record_order": ("Record an order the user has confirmed.", CONFIRM_TOOL["parameters"], record_order),
    }
    return agui.AgentConfig(system=SYSTEM, tools=tools, allowed_actions=set(ALLOWED_ACTIONS))


def build_app(llm):
    return make_app(
        "AG-UI / mixed mode",
        "Scripted/offline model: it replays a fixed script whatever you type.",
        llm, build_config, {"mode": "mixed", "clientTools": [CONFIRM_TOOL]},
    )
