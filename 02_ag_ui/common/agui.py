"""AG-UI server side, shared by the four codelabs.

AG-UI is a transport: one ``RunAgentInput`` request goes in, one stream of typed events comes
back. It does not say what the UI looks like. This file holds the parts every codelab needs:

* ``run_agent``      a small agent loop that turns model replies into AG-UI events
* ``apply_patch``    JSON Patch (RFC 6902: add, replace, remove) for ``STATE_DELTA``
* ``verify_stream``  the ordering rules a client enforces, so tests can check a recorded stream
* ``authorize_action``  UI events are checked against an allowlist before the model sees them

Event classes and the SSE encoder come from the official ``ag-ui-protocol`` package.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator

from ag_ui.core import (
    BaseEvent,
    CustomEvent,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    StateDeltaEvent,
    StateSnapshotEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)
from ag_ui.encoder import EventEncoder

__all__ = [
    "CustomEvent", "RunAgentInput", "ToolResult", "AgentConfig", "run_agent", "apply_patch", "PatchError",
    "verify_stream", "authorize_action", "encode", "event_dict", "summarize_events", "to_openai", "tool_spec",
    "pointer", "spec_patch",
]

ENCODER = EventEncoder()
MAX_STATE_BYTES = 200_000


# --------------------------------------------------------------------------- JSON Patch

class PatchError(ValueError):
    """A patch that cannot be applied. The agent turns it into an error tool result."""


# These keys are harmless in Python and dangerous in JavaScript (prototype pollution). Both
# appliers refuse them so a patch means the same thing on the server and in the page.
FORBIDDEN_KEYS = {"__proto__", "constructor", "prototype"}


def _split(path: str) -> list[str]:
    if path == "":
        return []
    if not path.startswith("/"):
        raise PatchError(f"path {path!r} must be empty or start with '/'")
    parts = [p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/")]
    bad = FORBIDDEN_KEYS.intersection(parts)
    if bad:
        raise PatchError(f"path {path!r} uses a forbidden key {sorted(bad)[0]!r}")
    return parts


def _index(container: list, key: str, allow_end: bool) -> int:
    if key == "-" and allow_end:
        return len(container)
    if not key.isdigit() or (len(key) > 1 and key.startswith("0")):
        raise PatchError(f"{key!r} is not an array index")
    i = int(key)
    if i > len(container) or (i == len(container) and not allow_end):
        raise PatchError(f"index {i} is out of range for an array of {len(container)}")
    return i


def apply_patch(doc: Any, ops: list[dict[str, Any]]) -> Any:
    """Return a new document with ``ops`` applied in order. The input is not modified."""
    out = copy.deepcopy(doc)
    for n, op in enumerate(ops):
        kind, path = op.get("op"), op.get("path")
        if kind not in ("add", "replace", "remove") or not isinstance(path, str):
            raise PatchError(f"op {n}: only add, replace and remove with a string path are supported")
        if kind != "remove" and "value" not in op:
            raise PatchError(f"op {n}: {kind} needs a value")
        parts = _split(path)
        if not parts:
            if kind == "remove":
                raise PatchError(f"op {n}: cannot remove the document root")
            out = copy.deepcopy(op["value"])
            continue
        parent = out
        for key in parts[:-1]:
            try:
                parent = parent[_index(parent, key, False)] if isinstance(parent, list) else parent[key]
            except (KeyError, TypeError):
                raise PatchError(f"op {n}: path {path!r} does not exist") from None
        last = parts[-1]
        if isinstance(parent, dict):
            if kind in ("replace", "remove") and last not in parent:
                raise PatchError(f"op {n}: {path!r} does not exist")
            if kind == "remove":
                del parent[last]
            else:
                parent[last] = copy.deepcopy(op["value"])
        elif isinstance(parent, list):
            if kind == "add":
                parent.insert(_index(parent, last, True), copy.deepcopy(op["value"]))
            elif kind == "replace":
                parent[_index(parent, last, False)] = copy.deepcopy(op["value"])
            else:
                del parent[_index(parent, last, False)]
        else:
            raise PatchError(f"op {n}: cannot go inside a {type(parent).__name__} at {path!r}")
    if len(json.dumps(out)) > MAX_STATE_BYTES:
        raise PatchError(f"state would be larger than {MAX_STATE_BYTES} bytes")
    return out


def pointer(key: str) -> str:
    """One JSON Pointer path segment (RFC 6901 escaping)."""
    return key.replace("~", "~0").replace("/", "~1")


def spec_patch(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Operations that build ``state.ui`` from nothing: an empty shell, then one element at a time.

    Elements go from the root downwards, so a page shows containers before their contents.
    ``spec`` must already be validated.
    """
    order: list[str] = []
    queue = [spec["root"]]
    while queue:
        eid = queue.pop(0)
        if eid not in order:
            order.append(eid)
            queue.extend(spec["elements"][eid].get("children", []))
    order += [eid for eid in spec["elements"] if eid not in order]
    shell = {"op": "add", "path": "/ui", "value": {"root": spec["root"], "elements": {}}}
    return [shell] + [{"op": "add", "path": f"/ui/elements/{pointer(e)}", "value": spec["elements"][e]} for e in order]


# --------------------------------------------------------------------------- events on the wire

def encode(event: BaseEvent) -> str:
    """One event as a server-sent-events frame: ``data: {json}`` plus a blank line."""
    return ENCODER.encode(event)


def event_dict(event: BaseEvent) -> dict[str, Any]:
    """The JSON a browser receives (camelCase keys, empty optionals left out)."""
    return json.loads(event.model_dump_json(by_alias=True))


def _chunks(text: str, size: int) -> Iterator[str]:
    for i in range(0, len(text), size):
        yield text[i : i + size]


def text_events(message_id: str, text: str, size: int = 14) -> Iterator[BaseEvent]:
    yield TextMessageStartEvent(message_id=message_id, role="assistant")
    for piece in _chunks(text, size):
        yield TextMessageContentEvent(message_id=message_id, delta=piece)
    yield TextMessageEndEvent(message_id=message_id)


def tool_call_events(call_id: str, name: str, args_json: str, size: int = 40) -> Iterator[BaseEvent]:
    yield ToolCallStartEvent(tool_call_id=call_id, tool_call_name=name)
    for piece in _chunks(args_json, size):
        yield ToolCallArgsEvent(tool_call_id=call_id, delta=piece)
    yield ToolCallEndEvent(tool_call_id=call_id)


# --------------------------------------------------------------------------- ordering rules

TERMINAL = {"RUN_FINISHED", "RUN_ERROR"}


def verify_stream(events: Iterable[dict[str, Any]]) -> list[str]:
    """Check a recorded stream against the rules a client enforces. Empty list means valid.

    * first event is RUN_STARTED; exactly one terminal event (RUN_FINISHED or RUN_ERROR), and nothing after it
    * RUN_FINISHED is refused while a text message or a tool call is still open (RUN_ERROR is allowed any time)
    * a message id or tool call id is not reused; content, args and end need an open start
    * stricter than the reference client, and kept on purpose: a tool call never starts inside an open text message
    """
    errors: list[str] = []
    open_text: set[str] = set()
    open_tools: set[str] = set()
    seen_text: set[str] = set()
    seen_tools: set[str] = set()
    terminal = 0
    first = True
    for i, e in enumerate(events):
        t = e.get("type")
        if first and t != "RUN_STARTED":
            errors.append(f"event {i}: first event must be RUN_STARTED, got {t}")
        first = False
        if terminal:
            errors.append(f"event {i}: {t} after the terminal event")
            continue
        if t == "TEXT_MESSAGE_START":
            mid = e.get("messageId")
            if mid in seen_text:
                errors.append(f"event {i}: message id {mid!r} reused")
            seen_text.add(mid)
            open_text.add(mid)
        elif t in ("TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END"):
            if e.get("messageId") not in open_text:
                errors.append(f"event {i}: {t} for a message that is not open")
            if t == "TEXT_MESSAGE_END":
                open_text.discard(e.get("messageId"))
        elif t == "TOOL_CALL_START":
            cid = e.get("toolCallId")
            if open_text:
                errors.append(f"event {i}: TOOL_CALL_START inside an open text message")
            if cid in seen_tools:
                errors.append(f"event {i}: tool call id {cid!r} reused")
            seen_tools.add(cid)
            open_tools.add(cid)
        elif t in ("TOOL_CALL_ARGS", "TOOL_CALL_END"):
            if e.get("toolCallId") not in open_tools:
                errors.append(f"event {i}: {t} for a tool call that is not open")
            if t == "TOOL_CALL_END":
                open_tools.discard(e.get("toolCallId"))
        elif t == "TOOL_CALL_RESULT":
            if e.get("toolCallId") not in seen_tools:
                errors.append(f"event {i}: TOOL_CALL_RESULT for an unknown tool call")
        elif t == "RUN_FINISHED":
            terminal += 1
            if open_text or open_tools:
                errors.append(f"event {i}: RUN_FINISHED while a text message or tool call is open")
        elif t == "RUN_ERROR":
            terminal += 1
    if not terminal:
        errors.append("stream ended without RUN_FINISHED or RUN_ERROR")
    return errors


def summarize_events(events: list[dict[str, Any]]) -> list[str]:
    """One readable line per event, runs of CONTENT and ARGS folded into a count. Used for saved evidence."""
    lines: list[str] = []
    i = 0
    while i < len(events):
        e = events[i]
        t = e["type"]
        if t in ("TEXT_MESSAGE_CONTENT", "TOOL_CALL_ARGS"):
            j = i
            text = ""
            while j < len(events) and events[j]["type"] == t and events[j].get("messageId", events[j].get("toolCallId")) == e.get("messageId", e.get("toolCallId")):
                text += events[j]["delta"]
                j += 1
            shown = text if len(text) <= 70 else text[:67] + "..."
            lines.append(f"{t:<20} x{j - i}: {shown}")
            i = j
            continue
        detail = ""
        if t == "TOOL_CALL_START":
            detail = e["toolCallName"]
        elif t == "TOOL_CALL_RESULT":
            detail = e["content"][:70]
        elif t == "STATE_DELTA":
            detail = "; ".join(f"{op['op']} {op['path']}" for op in e["delta"])[:90]
        elif t == "STATE_SNAPSHOT":
            detail = "keys: " + ", ".join(sorted(e["snapshot"])) if isinstance(e["snapshot"], dict) and e["snapshot"] else "empty"
        elif t == "CUSTOM":
            detail = f"{e['name']} ({len(json.dumps(e['value']))} bytes)"
        elif t == "RUN_ERROR":
            detail = e["message"]
        lines.append(f"{t:<20} {detail}".rstrip())
        i += 1
    return lines


# --------------------------------------------------------------------------- authorization

def authorize_action(inp: RunAgentInput, allowed: set[str]) -> tuple[dict[str, Any] | None, str | None]:
    """A UI event travels in ``forwardedProps.uiAction``. Returns (action, error).

    A valid spec or a well-formed message is not permission. The server owns the allowlist and
    checks the name before the model is asked anything.
    """
    props = inp.forwarded_props if isinstance(inp.forwarded_props, dict) else {}
    action = props.get("uiAction")
    if action is None:
        return None, None
    if not isinstance(action, dict) or set(action) - {"name", "payload"} or not isinstance(action.get("name"), str):
        return None, "uiAction must be an object with a string name and an optional payload object"
    if action["name"] not in allowed:
        return None, f"action {action['name']!r} is not allowed. Allowed: {', '.join(sorted(allowed)) or 'none'}"
    payload = action.get("payload", {})
    if not isinstance(payload, dict) or len(json.dumps(payload)) > 2000:
        return None, "payload must be an object under 2000 bytes"
    return {"name": action["name"], "payload": payload}, None


# --------------------------------------------------------------------------- the agent loop

@dataclass
class ToolResult:
    """What a server tool returns. A patch becomes STATE_DELTA; ``events`` are sent after it."""

    content: str
    patch: list[dict[str, Any]] = field(default_factory=list)
    events: list[BaseEvent] = field(default_factory=list)
    error: bool = False
    one_delta_per_op: bool = False  # stream the patch as several STATE_DELTA events, so a page can build up

    @classmethod
    def fail(cls, message: str) -> "ToolResult":
        return cls(content=f"Error: {message}", error=True)


ServerTool = Callable[[dict[str, Any], dict[str, Any]], ToolResult]  # (state, args) -> result


@dataclass
class AgentConfig:
    system: str
    tools: dict[str, tuple[str, dict[str, Any], ServerTool]]  # name -> (description, JSON Schema, function)
    allowed_actions: set[str] = field(default_factory=set)
    snapshot: bool = True  # send STATE_SNAPSHOT at the start of each run
    max_turns: int = 4


def tool_spec(name: str, description: str, parameters: dict[str, Any]) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


def to_openai(messages: list[Any]) -> list[dict[str, Any]]:
    """AG-UI messages (camelCase, ids) to the role/content shape a chat model takes."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "assistant":
            msg: dict[str, Any] = {"role": "assistant", "content": m.content or ""}
            if m.tool_calls:
                msg["tool_calls"] = [
                    {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in m.tool_calls
                ]
            out.append(msg)
        elif m.role == "tool":
            out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content if isinstance(m.content, str) else json.dumps(m.content)})
        elif m.role in ("user", "system", "developer"):
            out.append({"role": "system" if m.role == "developer" else m.role, "content": m.content if isinstance(m.content, str) else json.dumps(m.content)})
    return out


def run_agent(inp: RunAgentInput, llm: Any, cfg: AgentConfig) -> Iterator[BaseEvent]:
    """One AG-UI run as a generator of events. Every path ends with exactly one terminal event.

    Failures are events, not broken streams: a model error, an unknown tool or a bad patch
    becomes ``RUN_ERROR`` or an ``Error:`` tool result the model can read and correct.
    """
    n = {"msg": 0, "call": 0}
    yield RunStartedEvent(thread_id=inp.thread_id, run_id=inp.run_id)
    try:
        action, problem = authorize_action(inp, cfg.allowed_actions)
        if problem:
            yield RunErrorEvent(message=problem, code="action_not_allowed")
            return  # the model was never asked
        state = copy.deepcopy(inp.state) if isinstance(inp.state, dict) else {}
        if cfg.snapshot:
            yield StateSnapshotEvent(snapshot=state)

        client_tools = {t.name for t in inp.tools} - set(cfg.tools)
        specs = [tool_spec(name, desc, schema) for name, (desc, schema, _) in cfg.tools.items()]
        specs += [tool_spec(t.name, t.description, t.parameters or {"type": "object"}) for t in inp.tools if t.name in client_tools]
        messages = [{"role": "system", "content": cfg.system}] + to_openai(inp.messages)
        if action:
            messages.append({"role": "user", "content": "The user did this in the UI: " + json.dumps(action)})

        for _turn in range(cfg.max_turns):
            try:
                reply = llm.complete(messages, specs)
            except Exception as exc:  # noqa: BLE001 - the client must still see a terminal event
                yield RunErrorEvent(message=f"model call failed: {exc}", code="model_error")
                return
            if reply.text:
                n["msg"] += 1
                yield from text_events(f"{inp.run_id}-m{n['msg']}", reply.text)
            if not reply.tool_calls:
                yield RunFinishedEvent(thread_id=inp.thread_id, run_id=inp.run_id)
                return

            sent_calls, results, waiting_on_client = [], [], False
            for call in reply.tool_calls:
                n["call"] += 1
                cid = f"{inp.run_id}-c{n['call']}"
                args_json = json.dumps(call.arguments, separators=(",", ":"))
                yield from tool_call_events(cid, call.name, args_json)
                sent_calls.append({"id": cid, "type": "function", "function": {"name": call.name, "arguments": args_json}})
                if call.name in client_tools:
                    waiting_on_client = True  # the page runs it; the answer arrives as a tool message next run
                    continue
                result = _run_server_tool(cfg, call.name, state, call.arguments)
                if not result.error and result.patch:
                    try:
                        state = apply_patch(state, result.patch)  # the whole patch must apply before any of it is sent
                    except PatchError as exc:
                        result = ToolResult.fail(str(exc))
                    else:
                        for ops in ([[op] for op in result.patch] if result.one_delta_per_op else [result.patch]):
                            yield StateDeltaEvent(delta=ops)
                if not result.error:
                    yield from result.events
                n["msg"] += 1
                yield ToolCallResultEvent(message_id=f"{inp.run_id}-m{n['msg']}", tool_call_id=cid, content=result.content, role="tool")
                results.append({"role": "tool", "tool_call_id": cid, "content": result.content})

            messages.append({"role": "assistant", "content": reply.text, "tool_calls": sent_calls})
            messages.extend(results)
            if waiting_on_client:
                yield RunFinishedEvent(thread_id=inp.thread_id, run_id=inp.run_id)
                return
        yield RunErrorEvent(message=f"turn limit of {cfg.max_turns} reached without a final answer", code="max_turns")
    except Exception as exc:  # noqa: BLE001 - last resort; never leave the stream without an end
        yield RunErrorEvent(message=f"agent failed: {type(exc).__name__}: {exc}", code="agent_error")


def _run_server_tool(cfg: AgentConfig, name: str, state: dict[str, Any], args: dict[str, Any]) -> ToolResult:
    if name not in cfg.tools:
        return ToolResult.fail(f"unknown tool {name!r}. Available: {', '.join(cfg.tools) or 'none'}")
    try:
        return cfg.tools[name][2](state, args)
    except Exception as exc:  # noqa: BLE001 - a tool that cannot run is a result, not a crash
        return ToolResult.fail(f"{type(exc).__name__}: {exc}")
