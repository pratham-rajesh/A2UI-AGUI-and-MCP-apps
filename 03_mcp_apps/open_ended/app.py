"""MCP Apps, open-ended mode: the server's model writes HTML, shown two frames deep.

* ``generate_view`` (model only): the **server** calls its own model and returns the HTML as
  ``structuredContent``. The key stays in the server; the host and the view never see it.
* ``ui://genux-open/shell.html`` is a fixed view. It puts the HTML in a nested sandbox.
* ``view_action`` (app only): the one thing the generated page can reach, by way of the view.

The host's model gets one line of ``content``. It never reads the generated HTML.

Run as a script, this file is the MCP server (stdio).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mcp.server.apps import Apps  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp_types import CallToolResult  # noqa: E402
from mcpview import fail, ok, view_document  # noqa: E402

from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

VIEW_URI = "ui://genux-open/shell.html"
ALLOWED_ACTIONS = {"pick"}
FLAVORS = ("classic", "mint", "strawberry")
MAX_HTML = 20_000
MAX_REQUEST = 500

SYSTEM = "When the user wants something interactive, call generate_view with a short description, then reply briefly."

GENERATOR_SYSTEM = (
    "Reply with one self-contained HTML document and nothing else. No external files: the page has no network. "
    "To report a choice, define this function and call it: " + FRAME_SDK_JS +
    " The only action accepted is 'pick' with payload {flavor}, where flavor is one of: " + ", ".join(FLAVORS) + "."
)

VIEW_SCRIPT = """
const root = document.getElementById('root');
const note = document.getElementById('status');

// The generated page can only say {action, payload}. This view picks the tool; the page cannot.
async function onEvent(action, payload) {
  try { note.textContent = (await mcpApp.callTool('view_action', { action, payload })).content[0].text; }
  catch (err) { note.textContent = 'The host refused: ' + err.message; }
}

mcpApp.connect({
  'ui/notifications/tool-result': (result) => {
    const { html, title } = result.structuredContent;
    root.replaceChildren(catalogView.h('span', { class: 'badge' }, 'generated, sandboxed'), generatedFrame(html, title, onEvent));
  },
});
"""


def extract_html(text: str) -> str:
    """The reply, without a Markdown fence if the model added one."""
    fence = re.search(r"```(?:html)?\s*(.*?)```", text, re.S)
    return (fence.group(1) if fence else text).strip()


def build_server(llm) -> MCPServer:
    apps = Apps()
    votes: dict[str, int] = {}

    @apps.tool(resource_uri=VIEW_URI, visibility=["model"], description="Generate a small interactive view.")
    def generate_view(request: str) -> CallToolResult:
        if len(request) > MAX_REQUEST:
            return fail(f"request is longer than {MAX_REQUEST} characters")
        try:
            reply = llm.complete([{"role": "system", "content": GENERATOR_SYSTEM}, {"role": "user", "content": request}])
        except Exception as exc:  # noqa: BLE001 - only the type: a provider error can quote settings
            return fail(f"the view could not be generated ({type(exc).__name__})")
        document = extract_html(reply.text)
        if not document.startswith("<"):
            return fail("the generator did not return an HTML document")
        if len(document) > MAX_HTML:
            return fail(f"the generated document is over {MAX_HTML} characters")
        return ok(
            f"Generated an interactive view ({len(document)} characters of HTML), shown only inside a sandbox.",
            {"title": request, "html": document},
        )

    @apps.tool(resource_uri=VIEW_URI, visibility=["app"], description="The generated view reported a user action.")
    def view_action(action: str, payload: dict) -> CallToolResult:
        if action not in ALLOWED_ACTIONS:
            return fail(f"action {action!r} is not allowed. Allowed: {', '.join(sorted(ALLOWED_ACTIONS))}")
        flavor = payload.get("flavor")
        if flavor not in FLAVORS:
            return fail(f"flavor must be one of: {', '.join(FLAVORS)}")
        votes[flavor] = votes.get(flavor, 0) + 1
        return ok(f"The server recorded your vote for {flavor} ({votes[flavor]} so far).", {"votes": votes})

    apps.add_html_resource(VIEW_URI, view_document("Generated view", VIEW_SCRIPT, generated=True))
    return MCPServer("genux-open-ended", extensions=[apps])


def build_lab(llm, server=None):
    from host import server_params
    from serve import Codelab

    return Codelab(
        title="MCP Apps / open-ended mode",
        note="Scripted/offline model: it replays a fixed script whatever you type.",
        server=server or server_params(Path(__file__)),
        llm=llm,
        system=SYSTEM,
    )


if __name__ == "__main__":
    import scripted

    from shared.llm import get_llm

    build_server(get_llm(scripted.SERVER_REPLIES)).run("stdio")
