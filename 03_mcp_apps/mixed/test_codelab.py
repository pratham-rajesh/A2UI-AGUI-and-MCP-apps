import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
from testkit import ask, call_tool, of_kind, text  # noqa: E402  (also sets up the other paths)

import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402
import text_host  # noqa: E402
from host import server_params  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


def plan(model, spec=scripted.SPEC, views: bool = True, request: str = "bars"):
    return call_tool(app.build_server(model), "price_planner", {"spec": spec, "region_request": request}, views=views)


def test_the_view_gets_the_catalog_part_plus_one_generated_region():
    result = plan(llm.MockLLM([scripted.EXPLORER]))
    elements = result.structured_content["spec"]["elements"]
    assert result.structured_content["region_source"] == "model"
    assert [e["type"] for e in elements.values()].count("GeneratedView") == 1
    assert elements[app.REGION_ID]["props"]["html"] == scripted.EXPLORER
    assert result.structured_content["spec"]["elements"]["main"]["children"][-1] == app.REGION_ID
    assert "<" not in text(result)  # the host's model never reads the HTML


class Failing:
    def complete(self, messages, tools=None):
        raise TimeoutError("slow")


@pytest.mark.parametrize("model", [Failing(), llm.MockLLM(["no html here"]), llm.MockLLM(["<p>" + "x" * app.MAX_HTML])])
def test_a_failed_region_falls_back_to_a_labelled_stand_in(model):
    result = plan(model)
    assert not result.is_error and result.structured_content["region_source"] == "stand-in"
    assert result.structured_content["spec"]["elements"][app.REGION_ID]["props"]["html"] == app.STAND_IN
    assert "(stand-in)" in text(result)


def without(key: str) -> dict:
    spec = copy.deepcopy(scripted.SPEC)
    del spec["elements"][key]
    spec["elements"]["main"]["children"].remove(key)
    return spec


def changed(**elements) -> dict:
    spec = copy.deepcopy(scripted.SPEC)
    spec["elements"].update(elements)
    return spec


@pytest.mark.parametrize("spec,fragment", [
    (without("picked"), "needs a MetricCard with id 'picked'"),
    (changed(region={"type": "Text", "props": {"text": "x"}}), "reserved"),
    (changed(mine={"type": "GeneratedView", "props": {"html": "<p>x</p>"}}), "not in the catalog"),
    (changed(buttons={"type": "ButtonRow", "props": {"buttons": [{"label": "Pay", "action": "price_pick"}]}}), "'price_pick' is not allowed"),
])
def test_the_hosts_part_is_validated_before_anything_is_generated(spec, fragment):
    model = llm.MockLLM([])
    result = plan(model, spec)
    assert result.is_error and fragment in text(result) and model.calls == []


def test_a_client_without_views_gets_text_and_nothing_is_generated():
    model = llm.MockLLM([])
    result = plan(model, views=False)
    assert model.calls == [] and result.structured_content is None
    assert "Selected price: none yet" in text(result) and "Prices on offer: $2, $2.5, $3." in text(result)


def test_the_text_host_reads_no_view_over_real_stdio():
    import anyio

    steps, log = anyio.run(text_host.run, llm.MockLLM(scripted.TEXT_REPLIES), server_params(Path(app.__file__)))
    assert [s["kind"] for s in steps] == ["call", "text"] and "Price | Cups sold" in steps[0]["text"]
    assert log == ["tools/list -> price_planner, planner_action (app only)", "tools/call price_planner [from model] -> ok"]


def act(action: str, payload: dict):
    return call_tool(app.build_server(llm.MockLLM([])), "planner_action", {"action": action, "payload": payload})


@pytest.mark.parametrize("action,payload,fragment", [
    ("buy_now", {}, "is not allowed"),
    ("price_pick", {"price": 99}, "price must be one of"),
    ("price_pick", {"price": "3"}, "price must be one of"),
    ("price_pick", {}, "price must be one of"),
])
def test_the_server_checks_the_action_and_the_price(action, payload, fragment):
    result = act(action, payload)
    assert result.is_error and fragment in text(result)


def test_an_accepted_pick_returns_only_the_card_that_changed():
    assert act("price_pick", {"price": 2.5}).structured_content == {"update": {"id": "picked", "element": app.picked_card("$2.5")}}


needs_browser = pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")


def run_page(generator_replies, steps):
    lab = app.build_lab(llm.MockLLM(scripted.REPLIES), server=app.build_server(llm.MockLLM(generator_replies)))
    with serve.running(lab) as (url, _), open_page(url=url, height=1400) as page:
        serve.ask(page, scripted.PROMPT, views=1)
        view = serve.view_frame(page)
        return steps(view, view.frame_locator("iframe.genux-sandbox"))


@needs_browser
def test_a_pick_replaces_one_card_and_leaves_the_generated_frame_alone():
    def steps(view, region):
        picked = view.locator("[data-id='picked'] .value")
        region.locator("body").evaluate("() => { window.kept = 'same frame' }")
        region.locator("button[data-price='3']").click()
        view.locator("[data-id='picked'] .value", has_text="$3").wait_for()
        after_pick = (picked.inner_text(), region.locator("body").evaluate("() => window.kept || null"))
        view.locator("button[data-action='reset_pick']").click()
        view.locator("[data-id='picked'] .value", has_text="none yet").wait_for()
        return after_pick, picked.inner_text()

    assert run_page([scripted.EXPLORER], steps) == (("$3", "same frame"), "none yet")


@needs_browser
def test_the_stand_in_is_announced_and_still_works():
    def steps(view, region):
        notice = view.locator("#status").inner_text()
        region.locator("button[data-price='2']").click()
        view.locator("[data-id='picked'] .value", has_text="$2").wait_for()
        return notice

    assert "built-in stand-in, not model-written" in run_page(["not html"], steps)
