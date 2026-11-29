"""A2UI, declarative mode: the layout is described as messages against a fixed catalog.

Three things in this file:
1. a hand-written stream, applied message by message, so forward references show up as placeholders;
2. a model-written stream with a correction loop: schema errors go back to the model as text;
3. an action round trip: the page sends an action, the server checks its allowlist, the agent answers
   with an updateDataModel message.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import a2ui  # noqa: E402
from shared.correction import generate_validated  # noqa: E402

SID = "contact"
ALLOWED_ACTIONS = {"submit_contact"}  # the server's list. The UI cannot add to it.


# ---------------------------------------------------------------- 1. a hand-written stream


def contact_form_stream() -> list[list[dict]]:
    """Three network chunks. The first names children that have not arrived yet (forward references)."""
    a = [
        a2ui.create_surface(SID),
        a2ui.update_components(SID, [
            {"id": "root", "component": "Card", "child": "form"},
            {"id": "form", "component": "Column", "children": ["title", "name", "email", "send", "status"]},
            {"id": "title", "component": "Text", "text": "Contact us", "variant": "h2"},
        ]),
    ]
    b = [a2ui.update_components(SID, [
        {"id": "name", "component": "TextField", "label": "Your name", "value": {"path": "/contact/name"}},
        {"id": "email", "component": "TextField", "label": "Email", "value": {"path": "/contact/email"}},
    ])]
    c = [
        a2ui.update_components(SID, [
            {"id": "send_label", "component": "Text", "text": "Send"},
            {"id": "send", "component": "Button", "child": "send_label", "variant": "primary",
             "action": {"event": {"name": "submit_contact", "context": {"name": {"path": "/contact/name"}, "email": {"path": "/contact/email"}}}}},
            {"id": "status", "component": "Text", "text": {"path": "/status"}, "variant": "caption"},
        ]),
        a2ui.update_data_model(SID, "/", {"contact": {"name": "", "email": ""}, "status": ""}),
    ]
    return [a, b, c]


def play(chunks: list[list[dict]], store: a2ui.SurfaceStore, on_chunk=None) -> None:
    """Validate and apply each message. An invalid message is rejected, not applied."""
    for i, chunk in enumerate(chunks):
        for message in chunk:
            errors = a2ui.validate(message, require_root=False)
            if errors:
                raise ValueError(f"chunk {i}: {errors[0]}")
            store.apply(message)
        if on_chunk:
            on_chunk(i, store)


def placeholders(store: a2ui.SurfaceStore, sid: str = SID) -> list[str]:
    """Child ids that are referenced but not defined yet."""
    s = store.get(sid)
    wanted = set()
    for c in s.components.values():
        wanted |= set(c.get("children", [])) | ({c["child"]} if "child" in c else set())
    return sorted(wanted - set(s.components))


# ---------------------------------------------------------------- 2. model-written stream


def catalog_prompt() -> str:
    """Built from the official catalog file, so the prompt cannot drift from the validator."""
    cat = json.loads((a2ui.SCHEMA_DIR / "catalog.json").read_text(encoding="utf-8"))
    lines = ["You write A2UI v0.9.1 messages as JSON Lines, one message per line, nothing else.",
             "Order: createSurface, updateComponents (flat list, one component with id 'root'), updateDataModel.",
             f"Use catalogId {a2ui.BASIC_CATALOG_ID} and version {a2ui.VERSION}.",
             "A Button needs child (a Text id) and action.event.name. Bind fields with {\"path\": \"/pointer\"}.",
             "Components in this catalog:"]
    for name, spec in cat["components"].items():
        props, req = [], []
        for part in spec.get("allOf", []):
            props += [p for p in part.get("properties", {}) if p not in ("component",)]
            req += [r for r in part.get("required", []) if r not in ("component",)]
        lines.append(f"- {name}: properties {', '.join(props) or '-'}; required {', '.join(req) or '-'}")
    return "\n".join(lines)


def parse_jsonl(text: str) -> list[dict]:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {n} is not valid JSON: {exc}") from exc
    return out


def validate_stream(messages: list[dict]) -> list[str]:
    """Schema errors per message, plus whole-stream checks: createSurface first, a root, no dangling child ids."""
    errors: list[str] = []
    if not messages:
        return ["no messages"]
    if a2ui.message_type(messages[0]) != "createSurface":
        errors.append("the first message must be createSurface")
    store = a2ui.SurfaceStore()
    for i, m in enumerate(messages):
        problems = a2ui.validate(m, require_root=False)
        errors += [f"message {i + 1}: {e}" for e in problems]
        if not problems:  # apply what is valid so reference errors can be reported in the same round
            try:
                store.apply(m)
            except KeyError as exc:
                errors.append(f"message {i + 1}: {exc}")
    for sid, surf in store.surfaces.items():
        if "root" not in surf.components:
            errors.append(f"surface '{sid}' has no component with id 'root'")
        errors += [f"component '{c}' is referenced but never defined" for c in placeholders(store, sid)]
    return errors


def ask_model(llm, prompt: str):
    """Correction loop over whole streams. Returns (messages or None, attempts)."""
    outcome = generate_validated(
        llm,
        [{"role": "system", "content": catalog_prompt()}, {"role": "user", "content": prompt}],
        validate_stream,
        parse=parse_jsonl,
    )
    return outcome.value, outcome.attempts


# ---------------------------------------------------------------- 3. actions


def agent_on_action(action: dict, store: a2ui.SurfaceStore) -> list[dict]:
    """Server side of a click. Authorization first; the agent's answer is a data update, never code."""
    ok, reason = a2ui.handle_action(action, ALLOWED_ACTIONS)
    if not ok:
        return [a2ui.update_data_model(action.get("surfaceId", SID), "/status", f"Rejected: {reason}")]
    ctx = action.get("context", {})
    name = (ctx.get("name") or "friend").strip() or "friend"
    return [a2ui.update_data_model(action["surfaceId"], "/status", f"Thanks, {name}. We will write to {ctx.get('email') or 'you'}.")]
