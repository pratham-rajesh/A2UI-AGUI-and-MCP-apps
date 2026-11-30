"""Scripted models: the host's (catalog part and request) and the server's (the generated region)."""

from shared.sandbox.sandbox import FRAME_SDK_JS


def call(name: str, arguments: dict) -> dict:
    return {"name": name, "arguments": arguments}


SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "picked", "demand", "buttons"]},
        "title": {"type": "Text", "props": {"text": "Plan the price of a cup", "variant": "heading"}},
        "picked": {"type": "MetricCard", "props": {"title": "Selected price", "value": "none yet"}},
        "demand": {"type": "Table", "props": {"columns": ["Price", "Cups sold"], "rows": [["$2", 32], ["$2.5", 24], ["$3", 14]]}},
        "buttons": {"type": "ButtonRow", "props": {"buttons": [{"label": "Clear pick", "action": "reset_pick"}]}},
    },
}

EXPLORER = f"""<!doctype html><html><head><style>
body{{font:14px system-ui;margin:8px;color:#0f172a}}.bar{{display:inline-block;background:#0f766e;height:14px;vertical-align:middle}}
button{{margin-left:8px;padding:3px 10px;border:1px solid #0f766e;background:#fff;color:#0f766e;border-radius:6px}}div div{{margin:6px 0}}
</style></head><body><b>Revenue at each price</b><div id="rows"></div>
<script>{FRAME_SDK_JS}
for (const [price, cups] of [[2, 32], [2.5, 24], [3, 14]]) {{
  const row = document.createElement('div');
  row.innerHTML = '$' + price + ' <span class="bar" style="width:' + price * cups * 3 + 'px"></span> $' + price * cups;
  const pick = document.createElement('button');
  pick.textContent = 'pick'; pick.dataset.price = price;
  pick.onclick = () => genuxSend('price_pick', {{price}});
  row.append(pick); document.getElementById('rows').append(row);
}}
</script></body></html>"""

PROMPT = "Help me choose a price per cup"
ARGUMENTS = {"spec": SPEC, "region_request": "bars comparing revenue at each price, with a pick button per row"}

REPLIES = [{"tool_calls": [call("price_planner", ARGUMENTS)]}, "Pick a price in the planner."]
TEXT_REPLIES = [{"tool_calls": [call("price_planner", ARGUMENTS)]}, "Those are the numbers; picking needs a host that shows views."]
SERVER_REPLIES = [EXPLORER]
