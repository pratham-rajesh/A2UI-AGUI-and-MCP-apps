"""The scripted model: draw the report, redraw it for a pick, redraw it when cleared."""

import copy

from shared.sandbox.sandbox import FRAME_SDK_JS


def call(name: str, **arguments) -> dict:
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


BARS = f"""<!doctype html><html><head><style>
body{{font:14px system-ui;margin:8px;color:#0f172a}}.bar{{display:inline-block;background:#0f766e;height:14px;vertical-align:middle}}
button{{margin-left:8px;padding:3px 10px;border:1px solid #0f766e;background:#fff;color:#0f766e;border-radius:6px}}div div{{margin:6px 0}}
</style></head><body><b>Pass rate by module</b><div id="rows"></div>
<script>{FRAME_SDK_JS}
for (const [module, rate] of [['parser', 100], ['renderer', 86], ['server', 100]]) {{
  const row = document.createElement('div');
  row.innerHTML = module + ' <span class="bar" style="width:' + rate * 2 + 'px"></span> ' + rate + '%';
  const pick = document.createElement('button');
  pick.textContent = 'inspect'; pick.dataset.module = module;
  pick.onclick = () => genuxSend('module_pick', {{module}});
  row.append(pick); document.getElementById('rows').append(row);
}}
</script></body></html>"""

SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "picked", "bars", "buttons"]},
        "title": {"type": "Text", "props": {"text": "Where are the failures?", "variant": "heading"}},
        "picked": {"type": "MetricCard", "props": {"title": "Inspecting", "value": "nothing yet"}},
        "bars": {"type": "GeneratedView", "props": {"title": "pass rate", "html": BARS}},
        "buttons": {"type": "ButtonRow", "props": {"buttons": [{"label": "Clear", "action": "reset_pick"}]}},
    },
}


def picked(value: str, delta: str = "") -> dict:
    spec = copy.deepcopy(SPEC)
    spec["elements"]["picked"]["props"] = {"title": "Inspecting", "value": value, **({"delta": delta} if delta else {})}
    return spec


PROMPT = "Show me where the failures are"
REPLIES = [
    call("read_file", path="test_log.txt"),
    call("render_ui", spec=SPEC),
    "Pick a module to inspect.",
    call("render_ui", spec=picked("renderer", "-2 failed")),
    "renderer has two failing tests.",
    call("render_ui", spec=SPEC),
    "Cleared.",
]
