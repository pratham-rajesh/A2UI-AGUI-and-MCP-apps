"""Harness, mixed mode: catalog components plus exactly one generated region, on the same loop.

A pick in the generated region goes back into the loop; the model redraws the report. Buttons do
the same. Both are checked before the model hears of them.

    python app.py --web      # web page
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import SIX, Harness, spec_tool, system_prompt  # noqa: E402

from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

TYPES = [*SIX, "GeneratedView"]
CATALOG_ACTIONS = {"reset_pick"}
FRAME_ACTIONS = {"module_pick"}
TITLE = "Harness / mixed mode"
SYSTEM = system_prompt(
    "You are a coding assistant. Draw a report with render_ui: a Stack root and exactly one GeneratedView. "
    "In its html, report a choice with: " + FRAME_SDK_JS + " The only action is 'module_pick' with payload {module}.",
    TYPES, CATALOG_ACTIONS,
)


def one_region(spec: dict) -> list[str]:
    found = sum(el["type"] == "GeneratedView" for el in spec["elements"].values())
    errors = [] if found == 1 else [f"need exactly one GeneratedView, found {found}"]
    if spec["elements"][spec["root"]]["type"] != "Stack":
        errors.append("the root element must be a Stack")
    return errors


def build(llm) -> Harness:
    return Harness(llm, SYSTEM, spec_tool(TYPES, CATALOG_ACTIONS, one_region),
                   actions={"catalog": CATALOG_ACTIONS, "frame": FRAME_ACTIONS})


if __name__ == "__main__":
    import scripted
    from serve import make_app, running

    from shared.llm import get_llm

    with running(make_app(build(get_llm(scripted.REPLIES)), TITLE)) as url:
        input(f"{url}  (Enter to stop) ")
