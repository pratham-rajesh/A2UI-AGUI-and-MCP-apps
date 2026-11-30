import copy
import json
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
from shared.shot import browser_available, open_page, wait_until  # noqa: E402

DONE = "document.getElementById('status').dataset.status === 'finished'"


def post(replies, messages=None, **kw):
    mock = llm.MockLLM(replies)
    server = app.build_app(mock)
    body = run_input(messages or [user("order please")], tools=[app.CONFIRM_TOOL], **kw)
    events = parse_sse(TestClient(server).post("/agent", json=body).text)
    assert server.state.violations == [[]]
    return events, mock


def history(answer, asked=scripted.ORDER, tool="confirm_order"):
    """What the page sends after the user answers: the call, then the tool message."""
    return [
        user("order please"),
        {"id": "a1", "role": "assistant", "toolCalls": [{"id": "c9", "type": "function", "function": {"name": tool, "arguments": json.dumps(asked)}}]},
        {"id": "t1", "role": "tool", "toolCallId": "c9", "content": json.dumps(answer)},
    ]


def results(events):
    return [e["content"] for e in events if e["type"] == "TOOL_CALL_RESULT"]


def test_one_page_mixes_catalog_elements_and_exactly_one_generated_region():
    events, _ = post(scripted.BUILD)
    state: dict = {}
    for e in events:
        if e["type"] == "STATE_DELTA":
            state = agui.apply_patch(state, e["delta"])
    kinds = [el["type"] for el in state["ui"]["elements"].values()]
    assert kinds.count("GeneratedView") == 1 and {"Stack", "Text", "MetricCard"} <= set(kinds) and state["orders"] == []


@pytest.mark.parametrize("count", [0, 2])
def test_a_page_with_no_or_two_generated_regions_is_refused(count):
    spec = copy.deepcopy(scripted.SPEC)
    if count == 0:
        spec["elements"]["explorer"] = {"type": "Text", "props": {"text": "x"}}
    else:
        spec["elements"]["hint"] = copy.deepcopy(spec["elements"]["explorer"])
    result = app.render_ui({}, {"spec": spec})
    assert result.error and f"found {count}" in result.content


def test_the_generated_region_cannot_be_rewritten_by_a_small_update():
    result = app.update_element({"ui": scripted.SPEC}, {"id": "explorer", "props": {"html": "<p>new</p>"}})
    assert result.error and "only be set by render_ui" in result.content


def test_record_order_without_a_confirmation_is_refused_and_the_client_tool_ends_the_run():
    events, mock = post(scripted.PICK, state={"ui": scripted.SPEC, "orders": []}, action={"name": "price_pick", "payload": {"price": 3}})
    assert results(events)[0] == "Error: " + app.NEEDS_CONFIRMATION
    names = [e["toolCallName"] for e in events if e["type"] == "TOOL_CALL_START"]
    assert names == ["record_order", "update_element", "confirm_order"]
    answered = {e["toolCallId"] for e in events if e["type"] == "TOOL_CALL_RESULT"}
    confirm_id = [e["toolCallId"] for e in events if e["type"] == "TOOL_CALL_START"][-1]
    assert confirm_id not in answered and events[-1]["type"] == "RUN_FINISHED" and len(mock.calls) == 2
    assert not [e for e in events if e["type"] == "STATE_DELTA" and "/orders" in e["delta"][0]["path"]]


def test_a_confirmed_order_is_recorded_once_even_if_the_model_asks_twice():
    twice = [{"tool_calls": [scripted.call("record_order", scripted.ORDER), scripted.call("record_order", scripted.ORDER)]}, "done"]
    events, _ = post(twice, messages=history({"confirmed": True}), state={"orders": []})
    assert results(events) == ["ok: order recorded", "Error: that confirmation has already been used"]


@pytest.mark.parametrize("messages,fragment", [
    (history({"confirmed": False}), "did not confirm"),
    (history({"confirmed": "yes"}), "did not confirm"),
    (history({"confirmed": True}, asked={"item": scripted.ORDER["item"], "price": 1}), "does not match"),
    (history({"confirmed": True}, tool="something_else"), "needs the user's confirmation"),
    (history({"confirmed": True}) + [user("later", 2)], "needs the user's confirmation"),  # an old confirmation
])
def test_record_order_refuses_anything_but_a_fresh_matching_confirmation(messages, fragment):
    events, _ = post([{"tool_calls": [scripted.call("record_order", scripted.ORDER)]}, "done"], messages=messages, state={"orders": []})
    assert results(events)[0].startswith("Error:") and fragment in results(events)[0]
    assert not [e for e in events if e["type"] == "STATE_DELTA"]


def test_a_forged_action_never_reaches_the_model():
    events, mock = post([], action={"name": "refund_everything"})
    assert events[-1]["code"] == "action_not_allowed" and mock.calls == []


def drive(page, confirm: bool):
    page.fill("#prompt", "order please")
    page.click("#send")
    wait_until(page, DONE)
    page.frame_locator("iframe.genux-sandbox").locator("body").evaluate("() => { window.kept = 'same frame' }")
    page.frame_locator("iframe.genux-sandbox").locator("button[data-price='3']").click()
    page.wait_for_selector("#confirm-yes")
    kept = page.frame_locator("iframe.genux-sandbox").locator("body").evaluate("() => window.kept || null")
    picked = page.inner_text("[data-id='picked'] .value")
    page.click("#confirm-yes" if confirm else "#confirm-no")
    wait_until(page, "window.aguiClient.runCount === 3 && " + DONE)
    return kept, picked, page.locator("#orders li").all_inner_texts()


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_pick_confirm_record_in_the_page_without_reloading_the_frame():
    server = app.build_app(llm.MockLLM(scripted.REPLIES))
    with running(server) as url, open_page(url=url) as page:
        kept, picked, orders = drive(page, confirm=True)
        chat = page.inner_text("#chat")
    assert kept == "same frame"  # a card changed; the generated region was left alone
    assert picked == "$3" and orders == ["lemonade stand order — $3"] and "Order recorded." in chat
    assert server.state.violations == [[], [], []]


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_cancel_records_nothing():
    server = app.build_app(llm.MockLLM(scripted.BUILD + scripted.PICK + scripted.CANCELLED))
    with running(server) as url, open_page(url=url) as page:
        _, _, orders = drive(page, confirm=False)
    assert orders == []
