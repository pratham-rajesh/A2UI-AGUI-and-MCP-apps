"""python demo.py  ->  scripted/offline run of A2UI declarative mode, plus saved evidence."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app  # noqa: E402
import scripted  # noqa: E402
from shared import llm  # noqa: E402
from shared.evidence import Evidence  # noqa: E402
from shared.shot import open_page  # noqa: E402

ev = Evidence("01_a2ui", "declarative")
print(f"model: {ev.label()}")

print("\n== 1. hand-written stream, applied chunk by chunk")
store = app.a2ui.SurfaceStore()
pages = {}


def on_chunk(i, st):
    missing = app.placeholders(st)
    print(f"after chunk {i + 1}: {len(st.get(app.SID).components)} components defined, placeholders for: {missing or 'nothing'}")
    pages[i] = app.a2ui.render_surface_html(st.get(app.SID), "A2UI declarative", f"after chunk {i + 1} of 3", show_outbox=False)


app.play(app.contact_form_stream(), store, on_chunk)
ev.write("page_partial.html", pages[0])

print("\n== 2. the model writes the messages (first reply is wrong on purpose)")
mock = llm.get_llm(scripted.REPLIES)
messages, attempts = app.ask_model(mock, "A one-question survey with a Send button")
for a in attempts:
    print(f"attempt {a.number}: {'accepted' if not a.errors else str(len(a.errors)) + ' error(s)'}")
    for e in a.errors:
        print("   -", e[:150])
print("recovered:", messages is not None)

print("\n== 3. the user types, clicks Send; the server authorizes; the agent answers")
final = app.a2ui.render_surface_html(store.get(app.SID), "A2UI declarative", "final surface")
with open_page(pages[0], height=360) as page:
    print(ev.shot(page, "screenshot_partial.png"))
with open_page(final, height=520) as page:
    if page is None:
        print("SKIPPED browser interaction (no browser)")
    else:
        page.fill("input#name", "Ada")
        page.fill("input#email", "ada@example.com")
        page.click("button#send")
        outbox = page.evaluate("window.a2uiOutbox")
        print("client -> server:", json.dumps(outbox[0]))
        reply = app.agent_on_action(outbox[0], store)
        print("agent -> client:", json.dumps(reply[0]))
        forged = {**outbox[0], "name": "delete_everything"}
        print("forged action  :", app.agent_on_action(forged, store)[0]["updateDataModel"]["value"])
        for m in reply:
            store.apply(m)
            page.evaluate("(m) => window.a2uiApply(m)", m)  # the live page keeps what the user typed
        ev.write("page_final.html", page.content())
        print(ev.shot(page, "screenshot.png"))
