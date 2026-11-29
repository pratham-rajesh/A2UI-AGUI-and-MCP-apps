"""AG-UI, open-ended mode: the model writes the HTML, a CUSTOM event carries it to a sandbox.

AG-UI has no "here is some HTML" event, so the protocol's extension point is used: ``CUSTOM`` with
a name this app defines (``genux.html_artifact``) and a value it defines ({id, title, html}).

The page never puts that HTML in itself. It goes into an iframe built the same way as in
shared/sandbox (``sandbox="allow-scripts"``, CSP ahead of every byte of model markup, one message
shape out). What the frame sends back becomes ``forwardedProps.uiAction``, and the server checks
the name before the model hears about it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import agui  # noqa: E402
from serve import make_app  # noqa: E402

from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

EVENT_NAME = "genux.html_artifact"
ALLOWED_ACTIONS = {"order"}  # what generated HTML may ask for
MAX_HTML = 20_000

SYSTEM = (
    "When the user wants something interactive, call show_artifact with a complete self-contained HTML document. "
    "No external files or network. To report a user action, include this function and call it: " + FRAME_SDK_JS +
    " The only action accepted is 'order' with payload {cups}."
)


def show_artifact(_state: dict, args: dict) -> agui.ToolResult:
    html, title = args.get("html"), args.get("title", "Generated view")
    if not isinstance(html, str) or not html.strip():
        return agui.ToolResult.fail("html must be a non-empty string")
    if len(html) > MAX_HTML:
        return agui.ToolResult.fail(f"html is {len(html)} characters; the limit is {MAX_HTML}")
    if not isinstance(title, str):
        return agui.ToolResult.fail("title must be a string")
    # No attempt to "clean" the HTML. The containment is the sandbox, not a filter.
    value = {"title": title[:80], "html": html}
    return agui.ToolResult("ok: artifact shown", events=[agui.CustomEvent(name=EVENT_NAME, value=value)])


def build_config() -> agui.AgentConfig:
    schema = {"type": "object", "properties": {"title": {"type": "string"}, "html": {"type": "string"}}, "required": ["html"]}
    return agui.AgentConfig(
        system=SYSTEM,
        tools={"show_artifact": ("Show an interactive HTML view.", schema, show_artifact)},
        allowed_actions=set(ALLOWED_ACTIONS),
        snapshot=False,
    )


def build_app(llm):
    return make_app(
        "AG-UI / open-ended mode",
        "Scripted/offline model: it replays a fixed script whatever you type.",
        llm, build_config(), {"mode": "open_ended", "customEvent": EVENT_NAME},
    )
