"""Harness, declarative mode: ``render_ui(spec)`` over a six-component catalog.

The same events are drawn in the terminal (rich) and in a web page (SSE). A button press goes
back into the loop as a new turn.

    python app.py            # terminal
    python app.py --web      # web page
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import SIX, Harness, spec_tool, system_prompt  # noqa: E402

ACTIONS = {"show_failures"}
TITLE = "Harness / declarative mode"
SYSTEM = system_prompt("You are a coding assistant. Read the workspace, then draw a report with render_ui.", SIX, ACTIONS)


def build(llm) -> Harness:
    return Harness(llm, SYSTEM, spec_tool(SIX, ACTIONS), actions={"catalog": ACTIONS})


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
        harness.user_action("catalog", "show_failures")
        print(draw_events(harness.events))
