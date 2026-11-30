"""MCP Apps, declarative mode: the model writes a catalog spec, one view draws it.

* ``render_dashboard`` (model only) validates the spec and returns it as ``structuredContent``
* ``dashboard_action`` (app only) is what a button in the view calls; the model never sees it
* one fixed view, ``ui://genux-declarative/dashboard.html``, renders whatever valid spec arrives

An invalid spec is a result with ``isError``, so the model can read the errors and try again.

Run as a script, this file is the MCP server (stdio).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mcp.server.apps import Apps  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp_types import CallToolResult  # noqa: E402
from mcpview import fail, ok, spec_to_text, view_document  # noqa: E402

from shared.catalog.catalog import CORE_TYPES, catalog_prompt, check_actions, validate_spec  # noqa: E402

VIEW_URI = "ui://genux-declarative/dashboard.html"
ALLOWED_ACTIONS = {"show_details", "hide_details"}
DETAILS_ID = "server_details"
DETAILS = {"type": "Table", "props": {"columns": ["Day", "Cups"], "rows": [["Mon", 24], ["Tue", 31], ["Wed", 27]]}}

SYSTEM = "\n".join(
    [
        "You build a lemonade dashboard. Call render_dashboard with a spec {root, elements:{id:{type,props,children}}}. "
        "The root must be a Stack. Button actions allowed: " + ", ".join(sorted(ALLOWED_ACTIONS)) + ".",
        *catalog_prompt(CORE_TYPES).splitlines()[1:-1],
        "Then answer in one short sentence.",
    ]
)

VIEW_SCRIPT = """
const root = document.getElementById('root');
const note = document.getElementById('status');

function show(result) {
  if (result.isError) { note.textContent = result.content[0].text; return; }
  note.textContent = '';
  root.replaceChildren(catalogView.render(result.structuredContent.spec, ctx));
}

const ctx = {
  action: async (name) => {
    try { show(await mcpApp.callTool('dashboard_action', { action: name })); }
    catch (err) { note.textContent = 'The host refused: ' + err.message; }
  },
};

// Only the server's validated result is drawn. tool-input carries the model's raw arguments.
mcpApp.connect({ 'ui/notifications/tool-result': show });
"""


def check_spec(spec: dict) -> list[str]:
    """Shape first, then action names, then this codelab's one extra rule."""
    errors = validate_spec(spec, CORE_TYPES) or check_actions(spec, ALLOWED_ACTIONS)
    if not errors and spec["elements"][spec["root"]]["type"] != "Stack":
        errors = ["the root element must be a Stack"]
    return errors


def build_server() -> MCPServer:
    apps = Apps()
    current: dict = {}  # the last dashboard. One user, one process: a local demo.

    @apps.tool(resource_uri=VIEW_URI, visibility=["model"], description="Render a dashboard from a catalog spec.")
    def render_dashboard(spec: dict) -> CallToolResult:
        errors = check_spec(spec)
        if errors:
            return fail("; ".join(errors))
        current["spec"] = copy.deepcopy(spec)
        return ok(spec_to_text(spec), {"spec": spec})

    @apps.tool(resource_uri=VIEW_URI, visibility=["app"], description="A button on the dashboard was pressed.")
    def dashboard_action(action: str) -> CallToolResult:
        if action not in ALLOWED_ACTIONS:
            return fail(f"action {action!r} is not allowed. Allowed: {', '.join(sorted(ALLOWED_ACTIONS))}")
        if "spec" not in current:
            return fail("there is no dashboard yet")
        spec = copy.deepcopy(current["spec"])
        children = spec["elements"][spec["root"]].setdefault("children", [])
        if action == "show_details":
            spec["elements"][DETAILS_ID] = copy.deepcopy(DETAILS)
            if DETAILS_ID not in children:
                children.append(DETAILS_ID)
        else:
            spec["elements"].pop(DETAILS_ID, None)
            if DETAILS_ID in children:
                children.remove(DETAILS_ID)
        current["spec"] = spec
        return ok(spec_to_text(spec), {"spec": spec})

    apps.add_html_resource(VIEW_URI, view_document("Catalog dashboard", VIEW_SCRIPT))
    return MCPServer("genux-declarative", extensions=[apps])


def build_lab(llm, server=None):
    from host import server_params
    from serve import Codelab

    return Codelab(
        title="MCP Apps / declarative mode",
        note="Scripted/offline model: it replays a fixed script whatever you type.",
        server=server or server_params(Path(__file__)),
        llm=llm,
        system=SYSTEM,
    )


if __name__ == "__main__":
    build_server().run("stdio")
