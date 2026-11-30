"""Harness, open-ended mode: a tool that emits HTML, shown in a sandboxed page.

The page can send one message shape. The only action accepted is ``pick``, and it goes back
into the loop.

    python app.py --web      # web page (the terminal cannot show HTML)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness import Harness, html_tool  # noqa: E402

from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

ACTIONS = {"pick"}
TITLE = "Harness / open-ended mode"
SYSTEM = (
    "You are a coding assistant. When a picture or a control helps, call render_html with one self-contained "
    "page (it has no network). To report a choice, define and call: " + FRAME_SDK_JS +
    " The only action accepted is 'pick' with payload {module}."
)


def build(llm) -> Harness:
    return Harness(llm, SYSTEM, html_tool, actions={"frame": ACTIONS})


if __name__ == "__main__":
    import scripted
    from serve import make_app, running

    from shared.llm import get_llm

    with running(make_app(build(get_llm(scripted.REPLIES)), TITLE)) as url:
        input(f"{url}  (Enter to stop) ")
