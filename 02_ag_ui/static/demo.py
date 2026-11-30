"""python demo.py  ->  scripted/offline run of AG-UI static mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import agui  # noqa: E402
import app  # noqa: E402
import scripted  # noqa: E402
from serve import running  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page, wait_until  # noqa: E402

ev = Evidence("02_ag_ui", "static")
print(f"model: {ev.label()}")
server = app.build_app(llm.get_llm(scripted.REPLIES))

with running(server) as url, open_page(url=url) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    print(f"server: {url}  (POST /agent streams text/event-stream)")
    print("\n== user types a prompt; the script replies whatever it is")
    page.fill("#prompt", "Show me this week's lemonade sales")
    page.click("#send")
    wait_until(page, "document.getElementById('status').dataset.status !== 'running'")
    print("status:", page.inner_text("#status"))

    events = server.state.runs[0]
    lines = agui.summarize_events(events)
    ev.write("events.txt", "\n".join(lines) + "\n")
    print("\n== the wire, as the page received it (runs of CONTENT/ARGS folded)")
    print("\n".join("  " + line for line in lines))
    print("\nstream order problems:", server.state.violations[0] or "none")
    drawn = [c.replace("→", "->") for c in page.locator(".tile > .caption").all_inner_texts()]  # redirected Windows stdout is cp1252
    print("components drawn by the page:", drawn)
    print(ev.shot(page, "screenshot.png"))
