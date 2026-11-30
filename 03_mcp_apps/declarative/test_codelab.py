import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
from testkit import ask, call_tool, of_kind, text, with_host  # noqa: E402  (also sets up the other paths)

import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def render(spec: dict):
    return call_tool(app.build_server(), "render_dashboard", {"spec": spec})


def changed(**elements) -> dict:
    spec = copy.deepcopy(scripted.SPEC)
    spec["elements"].update(elements)
    return spec


def test_the_invalid_spec_is_explained_and_the_next_attempt_succeeds():
    steps, _, model = ask(app.build_server(), scripted.REPLIES, scripted.PROMPT)
    assert [s["ok"] for s in of_kind(steps, "call")] == [False, True]
    assert "elements.sales.props: 'value' is a required property" in model.calls[1]["messages"][3]["content"]  # the first tool answer (the list grows)
    views = of_kind(steps, "view")
    assert len(views) == 1 and views[0]["result"]["structuredContent"]["spec"] == scripted.SPEC


@pytest.mark.parametrize("spec,fragment", [
    (changed(x={"type": "Iframe", "props": {}}), "'Iframe' is not in the catalog"),
    (changed(x={"type": "GeneratedView", "props": {"html": "<p>x</p>"}}), "'GeneratedView' is not in the catalog"),
    (changed(buttons={"type": "ButtonRow", "props": {"buttons": [{"label": "Go", "action": "delete_all"}]}}), "'delete_all' is not allowed"),
    ({"root": "t", "elements": {"t": {"type": "Text", "props": {"text": "x"}}}}, "root element must be a Stack"),
    (changed(main={"type": "Stack", "props": {}, "children": "title"}), "must be a list of element ids"),
])
def test_what_the_catalog_does_not_allow_is_refused(spec, fragment):
    result = render(spec)
    assert result.is_error and fragment in text(result) and result.structured_content is None


def test_content_carries_the_dashboard_as_text():
    assert text(render(scripted.SPEC)).splitlines()[:2] == ["Lemonade this week", "Cups sold: 142 (+8%)"]


@pytest.mark.parametrize("action,fragment", [
    ("delete_everything", "is not allowed"),
    ("show_details", "there is no dashboard yet"),
])
def test_the_server_checks_the_action_itself(action, fragment):
    result = call_tool(app.build_server(), "dashboard_action", {"action": action})
    assert result.is_error and fragment in text(result)


def test_show_and_hide_change_the_servers_spec_and_never_duplicate():
    async def work(host):
        await host.ask(scripted.PROMPT)
        return [await host.app_call("dashboard_action", {"action": a}) for a in ("show_details", "show_details", "hide_details")]

    results, _, _ = with_host(app.build_server(), scripted.REPLIES, work)
    children = [r["structuredContent"]["spec"]["elements"]["main"]["children"] for r in results]
    assert [c.count(app.DETAILS_ID) for c in children] == [1, 1, 0]


def test_the_model_never_sees_the_app_only_tool():
    steps, _, model = ask(app.build_server(), [{"tool_calls": [scripted.call("dashboard_action", {"action": "show_details"})]}, "ok"])
    assert [t["function"]["name"] for t in model.calls[0]["tools"]] == ["render_dashboard"]
    assert steps[0]["ok"] is False


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_a_button_in_the_view_adds_and_removes_the_table():
    lab = app.build_lab(llm.MockLLM(scripted.REPLIES), server=app.build_server())
    with serve.running(lab) as (url, server), open_page(url=url, height=1300) as page:
        serve.ask(page, scripted.PROMPT, views=1)
        view = serve.view_frame(page)
        before = view.locator("table").count()
        view.locator("button[data-action='show_details']").click()
        view.locator("table").wait_for()
        rows = view.locator("tbody tr").count()
        view.locator("button[data-action='hide_details']").click()
        view.locator("table").wait_for(state="detached")
        log = list(server.state.host.log)
    assert before == 0 and rows == 3
    assert log.count("tools/call dashboard_action [from view] -> ok") == 2
