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
from shared.catalog.catalog import CATALOG  # noqa: E402
from shared.shot import browser_available, open_page, wait_until  # noqa: E402


def stream(replies=scripted.REPLIES):
    mock = llm.MockLLM(replies)
    server = app.build_app(mock)
    res = TestClient(server).post("/agent", json=run_input([user("sales please")]))
    return parse_sse(res.text), mock, server


def test_stream_uses_only_the_basic_vocabulary_and_is_in_order():
    events, _, server = stream()
    kinds = {e["type"] for e in events}
    assert kinds == {"RUN_STARTED", "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "TOOL_CALL_START",
                     "TOOL_CALL_ARGS", "TOOL_CALL_END", "TOOL_CALL_RESULT", "RUN_FINISHED"}  # no state events in static mode
    assert events[0]["type"] == "RUN_STARTED" and events[-1]["type"] == "RUN_FINISHED"
    assert server.state.violations == [[]]


def test_tool_arguments_arrive_in_pieces_and_reassemble_to_the_props():
    events, _, _ = stream()
    args: dict[str, str] = {}
    names: dict[str, str] = {}
    for e in events:
        if e["type"] == "TOOL_CALL_START":
            names[e["toolCallId"]] = e["toolCallName"]
        if e["type"] == "TOOL_CALL_ARGS":
            args[e["toolCallId"]] = args.get(e["toolCallId"], "") + e["delta"]
    assert sum(e["type"] == "TOOL_CALL_ARGS" for e in events) > len(args)  # more than one piece per call
    by_name = {names[c]: json.loads(a) for c, a in args.items() if names[c] != "show_chart"}
    assert by_name == {"show_metric": scripted.METRIC, "show_table": scripted.TABLE}


def test_invalid_props_get_an_error_result_and_the_model_corrects():
    events, mock, _ = stream()
    results = [e["content"] for e in events if e["type"] == "TOOL_CALL_RESULT"]
    assert results[0] == "ok" and results[2:] == ["ok", "ok"]
    assert results[1].startswith("Error:") and "pie" in results[1]
    # the second model call was shown the rejection of the first chart
    assert any(m["role"] == "tool" and "pie" in m["content"] for m in mock.calls[1]["messages"])
    assert len(mock.calls) == 3


def test_each_tool_takes_its_schema_from_the_shared_catalog():
    cfg = app.build_config()
    for name, component in app.STATIC_TOOLS.items():
        assert cfg.tools[name][1] is CATALOG[component]["props"]
    assert set(app.STATIC_TOOLS.values()) == {"MetricCard", "Chart", "Table"}  # three pre-built components, nothing else


def test_a_component_outside_the_three_is_an_unknown_tool():
    events, _, _ = stream([{"tool_calls": [{"name": "show_form", "arguments": {}}]}, "done"])
    assert next(e for e in events if e["type"] == "TOOL_CALL_RESULT")["content"].startswith("Error: unknown tool 'show_form'")


def test_a_model_that_never_fixes_its_props_ends_in_run_error():
    bad = {"tool_calls": [{"name": "show_metric", "arguments": {"title": "x"}}]}  # value is required
    events, mock, server = stream([bad] * 9)
    assert events[-1]["type"] == "RUN_ERROR" and events[-1]["code"] == "max_turns" and len(mock.calls) == 4
    assert server.state.violations == [[]]


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_page_draws_only_components_whose_call_succeeded():
    server = app.build_app(llm.MockLLM(scripted.REPLIES))
    with running(server) as url, open_page(url=url) as page:
        page.fill("#prompt", "sales please")
        page.click("#send")
        wait_until(page, "document.getElementById('status').dataset.status === 'finished'")
        captions = page.locator(".tile > .caption").all_inner_texts()  # not the chart's own title
        value = page.inner_text(".tile .metric .value")
        wire = len(page.evaluate("window.aguiWire"))
    assert captions == ["show_metric → MetricCard", "show_chart → Chart", "show_table → Table"]  # the pie call drew nothing
    assert value == "128" and wire == len(server.state.log)


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_markup_in_props_is_shown_as_text_not_run():
    evil = {"title": '<img src=x onerror="window.pwned=1">', "value": "<b>1</b>"}
    server = app.build_app(llm.MockLLM([{"tool_calls": [{"name": "show_metric", "arguments": evil}]}, "done"]))
    with running(server) as url, open_page(url=url) as page:
        page.fill("#prompt", "x")
        page.click("#send")
        wait_until(page, "document.getElementById('status').dataset.status === 'finished'")
        page.wait_for_timeout(200)
        pwned = page.evaluate("window.pwned")
        shown = page.inner_text(".tile .metric")
        images = page.locator(".tile img").count()
    assert pwned is None and images == 0 and "<b>1</b>" in shown
