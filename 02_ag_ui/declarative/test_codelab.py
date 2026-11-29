import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
import agui  # noqa: E402
import app  # noqa: E402
import scripted  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from serve import parse_sse, run_input, running, user  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def post(server, **kw):
    kw.setdefault("messages", [user("dashboard please")])
    return parse_sse(TestClient(server).post("/agent", json=run_input(**kw)).text)


def replay(state, events):
    """What a client does with the state events."""
    for e in events:
        if e["type"] == "STATE_SNAPSHOT":
            state = e["snapshot"]
        elif e["type"] == "STATE_DELTA":
            state = agui.apply_patch(state, e["delta"])
    return state


def test_the_patches_rebuild_exactly_the_validated_spec():
    server = app.build_app(llm.MockLLM(scripted.REPLIES))
    events = post(server)
    deltas = [e for e in events if e["type"] == "STATE_DELTA"]
    assert len(deltas) == 1 + len(scripted.GOOD_SPEC["elements"])  # the shell, then one per element
    assert deltas[1]["delta"][0]["path"] == "/ui/elements/main"  # parents first
    assert replay({}, events) == {"ui": scripted.GOOD_SPEC}
    assert server.state.violations == [[]]


def test_rejected_specs_change_no_state_and_the_model_sees_why():
    mock = llm.MockLLM(scripted.REPLIES)
    events = post(app.build_app(mock))
    results = [e["content"] for e in events if e["type"] == "TOOL_CALL_RESULT"]
    assert "'Map' is not in the catalog" in results[0]  # validity
    assert "'delete_all_orders' is not allowed" in results[1]  # authorization
    assert results[2].startswith("ok")
    first_delta = next(i for i, e in enumerate(events) if e["type"] == "STATE_DELTA")
    second_error = [i for i, e in enumerate(events) if e["type"] == "TOOL_CALL_RESULT"][1]
    assert first_delta > second_error  # nothing reached the page from the two bad specs
    assert any("delete_all_orders" in m["content"] for m in mock.calls[2]["messages"] if m["role"] == "tool")


def test_a_button_click_sends_one_small_delta():
    server = app.build_app(llm.MockLLM(scripted.REPLIES[4:]))
    events = post(server, state={"ui": scripted.GOOD_SPEC}, action={"name": "refresh_sales", "payload": {}})
    deltas = [e["delta"] for e in events if e["type"] == "STATE_DELTA"]
    assert deltas == [[{"op": "replace", "path": "/ui/elements/total/props", "value": scripted.NEW_TOTAL}]]


def test_a_forged_action_never_reaches_the_model():
    mock = llm.MockLLM([])
    events = post(app.build_app(mock), state={"ui": scripted.GOOD_SPEC}, action={"name": "delete_all_orders"})
    assert [e["type"] for e in events] == ["RUN_STARTED", "RUN_ERROR"] and mock.calls == []


def test_update_is_refused_for_missing_elements_bad_props_and_tampered_state():
    state = {"ui": copy.deepcopy(scripted.GOOD_SPEC)}
    assert "no element 'nope'" in app.update_element(state, {"id": "nope", "props": {}}).content
    assert "value" in app.update_element(state, {"id": "total", "props": {"title": "x"}}).content
    state["ui"]["elements"]["actions"]["props"]["buttons"][0]["action"] = "delete_all_orders"  # edited in the browser
    tampered = app.update_element(state, {"id": "total", "props": scripted.NEW_TOTAL})
    assert tampered.error and "not allowed" in tampered.content


def test_generated_html_is_not_part_of_this_catalog():
    spec = {"root": "g", "elements": {"g": {"type": "GeneratedView", "props": {"html": "<p>"}}}}
    result = app.render_ui({}, {"spec": spec})
    assert result.error and "not in the catalog" in result.content


def test_a_second_render_replaces_the_dashboard_in_one_delta():
    result = app.render_ui({"ui": scripted.GOOD_SPEC}, {"spec": scripted.GOOD_SPEC})
    assert [op["op"] for op in result.patch] == ["replace"] and not result.one_delta_per_op


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_page_builds_the_dashboard_and_a_click_updates_it():
    mock = llm.MockLLM(scripted.REPLIES)
    server = app.build_app(mock)
    done = "document.getElementById('status').dataset.status === 'finished'"
    with running(server) as url, open_page(url=url) as page:
        page.fill("#prompt", "dashboard please")
        page.click("#send")
        page.wait_for_function(done)
        before = page.inner_text("[data-id='total'] .value")
        skeletons = page.locator(".skeleton").count()
        page.click("button[data-action='refresh_sales']")
        page.wait_for_function("document.querySelector(\"[data-id='total'] .value\").textContent === '$355' && " + done)
        calls_before = len(mock.calls)
        page.evaluate("window.aguiClient.sendAction('delete_all_orders', {})")
        page.wait_for_function("document.getElementById('status').dataset.status === 'error'")
        status = page.inner_text("#status")
        after = page.inner_text("[data-id='total'] .value")
    assert before == "$320" and skeletons == 0 and after == "$355"
    assert "not allowed" in status and len(mock.calls) == calls_before
