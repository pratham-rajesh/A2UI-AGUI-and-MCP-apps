"""python demo.py  ->  scripted/offline run of A2UI static mode, plus saved evidence."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app  # noqa: E402
from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("01_a2ui", "static")
print(f"model: {ev.label()}")
mock = llm.get_llm([{"tool_calls": [{"name": "show_metric", "arguments": {"title": "Lemonade sales today", "value": "$482", "delta": "+12% vs yesterday"}}]}])

print("\n== the model's turn: one tool call, no A2UI written by the model")
messages, store = app.run(mock, "How did the lemonade stand do today?")
print("\n== the A2UI messages the server built from that call")
for m in messages:
    print(json.dumps(m)[:170])

surface = store.get(app.SURFACE_ID)
print(f"\n== surface state: {len(surface.components)} components, data model {json.dumps(surface.model)}")
page = app.a2ui.render_surface_html(surface, "A2UI static", "A2UI / static mode (scripted model)", show_outbox=False)
ev.write("page.html", page)
with open_page(page, height=320) as p:
    print(ev.shot(p, "screenshot.png"))

print("\n== failure path: a tool with no fixed component")
try:
    app.surface_for("show_pie_chart", {})
except app.UnknownTool as exc:
    print("error result:", exc)
