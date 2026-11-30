"""python demo.py  ->  scripted/offline run of harness open-ended mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
from draw import draw_events  # noqa: E402
from serve import click, make_app, running, send, wait_until  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("06_harness", "open_ended")
print(f"model: {ev.label()}")

harness = app.build(llm.get_llm(scripted.REPLIES))
with running(make_app(harness, app.TITLE)) as url, open_page(url=url, height=1000) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    send(page, scripted.PROMPTS[0])
    click(page, page.frame_locator("iframe.genux-sandbox").locator("button[data-module='renderer']"))
    print("\n== a click inside the generated page went back into the loop")
    print(ev.shot(page, "screenshot.png"))

    send(page, scripted.PROMPTS[1])
    frame = page.frame_locator("iframe.genux-sandbox")
    frame.locator("li", has_text="network:").wait_for()
    wait_until(page, "document.getElementById('log').textContent.includes('refused>')")
    print("\n== the probe's own report")
    for line in frame.locator("li").all_inner_texts():
        print("  " + line)
    print(ev.shot(page, "screenshot_probe.png"))

print("\n== the events (the terminal cannot show HTML)")
print(draw_events(harness.events))
ev.write("events.txt", "\n".join(f"{e['n']:>2} {e['kind']} {e.get('name', '')}".rstrip() for e in harness.events))
