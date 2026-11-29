"""python demo.py  ->  scripted/offline run of AG-UI open-ended mode, plus saved evidence."""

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

ev = Evidence("02_ag_ui", "open_ended")
print(f"model: {ev.label()}")
log: list[str] = []


def show(title, server, run):
    lines = agui.summarize_events(server.state.runs[run])
    print(f"\n== {title}")
    print("\n".join("  " + line for line in lines))
    print("stream order problems:", server.state.violations[run] or "none")
    log.extend([f"== {title}", *lines, ""])


server = app.build_app(llm.get_llm(scripted.CALCULATOR_REPLIES))
with running(server) as url, open_page(url=url) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    page.fill("#prompt", "I want to work out an order")
    page.click("#send")
    page.wait_for_function(SETTLED)
    show("run 1: the HTML arrives in a CUSTOM event", server, 0)
    frame = page.frame_locator("iframe.genux-sandbox")
    frame.locator("#cups").fill("4")
    print("total computed inside the frame:", frame.locator("#total").inner_text())
    print("iframe sandbox attribute:", page.get_attribute("iframe.genux-sandbox", "sandbox"))
    frame.locator("#order").click()
    page.wait_for_function("window.aguiClient.runCount === 2 && " + SETTLED)
    show("run 2: the frame's Order button came back as an allowed action", server, 1)
    print(ev.shot(page, "screenshot.png"))

mock = llm.MockLLM(scripted.PROBE_REPLIES)  # always scripted: a live model is not asked to attack the page
probe = app.build_app(mock)
with running(probe) as url, open_page(url=url) as page:
    page.fill("#prompt", "show the probe")
    page.click("#send")
    page.wait_for_function("window.aguiClient.runCount === 2 && " + SETTLED)
    print("\n== hostile document (scripted), same wire")
    print("what the frame could do:")
    print("\n".join("  " + line for line in page.frame_locator("iframe.genux-sandbox").locator("#r").inner_text().splitlines()))
    show("run 2: the frame asked for wipe_database", probe, 1)
    print("model calls for that action:", len(mock.calls) - 2)
    print(ev.shot(page, "screenshot_probe.png"))

ev.write("events.txt", "\n".join(log))
