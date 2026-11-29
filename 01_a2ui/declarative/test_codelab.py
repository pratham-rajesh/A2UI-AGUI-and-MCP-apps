import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).parent))
import app  # noqa: E402
import scripted  # noqa: E402
from shared import llm  # noqa: E402
from shared.shot import browser_available  # noqa: E402


def test_hand_written_stream_is_schema_valid_and_forward_references_resolve():
    store = app.a2ui.SurfaceStore()
    seen = []
    app.play(app.contact_form_stream(), store, lambda i, s: seen.append(app.placeholders(s)))
    assert seen[0] == ["email", "name", "send", "status"]  # children named before they arrive
    assert seen[1] == ["send", "status"]
    assert seen[2] == []


def test_placeholder_is_drawn_until_the_component_arrives():
    store = app.a2ui.SurfaceStore()
    app.play(app.contact_form_stream()[:1], store)
    assert "waiting for component" in app.a2ui.render_surface_html(store.get(app.SID))


def test_update_before_create_is_an_error():
    store = app.a2ui.SurfaceStore()
    with pytest.raises(KeyError, match="createSurface"):
        store.apply(app.a2ui.update_data_model("nope", "/x", 1))


def test_validation_names_the_real_cause():
    bad = app.a2ui.update_components("s", [{"id": "root", "component": "Dropdown"}])
    assert "not in the catalog" in app.a2ui.validate(bad)[0]
    no_action = app.a2ui.update_components("s", [{"id": "root", "component": "Button", "child": "x"}])
    assert "action" in app.a2ui.validate(no_action)[0]
    no_root = app.a2ui.update_components("s", [{"id": "a", "component": "Text", "text": "x"}])
    assert "root" in app.a2ui.validate(no_root)[0]


def test_correction_loop_recovers_with_specific_feedback():
    mock = llm.MockLLM(scripted.REPLIES)
    messages, attempts = app.ask_model(mock, "survey")
    assert messages is not None and len(attempts) == 2
    first = " ".join(attempts[0].errors)
    assert "Dropdown" in first and "action" in first
    assert "Dropdown" in mock.calls[1]["messages"][-1]["content"]  # the model saw its errors


def test_prompt_is_generated_from_the_catalog():
    prompt = app.catalog_prompt()
    for name in ("Text", "Button", "TextField", "Card"):
        assert f"- {name}:" in prompt


def test_garbage_reply_fails_cleanly():
    messages, attempts = app.ask_model(llm.MockLLM(["not jsonl"] * 3), "x")
    assert messages is None and "not valid JSON" in attempts[0].errors[0]


def test_action_allowlist():
    store = app.a2ui.SurfaceStore()
    good = {"name": "submit_contact", "surfaceId": "contact", "sourceComponentId": "send", "context": {"name": "Ada", "email": "a@b.c"}}
    assert "Thanks, Ada" in app.agent_on_action(good, store)[0]["updateDataModel"]["value"]
    forged = {**good, "name": "delete_everything"}
    assert "Rejected" in app.agent_on_action(forged, store)[0]["updateDataModel"]["value"]
    assert not app.a2ui.handle_action({"name": 5}, {"x"})[0]


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_click_resolves_context_from_the_data_model_in_a_real_page():
    from shared.shot import open_page

    store = app.a2ui.SurfaceStore()
    app.play(app.contact_form_stream(), store)
    page_html = app.a2ui.render_surface_html(store.get(app.SID))
    with open_page(page_html) as page:
        page.fill("input#name", "Ada")
        page.click("button#send")
        sent = page.evaluate("window.a2uiOutbox")[0]
    assert sent["name"] == "submit_contact" and sent["context"]["name"] == "Ada"
    assert json.dumps(sent)  # serializable


def test_dangling_reference_is_caught_for_the_whole_stream():
    sid = "s"
    stream = [
        app.a2ui.create_surface(sid),
        app.a2ui.update_components(sid, [{"id": "root", "component": "Column", "children": ["ghost"]}]),
    ]
    assert any("'ghost' is referenced but never defined" in e for e in app.validate_stream(stream))
    assert app.validate_stream(stream[1:])[0].startswith("the first message must be createSurface")
