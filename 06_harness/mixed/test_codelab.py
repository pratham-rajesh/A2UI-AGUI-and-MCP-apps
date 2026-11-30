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

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


@pytest.mark.parametrize("count", [0, 2])
def test_no_or_two_generated_regions_are_refused(count):
    spec = copy.deepcopy(scripted.SPEC)
    if count == 0:
        spec["elements"]["bars"] = {"type": "Text", "props": {"text": "x"}}
    else:
        spec["elements"]["buttons"] = copy.deepcopy(spec["elements"]["bars"])
    model = llm.MockLLM([scripted.call("render_ui", spec=spec), "sorry"])
    app.build(model).ask("x")
    assert f"found {count}" in model.calls[1]["messages"][-1]["content"]


def test_each_source_has_its_own_actions():
    model = llm.MockLLM(["ok", "ok"])
    harness = app.build(model)
    assert harness.user_action("frame", "reset_pick") and harness.user_action("catalog", "module_pick")
    assert model.calls == []
    assert harness.user_action("frame", "module_pick", {"module": "server"}) is None
    assert harness.user_action("catalog", "reset_pick") is None and len(model.calls) == 2


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_a_pick_goes_through_the_loop_and_redraws_the_report():
    model = llm.MockLLM(scripted.REPLIES)
    harness = app.build(model)
    with serve.running(serve.make_app(harness, app.TITLE)) as url, open_page(url=url, height=1200) as page:
        serve.send(page, scripted.PROMPT)
        serve.click(page, page.frame_locator("iframe.genux-sandbox").locator("button[data-module='renderer']"))
        after = page.locator("[data-id='picked'] .value").inner_text()
        serve.click(page, page.locator("button[data-action='reset_pick']"))
        cleared = page.locator("[data-id='picked'] .value").inner_text()
    assert (after, cleared) == ("renderer", "nothing yet")
    assert '"module": "renderer"' in model.calls[3]["messages"][-1]["content"]
