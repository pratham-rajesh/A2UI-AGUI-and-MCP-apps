"""python demo.py  ->  scripted/offline run of harness static mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
from draw import draw_events  # noqa: E402
from serve import make_app, running, send  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("06_harness", "static")
print(f"model: {ev.label()}")

harness = app.build(llm.get_llm(scripted.REPLIES))
with running(make_app(harness, app.TITLE)) as url, open_page(url=url) as page:
    if page is None:
        harness.ask(scripted.PROMPT)
        print("SKIPPED browser steps (no browser)")
    else:
        send(page, scripted.PROMPT)
        print("\n== the web page draws: " + page.inner_text("#ui").replace("\n", " | "))
        print(ev.shot(page, "screenshot.png"))

print("\n== the same events in the terminal")
print(draw_events(harness.events))
ev.write("events.txt", "\n".join(f"{e['n']:>2} {e['kind']} {e.get('name', '')}".rstrip() for e in harness.events))
