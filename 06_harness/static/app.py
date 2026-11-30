"""Harness, static mode: ``render_ui`` accepts one component only.

    python app.py            # terminal
    python app.py --web      # web page
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import Harness, spec_tool, system_prompt  # noqa: E402

TYPES = ["MetricCard"]
TITLE = "Harness / static mode"


def one_element(spec: dict) -> list[str]:
    return [] if len(spec["elements"]) == 1 else ["send exactly one MetricCard"]


SYSTEM = system_prompt("You are a coding assistant. Read the workspace, then show one MetricCard with render_ui.", TYPES, set())


def build(llm) -> Harness:
    return Harness(llm, SYSTEM, spec_tool(TYPES, set(), one_element))


if __name__ == "__main__":
    import scripted
    from draw import draw_events
    from serve import make_app, running

    from shared.llm import get_llm

    harness = build(get_llm(scripted.REPLIES))
    if "--web" in sys.argv:
        with running(make_app(harness, TITLE)) as url:
            input(f"{url}  (Enter to stop) ")
    else:
        harness.ask(scripted.PROMPT)
        print(draw_events(harness.events))
