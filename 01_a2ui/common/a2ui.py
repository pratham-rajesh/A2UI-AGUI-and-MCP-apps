"""A2UI messages, validation, surface state and a small renderer, shared by the four Part 01 codelabs.

Four ideas, kept apart on purpose:

* representation: the four envelope messages (createSurface, updateComponents,
  updateDataModel, deleteSurface). Structure (a flat component list) and data (a
  JSON Pointer addressed model) are separate messages.
* delivery: how the messages reach the client. Here a Python list; Part 02 and 03
  carry them over AG-UI and MCP.
* rendering: ``Surface`` keeps the state, ``render_surface_html`` draws a subset of
  the Basic Catalog plus an optional custom ``HtmlArtifact`` component.
* authorization: ``handle_action`` accepts an action only if its name is on the
  server's allowlist. A valid message is not permission to run anything.

The three JSON files in ../schema are the official v0.9.1 schemas from a2ui.org.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.render_html import CSS as BASE_CSS  # noqa: E402
from shared.sandbox.sandbox import (  # noqa: E402
    FRAME_SDK_JS,
    HOST_LISTENER_JS,
    sandbox_iframe,
    HOST_PAGE_CSP,
    validate_event,
)

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schema"
VERSION = "v0.9.1"
BASIC_CATALOG_ID = "https://a2ui.org/specification/v0_9/catalogs/basic/catalog.json"
HTML_CATALOG_ID = "https://genux.example/catalogs/basic-plus-html/v1"  # our own catalog: Basic + HtmlArtifact

# A custom catalog entry: how a catalog adds a component the Basic Catalog lacks.
HTML_ARTIFACT_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "component": {"const": "HtmlArtifact"},
        "title": {"type": "string"},
        "html": {"type": "string", "maxLength": 20000},
    },
    "required": ["id", "component", "html"],
    "additionalProperties": False,
}
CUSTOM_COMPONENTS = {"HtmlArtifact": HTML_ARTIFACT_SCHEMA}

# ------------------------------------------------------------------ the four messages


def create_surface(surface_id: str, catalog_id: str = BASIC_CATALOG_ID) -> dict:
    return {"version": VERSION, "createSurface": {"surfaceId": surface_id, "catalogId": catalog_id}}


def update_components(surface_id: str, components: list[dict]) -> dict:
    return {"version": VERSION, "updateComponents": {"surfaceId": surface_id, "components": list(components)}}


def update_data_model(surface_id: str, path: str = "/", value: Any = None) -> dict:
    return {"version": VERSION, "updateDataModel": {"surfaceId": surface_id, "path": path, "value": value}}


def delete_surface(surface_id: str) -> dict:
    return {"version": VERSION, "deleteSurface": {"surfaceId": surface_id}}


def message_type(message: dict) -> str | None:
    for key in ("createSurface", "updateComponents", "updateDataModel", "deleteSurface"):
        if key in message:
            return key
    return None


# ------------------------------------------------------------------ validation

_cache: dict[str, Any] = {}


def _load(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


def _schemas() -> dict[str, Any]:
    if not _cache:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource

        envelope, common, catalog = _load("server_to_client.json"), _load("common_types.json"), _load("catalog.json")
        # server_to_client.json refers to a sibling "catalog.json"; register the Basic Catalog under that name too.
        placeholder = envelope["$id"].rsplit("/", 1)[0] + "/catalog.json"
        registry = Registry().with_resources(
            [
                (envelope["$id"], Resource.from_contents(envelope)),
                (common["$id"], Resource.from_contents(common)),
                (catalog["$id"], Resource.from_contents(catalog)),
                (placeholder, Resource.from_contents(catalog)),
            ]
        )
        _cache.update(envelope=Draft202012Validator(envelope, registry=registry), registry=registry, catalog=catalog, Draft=Draft202012Validator)
    return _cache


def _component_error(component: dict, allow_custom: bool) -> str | None:
    """Check one component against its own catalog entry so the error names the real cause."""
    s = _schemas()
    name = component.get("component") if isinstance(component, dict) else None
    if allow_custom and name in CUSTOM_COMPONENTS:
        errs = list(s["Draft"](CUSTOM_COMPONENTS[name]).iter_errors(component))
        return f"{name}: {errs[0].message[:160]}" if errs else None
    if name not in s["catalog"]["components"]:
        known = ", ".join(sorted(s["catalog"]["components"]) + (list(CUSTOM_COMPONENTS) if allow_custom else []))
        return f"component {name!r} is not in the catalog. Known: {known}"
    entry = s["Draft"]({"$ref": f"{s['catalog']['$id']}#/components/{name}"}, registry=s["registry"])
    errs = list(entry.iter_errors(component))
    if not errs:
        return None
    weak = ("unevaluatedProperties", "additionalProperties")
    err = max(errs, key=lambda e: (len(e.absolute_path), e.validator not in weak))
    where = "/".join(str(p) for p in err.absolute_path)
    return f"{name} '{component.get('id')}'{' at ' + where if where else ''}: {err.message[:160]}"


def validate(message: Any, allow_custom: bool = False, require_root: bool = True) -> list[str]:
    """Return error strings (empty = valid). With ``allow_custom`` the HtmlArtifact component is accepted.

    ``require_root`` is for a single self-contained message. A later incremental update does not need to repeat the root."""
    from jsonschema.exceptions import best_match

    if not isinstance(message, dict):
        return ["message must be a JSON object"]
    mtype = message_type(message)
    if mtype is None:
        return ["message must carry one of createSurface, updateComponents, updateDataModel, deleteSurface"]
    probe = message
    if mtype == "updateComponents":
        body = message["updateComponents"]
        comps = body.get("components") if isinstance(body, dict) else None
        if isinstance(comps, list):
            errors = [e for c in comps if (e := _component_error(c, allow_custom))]
            ids = [c.get("id") for c in comps if isinstance(c, dict)]
            if require_root and "root" not in ids:
                errors.append("updateComponents must include a component with id 'root'")
            if len(ids) != len(set(ids)):
                errors.append("component ids must be unique within one updateComponents message")
            if errors:
                return errors
            # components are fine individually; check the envelope with a stand-in so the oneOf over the Basic Catalog does not fire
            probe = {**message, "updateComponents": {**body, "components": [{"id": "root", "component": "Text", "text": "x"}]}}
    err = best_match(_schemas()["envelope"].iter_errors(probe))
    if err is None:
        return []
    where = "/".join(str(p) for p in err.absolute_path)
    return [f"{mtype}{'/' + where if where else ''}: {err.message[:160]}"]


# ------------------------------------------------------------------ JSON Pointer + surface state


def _tokens(path: str) -> list[str]:
    if path in ("", "/"):
        return []
    if not path.startswith("/"):
        raise ValueError(f"JSON Pointer must start with '/': {path!r}")
    return [t.replace("~1", "/").replace("~0", "~") for t in path[1:].split("/")]


def pointer_get(model: Any, path: str, default: Any = None) -> Any:
    cur = model
    for tok in _tokens(path):
        if isinstance(cur, dict) and tok in cur:
            cur = cur[tok]
        elif isinstance(cur, list) and tok.isdigit() and int(tok) < len(cur):
            cur = cur[int(tok)]
        else:
            return default
    return cur


def pointer_set(model: dict, path: str, value: Any) -> dict:
    toks = _tokens(path)
    if not toks:
        return value if isinstance(value, dict) else model
    cur = model
    for tok in toks[:-1]:
        cur = cur.setdefault(tok, {})
    cur[toks[-1]] = value
    return model


class Surface:
    """What a renderer keeps per surface: a flat component map and a data model."""

    def __init__(self, surface_id: str, catalog_id: str):
        self.id, self.catalog_id = surface_id, catalog_id
        self.components: dict[str, dict] = {}
        self.model: dict = {}


class SurfaceStore:
    """Applies messages in order. A repeat createSurface resets that surface; deleteSurface drops it."""

    def __init__(self) -> None:
        self.surfaces: dict[str, Surface] = {}
        self.log: list[str] = []

    def apply(self, message: dict) -> None:
        kind = message_type(message)
        body = message[kind]
        sid = body["surfaceId"]
        if kind == "createSurface":
            self.surfaces[sid] = Surface(sid, body["catalogId"])
        elif kind == "deleteSurface":
            self.surfaces.pop(sid, None)
        else:
            if sid not in self.surfaces:
                raise KeyError(f"surface {sid!r} does not exist; send createSurface first")
            surface = self.surfaces[sid]
            if kind == "updateComponents":
                for comp in body["components"]:
                    surface.components[comp["id"]] = comp  # same id again replaces: that is how a component is updated
            else:
                if body["path"] in ("", "/"):
                    surface.model = body.get("value", {}) or {}
                else:
                    pointer_set(surface.model, body["path"], body.get("value"))
        self.log.append(f"{kind} -> {sid}")

    def get(self, surface_id: str) -> Surface:
        return self.surfaces[surface_id]


# ------------------------------------------------------------------ actions (authorization)


def handle_action(action_message: dict, allowed: set[str]) -> tuple[bool, str]:
    """Server side. The action name is checked against the server's own allowlist."""
    if not isinstance(action_message, dict):
        return False, "action must be an object"
    for key in ("name", "surfaceId", "sourceComponentId"):
        if not isinstance(action_message.get(key), str):
            return False, f"action.{key} must be a string"
    if action_message["name"] not in allowed:
        return False, f"action {action_message['name']!r} is not allowed. Allowed: {', '.join(sorted(allowed))}"
    return True, "ok"


# ------------------------------------------------------------------ rendering


def _e(v: Any) -> str:
    return html.escape(str(v), quote=True)


def _dyn(value: Any, model: dict) -> Any:
    """A DynamicValue is a literal or {"path": "/pointer"}."""
    if isinstance(value, dict) and "path" in value:
        return pointer_get(model, value["path"], "")
    return value


PAGE_JS = """
const SID = document.body.dataset.surface;
const model = JSON.parse(document.getElementById('model').textContent);
window.a2uiOutbox = [];
const get = (p) => p.split('/').slice(1).reduce((o, k) => (o == null ? o : o[k]), model);
const set = (p, v) => { const ks = p.split('/').slice(1); let o = model; ks.slice(0, -1).forEach(k => o = (o[k] = o[k] || {})); o[ks[ks.length - 1]] = v; };
const resolve = (v) => (v && typeof v === 'object' && 'path' in v) ? get(v.path) : v;
document.querySelectorAll('[data-bind]').forEach((el) => el.addEventListener('input', () => set(el.dataset.bind, el.type === 'checkbox' ? el.checked : el.value)));
function send(msg) { window.a2uiOutbox.push(msg); const log = document.getElementById('outbox'); if (log) log.textContent += JSON.stringify(msg) + '\\n'; }
document.querySelectorAll('button[data-event]').forEach((b) => b.addEventListener('click', () => {
  const ctx = JSON.parse(b.dataset.context || '{}'); const out = {};
  Object.keys(ctx).forEach((k) => out[k] = resolve(ctx[k]));
  send({name: b.dataset.event, surfaceId: SID, sourceComponentId: b.id, timestamp: new Date().toISOString(), context: out});
}));
window.a2uiApply = (m) => {  // a live page applies an updateDataModel without re-rendering, so typed text survives
  const b = m.updateDataModel; if (!b || b.path === '/') return;
  set(b.path, b.value);
  document.querySelectorAll('[data-text-path]').forEach((el) => { if (el.dataset.textPath === b.path) el.textContent = b.value; });
  document.querySelectorAll('[data-bind]').forEach((el) => { if (el.dataset.bind === b.path) el.value = b.value; });
};
document.addEventListener('genux-action', (e) => send({name: e.detail.action, surfaceId: SID, sourceComponentId: 'html-artifact', timestamp: new Date().toISOString(), context: e.detail.payload || {}}));
"""

A2UI_CSS = """
.surface .row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.surface .col{display:flex;flex-direction:column;gap:10px}
.surface .missing{border:1px dashed #94a3b8;color:#94a3b8;border-radius:6px;padding:6px 10px;font-size:13px}
.surface h1,.surface h2,.surface h3{margin:0}.surface hr{border:0;border-top:1px solid #e2e8f0;width:100%}
#outbox{background:#0f172a;color:#a7f3d0;border-radius:8px;padding:10px;font-size:12px;white-space:pre-wrap;min-height:1.5em}
"""


def _render_component(surface: Surface, cid: str, seen: tuple[str, ...] = ()) -> str:
    """Render one component. A child id with no component yet draws a placeholder (progressive rendering)."""
    comp = surface.components.get(cid)
    if comp is None:
        return f'<div class="missing">waiting for component “{_e(cid)}”</div>'
    if cid in seen:
        return f'<div class="missing">cycle at “{_e(cid)}”</div>'
    seen = seen + (cid,)
    kind, model = comp["component"], surface.model
    child = lambda i: _render_component(surface, i, seen)  # noqa: E731
    if kind == "Text":
        text, variant = _e(_dyn(comp["text"], model)), comp.get("variant", "body")
        bound = comp["text"]["path"] if isinstance(comp["text"], dict) else None
        a = f' data-text-path="{_e(bound)}"' if bound else ""  # lets a live page update this text from updateDataModel
        return {"h1": f"<h1{a}>{text}</h1>", "h2": f"<h2{a}>{text}</h2>", "h3": f"<h3{a}>{text}</h3>", "caption": f'<div class="caption"{a}>{text}</div>'}.get(variant, f"<div{a}>{text}</div>")
    if kind in ("Row", "Column"):
        cls = "row" if kind == "Row" else "col"
        return f'<div class="{cls}">' + "".join(child(i) for i in comp["children"]) + "</div>"
    if kind == "Card":
        return f'<div class="card">{child(comp["child"])}</div>'
    if kind == "Divider":
        return "<hr>"
    if kind == "TextField":
        bind = comp["value"]["path"] if isinstance(comp.get("value"), dict) else ""
        return f'<label>{_e(comp["label"])}<input id="{_e(cid)}" data-bind="{_e(bind)}" value="{_e(_dyn(comp.get("value", ""), model))}"></label>'
    if kind == "CheckBox":
        bind = comp["value"]["path"] if isinstance(comp["value"], dict) else ""
        checked = " checked" if _dyn(comp["value"], model) else ""
        return f'<label><input type="checkbox" id="{_e(cid)}" data-bind="{_e(bind)}"{checked}> {_e(comp["label"])}</label>'
    if kind == "Button":
        ev = comp["action"].get("event", {})
        return (
            f'<button id="{_e(cid)}" data-event="{_e(ev.get("name", ""))}" data-context="{_e(json.dumps(ev.get("context", {})))}">'
            f'{child(comp["child"])}</button>'
        )
    if kind == "HtmlArtifact":  # custom catalog component: always through the sandbox
        return f'<span class="badge">custom component, sandboxed</span>{sandbox_iframe(comp["html"], comp.get("title", "artifact"))}'
    return f'<div class="missing">no renderer for {_e(kind)}</div>'


def render_surface_html(surface: Surface, title: str = "A2UI surface", banner: str = "", show_outbox: bool = True) -> str:
    """A full page. The data model is embedded so the page script can resolve action contexts."""
    root = _render_component(surface, "root") if "root" in surface.components else '<div class="missing">waiting for root</div>'
    model_json = json.dumps(surface.model).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    note = f'<div class="caption" style="margin-bottom:8px">{_e(banner)}</div>' if banner else ""
    outbox = '<p class="caption">Messages the client sends to the agent:</p><pre id="outbox"></pre>' if show_outbox else ""
    return (
        f'<!doctype html><html><head><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="{HOST_PAGE_CSP}">'
        f"<title>{_e(title)}</title><style>{BASE_CSS}{A2UI_CSS}</style></head>"
        f'<body data-surface="{_e(surface.id)}"><div class="page">{note}<div class="surface">{root}</div>{outbox}</div>'
        f'<script type="application/json" id="model">{model_json}</script><script>{HOST_LISTENER_JS}{PAGE_JS}</script></body></html>'
    )


__all__ = [n for n in dir() if not n.startswith("_")]
_ = (FRAME_SDK_JS, validate_event)  # re-exported for codelabs
