"""A2UI, mixed mode: Basic Catalog components plus one HtmlArtifact region in the same surface.

The catalog parts (headings, text field, button) are drawn by fixed code. One region, a price explorer,
is model-written HTML in the sandbox. Both kinds of control send actions back to the agent, and the
agent answers with data-model updates only. Its replies are validated before they are applied.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import a2ui  # noqa: E402
from shared.correction import generate_validated  # noqa: E402
from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

SID = "stand"
ALLOWED_ACTIONS = {"submit_order", "price_pick"}

EXPLORER_HTML = f"""<!doctype html><html><head><style>body{{font:14px system-ui;margin:8px}}
button{{margin:2px;padding:4px 10px;border:1px solid #0f766e;background:#fff;color:#0f766e;border-radius:6px}}
.bar{{display:inline-block;background:#0f766e;height:14px;vertical-align:middle}}</style></head><body>
<b>Price explorer</b> (generated)<div id="rows"></div>
<script>{FRAME_SDK_JS}
const demand = {{1.5: 40, 2: 32, 2.5: 24, 3: 14}};
document.getElementById('rows').innerHTML = Object.keys(demand).map(p =>
  '<div>$' + p + ' <span class="bar" style="width:' + demand[p] * 4 + 'px"></span> ' + demand[p] + ' cups ' +
  '<button data-p="' + p + '">pick</button></div>').join('');
document.querySelectorAll('button[data-p]').forEach(b => b.onclick = () => genuxSend('price_pick', {{price: Number(b.dataset.p)}}));
</script></body></html>"""


def surface_messages() -> list[dict]:
    comps = [
        {"id": "root", "component": "Card", "child": "col"},
        {"id": "col", "component": "Column", "children": ["h", "sub", "explorer", "note", "send", "status"]},
        {"id": "h", "component": "Text", "text": "Lemonade stand", "variant": "h2"},
        {"id": "sub", "component": "Text", "text": "Pick a price, add a note, send the order.", "variant": "caption"},
        {"id": "explorer", "component": "HtmlArtifact", "title": "Price explorer", "html": EXPLORER_HTML},
        {"id": "note", "component": "TextField", "label": "Note for the stand", "value": {"path": "/order/note"}},
        {"id": "send_t", "component": "Text", "text": "Send order"},
        {"id": "send", "component": "Button", "child": "send_t", "variant": "primary",
         "action": {"event": {"name": "submit_order", "context": {"note": {"path": "/order/note"}, "price": {"path": "/order/price"}}}}},
        {"id": "status", "component": "Text", "text": {"path": "/status"}, "variant": "caption"},
    ]
    return [
        a2ui.create_surface(SID, a2ui.HTML_CATALOG_ID),
        a2ui.update_components(SID, comps),
        a2ui.update_data_model(SID, "/", {"order": {"note": "", "price": 2.5}, "status": ""}),
    ]


def build_store() -> a2ui.SurfaceStore:
    store = a2ui.SurfaceStore()
    for m in surface_messages():
        errors = a2ui.validate(m, allow_custom=True)
        if errors:
            raise ValueError(errors[0])
        store.apply(m)
    return store


def _only_data_updates(msgs) -> list[str]:
    if not isinstance(msgs, list) or not msgs:
        return ["reply must be a JSON list of messages"]
    errs: list[str] = []
    for m in msgs:
        errs += a2ui.validate(m)
        if a2ui.message_type(m) != "updateDataModel":
            errs.append("an action reply may only contain updateDataModel messages")
    return errs


def _parse_list(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def agent_turn(llm, action: dict) -> list[dict]:
    """An action returns to the agent (the model). The reply must be updateDataModel messages only."""
    ok, reason = a2ui.handle_action(action, ALLOWED_ACTIONS)
    if not ok:  # authorization happens before the model is asked anything
        return [a2ui.update_data_model(SID, "/status", f"Rejected: {reason}")]
    out = generate_validated(
        llm,
        [
            {"role": "system", "content": "Reply with a JSON list of A2UI updateDataModel messages only."},
            {"role": "user", "content": "The user did: " + json.dumps(action)},
        ],
        _only_data_updates,
        parse=_parse_list,
    )
    if not out.ok:
        return [a2ui.update_data_model(SID, "/status", "The agent could not answer that action.")]
    return out.value
