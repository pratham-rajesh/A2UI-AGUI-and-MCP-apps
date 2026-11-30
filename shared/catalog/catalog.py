"""The shared component catalog and its validator.

A spec is a flat element map, the shape A2UI, json-render and OpenUI all reduce to:

    {"root": "main",
     "elements": {"main": {"type": "Stack", "props": {}, "children": ["m1", "c1"]},
                  "m1":   {"type": "MetricCard", "props": {"title": "Sales", "value": "$120"}},
                  ...}}

The catalog says which types exist and what each prop must look like. Validation
returns a list of plain-language errors, which the correction loop sends back to
the model. A valid spec only proves the shape is allowed. It does not authorize
an action: ``check_actions`` is a separate step, and the server owns the allowlist.
"""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

STR = {"type": "string"}

# type name -> JSON Schema for props. Containers list "children" separately.
CATALOG: dict[str, dict[str, Any]] = {
    "Stack": {
        "description": "Vertical layout container.",
        "container": True,
        "props": {"type": "object", "properties": {"gap": {"type": "integer", "minimum": 0, "maximum": 48}}, "additionalProperties": False},
    },
    "Text": {
        "description": "A line of text.",
        "props": {
            "type": "object",
            "properties": {"text": STR, "variant": {"enum": ["heading", "body", "caption"]}},
            "required": ["text"],
            "additionalProperties": False,
        },
    },
    "MetricCard": {
        "description": "One headline number.",
        "props": {
            "type": "object",
            "properties": {"title": STR, "value": STR, "delta": STR},
            "required": ["title", "value"],
            "additionalProperties": False,
        },
    },
    "Chart": {
        "description": "A bar or line chart of one series.",
        "props": {
            "type": "object",
            "properties": {
                "kind": {"enum": ["bar", "line"]},
                "labels": {"type": "array", "items": STR, "minItems": 1},
                "values": {"type": "array", "items": {"type": "number"}, "minItems": 1},
                "title": STR,
            },
            "required": ["kind", "labels", "values"],
            "additionalProperties": False,
        },
    },
    "Table": {
        "description": "A table of strings.",
        "props": {
            "type": "object",
            "properties": {
                "columns": {"type": "array", "items": STR, "minItems": 1},
                "rows": {"type": "array", "items": {"type": "array", "items": {"type": ["string", "number"]}}},
            },
            "required": ["columns", "rows"],
            "additionalProperties": False,
        },
    },
    "ButtonRow": {
        "description": "Buttons that name an action. The server decides which names are allowed.",
        "props": {
            "type": "object",
            "properties": {
                "buttons": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "properties": {"label": STR, "action": STR},
                        "required": ["label", "action"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["buttons"],
            "additionalProperties": False,
        },
    },
    "Form": {
        "description": "Text fields plus a submit action.",
        "props": {
            "type": "object",
            "properties": {
                "fields": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "properties": {"name": STR, "label": STR},
                        "required": ["name", "label"],
                        "additionalProperties": False,
                    },
                },
                "submit_label": STR,
                "submit_action": STR,
            },
            "required": ["fields", "submit_action"],
            "additionalProperties": False,
        },
    },
    # Only the open-ended and mixed codelabs enable this one.
    "GeneratedView": {
        "description": "Model-written HTML, rendered only inside the sandbox.",
        "props": {
            "type": "object",
            "properties": {"title": STR, "html": STR},
            "required": ["html"],
            "additionalProperties": False,
        },
    },
}

CORE_TYPES = [t for t in CATALOG if t != "GeneratedView"]
ALL_TYPES = list(CATALOG)


def _validators() -> dict[str, Draft202012Validator]:
    return {name: Draft202012Validator(entry["props"]) for name, entry in CATALOG.items()}


_VALIDATORS = _validators()


def validate_spec(spec: Any, allowed_types: list[str] | None = None) -> list[str]:
    """Return a list of error strings. An empty list means the spec is valid."""
    allowed = allowed_types or CORE_TYPES
    if not isinstance(spec, dict):
        return ["spec must be a JSON object with 'root' and 'elements'"]
    elements = spec.get("elements")
    root = spec.get("root")
    if not isinstance(elements, dict) or not elements:
        return ["spec.elements must be a non-empty object keyed by element id"]
    if not isinstance(root, str) or root not in elements:
        return [f"spec.root {root!r} is not a key of spec.elements"]

    errors: list[str] = []
    for eid, el in elements.items():
        if not isinstance(el, dict):
            errors.append(f"elements.{eid}: must be an object")
            continue
        etype = el.get("type")
        if etype not in allowed:
            errors.append(f"elements.{eid}.type: {etype!r} is not in the catalog. Allowed: {', '.join(allowed)}")
            continue
        for err in _VALIDATORS[etype].iter_errors(el.get("props", {})):
            where = ".".join(str(p) for p in err.absolute_path)
            errors.append(f"elements.{eid}.props{'.' + where if where else ''}: {err.message[:120]}")
        kids = el.get("children", [])
        if not isinstance(kids, list) or not all(isinstance(kid, str) for kid in kids):
            errors.append(f"elements.{eid}.children: must be a list of element ids")
            continue
        if kids and not CATALOG[etype].get("container"):
            errors.append(f"elements.{eid}: {etype} cannot have children")
        for kid in kids:
            if kid not in elements:
                errors.append(f"elements.{eid}.children: unknown element id {kid!r}")
    errors.extend(_cycle_errors(elements, root))
    return errors


def _cycle_errors(elements: dict[str, Any], root: str) -> list[str]:
    seen: set[str] = set()

    def walk(eid: str, stack: tuple[str, ...]) -> list[str]:
        if eid in stack:
            return [f"cycle through element {eid!r}"]
        if eid in seen or eid not in elements:
            return []
        seen.add(eid)
        out: list[str] = []
        kids = elements[eid].get("children", []) if isinstance(elements[eid], dict) else []
        for kid in kids if isinstance(kids, list) else []:
            if not isinstance(kid, str):
                continue  # already reported
            out.extend(walk(kid, stack + (eid,)))
        return out

    return walk(root, ())


def collect_actions(spec: dict[str, Any]) -> list[str]:
    """Every action name a spec asks the user to be able to trigger."""
    names: list[str] = []
    for el in spec.get("elements", {}).values():
        props = el.get("props", {})
        names += [b.get("action") for b in props.get("buttons", []) if isinstance(b, dict)]
        if "submit_action" in props:
            names.append(props["submit_action"])
    return [n for n in names if isinstance(n, str)]


def check_actions(spec: dict[str, Any], allowed_actions: set[str]) -> list[str]:
    """Authorization, separate from validity: unknown action names are rejected."""
    return [
        f"action {n!r} is not allowed. Allowed: {', '.join(sorted(allowed_actions))}"
        for n in collect_actions(spec)
        if n not in allowed_actions
    ]


def catalog_prompt(allowed_types: list[str] | None = None) -> str:
    """A prompt fragment generated from the catalog, so the prompt cannot drift from the validator."""
    import json

    lines = ["Reply with one JSON object: {\"root\": id, \"elements\": {id: {\"type\", \"props\", \"children\"}}}.",
             "Allowed element types and their props (JSON Schema):"]
    for name in allowed_types or CORE_TYPES:
        entry = CATALOG[name]
        lines.append(f"- {name}: {entry['description']} props={json.dumps(entry['props'], separators=(',', ':'))}")
    lines.append("Only Stack may have children. Reply with JSON only.")
    return "\n".join(lines)
