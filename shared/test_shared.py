"""Offline tests for the catalog, renderer, sandbox and correction loop."""

import copy

import pytest

from shared import llm
from shared.catalog.catalog import CORE_TYPES, check_actions, validate_spec
from shared.correction import generate_validated
from shared.render_html import render_page
from shared.sandbox import sandbox as sb
from shared.shot import browser_available, open_page

GOOD = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["m", "c", "b"]},
        "m": {"type": "MetricCard", "props": {"title": "Sales", "value": "$120", "delta": "+4%"}},
        "c": {"type": "Chart", "props": {"kind": "bar", "labels": ["a", "b"], "values": [1, 2]}},
        "b": {"type": "ButtonRow", "props": {"buttons": [{"label": "Refresh", "action": "refresh"}]}},
    },
}


def test_valid_spec_has_no_errors():
    assert validate_spec(GOOD) == []


def test_unknown_type_prop_and_child_errors_are_specific():
    bad = copy.deepcopy(GOOD)
    bad["elements"]["m"]["props"] = {"title": "x"}  # missing value
    bad["elements"]["c"]["type"] = "Pie"
    bad["elements"]["main"]["children"].append("ghost")
    errors = " | ".join(validate_spec(bad))
    assert "elements.m.props" in errors and "'value' is a required property" in errors
    assert "'Pie' is not in the catalog" in errors
    assert "unknown element id 'ghost'" in errors


def test_cycle_and_missing_root_are_reported():
    cyc = copy.deepcopy(GOOD)
    cyc["elements"]["main"]["children"] = ["main"]
    assert any("cycle" in e for e in validate_spec(cyc))
    assert validate_spec({"root": "x", "elements": {"y": {}}})[0].startswith("spec.root")


@pytest.mark.parametrize("spec", [
    {"root": "a", "elements": {"a": {"type": "Stack", "children": "a"}}},
    {"root": "a", "elements": {"a": {"type": "Stack", "children": [{}]}}},
    {"root": ["a"], "elements": {"a": {"type": "Stack"}}},
])
def test_wrongly_typed_ids_are_errors_not_crashes(spec):
    assert validate_spec(spec)


def test_generated_view_needs_explicit_opt_in():
    spec = {"root": "g", "elements": {"g": {"type": "GeneratedView", "props": {"html": "<b>x</b>"}}}}
    assert validate_spec(spec)  # core catalog rejects it
    assert validate_spec(spec, CORE_TYPES + ["GeneratedView"]) == []


def test_valid_spec_is_not_permission_to_act():
    assert validate_spec(GOOD) == []
    assert check_actions(GOOD, {"refresh"}) == []
    assert check_actions(GOOD, {"export"})  # 'refresh' is valid JSON but not allowed


def test_renderer_escapes_model_text():
    spec = copy.deepcopy(GOOD)
    spec["elements"]["m"]["props"]["title"] = "<script>alert(1)</script>"
    page = render_page(spec)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_sandbox_iframe_is_locked_down():
    frame = sb.sandbox_iframe("<html><head><title>t</title></head><body><script>1</script></body></html>")
    assert 'sandbox="allow-scripts"' in frame and "allow-same-origin" not in frame
    assert "Content-Security-Policy" in frame and "default-src" in frame


def test_csp_is_first_in_head_even_with_no_head():
    doc = sb.inject_csp("<p>hi</p>")
    assert doc.index("Content-Security-Policy") < doc.index("<p>hi</p>")
    doc2 = sb.inject_csp("<html><head><script>x</script></head></html>")
    assert doc2.index("Content-Security-Policy") < doc2.index("<script>")


def test_csp_precedes_a_script_written_before_head_and_replaces_a_doctype():
    doc = sb.inject_csp("<!DOCTYPE html><script>early()</script><head></head><body></body>")
    assert doc.startswith("<!doctype html><meta http-equiv=")
    assert doc.index("Content-Security-Policy") < doc.index("early()")
    assert doc.lower().count("<!doctype") == 1


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_script_placed_before_head_is_still_under_the_csp():
    probe = (
        "var v=[];document.addEventListener('securitypolicyviolation',e=>v.push(e.violatedDirective));"
        "fetch('http://127.0.0.1:9/x').catch(()=>{});setTimeout(()=>parent.postMessage({v:v},'*'),300)"
    )
    host = "<body>" + sb.sandbox_iframe(f"<script>{probe}</script><head></head><body>x</body>") + "<script>window.got=null;addEventListener('message',e=>window.got=e.data)</script></body>"
    with open_page(host) as page:
        page.wait_for_function("window.got!==null", timeout=5000)
        assert page.evaluate("window.got") == {"v": ["connect-src"]}


def test_sandbox_message_validation():
    ok = {"type": "genux:event", "action": "refresh", "payload": {}}
    assert sb.validate_event(ok, {"refresh"}) == (True, "ok")
    assert not sb.validate_event({**ok, "action": "rm_rf"}, {"refresh"})[0]
    assert not sb.validate_event({**ok, "extra": 1}, {"refresh"})[0]
    assert not sb.validate_event({**ok, "type": "other"}, {"refresh"})[0]
    assert not sb.validate_event("refresh", {"refresh"})[0]
    assert not sb.validate_event({**ok, "payload": {"x": "y" * 5000}}, {"refresh"})[0]


def test_correction_loop_recovers_from_bad_json_then_bad_spec():
    import json

    broken = copy.deepcopy(GOOD)
    broken["elements"]["m"]["props"] = {"title": "x"}
    mock = llm.MockLLM(["not json at all", json.dumps(broken), "```json\n" + json.dumps(GOOD) + "\n```"])
    out = generate_validated(mock, [{"role": "user", "content": "dashboard"}], validate_spec)
    assert out.ok and len(out.attempts) == 3
    assert "not valid JSON" in out.attempts[0].errors[0]
    assert "value" in out.attempts[1].errors[0]
    # the model was shown the errors on its next turn
    assert "rejected" in mock.calls[1]["messages"][-1]["content"]


def test_correction_loop_gives_up_cleanly():
    mock = llm.MockLLM(["nope", "nope", "nope"])
    out = generate_validated(mock, [], validate_spec, max_attempts=3)
    assert not out.ok and len(out.attempts) == 3
