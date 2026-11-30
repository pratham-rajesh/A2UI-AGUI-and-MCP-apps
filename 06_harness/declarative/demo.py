"""python demo.py  ->  scripted/offline run of harness declarative mode, plus saved evidence."""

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

ev = Evidence("06_harness", "declarative")
print(f"model: {ev.label()}")

harness = app.build(llm.get_llm(scripted.REPLIES))
with running(make_app(harness, app.TITLE)) as url, open_page(url=url, height=1100) as page:
    if page is None:
        harness.ask(scripted.PROMPT)
        harness.user_action("catalog", "show_failures")
        print("SKIPPED browser steps (no browser)")
    else:
        send(page, scripted.PROMPT)
        print(ev.shot(page, "screenshot.png"))
        click(page, page.locator("button[data-action='show_failures']"))
        print("== the button went back into the loop; rows now on the page:", page.locator("#ui tbody tr").count())
        print(ev.shot(page, "screenshot_after_click.png"))

print("\n== the same events in the terminal")
print(draw_events(harness.events))
print("\n== an action the harness does not allow")
print("  " + str(harness.user_action("catalog", "delete_logs")))
ev.write("events.txt", "\n".join(f"{e['n']:>2} {e['kind']} {e.get('name', '')}".rstrip() for e in harness.events))
