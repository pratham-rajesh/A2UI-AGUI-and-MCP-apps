"""Offline tests for the shared AG-UI layer: patches, event order, authorization, the agent loop, the page."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).parent))
import agui  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from serve import make_app, page_html, parse_sse, run_input, user  # noqa: E402

from shared import llm  # noqa: E402
from shared.sandbox import sandbox as sb  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402

DOC = {"ui": {"root": "a", "elements": {"a": {"type": "Text", "props": {"text": "hi"}}}}, "orders": []}

# (document, ops, expected result or None when the patch must be refused). Run in Python and in the page.
PATCH_CASES = [
    (DOC, [{"op": "add", "path": "/orders/-", "value": {"item": "x"}}], {**DOC, "orders": [{"item": "x"}]}),
    (DOC, [{"op": "replace", "path": "/ui/elements/a/props/text", "value": "yo"}], None),  # filled below
    (DOC, [{"op": "add", "path": "/orders/0", "value": 1}, {"op": "add", "path": "/orders/0", "value": 0}], {**DOC, "orders": [0, 1]}),
    (DOC, [{"op": "remove", "path": "/orders"}], {"ui": DOC["ui"]}),
    (DOC, [{"op": "replace", "path": "/missing", "value": 1}], None),
    (DOC, [{"op": "add", "path": "/orders/3", "value": 1}], None),            # index past the end
    (DOC, [{"op": "add", "path": "/orders/01", "value": 1}], None),           # leading zero
    (DOC, [{"op": "add", "path": "/__proto__/x", "value": 1}], None),         # prototype key
    (DOC, [{"op": "add", "path": "/a~1b", "value": 1}], {**DOC, "a/b": 1}),   # ~1 is "/"
    (DOC, [{"op": "move", "from": "/a", "path": "/b"}], None),                # not supported
    (DOC, [{"op": "add", "path": "/orders/-"}], None),                        # no value
]


def expected(i):
    if i == 1:
        out = json.loads(json.dumps(DOC))
        out["ui"]["elements"]["a"]["props"]["text"] = "yo"
        return out
    return PATCH_CASES[i][2]


@pytest.mark.parametrize("i", range(len(PATCH_CASES)))
def test_json_patch_in_python(i):
    doc, ops, _ = PATCH_CASES[i]
    want = expected(i)
    if want is None:
        with pytest.raises(agui.PatchError):
            agui.apply_patch(doc, ops)
    else:
        assert agui.apply_patch(doc, ops) == want


def test_patch_does_not_modify_its_input():
    before = json.dumps(DOC)
    agui.apply_patch(DOC, [{"op": "add", "path": "/orders/-", "value": 1}])
    assert json.dumps(DOC) == before


def ev(*types, **extra):
    return [{"type": t, **extra.get(t, {})} for t in types]


def test_verify_stream_accepts_a_good_run():
    events = [
        {"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m", "delta": "x"},
        {"type": "TEXT_MESSAGE_END", "messageId": "m"}, {"type": "TOOL_CALL_START", "toolCallId": "c"}, {"type": "TOOL_CALL_END", "toolCallId": "c"},
        {"type": "RUN_FINISHED"},
    ]
    assert agui.verify_stream(events) == []


@pytest.mark.parametrize("events,fragment", [
    ([{"type": "TEXT_MESSAGE_START", "messageId": "m"}], "first event must be RUN_STARTED"),
    ([{"type": "RUN_STARTED"}], "without RUN_FINISHED or RUN_ERROR"),
    ([{"type": "RUN_STARTED"}, {"type": "RUN_FINISHED"}, {"type": "RUN_FINISHED"}], "after the terminal event"),
    ([{"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "RUN_FINISHED"}], "is open"),
    ([{"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m", "delta": "x"}, {"type": "RUN_ERROR"}], "not open"),
    ([{"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "TEXT_MESSAGE_END", "messageId": "m"},
      {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "TEXT_MESSAGE_END", "messageId": "m"}, {"type": "RUN_FINISHED"}], "reused"),
    ([{"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "TOOL_CALL_START", "toolCallId": "c"}], "inside an open text message"),
    ([{"type": "RUN_STARTED"}, {"type": "TEXT_MESSAGE_START", "messageId": "m"}, {"type": "RUN_ERROR"}], None),  # RUN_ERROR is allowed while open
])
def test_verify_stream_rejects_bad_order(events, fragment):
    errors = agui.verify_stream(events)
    if fragment is None:
        assert errors == []
    else:
        assert any(fragment in e for e in errors), errors


def body(**kw):
    return agui.RunAgentInput.model_validate(run_input([user("hi")], **kw))


def test_authorize_action():
    ok = body(action={"name": "go", "payload": {"a": 1}})
    assert agui.authorize_action(ok, {"go"}) == ({"name": "go", "payload": {"a": 1}}, None)
    assert agui.authorize_action(body(), {"go"}) == (None, None)
    assert "not allowed" in agui.authorize_action(body(action={"name": "wipe"}), {"go"})[1]
    assert "uiAction must be" in agui.authorize_action(body(action={"name": 5}), {"go"})[1]
    assert "uiAction must be" in agui.authorize_action(body(action={"name": "go", "extra": 1}), {"go"})[1]
    assert "payload" in agui.authorize_action(body(action={"name": "go", "payload": {"x": "y" * 3000}}), {"go"})[1]


def echo_tool(state, args):
    return agui.ToolResult("done", patch=[{"op": "add", "path": "/seen", "value": args.get("v")}])


def cfg(**kw):
    tools = {"echo": ("echo", {"type": "object"}, echo_tool),
             "boom": ("raises", {"type": "object"}, lambda s, a: 1 / 0),
             "badpatch": ("bad patch", {"type": "object"}, lambda s, a: agui.ToolResult("x", patch=[{"op": "replace", "path": "/nope", "value": 1}]))}
    return agui.AgentConfig(system="s", tools=tools, allowed_actions={"go"}, **kw)


def run(replies, inp=None, **kw):
    mock = llm.MockLLM(replies)
    events = [agui.event_dict(e) for e in agui.run_agent(inp or body(), mock, cfg(**kw))]
    return events, mock


def types(events):
    return [e["type"] for e in events]


def test_run_agent_stream_shape_and_state_delta():
    events, _ = run([{"text": "ok", "tool_calls": [{"name": "echo", "arguments": {"v": 7}}]}, "bye"])
    t = types(events)
    assert t[0] == "RUN_STARTED" and t[-1] == "RUN_FINISHED" and agui.verify_stream(events) == []
    assert t.index("STATE_DELTA") < t.index("TOOL_CALL_RESULT")
    assert next(e for e in events if e["type"] == "STATE_DELTA")["delta"] == [{"op": "add", "path": "/seen", "value": 7}]
    args = "".join(e["delta"] for e in events if e["type"] == "TOOL_CALL_ARGS")
    assert json.loads(args) == {"v": 7}


def test_tool_failures_become_results_the_model_can_read():
    events, mock = run([{"tool_calls": [{"name": "nope", "arguments": {}}, {"name": "boom", "arguments": {}}, {"name": "badpatch", "arguments": {}}]}, "done"])
    results = [e["content"] for e in events if e["type"] == "TOOL_CALL_RESULT"]
    assert results[0].startswith("Error: unknown tool 'nope'") and "ZeroDivisionError" in results[1] and "does not exist" in results[2]
    assert "STATE_DELTA" not in types(events)  # a patch that cannot apply is never sent
    assert events[-1]["type"] == "RUN_FINISHED"
    seen = [m["content"] for m in mock.calls[1]["messages"] if m["role"] == "tool"]
    assert len(seen) == 3 and all(s.startswith("Error:") for s in seen)  # the model saw all three


def test_model_failure_is_a_terminal_run_error():
    events, _ = run([])  # script exhausted on the first call
    assert events[-1]["type"] == "RUN_ERROR" and events[-1]["code"] == "model_error" and agui.verify_stream(events) == []


def test_turn_cap_ends_the_run_with_an_error():
    events, mock = run([{"tool_calls": [{"name": "echo", "arguments": {}}]}] * 10, max_turns=3)
    assert events[-1]["type"] == "RUN_ERROR" and events[-1]["code"] == "max_turns" and len(mock.calls) == 3


def test_client_tool_call_ends_the_run_without_a_result():
    inp = agui.RunAgentInput.model_validate(run_input([user("hi")], tools=[{"name": "ask", "description": "d", "parameters": {"type": "object"}}]))
    events, mock = run([{"tool_calls": [{"name": "ask", "arguments": {"q": 1}}]}], inp=inp)
    assert "TOOL_CALL_RESULT" not in types(events) and events[-1]["type"] == "RUN_FINISHED" and len(mock.calls) == 1
    assert [t["function"]["name"] for t in mock.calls[0]["tools"]][-1] == "ask"  # the page's tool reached the model


def test_forbidden_action_never_reaches_the_model():
    events, mock = run([], inp=body(action={"name": "wipe_database"}))
    assert types(events) == ["RUN_STARTED", "RUN_ERROR"] and events[-1]["code"] == "action_not_allowed" and mock.calls == []


def test_allowed_action_is_given_to_the_model_as_a_user_message():
    _, mock = run(["fine"], inp=body(action={"name": "go", "payload": {"n": 1}}))
    assert '"name": "go"' in mock.calls[0]["messages"][-1]["content"] and mock.calls[0]["messages"][-1]["role"] == "user"


def test_endpoint_streams_sse_with_camel_case_and_logs_the_run():
    app = make_app("t", "n", llm.MockLLM(["hello there"]), cfg(), {"mode": "x"})
    res = TestClient(app).post("/agent", json=run_input([user("hi")], run="r9", thread="t9"))
    assert res.headers["content-type"].startswith("text/event-stream")
    assert res.text.startswith('data: {"type":"RUN_STARTED","threadId":"t9","runId":"r9"}\n\n')
    events = parse_sse(res.text)
    assert events == app.state.log and app.state.violations == [[]]
    assert "".join(e["delta"] for e in events if e["type"] == "TEXT_MESSAGE_CONTENT") == "hello there"


def test_endpoint_rejects_a_body_that_is_not_a_run_input():
    app = make_app("t", "n", llm.MockLLM([]), cfg(), {})
    res = TestClient(app).post("/agent", content=b'{"nope": 1}', headers={"content-type": "application/json"})
    assert res.status_code == 422 and res.json()["error"] == "not a RunAgentInput"


def test_page_embeds_config_safely():
    page = page_html("T <b>", "n", {"x": "</script><script>alert(1)</script>"})
    assert "<b>" not in page.split("<h2")[1].split("</h2>")[0] and "</script><script>alert(1)" not in page
    assert sb.CSP in page


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_page_and_python_apply_patches_the_same_way():
    with open_page(page_html("t", "n", {})) as page:
        for i, (doc, ops, _) in enumerate(PATCH_CASES):
            got = page.evaluate("([d, o]) => { try { return {ok: window.aguiTools.applyPatch(d, o)} } catch (e) { return {err: String(e.message)} } }", [doc, ops])
            want = expected(i)
            if want is None:
                assert "err" in got, (i, got)
            else:
                assert got == {"ok": want}, (i, got)


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_page_csp_matches_python_csp():
    doc = "<!DOCTYPE html><script>early()</script><head></head><body></body>"
    with open_page(page_html("t", "n", {})) as page:
        assert page.evaluate("(d) => window.aguiTools.injectCsp(d)", doc) == sb.inject_csp(doc).replace("&#x27;", "'")
