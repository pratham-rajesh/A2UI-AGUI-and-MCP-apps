import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).parent))
import app  # noqa: E402
import scripted  # noqa: E402
from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page, wait_until  # noqa: E402

ACTION = {"name": "price_pick", "surfaceId": "stand", "sourceComponentId": "html-artifact", "context": {"price": 3}}


def test_one_surface_mixes_catalog_components_and_one_html_region():
    kinds = [c["component"] for c in app.build_store().get(app.SID).components.values()]
    assert kinds.count("HtmlArtifact") == 1 and {"Text", "TextField", "Button", "Card", "Column"} <= set(kinds)


def test_messages_validate_only_with_the_custom_catalog_enabled():
    for m in app.surface_messages():
        assert app.a2ui.validate(m, allow_custom=True) == []
    assert app.a2ui.validate(app.surface_messages()[1])  # Basic Catalog alone rejects HtmlArtifact


def test_agent_reply_that_changes_components_is_rejected_and_corrected():
    mock = llm.MockLLM(scripted.REPLIES)
    reply = app.agent_turn(mock, ACTION)
    assert len(mock.calls) == 2  # bad reply, then the corrected one
    assert "only contain updateDataModel" in mock.calls[1]["messages"][-1]["content"]
    assert all(app.a2ui.message_type(m) == "updateDataModel" for m in reply)


def test_agent_that_never_complies_yields_a_safe_status():
    reply = app.agent_turn(llm.MockLLM([scripted.BAD_PICK] * 3), ACTION)
    assert "could not answer" in reply[0]["updateDataModel"]["value"]


def test_forged_action_never_reaches_the_model():
    mock = llm.MockLLM([])
    reply = app.agent_turn(mock, {**ACTION, "name": "drop_tables"})
    assert mock.calls == [] and "Rejected" in reply[0]["updateDataModel"]["value"]


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_both_kinds_of_control_send_actions_and_the_page_updates():
    store = app.build_store()
    page_html = app.a2ui.render_surface_html(store.get(app.SID))
    mock = llm.MockLLM([scripted.GOOD_PICK, scripted.ORDER_DONE])
    with open_page(page_html) as page:
        page.frame_locator("iframe.genux-sandbox").locator("button[data-p='3']").click()
        page.fill("input#note", "no ice")
        page.click("button#send")
        wait_until(page, "window.a2uiOutbox.length >= 2")
        first, second = page.evaluate("window.a2uiOutbox")
        for m in app.agent_turn(mock, first):
            page.evaluate("(m) => window.a2uiApply(m)", m)
        text = page.inner_text("[data-text-path='/status']")
    assert first["name"] == "price_pick" and first["context"] == {"price": 3}
    assert second["name"] == "submit_order" and second["context"]["note"] == "no ice"
    assert "Price set" in text
    assert json.dumps(second)
