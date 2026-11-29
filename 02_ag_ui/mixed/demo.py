"""python demo.py  ->  scripted/offline run of AG-UI mixed mode, plus saved evidence."""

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

ev = Evidence("02_ag_ui", "mixed")
print(f"model: {ev.label()}")
server = app.build_app(llm.get_llm(scripted.REPLIES))
log: list[str] = []


def show(title, run):
    lines = agui.summarize_events(server.state.runs[run])
    print(f"\n== {title}")
    print("\n".join("  " + line for line in lines))
    print("stream order problems:", server.state.violations[run] or "none")
    log.extend([f"== {title}", *lines, ""])


with running(server) as url, open_page(url=url) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    page.fill("#prompt", "Help me order lemonade supplies")
    page.click("#send")
    page.wait_for_function(SETTLED)
    show("run 1: catalog elements and one generated region arrive as state", 0)

    page.frame_locator("iframe.genux-sandbox").locator("button[data-price='3']").click()
    page.wait_for_selector("#confirm-yes")
    show("run 2: price_pick from the frame; an early record_order is refused; the page's tool is called", 1)
    print("selected-price card reads:", page.inner_text("[data-id='picked'] .value"))
    print(ev.shot(page, "screenshot_confirm.png"))

    page.click("#confirm-yes")
    page.wait_for_function("window.aguiClient.runCount === 3 && " + SETTLED)
    show("run 3: the user's answer goes back as a tool message; now record_order runs", 2)
    print("orders on the page:", [t.replace("—", "-") for t in page.locator("#orders li").all_inner_texts()])
    print(ev.shot(page, "screenshot_recorded.png"))
    ev.write("events.txt", "\n".join(log))
