"""python demo.py  ->  scripted/offline run of MCP Apps mixed mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
import text_host  # noqa: E402
from serve import ask, running, settle, view_frame, wire_lines  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("03_mcp_apps", "mixed")
print(f"model: {ev.label()} (the host and the server each use one)")

with running(app.build_lab(llm.get_llm(scripted.REPLIES))) as (url, server), open_page(url=url, height=1400) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
    else:
        ask(page, scripted.PROMPT, views=1)
        view = view_frame(page)
        region = view.frame_locator("iframe.genux-sandbox")
        picked = view.locator("[data-id='picked'] .value")
        print("\n== the tool's text for the model")
        print("  " + page.locator(".call").first.inner_text())
        print("selected price before:", picked.inner_text())

        region.locator("body").evaluate("() => { window.kept = 'same frame' }")
        region.locator("button[data-price='3']").click()
        view.locator("[data-id='picked'] .value", has_text="$3").wait_for()
        settle(page, 1)
        print("\n== pick in the generated region -> view -> app-only tool -> one card replaced")
        print("selected price after:", picked.inner_text())
        print("status:", view.locator("#status").inner_text())
        print("generated frame was reloaded:", region.locator("body").evaluate("() => window.kept") != "same frame")
        print(ev.shot(page, "screenshot_picked.png"))

        view.locator("button[data-action='reset_pick']").click()
        view.locator("[data-id='picked'] .value", has_text="none yet").wait_for()
        print("\n== catalog button -> the same tool")
        print("selected price:", picked.inner_text())

        print("\n== MCP connection (browser host <-> server, stdio)")
        print("\n".join("  " + line for line in server.state.host.log))
        ev.write("events.txt", "\n".join(["== MCP connection", *server.state.host.log, "", "== bridge (host <-> view)", *wire_lines(page)]))

# Outside the browser block: the text host needs no browser.
print("\n== text host: same server, no views (text_host.py)")
sys.stdout.flush()
text_host.main()
