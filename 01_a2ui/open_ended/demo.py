"""python demo.py  ->  scripted/offline run of A2UI open-ended mode, plus saved evidence."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app  # noqa: E402
from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.sandbox.sandbox import LIMITATIONS  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("01_a2ui", "open_ended")
print(f"model: {ev.label()}")

mock = llm.get_llm([{"tool_calls": [{"name": "show_artifact", "arguments": {"title": "Lemonade calculator", "html": app.CALCULATOR_HTML}}]}])
messages = app.ask_model(mock, "Give me an interactive lemonade order calculator")
print("\n== A2UI messages (custom catalog:", messages[0]["createSurface"]["catalogId"] + ")")
for m in messages:
    print(json.dumps(m)[:150])
print("schema errors (custom components allowed):", [e for m in messages for e in app.a2ui.validate(m, allow_custom=True)])
print("schema errors with the plain Basic Catalog:", app.a2ui.validate(messages[1])[0][:90])

store = app.build_store(messages)
page_html = app.a2ui.render_surface_html(store.get(app.SID), "A2UI open-ended", "A2UI / open-ended mode (scripted model)")
ev.write("page.html", page_html)

print("\n== a click inside the sandboxed frame")
with open_page(page_html, height=420) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
    else:
        frame = page.frame_locator("iframe.genux-sandbox")
        frame.locator("#cups").fill("5")
        frame.locator("#order").click()
        page.wait_for_function("window.a2uiOutbox.length > 0")
        action = page.evaluate("window.a2uiOutbox[0]")
        print("client -> server:", json.dumps(action))
        reply = app.server_on_action(action)
        print("server -> client:", reply["updateDataModel"]["value"])
        print(ev.shot(page, "screenshot.png"))

print("\n== a hostile page in the same sandbox")
hostile = app.a2ui.render_surface_html(app.build_store(app.messages_for(app.PROBE_HTML)).get(app.SID), "probe", "probe page")
with open_page(hostile, height=360) as page:
    if page is not None:
        page.wait_for_function("window.a2uiOutbox.length > 0")
        print("what the frame reported about itself:")
        for line in page.frame_locator("iframe.genux-sandbox").locator("#r").inner_text().splitlines():
            print("  ", line)
        action = page.evaluate("window.a2uiOutbox[0]")
        print("frame asked for action:", action["name"], "->", app.server_on_action(action)["updateDataModel"]["value"])
        print(ev.shot(page, "screenshot_probe.png"))

print("\n== what the sandbox does NOT protect against")
for item in LIMITATIONS:
    print(" -", item)
