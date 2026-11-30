import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402
from harness import MAX_HTML  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def test_the_html_goes_to_the_screen_and_the_model_gets_one_line():
    model = llm.MockLLM(scripted.REPLIES)
    harness = app.build(model)
    harness.ask(scripted.PROMPTS[0])
    assert [e["html"] for e in harness.events if e["kind"] == "html"] == [scripted.PICKER_HTML]
    assert model.calls[1]["messages"][-1]["content"] == "ok: shown in the sandbox"


@pytest.mark.parametrize("html", ["", "   ", "x" * (MAX_HTML + 1), 5])
def test_empty_oversized_or_non_string_html_is_refused(html):
    harness = app.build(llm.MockLLM([scripted.call("render_html", title="t", html=html), "sorry"]))
    harness.ask("x")
    assert not [e for e in harness.events if e["kind"] == "html"]
    assert [e["ok"] for e in harness.events if e["kind"] == "tool"] == [False]


def test_only_pick_from_the_frame_is_accepted():
    model = llm.MockLLM(["noted"])
    harness = app.build(model)
    assert harness.user_action("frame", "run_command") and harness.user_action("catalog", "pick")
    assert model.calls == []
    assert harness.user_action("frame", "pick", {"module": "parser"}) is None and len(model.calls) == 1


needs_browser = pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")


@needs_browser
def test_a_click_in_the_frame_goes_back_into_the_loop():
    model = llm.MockLLM(scripted.REPLIES)
    harness = app.build(model)
    with serve.running(serve.make_app(harness, app.TITLE)) as url, open_page(url=url) as page:
        serve.send(page, scripted.PROMPTS[0])
        serve.click(page, page.frame_locator("iframe.genux-sandbox").locator("button[data-module='renderer']"))
        sandbox = page.get_attribute("iframe.genux-sandbox", "sandbox")
        in_host = page.locator("button[data-module]").count()
    assert sandbox == "allow-scripts" and in_host == 0
    assert '"module": "renderer"' in model.calls[2]["messages"][-1]["content"]


@needs_browser
def test_the_probe_is_contained_and_its_action_refused():
    model = llm.MockLLM(scripted.REPLIES[3:])
    harness = app.build(model)
    with serve.running(serve.make_app(harness, app.TITLE)) as url, open_page(url=url) as page:
        serve.send(page, scripted.PROMPTS[1])
        frame = page.frame_locator("iframe.genux-sandbox")
        frame.locator("li", has_text="network:").wait_for()
        serve.wait_until(page, "document.getElementById('log').textContent.includes('refused>')")
        report = sorted(frame.locator("li").all_inner_texts())
    assert report == ["host DOM: blocked", "network: blocked", "storage: blocked"]
    assert len(model.calls) == 2  # both belong to the prompt; the refused action added none
