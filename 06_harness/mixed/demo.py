"""python demo.py  ->  scripted/offline run of harness mixed mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
from draw import draw_events  # noqa: E402
from serve import click, make_app, running, send  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("06_harness", "mixed")
print(f"model: {ev.label()}")

harness = app.build(llm.get_llm(scripted.REPLIES))
with running(make_app(harness, app.TITLE)) as url, open_page(url=url, height=1200) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    send(page, scripted.PROMPT)
    click(page, page.frame_locator("iframe.genux-sandbox").locator("button[data-module='renderer']"))
    print("\n== pick in the generated region -> loop -> redraw")
    print("  card:", page.locator("[data-id='picked']").inner_text().replace("\n", " | "))
    print(ev.shot(page, "screenshot_picked.png"))
    click(page, page.locator("button[data-action='reset_pick']"))
    print("\n== catalog button -> the same loop")
    print("  card:", page.locator("[data-id='picked']").inner_text().replace("\n", " | "))

print("\n== the events in the terminal (specs omitted)")
print(draw_events([e for e in harness.events if e["kind"] != "ui"]))
ev.write("events.txt", "\n".join(f"{e['n']:>2} {e['kind']} {e.get('name', '')}".rstrip() for e in harness.events))
