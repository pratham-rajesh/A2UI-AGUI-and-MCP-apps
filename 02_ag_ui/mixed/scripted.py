"""The scripted model for the mixed codelab, in three runs.

Run 1 builds the page. Run 2 follows a price pick: the model first tries to record the order
without asking (refused), then updates a card and calls the page's confirm_order tool.
Run 3 follows the user's answer.
"""

from shared.sandbox.sandbox import FRAME_SDK_JS

EXPLORER = f"""<!doctype html><html><head><style>
body{{font:14px system-ui;margin:8px;color:#0f172a}}.bar{{display:inline-block;background:#0f766e;height:14px;vertical-align:middle}}
button{{margin-left:8px;padding:3px 10px;border:1px solid #0f766e;background:#fff;color:#0f766e;border-radius:6px}}div div{{margin:6px 0}}
</style></head><body><b>How many cups sell at each price?</b><div id="rows"></div>
<script>{FRAME_SDK_JS}
const demand = [[2, 32], [2.5, 24], [3, 14]];
for (const [price, cups] of demand) {{
  const row = document.createElement('div');
  row.innerHTML = '$' + price + ' <span class="bar" style="width:' + cups * 5 + 'px"></span> ' + cups + ' cups';
  const pick = document.createElement('button');
  pick.textContent = 'pick'; pick.dataset.price = price;
  pick.onclick = () => {{ genuxSend('price_pick', {{price: price}}); }};
  row.append(pick); document.getElementById('rows').append(row);
}}
</script></body></html>"""

SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "picked", "explorer", "hint"]},
        "title": {"type": "Text", "props": {"text": "Plan a lemonade order", "variant": "heading"}},
        "picked": {"type": "MetricCard", "props": {"title": "Selected price", "value": "none yet"}},
        "explorer": {"type": "GeneratedView", "props": {"title": "Price explorer", "html": EXPLORER}},
        "hint": {"type": "Text", "props": {"text": "Pick a price in the box above.", "variant": "caption"}},
    },
}

ORDER = {"item": "lemonade stand order", "price": 3}
PICKED = {"title": "Selected price", "value": "$3"}


def call(name: str, arguments: dict) -> dict:
    return {"name": name, "arguments": arguments}


BUILD = [{"tool_calls": [call("render_ui", {"spec": SPEC})]}, "Pick a price to continue."]
PICK = [
    {"tool_calls": [call("record_order", ORDER)]},  # too eager: nobody has confirmed anything
    {"tool_calls": [call("update_element", {"id": "picked", "props": PICKED}), call("confirm_order", ORDER)]},
]
CONFIRMED = [{"tool_calls": [call("record_order", ORDER)]}, "Order recorded."]
CANCELLED = ["Nothing was ordered."]

REPLIES = BUILD + PICK + CONFIRMED
