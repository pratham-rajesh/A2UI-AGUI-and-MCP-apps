"""python demo.py  ->  scripted/offline run of AG-UI declarative mode, plus saved evidence."""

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
from shared.shot import open_page  # noqa: E402

SETTLED = "document.getElementById('status').dataset.status !== 'running'"

ev = Evidence("02_ag_ui", "declarative")
print(f"model: {ev.label()}")
mock = llm.get_llm(scripted.REPLIES)
server = app.build_app(mock)


def show(title, run):
    lines = agui.summarize_events(server.state.runs[run])
    print(f"\n== {title}")
    print("\n".join("  " + line for line in lines))
    print("stream order problems:", server.state.violations[run] or "none")
    return [f"== {title}", *lines, ""]


with running(server) as url, open_page(url=url) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    log = []
    page.fill("#prompt", "Show me the lemonade dashboard")
    page.click("#send")
    page.wait_for_function(SETTLED)
    log += show("run 1: two rejected specs, then the dashboard arrives element by element", 0)
    print(ev.shot(page, "screenshot.png"))

    page.click("button[data-action='refresh_sales']")
    page.wait_for_function("window.aguiClient.runCount === 2 && " + SETTLED)
    log += show("run 2: the Refresh button sends an allowed action; one small delta comes back", 1)
    print("revenue card now reads:", page.inner_text("[data-id='total'] .value"))
    print(ev.shot(page, "screenshot_after_click.png"))

    calls = len(getattr(mock, "calls", []))
    page.evaluate("window.aguiClient.sendAction('delete_all_orders', {})")  # forged from the console
    page.wait_for_function("window.aguiClient.runCount === 3 && " + SETTLED)
    log += show("run 3: a forged action", 2)
    print("page status:", page.inner_text("#status"))
    print("model calls made for the forged action:", len(getattr(mock, "calls", [])) - calls)
    ev.write("events.txt", "\n".join(log))

    # The stream above is too fast to photograph. This replays the first events of run 1 into a fresh page.
    events = server.state.runs[0]
    cut = [i for i, e in enumerate(events) if e["type"] == "STATE_DELTA"][2] + 1
    page.reload()
    page.evaluate("(events) => events.filter(e => e.type.startsWith('STATE_')).forEach(e => window.aguiClient.apply(e))", events[:cut])
    print(f"\nreplayed the state events among the first {cut} events of run 1; placeholders on the page:", page.locator(".skeleton").count())
    print(ev.shot(page, "screenshot_partial.png"))
