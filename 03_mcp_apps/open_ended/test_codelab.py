import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
from testkit import ask, call_tool, of_kind, text  # noqa: E402  (also sets up the other paths)

import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def server(*generator_replies):
    return app.build_server(llm.MockLLM(list(generator_replies)))


def generate(reply, request: str = "a thing"):
    return call_tool(server(reply), "generate_view", {"request": request})


def test_the_html_goes_to_the_view_and_the_hosts_model_gets_one_line():
    steps, _, model = ask(server(scripted.PICKER_HTML), scripted.REPLIES[:2], scripted.PROMPTS[0])
    assert of_kind(steps, "view")[0]["result"]["structuredContent"]["html"] == scripted.PICKER_HTML
    told = model.calls[1]["messages"][-1]["content"]
    assert told.startswith("Generated an interactive view") and "<" not in told
    assert "genuxSend" not in json.dumps(model.calls)


def test_a_markdown_fence_is_removed():
    result = generate("Here you go:\n```html\n<!doctype html><p>x</p>\n```")
    assert result.structured_content["html"] == "<!doctype html><p>x</p>"


@pytest.mark.parametrize("reply,fragment", [
    ("I cannot do that.", "did not return an HTML document"),
    ("<p>" + "x" * app.MAX_HTML, "over 20000 characters"),
])
def test_a_bad_generation_is_an_error_with_no_view(reply, fragment):
    result = generate(reply)
    assert result.is_error and fragment in text(result) and result.structured_content is None


def test_a_long_request_is_refused_before_the_model_is_called():
    model = llm.MockLLM([])
    result = call_tool(app.build_server(model), "generate_view", {"request": "x" * (app.MAX_REQUEST + 1)})
    assert result.is_error and model.calls == []


def test_a_provider_error_is_named_but_its_message_is_not_passed_on():
    class Failing:
        def complete(self, messages, tools=None):
            raise ConnectionError("detail that could quote a setting")

    result = call_tool(app.build_server(Failing()), "generate_view", {"request": "x"})
    assert result.is_error and "ConnectionError" in text(result) and "quote a setting" not in text(result)


@pytest.mark.parametrize("action,payload,fragment", [
    ("delete_everything", {}, "is not allowed"),
    ("pick", {"flavor": "petrol"}, "flavor must be one of"),
    ("pick", {}, "flavor must be one of"),
])
def test_the_server_checks_the_action_and_its_value(action, payload, fragment):
    result = call_tool(server(), "view_action", {"action": action, "payload": payload})
    assert result.is_error and fragment in text(result)


needs_browser = pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")


def lab(host_replies, generator_replies):
    return app.build_lab(llm.MockLLM(host_replies), server=server(*generator_replies))


@needs_browser
def test_a_click_two_frames_deep_reaches_the_server():
    with serve.running(lab(scripted.REPLIES[:2], [scripted.PICKER_HTML])) as (url, app_), open_page(url=url, height=1000) as page:
        serve.ask(page, scripted.PROMPTS[0], views=1)
        view = serve.view_frame(page)
        view.frame_locator("iframe.genux-sandbox").locator("button[data-flavor='mint']").click()
        view.locator("#status:not(:empty)").wait_for()
        status = view.locator("#status").inner_text()
        sandbox = view.locator("iframe.genux-sandbox").get_attribute("sandbox")
        outer = page.get_attribute("iframe.mcp-proxy", "sandbox")
        in_host = page.locator("button[data-flavor]").count()
        log = list(app_.state.host.log)
    assert status == "The server recorded your vote for mint (1 so far)."
    assert sandbox == "allow-scripts" and outer == "allow-scripts allow-same-origin" and in_host == 0
    assert "tools/call view_action [from view] -> ok" in log


@needs_browser
def test_the_probe_is_contained_its_forged_calls_ignored_and_its_action_refused():
    with serve.running(lab(scripted.REPLIES[2:], [scripted.PROBE_HTML])) as (url, app_), open_page(url=url, height=1000) as page:
        serve.ask(page, scripted.PROMPTS[1], views=1)
        view = serve.view_frame(page)
        probe = view.frame_locator("iframe.genux-sandbox")
        probe.locator("li", has_text="network:").wait_for()
        view.locator("#status:not(:empty)").wait_for()
        page.wait_for_timeout(500)  # give any forged message time to arrive
        report = probe.locator("li").all_inner_texts()
        status = view.locator("#status").inner_text()
        from_view = [line for line in app_.state.host.log if "from view" in line or line.startswith("refused")]
        calls_on_wire = [line for line in serve.wire_lines(page) if "tools/call" in line]
    assert report == [
        "forged tools/call sent to three windows",
        "view DOM: blocked", "host DOM: blocked", "storage: blocked", "network: blocked",
    ]
    assert "'delete_everything' is not allowed" in status
    # One call got through: the one the view itself made for the well-shaped but unknown action.
    assert from_view == ["tools/call view_action [from view] -> isError"] and len(calls_on_wire) == 1
