import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).parent))
import app  # noqa: E402
from shared import llm  # noqa: E402


def call(name, **args):
    return llm.MockLLM([{"tool_calls": [{"name": name, "arguments": args}]}])


@pytest.mark.parametrize(
    "name,args",
    [("show_metric", {"title": "T", "value": "1"}), ("show_note", {"title": "T", "text": "x"}), ("show_signup", {"heading": "Hi"})],
)
def test_every_fixed_surface_passes_the_official_schema(name, args):
    for message in app.surface_for(name, args):
        assert app.a2ui.validate(message) == []


def test_model_choice_becomes_a_surface_with_bound_data():
    messages, store = app.run(call("show_metric", title="Sales", value="$5"), "sales?")
    assert [app.a2ui.message_type(m) for m in messages] == ["createSurface", "updateComponents", "updateDataModel"]
    surface = store.get(app.SURFACE_ID)
    assert surface.model["metric"]["value"] == "$5"
    assert "$5" in app.a2ui.render_surface_html(surface)


def test_unknown_tool_is_a_useful_error_not_a_crash():
    with pytest.raises(app.UnknownTool, match="show_metric"):
        app.run(call("delete_database"), "x")


def test_no_tool_call_is_an_error():
    with pytest.raises(app.UnknownTool):
        app.run(llm.MockLLM(["I would just describe it in words."]), "x")


def test_model_text_is_escaped_in_the_page():
    _, store = app.run(call("show_note", title="<img src=x onerror=alert(1)>", text="ok"), "x")
    page = app.a2ui.render_surface_html(store.get(app.SURFACE_ID))
    assert "<img src=x" not in page
