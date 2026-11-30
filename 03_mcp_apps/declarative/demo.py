"""python demo.py  ->  scripted/offline run of MCP Apps declarative mode, plus saved evidence."""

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

# Runs inside the view: ask the host to call a tool and report what happened.
PROBE = """(body, [name, args]) => window.mcpApp.callTool(name, args).then(
  (r) => (r.isError ? 'server error: ' : 'ok: ') + r.content[0].text.split('\\n')[0],
  (e) => 'host refused: ' + e.message)"""

ev = Evidence("03_mcp_apps", "declarative")
print(f"model: {ev.label()}")

with running(app.build_lab(llm.get_llm(scripted.REPLIES))) as (url, server), open_page(url=url, height=1300) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    ask(page, scripted.PROMPT, views=1)
    print("\n== the model's calls (invalid spec, then corrected)")
    for line in page.locator(".call").all_inner_texts():
        print("  " + line.split("\n")[0])
    view = view_frame(page)
    print(ev.shot(page, "screenshot.png"))

    print("\n== a button in the view calls the app-only tool")
    view.locator("button[data-action='show_details']").click()
    view.locator("table").wait_for()
    settle(page, 1)
    print("  table rows now in the view:", view.locator("tbody tr").count())
    print(ev.shot(page, "screenshot_after_click.png"))

    print("\n== calls the view should not get away with")
    for name, args in [("render_dashboard", {"spec": scripted.SPEC}), ("no_such_tool", {}), ("dashboard_action", {"action": "delete_everything"})]:
        print(f"  {name}: {view.locator('body').evaluate(PROBE, [name, args])}")

    print("\n== MCP connection (host <-> server, stdio)")
    print("\n".join("  " + line for line in server.state.host.log))
    ev.write("events.txt", "\n".join(["== MCP connection", *server.state.host.log, "", "== bridge (host <-> view)", *wire_lines(page)]))
