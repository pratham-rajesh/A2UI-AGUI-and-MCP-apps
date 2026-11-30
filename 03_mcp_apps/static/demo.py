"""python demo.py  ->  scripted/offline run of MCP Apps static mode, plus saved evidence."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import app  # noqa: E402
import scripted  # noqa: E402
from serve import ask, running, view_frame, wire_lines  # noqa: E402

from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("03_mcp_apps", "static")
print(f"model: {ev.label()}")

with running(app.build_lab(llm.get_llm(scripted.REPLIES))) as (url, server), open_page(url=url, height=1800) as page:  # all views on screen, or the screenshot shows them blank
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    for n, prompt in enumerate(scripted.PROMPTS, 1):
        ask(page, prompt, views=n)
        print(f"\n== {prompt}")
        print("  view draws:", view_frame(page, n).locator("#root").inner_text().replace("\n", " | "))
    print("\n== MCP connection (host <-> server, stdio)")
    print("\n".join("  " + line for line in server.state.host.log))
    print(ev.shot(page, "screenshot.png"))

    print("\n== close the first view")
    page.click(".tile[data-view='1'] button.close")
    page.wait_for_function("!document.querySelector(\".tile[data-view='1']\")")
    bridge = wire_lines(page)
    print("  " + "\n  ".join(line for line in bridge if line.startswith("view 1 ")))
    ev.write("events.txt", "\n".join(["== MCP connection", *server.state.host.log, "", "== bridge (host <-> view)", *bridge]))
