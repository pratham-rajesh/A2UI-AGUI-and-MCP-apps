"""python demo.py  ->  scripted/offline run of MCP Apps open-ended mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
from serve import ask, running, settle, view_frame, wire_lines  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("03_mcp_apps", "open_ended")
print(f"model: {ev.label()} (the host and the server each use one)")

with running(app.build_lab(llm.get_llm(scripted.REPLIES))) as (url, server), open_page(url=url, height=1500) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    host = server.state.host

    ask(page, scripted.PROMPTS[0], views=1)
    print("\n== what the host's model was told")
    print("  " + page.locator(".call").first.inner_text())
    view = view_frame(page)
    view.frame_locator("iframe.genux-sandbox").locator("button[data-flavor='mint']").click()
    view.locator("#status:not(:empty)").wait_for()
    settle(page, 1)
    print("\n== a click inside the generated page")
    print("  " + view.locator("#status").inner_text())
    print(ev.shot(page, "screenshot.png"))

    before = len(host.log)
    ask(page, scripted.PROMPTS[1], views=2)
    probe = view_frame(page, 2).frame_locator("iframe.genux-sandbox")
    probe.locator("li", has_text="network:").wait_for()
    view_frame(page, 2).locator("#status:not(:empty)").wait_for()
    page.wait_for_timeout(500)  # give any forged message time to arrive
    settle(page, 2)
    print("\n== the probe's own report")
    for line in probe.locator("li").all_inner_texts():
        print("  " + line)
    print("  view says:", view_frame(page, 2).locator("#status").inner_text())
    print("\n== tool calls that reached the host during the probe")
    for line in [entry for entry in host.log[before:] if "view" in entry]:
        print("  " + line)
    print("  (the forged calls are not here)")
    print(ev.shot(page, "screenshot_probe.png"))

    print("\n== MCP connection (host <-> server, stdio)")
    print("\n".join("  " + line for line in host.log))
    ev.write("events.txt", "\n".join(["== MCP connection", *host.log, "", "== bridge (host <-> view)", *wire_lines(page)]))
