"""The loop, the workspace tools and the web endpoints, shared by all four modes."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import harness as hs  # noqa: E402
import serve  # noqa: E402
from draw import draw_events  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from shared import llm  # noqa: E402


def make(replies, **kw):
    model = llm.MockLLM(replies)
    return hs.Harness(model, "system", hs.spec_tool(["Text"], set()), **kw), model


def call(name, **arguments):
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


def of_kind(harness, kind):
    return [e for e in harness.events if e["kind"] == kind]


def test_a_tool_result_goes_back_to_the_model_for_the_next_turn():
    harness, model = make([call("read_file", path="test_log.txt"), "two tests failed"])
    harness.ask("what failed?")
    assert "test_empty_table" in model.calls[1]["messages"][-1]["content"]
    assert of_kind(harness, "text")[0]["text"] == "two tests failed"


def test_the_workspace_lists_only_its_own_files():
    assert hs.list_files().splitlines() == ["about.md", "test_log.txt"]


@pytest.mark.parametrize("path", ["../common/harness.py", "../../README.md", str(Path(__file__).resolve()), "nope.txt"])
def test_read_file_cannot_leave_the_workspace(path):
    assert hs.read_file(path).startswith("Error:")


@pytest.mark.parametrize("reply,fragment", [
    (call("run_shell", command="x"), "there is no tool"),
    (call("read_file", file="x"), "exactly these arguments"),
    (call("render_ui", spec={"root": "a", "elements": {}}), "non-empty"),
])
def test_a_bad_call_is_an_error_result_not_a_crash(reply, fragment):
    harness, model = make([reply, "ok"])
    harness.ask("x")
    assert fragment in model.calls[1]["messages"][-1]["content"] and of_kind(harness, "tool")[0]["ok"] is False


def test_a_model_that_never_stops_hits_the_turn_limit():
    harness, model = make([call("list_files")] * 6)
    harness.ask("x")
    assert len(model.calls) == 6 and "turn limit" in harness.events[-1]["text"]


def test_an_unlisted_action_never_reaches_the_model():
    harness, model = make([], actions={"catalog": {"refresh"}})
    assert harness.user_action("frame", "refresh") and harness.user_action("catalog", "delete_all")
    assert harness.user_action("catalog", "refresh", {"x": "y" * 3000}) == "payload must be a small object"
    assert model.calls == [] and len(of_kind(harness, "refused")) == 3


def test_model_text_is_not_read_as_terminal_markup():
    out = draw_events([{"kind": "ui", "spec": {"root": "t", "elements": {"t": {"type": "Text", "props": {"text": "[red]x[/red]"}}}}}])
    assert out == "[red]x[/red]"


def test_the_terminal_draws_all_six_catalog_components():
    elements = {
        "s": {"type": "Stack", "props": {}, "children": ["t", "m", "c", "g", "b"]},
        "t": {"type": "Text", "props": {"text": "Report"}},
        "m": {"type": "MetricCard", "props": {"title": "Failed", "value": "2"}},
        "c": {"type": "Chart", "props": {"kind": "bar", "labels": ["parser"], "values": [18]}},
        "g": {"type": "Table", "props": {"columns": ["[red]Module"], "rows": [["renderer"]]}},
        "b": {"type": "ButtonRow", "props": {"buttons": [{"label": "Show", "action": "show"}]}},
    }
    out = draw_events([{"kind": "ui", "spec": {"root": "s", "elements": elements}}])
    for fragment in ["Report", "Failed", "parser", "[red]Module", "renderer", "[ Show ]"]:
        assert fragment in out


def test_the_endpoints_refuse_bad_requests_and_replay_events():
    harness, _ = make(["hello"])
    client = TestClient(serve.make_app(harness, "t"))
    json_type = {"content-type": "application/json"}
    codes = [
        client.post("/ask", content="{}", headers={"content-type": "text/plain"}).status_code,
        client.post("/ask", content="x" * (serve.MAX_BODY + 1), headers=json_type).status_code,
        client.post("/ask", content="[1]", headers=json_type).status_code,
        client.post("/ask", json={"prompt": 1}).status_code,
        client.post("/action", json={"source": "catalog", "name": "x"}).status_code,
        client.post("/ask", json={"prompt": "hi"}).status_code,
        client.post("/ask", json={"prompt": "again"}).status_code,  # the script has run out
    ]
    assert codes == [415, 413, 422, 422, 403, 200, 502]
    sent = [json.loads(line[6:]) for line in client.get("/events?follow=false").text.splitlines() if line.startswith("data: ")]
    assert sent == harness.events
    assert "frame-src 'none'" in client.get("/").headers["content-security-policy"]
