"""The terminal screen: the same events the web page gets, drawn with rich."""

from __future__ import annotations

import io
import sys
from typing import Any

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

BAR = 24

# Redirected output on Windows defaults to a legacy code page without the box characters rich draws.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def draw_spec(spec: dict[str, Any], eid: str | None = None):
    """One catalog element as a rich renderable. Model strings go in Text, so no markup runs."""
    eid = eid or spec["root"]
    el = spec["elements"][eid]
    p = el.get("props", {})
    kind = el["type"]
    if kind == "Stack":
        return Group(*(draw_spec(spec, kid) for kid in el.get("children", [])))
    if kind == "Text":
        return Text(p["text"], style="bold" if p.get("variant") == "heading" else "")
    if kind == "MetricCard":
        value = p["value"] + (f"  ({p['delta']})" if p.get("delta") else "")
        return Panel(Text(value, style="bold"), title=Text(p["title"]), expand=False)
    if kind == "Chart":
        top = max([1, *p["values"]])
        wide = max((len(str(label)) for label in p["labels"]), default=0)
        rows = [Text(f"{label:<{wide}} {'#' * max(0, round(BAR * value / top))} {value:g}") for label, value in zip(p["labels"], p["values"])]
        return Group(*([Text(p["title"])] if p.get("title") else []), *rows)
    if kind == "Table":
        table = Table()
        for column in p["columns"]:
            table.add_column(Text(str(column)))  # the constructor takes only plain str, which rich reads as markup
        for row in p["rows"]:
            table.add_row(*(Text(str(c)) for c in row))
        return table
    if kind == "ButtonRow":
        return Text("  ".join(f"[ {b['label']} ]" for b in p["buttons"]))
    if kind == "GeneratedView":
        return Text(f"(generated view \"{p.get('title', '')}\": open the web page to see it)", style="dim")
    return Text(f"(cannot draw {kind})", style="dim")


def draw_events(events: list[dict[str, Any]], width: int = 76) -> str:
    out = io.StringIO()
    console = Console(file=out, width=width, force_terminal=False, color_system=None)
    for e in events:
        kind = e["kind"]
        if kind == "user":
            console.print(Text(f"you> {e['text']}"))
        elif kind == "text":
            console.print(Text(f"agent> {e['text']}"))
        elif kind == "tool":
            console.print(Text(f"  [{'ok' if e['ok'] else 'refused'}] {e['name']}: {e['text']}"))
        elif kind == "action":
            console.print(Text(f"ui action ({e['source']})> {e['name']} {e['payload']}"))
        elif kind == "ui":
            console.print(draw_spec(e["spec"]))
        elif kind == "html":
            console.print(Text(f"(HTML page \"{e['title']}\", {len(e['html'])} characters: open the web page to see it)"))
        else:
            console.print(Text(f"{kind}> {e['text']}"))
    return out.getvalue().rstrip()
