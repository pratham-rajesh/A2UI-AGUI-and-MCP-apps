"""A2UI, static mode: the model picks one fixed component and fills its props.

The component trees below are written by us, ahead of time. The model never writes
A2UI. It calls a tool; the server turns the call into a minimal A2UI surface that
uses the Basic Catalog. A2UI is naturally declarative, so static mode is thin here:
all it adds is a fixed surface per tool.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import a2ui  # noqa: E402

SURFACE_ID = "static"

TOOLS = [
    {"type": "function", "function": {"name": "show_metric", "description": "Show one headline number.",
        "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "value": {"type": "string"}, "delta": {"type": "string"}}, "required": ["title", "value"]}}},
    {"type": "function", "function": {"name": "show_note", "description": "Show a titled note.",
        "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "text": {"type": "string"}}, "required": ["title", "text"]}}},
    {"type": "function", "function": {"name": "show_signup", "description": "Show an email sign-up box.",
        "parameters": {"type": "object", "properties": {"heading": {"type": "string"}}, "required": ["heading"]}}},
]


class UnknownTool(ValueError):
    pass


def surface_for(name: str, args: dict) -> list[dict]:
    """One fixed A2UI surface per tool. Only the data model changes with the arguments."""
    sid = SURFACE_ID
    if name == "show_metric":
        comps = [
            {"id": "root", "component": "Card", "child": "col"},
            {"id": "col", "component": "Column", "children": ["title", "value", "delta"]},
            {"id": "title", "component": "Text", "text": {"path": "/metric/title"}, "variant": "caption"},
            {"id": "value", "component": "Text", "text": {"path": "/metric/value"}, "variant": "h1"},
            {"id": "delta", "component": "Text", "text": {"path": "/metric/delta"}, "variant": "caption"},
        ]
        data = {"metric": {"title": args["title"], "value": args["value"], "delta": args.get("delta", "")}}
    elif name == "show_note":
        comps = [
            {"id": "root", "component": "Card", "child": "col"},
            {"id": "col", "component": "Column", "children": ["title", "text"]},
            {"id": "title", "component": "Text", "text": {"path": "/note/title"}, "variant": "h3"},
            {"id": "text", "component": "Text", "text": {"path": "/note/text"}},
        ]
        data = {"note": {"title": args["title"], "text": args["text"]}}
    elif name == "show_signup":
        comps = [
            {"id": "root", "component": "Card", "child": "col"},
            {"id": "col", "component": "Column", "children": ["heading", "email", "go"]},
            {"id": "heading", "component": "Text", "text": {"path": "/signup/heading"}, "variant": "h3"},
            {"id": "email", "component": "TextField", "label": "Email", "value": {"path": "/signup/email"}},
            {"id": "go_label", "component": "Text", "text": "Sign up"},
            {"id": "go", "component": "Button", "child": "go_label", "variant": "primary",
             "action": {"event": {"name": "signup", "context": {"email": {"path": "/signup/email"}}}}},
        ]
        data = {"signup": {"heading": args["heading"], "email": ""}}
    else:
        raise UnknownTool(f"no fixed component for tool {name!r}. Known: show_metric, show_note, show_signup")
    return [a2ui.create_surface(sid), a2ui.update_components(sid, comps), a2ui.update_data_model(sid, "/", data)]


def run(llm, prompt: str) -> tuple[list[dict], a2ui.SurfaceStore]:
    """One model turn. The model must answer with a tool call; anything else is an error result."""
    reply = llm.complete([{"role": "user", "content": prompt}], tools=TOOLS)
    if not reply.tool_calls:
        raise UnknownTool("the model did not choose a component")
    call = reply.tool_calls[0]
    messages = surface_for(call.name, call.arguments)
    problems = [e for m in messages for e in a2ui.validate(m)]
    if problems:  # our own templates must be valid; this catches a bad argument shape
        raise ValueError("; ".join(problems))
    store = a2ui.SurfaceStore()
    for m in messages:
        store.apply(m)
    return messages, store
