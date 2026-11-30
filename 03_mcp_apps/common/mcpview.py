"""What the MCP servers share: building ``ui://`` documents and tool results.

A view is one self-contained HTML document. Its policy allows no network, so the bridge, the
catalog renderer and the styles are all inlined.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from mcp_types import CallToolResult, TextContent

from shared.render_html import CSS
from shared.sandbox import sandbox as sb

HERE = Path(__file__).resolve().parent

VIEW_CSS = "html,body{background:#fff}body{margin:0;padding:12px}#status{color:#64748b;font-size:13px;margin-top:8px}"


def _js(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8").replace("</script", "<\\/script")


def view_document(title: str, script: str, generated: bool = False) -> str:
    """A ``ui://`` document: ``#root`` to draw in, ``#status`` for messages, then ``script``.

    ``generated=True`` adds what a view needs to host a nested sandbox.
    """
    parts = [_js("view_bridge.js"), _js("catalog_view.js")]
    if generated:
        config = {
            "csp": sb.CSP, "iframeSandbox": sb.IFRAME_SANDBOX,
            "messageType": sb.MESSAGE_TYPE, "maxPayload": sb.MAX_PAYLOAD_BYTES,
        }
        parts += [f"window.GENUX_SANDBOX={json.dumps(config)};", _js("generated.js")]
    parts.append(script)
    scripts = "".join(f"<script>{part}</script>" for part in parts)
    return (
        f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title>"
        f"<style>{CSS}{VIEW_CSS}</style></head>"
        f'<body><div id="root"></div><div id="status"></div>{scripts}</body></html>'
    )


def ok(text: str, data: dict[str, Any] | None = None) -> CallToolResult:
    """``text`` is for the model and for hosts without views. ``data`` is for the view only."""
    return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=data)


def fail(message: str) -> CallToolResult:
    """An error the model can read and correct. (A raised exception would lose the message.)"""
    return CallToolResult(content=[TextContent(type="text", text=f"Error: {message}")], is_error=True)


def spec_to_text(spec: dict[str, Any]) -> str:
    """A catalog spec as plain text, for the result's ``content``."""
    lines: list[str] = []

    def walk(eid: str) -> None:
        el = spec["elements"][eid]
        p = el.get("props", {})
        kind = el["type"]
        if kind == "Text":
            lines.append(p["text"])
        elif kind == "MetricCard":
            lines.append(f"{p['title']}: {p['value']}" + (f" ({p['delta']})" if p.get("delta") else ""))
        elif kind == "Chart":
            pairs = ", ".join(f"{label} {value:g}" for label, value in zip(p["labels"], p["values"]))
            lines.append(f"{p.get('title', 'Chart')}: {pairs}")
        elif kind == "Table":
            lines.append(" | ".join(p["columns"]))
            lines.extend(" | ".join(str(c) for c in row) for row in p["rows"])
        elif kind == "ButtonRow":
            lines.append("Actions: " + ", ".join(b["label"] for b in p["buttons"]))
        elif kind == "Form":
            lines.append("Form: " + ", ".join(f["label"] for f in p["fields"]))
        for kid in el.get("children", []):
            walk(kid)

    walk(spec["root"])
    return "\n".join(lines)
