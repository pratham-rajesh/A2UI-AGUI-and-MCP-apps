"""python demo.py  ->  scripted/offline run of A2UI mixed mode, plus saved evidence."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app  # noqa: E402
import scripted  # noqa: E402
from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("01_a2ui", "mixed")
print(f"model: {ev.label()}")
store = app.build_store()
surface = store.get(app.SID)
kinds = sorted({c["component"] for c in surface.components.values()})
print("components in one surface:", ", ".join(kinds))
page_html = app.a2ui.render_surface_html(surface, "A2UI mixed", "A2UI / mixed mode (scripted model)")
ev.write("page.html", page_html)
mock = llm.get_llm(scripted.REPLIES)


def deliver(page, action):
    """Server hands an action to the agent and applies the validated reply to the live page."""
    for m in app.agent_turn(mock, action):
        store.apply(m)
        page.evaluate("(m) => window.a2uiApply(m)", m)


with open_page(page_html, height=620) as page:
    if page is None:
        print("SKIPPED browser steps (no browser)")
        sys.exit(0)
    print(ev.shot(page, "screenshot_before.png"))
    print("\n== 1. click 'pick' on the $3 row inside the generated region")
    page.frame_locator("iframe.genux-sandbox").locator("button[data-p='3']").click()
    page.wait_for_function("window.a2uiOutbox.length >= 1")
    action = page.evaluate("window.a2uiOutbox[0]")
    print("client -> agent:", json.dumps(action))
    deliver(page, action)  # reply 1 is wrong; the correction loop asks again and gets reply 2
    print("model turns used:", len(mock.calls), "(the first reply tried to change components and was rejected)")
    print("rejection shown to the model:", mock.calls[1]["messages"][-1]["content"].splitlines()[-1])

    print("\n== 2. type a note in the catalog text field and press Send order")
    page.fill("input#note", "no ice please")
    page.click("button#send")
    page.wait_for_function("window.a2uiOutbox.length >= 2")
    action = page.evaluate("window.a2uiOutbox[1]")
    print("client -> agent context:", json.dumps(action["context"]))
    deliver(page, action)
    print(ev.shot(page, "screenshot_after.png"))
    print("status text on page:", page.inner_text("[data-text-path='/status']"))
