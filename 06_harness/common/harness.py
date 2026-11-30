"""A small coding-agent loop with UI joined to it.

model -> tool call -> result -> next model turn, until the model answers in text.

Two ordinary tools read a sample workspace. A UI tool (``render_ui`` or ``render_html``) puts
something on screen: what it draws becomes an event, and the model gets back only "ok" or the
reasons for refusal. A user action on that UI comes back in as the next turn of the same loop.

This is a local stand-in written for these codelabs. It is not the TrueForge SDK.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from shared.catalog.catalog import catalog_prompt, check_actions, validate_spec  # noqa: E402

WORKSPACE = HERE.parent / "workspace"
SIX = ["Stack", "Text", "MetricCard", "Chart", "Table", "ButtonRow"]
MAX_FILE_CHARS = 4_000
MAX_HTML = 20_000


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    run: Callable[..., str]

    def schema(self) -> dict[str, Any]:
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": self.parameters}}


def _object(**properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


# --------------------------------------------------------------------------- workspace tools

def list_files() -> str:
    return "\n".join(sorted(p.name for p in WORKSPACE.iterdir() if p.is_file()))


def read_file(path: str) -> str:
    """Only files inside the workspace, whatever the model writes in ``path``."""
    target = (WORKSPACE / path).resolve()
    if not target.is_relative_to(WORKSPACE.resolve()):
        return f"Error: {path!r} is outside the workspace"
    if not target.is_file():
        return f"Error: there is no file {path!r}"
    return target.read_text(encoding="utf-8")[:MAX_FILE_CHARS]


WORKSPACE_TOOLS = [
    Tool("list_files", "List the files in the workspace.", _object(), list_files),
    Tool("read_file", "Read one workspace file.", _object(path={"type": "string"}), read_file),
]


# --------------------------------------------------------------------------- the loop

class Harness:
    def __init__(self, llm: Any, system: str, ui_tools: Callable[["Harness"], list[Tool]],
                 actions: dict[str, set[str]] | None = None, max_turns: int = 6):
        self.llm, self.max_turns = llm, max_turns
        self.tools = {t.name: t for t in [*WORKSPACE_TOOLS, *ui_tools(self)]}
        # Who may name which action: {"catalog": {...}, "frame": {...}}.
        self.actions = actions or {}
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
        self.events: list[dict[str, Any]] = []  # everything a screen needs, in order

    def emit(self, kind: str, **data: Any) -> None:
        self.events.append({"n": len(self.events), "kind": kind, **data})

    def ask(self, prompt: str) -> None:
        self.emit("user", text=prompt)
        self._run(prompt)

    def user_action(self, source: str, name: str, payload: dict[str, Any] | None = None) -> str | None:
        """An action from the UI. Returns why it was refused, or None after the loop has run."""
        payload = payload or {}
        if name not in self.actions.get(source, set()):
            why = f"action {name!r} is not allowed from the {source}"
        elif not isinstance(payload, dict) or len(json.dumps(payload)) > 2000:
            why = "payload must be a small object"
        else:
            self.emit("action", source=source, name=name, payload=payload)
            # Fixed wording around checked values: the UI cannot write instructions to the model.
            self._run(f"[ui action] {json.dumps({'name': name, 'payload': payload}, sort_keys=True)}")
            return None
        self.emit("refused", text=why)
        return why

    def _run(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})
        for _turn in range(self.max_turns):
            reply = self.llm.complete(list(self.messages), [t.schema() for t in self.tools.values()])
            message: dict[str, Any] = {"role": "assistant", "content": reply.text}
            if reply.tool_calls:
                message["tool_calls"] = [
                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                    for c in reply.tool_calls
                ]
            self.messages.append(message)
            if reply.text:
                self.emit("text", text=reply.text)
            if not reply.tool_calls:
                return
            for call in reply.tool_calls:
                result = self._call(call.name, call.arguments)
                self.emit("tool", name=call.name, ok=not result.startswith("Error:"), text=result.splitlines()[0] if result else "")
                self.messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        self.emit("error", text=f"turn limit of {self.max_turns} reached")

    def _call(self, name: str, arguments: Any) -> str:
        tool = self.tools.get(name)
        if tool is None:
            return f"Error: there is no tool {name!r}"
        if not isinstance(arguments, dict) or set(arguments) != set(tool.parameters["properties"]):
            return f"Error: {name} takes exactly these arguments: {', '.join(tool.parameters['properties']) or 'none'}"
        try:
            return tool.run(**arguments)
        except Exception as exc:  # noqa: BLE001 - a broken call must not end the loop
            return f"Error: {name} failed ({type(exc).__name__})"


# --------------------------------------------------------------------------- UI tools

def spec_tool(types: list[str], actions: set[str], rule: Callable[[dict], list[str]] = lambda spec: []):
    """``render_ui(spec)``: validate the shape, then the action names, then the codelab's rule."""

    def make(harness: Harness) -> list[Tool]:
        def render_ui(spec: dict) -> str:
            errors = validate_spec(spec, types) or check_actions(spec, actions) or rule(spec)
            if errors:
                return "Error: " + "; ".join(errors)
            harness.emit("ui", spec=spec)
            return "ok: drawn"

        return [Tool("render_ui", "Draw a UI spec {root, elements:{id:{type,props,children}}}.", _object(spec={"type": "object"}), render_ui)]

    return make


def html_tool(harness: Harness) -> list[Tool]:
    def render_html(title: str, html: str) -> str:
        if not isinstance(html, str) or not html.strip() or len(html) > MAX_HTML:
            return f"Error: html must be a non-empty string under {MAX_HTML} characters"
        harness.emit("html", title=str(title), html=html)
        return "ok: shown in the sandbox"

    return [Tool("render_html", "Show one self-contained HTML page in a sandbox.", _object(title={"type": "string"}, html={"type": "string"}), render_html)]


def system_prompt(intro: str, types: list[str], actions: set[str]) -> str:
    lines = catalog_prompt(types).splitlines()[1:-1]
    return "\n".join([intro, *lines, "Button actions allowed: " + (", ".join(sorted(actions)) or "none") + "."])
