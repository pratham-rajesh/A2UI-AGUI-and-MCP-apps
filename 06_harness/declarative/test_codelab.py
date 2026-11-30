import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402
from draw import draw_events  # noqa: E402
from harness import SIX  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def run(replies=scripted.REPLIES):
    model = llm.MockLLM(replies)
    harness = app.build(model)
    harness.ask(scripted.PROMPT)
    return harness, model


def drawn(harness):
    return [e["spec"] for e in harness.events if e["kind"] == "ui"]


def test_the_catalog_has_six_components():
    assert len(SIX) == 6 and all(name in app.SYSTEM for name in SIX) and "Form" not in app.SYSTEM


def test_the_invalid_report_is_explained_and_corrected():
    harness, model = run()
    assert drawn(harness) == [scripted.SPEC]
    assert "elements.chart.props.kind" in model.calls[2]["messages"][-1]["content"]


def with_element(key, element):
    spec = copy.deepcopy(scripted.SPEC)
    spec["elements"][key] = element
    return spec


@pytest.mark.parametrize("spec,fragment", [
    (with_element("failed", {"type": "Form", "props": {"fields": [{"name": "a", "label": "A"}], "submit_action": "x"}}), "not in the catalog"),
    (with_element("buttons", {"type": "ButtonRow", "props": {"buttons": [{"label": "x", "action": "delete_logs"}]}}), "'delete_logs' is not allowed"),
])
def test_a_spec_outside_the_catalog_or_actions_is_refused(spec, fragment):
    harness, model = run([scripted.call("render_ui", spec=spec), "sorry"])
    assert drawn(harness) == [] and fragment in model.calls[1]["messages"][-1]["content"]


def test_a_button_press_is_the_next_turn_of_the_same_conversation():
    harness, model = run()
    assert harness.user_action("catalog", "show_failures") is None
    assert model.calls[4]["messages"][-1] == {"role": "user", "content": '[ui action] {"name": "show_failures", "payload": {}}'}
    assert drawn(harness)[-1] == scripted.DETAILED


def test_the_terminal_draws_the_same_events():
    harness, _ = run()
    out = draw_events(harness.events)
    for word in ["Test report", "Failed tests", "parser", "[ Show failures ]"]:
        assert word in out


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_the_button_in_the_page_reaches_the_loop():
    harness = app.build(llm.MockLLM(scripted.REPLIES))
    with serve.running(serve.make_app(harness, app.TITLE)) as url, open_page(url=url) as page:
        serve.send(page, scripted.PROMPT)
        before = page.locator("#ui table").count()
        serve.click(page, page.locator("button[data-action='show_failures']"))
        rows = page.locator("#ui tbody tr").count()
    assert before == 0 and rows == 2
