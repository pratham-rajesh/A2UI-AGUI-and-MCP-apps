"""MCP Apps, static mode: three tools, each tied to one pre-written ``ui://`` view.

The model picks a tool and fills its arguments. It writes no layout and no markup. The view for
that tool was written ahead of time and only draws the values the server returns.

Run as a script, this file is the MCP server (stdio).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mcp.server.apps import Apps  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp_types import CallToolResult  # noqa: E402
from mcpview import fail, ok, spec_to_text, view_document  # noqa: E402

from shared.catalog.catalog import validate_spec  # noqa: E402

VIEWS = {  # view URI -> the one catalog component it draws
    "ui://genux-static/metric.html": "MetricCard",
    "ui://genux-static/chart.html": "Chart",
    "ui://genux-static/table.html": "Table",
}
METRIC_URI, CHART_URI, TABLE_URI = VIEWS

SYSTEM = (
    "You show numbers to the user. Call exactly one of show_metric, show_chart or show_table, "
    "then answer in one short sentence."
)


def view_script(component: str) -> str:
    return f"""
mcpApp.connect({{
  'ui/notifications/tool-result': (result) => {{
    const spec = {{ elements: {{ only: {{ type: '{component}', props: result.structuredContent }} }} }};
    document.getElementById('root').replaceChildren(catalogView.draw(spec, 'only', {{}}));
  }},
}});
"""


def present(component: str, props: dict, extra: list[str] | None = None) -> CallToolResult:
    """Check the values against the catalog, then answer with text and view data."""
    spec = {"root": "only", "elements": {"only": {"type": component, "props": props}}}
    errors = validate_spec(spec) + (extra or [])
    if errors:
        return fail("; ".join(errors))
    return ok(spec_to_text(spec), props)


def build_server() -> MCPServer:
    apps = Apps()

    @apps.tool(resource_uri=METRIC_URI, description="Show one headline number.")
    def show_metric(title: str, value: str, delta: str = "") -> CallToolResult:
        return present("MetricCard", {"title": title, "value": value, **({"delta": delta} if delta else {})})

    @apps.tool(resource_uri=CHART_URI, description="Show one series as a chart. kind is 'bar' or 'line'.")
    def show_chart(title: str, kind: str, labels: list[str], values: list[float]) -> CallToolResult:
        mismatch = [] if len(labels) == len(values) else [f"{len(labels)} labels but {len(values)} values"]
        return present("Chart", {"title": title, "kind": kind, "labels": labels, "values": values}, mismatch)

    @apps.tool(resource_uri=TABLE_URI, description="Show a small table.")
    def show_table(columns: list[str], rows: list[list[str]]) -> CallToolResult:
        ragged = [f"row {i} has {len(r)} cells, expected {len(columns)}" for i, r in enumerate(rows) if len(r) != len(columns)]
        return present("Table", {"columns": columns, "rows": rows}, ragged)

    for uri, component in VIEWS.items():
        apps.add_html_resource(uri, view_document(f"{component} view", view_script(component)))
    return MCPServer("genux-static", extensions=[apps])


def build_lab(llm, server=None):
    """The host side of this codelab. By default the server runs as a subprocess over stdio."""
    from host import server_params
    from serve import Codelab

    return Codelab(
        title="MCP Apps / static mode",
        note="Scripted/offline model: it replays a fixed script whatever you type.",
        server=server or server_params(Path(__file__)),
        llm=llm,
        system=SYSTEM,
    )


if __name__ == "__main__":
    build_server().run("stdio")
