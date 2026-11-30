import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).parent))
from testkit import ask, call_tool, of_kind, text  # noqa: E402  (also sets up the other paths)

import app  # noqa: E402
import scripted  # noqa: E402
import serve  # noqa: E402
from host import APP_MIME_TYPE, server_params  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402


@pytest.mark.parametrize("turn,uri", [(0, app.METRIC_URI), (1, app.CHART_URI), (2, app.TABLE_URI)])
def test_each_tool_mounts_its_own_pre_written_view(turn, uri):
    steps, _, _ = ask(app.build_server(), scripted.REPLIES[2 * turn : 2 * turn + 2])
    view = of_kind(steps, "view")[0]
    assert view["uri"] == uri and view["html"].startswith("<!doctype html>")
    assert view["result"]["structuredContent"] == [scripted.METRIC, scripted.CHART, scripted.TABLE][turn]


def test_the_views_are_the_same_whatever_the_values_are():
    other = {"tool_calls": [scripted.call("show_metric", {"title": "Other", "value": "<script>x</script>"})]}
    first, _, _ = ask(app.build_server(), scripted.REPLIES[:2])
    second, _, _ = ask(app.build_server(), [other, "ok"])
    assert of_kind(first, "view")[0]["html"] == of_kind(second, "view")[0]["html"]


@pytest.mark.parametrize("name,arguments,fragment", [
    ("show_chart", {**scripted.CHART, "kind": "pie"}, "kind"),
    ("show_chart", {**scripted.CHART, "values": [1]}, "5 labels but 1 values"),
    ("show_table", {"columns": ["a", "b"], "rows": [["only one"]]}, "row 0 has 1 cells, expected 2"),
    ("show_metric", {"title": "no value"}, "value"),
])
def test_bad_values_give_a_readable_error_and_mount_no_view(name, arguments, fragment):
    steps, _, model = ask(app.build_server(), [{"tool_calls": [scripted.call(name, arguments)]}, "sorry"])
    assert steps[0]["ok"] is False and fragment in steps[0]["text"] and not of_kind(steps, "view")
    assert fragment in model.calls[1]["messages"][-1]["content"]  # so the model can correct it


def test_the_model_can_correct_itself_after_an_error():
    wrong = {"tool_calls": [scripted.call("show_chart", {**scripted.CHART, "values": [1]})]}
    steps, _, _ = ask(app.build_server(), [wrong, scripted.REPLIES[2], "fixed"])
    assert [s["ok"] for s in of_kind(steps, "call")] == [False, True] and len(of_kind(steps, "view")) == 1


def test_content_is_complete_text_for_a_host_without_views():
    result = call_tool(app.build_server(), "show_table", scripted.TABLE, views=False)
    assert text(result) == "Supply | In stock\nLemons | 60\nSugar (kg) | 4\nCups | 210"


def test_the_same_server_works_as_a_subprocess_over_stdio():
    steps, host, _ = ask(server_params(Path(app.__file__)), scripted.REPLIES[:2])
    assert of_kind(steps, "view")[0]["uri"] == app.METRIC_URI
    assert host.log[0] == "tools/list -> show_metric, show_chart, show_table"
    assert APP_MIME_TYPE == "text/html;profile=mcp-app"


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_three_views_draw_in_the_page_and_values_stay_text():
    hostile = {"tool_calls": [scripted.call("show_metric", {"title": "<img src=x>", "value": "<b>1</b>"})]}
    lab = app.build_lab(llm.MockLLM(scripted.REPLIES + [hostile, "done"]), server=app.build_server())
    with serve.running(lab) as (url, _), open_page(url=url, height=2200) as page:
        for n, prompt in enumerate(scripted.PROMPTS + ["markup"], 1):
            serve.ask(page, prompt, views=n)
        drawn = [serve.view_frame(page, n).locator("#root").inner_text() for n in range(1, 5)]
        elements = serve.view_frame(page, 4).locator("#root img, #root b").count()
    assert "142" in drawn[0] and "Cups sold per day" in drawn[1] and "Lemons" in drawn[2]
    assert "<img src=x>" in drawn[3] and "<b>1</b>" in drawn[3] and elements == 0
