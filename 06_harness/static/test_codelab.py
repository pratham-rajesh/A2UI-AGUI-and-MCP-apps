import os
import subprocess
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


def run(replies=scripted.REPLIES):
    model = llm.MockLLM(replies)
    harness = app.build(model)
    harness.ask(scripted.PROMPT)
    return harness, model


def drawn(harness):
    return [e["spec"] for e in harness.events if e["kind"] == "ui"]


def test_the_loop_reads_is_refused_once_then_draws_one_card():
    harness, model = run()
    assert drawn(harness) == [scripted.SPEC]
    assert [e["ok"] for e in harness.events if e["kind"] == "tool"] == [True, False, True]
    assert "send exactly one MetricCard" in model.calls[2]["messages"][-1]["content"]


@pytest.mark.parametrize("spec,fragment", [
    ({"root": "t", "elements": {"t": {"type": "Table", "props": {"columns": ["a"], "rows": []}}}}, "not in the catalog"),
    ({"root": "failed", "elements": {"failed": {"type": "MetricCard", "props": {"title": "x"}}}}, "'value' is a required property"),
])
def test_anything_but_a_valid_metric_card_is_refused(spec, fragment):
    harness, model = run([scripted.call("render_ui", spec=spec), "sorry"])
    assert drawn(harness) == [] and fragment in model.calls[1]["messages"][-1]["content"]


def test_the_model_is_told_only_that_it_was_drawn():
    _, model = run()
    assert model.calls[3]["messages"][-1]["content"] == "ok: drawn"


@pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")
def test_the_card_arrives_in_the_page_over_sse():
    harness = app.build(llm.MockLLM(scripted.REPLIES))
    with serve.running(serve.make_app(harness, app.TITLE)) as url, open_page(url=url) as page:
        serve.send(page, scripted.PROMPT)
        ui, log = page.inner_text("#ui"), page.inner_text("#log")
    assert ui.split() == ["Failed", "tests", "2"] and "[refused] render_ui" in log


def test_the_terminal_app_runs_with_redirected_output():
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "LIVE")}
    proc = subprocess.run([sys.executable, "app.py"], cwd=Path(__file__).parent, capture_output=True, env=env, timeout=60)
    assert proc.returncode == 0, proc.stderr.decode(errors="replace")[-500:]
    assert "Failed tests" in proc.stdout.decode("utf-8")
