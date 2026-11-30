"""Render a catalog spec to HTML on the server.

Every value is escaped. Components are fixed code; the model only supplies props.
``GeneratedView`` is the one exception and goes through the sandbox, never inline.
"""

from __future__ import annotations

import html
from typing import Any

from .sandbox.sandbox import FRAME_SDK_JS, HOST_LISTENER_JS, HOST_PAGE_CSP, sandbox_iframe

CSS = """
body{font:15px/1.5 system-ui,Segoe UI,sans-serif;margin:0;background:#f1f5f9;color:#0f172a}
.page{max-width:760px;margin:24px auto;padding:0 16px}
.stack{display:flex;flex-direction:column;gap:12px}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px}
.metric .title{color:#64748b;font-size:13px}.metric .value{font-size:30px;font-weight:700}
.metric .delta{color:#15803d;font-size:13px}.metric .delta.neg{color:#b91c1c}
h2.heading{margin:0;font-size:22px}.caption{color:#64748b;font-size:13px}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #e2e8f0;padding:6px 8px;text-align:left}
.buttons{display:flex;gap:8px;flex-wrap:wrap}
button{background:#0f766e;color:#fff;border:0;border-radius:6px;padding:8px 14px;font:inherit;cursor:pointer}
label{display:block;font-size:13px;color:#475569;margin-top:8px}input{width:100%;box-sizing:border-box;padding:6px 8px;border:1px solid #cbd5e1;border-radius:6px;font:inherit}
.badge{display:inline-block;font-size:11px;background:#e0f2fe;color:#075985;border-radius:99px;padding:1px 8px;margin-bottom:6px}
"""


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _chart(props: dict[str, Any]) -> str:
    labels, values = props["labels"], props["values"]
    w, h, pad = 520, 180, 24
    top = max(values) or 1
    step = (w - 2 * pad) / max(len(values), 1)
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{_e(props.get("title", "chart"))}" width="100%">']
    if props["kind"] == "bar":
        for i, v in enumerate(values):
            bh = (h - 2 * pad) * (v / top)
            x = pad + i * step + step * 0.15
            parts.append(f'<rect x="{x:.1f}" y="{h - pad - bh:.1f}" width="{step * 0.7:.1f}" height="{bh:.1f}" fill="#0f766e"/>')
    else:
        pts = " ".join(f"{pad + i * step + step / 2:.1f},{h - pad - (h - 2 * pad) * (v / top):.1f}" for i, v in enumerate(values))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="#0f766e" stroke-width="3"/>')
    for i, label in enumerate(labels):
        parts.append(f'<text x="{pad + i * step + step / 2:.1f}" y="{h - 6}" font-size="11" text-anchor="middle" fill="#64748b">{_e(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def render_element(spec: dict[str, Any], eid: str) -> str:
    el = spec["elements"][eid]
    p = el.get("props", {})
    t = el["type"]
    if t == "Stack":
        return '<div class="stack">' + "".join(render_element(spec, k) for k in el.get("children", [])) + "</div>"
    if t == "Text":
        if p.get("variant") == "heading":
            return f'<h2 class="heading">{_e(p["text"])}</h2>'
        return f'<div class="{"caption" if p.get("variant") == "caption" else "body"}">{_e(p["text"])}</div>'
    if t == "MetricCard":
        delta = p.get("delta")
        neg = " neg" if delta and delta.strip().startswith("-") else ""
        d = f'<div class="delta{neg}">{_e(delta)}</div>' if delta else ""
        return f'<div class="card metric"><div class="title">{_e(p["title"])}</div><div class="value">{_e(p["value"])}</div>{d}</div>'
    if t == "Chart":
        title = f'<div class="caption">{_e(p["title"])}</div>' if p.get("title") else ""
        return f'<div class="card">{title}{_chart(p)}</div>'
    if t == "Table":
        head = "".join(f"<th>{_e(c)}</th>" for c in p["columns"])
        rows = "".join("<tr>" + "".join(f"<td>{_e(c)}</td>" for c in row) + "</tr>" for row in p["rows"])
        return f'<div class="card"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    if t == "ButtonRow":
        btns = "".join(f'<button data-action="{_e(b["action"])}">{_e(b["label"])}</button>' for b in p["buttons"])
        return f'<div class="buttons">{btns}</div>'
    if t == "Form":
        fields = "".join(f'<label>{_e(f["label"])}<input name="{_e(f["name"])}"></label>' for f in p["fields"])
        return f'<form class="card" onsubmit="return false">{fields}<p><button data-action="{_e(p["submit_action"])}">{_e(p.get("submit_label", "Submit"))}</button></p></form>'
    if t == "GeneratedView":
        return f'<div class="card"><span class="badge">generated, sandboxed</span>{sandbox_iframe(p["html"], p.get("title", "generated view"))}</div>'
    raise ValueError(f"no renderer for {t!r}")


def render_spec(spec: dict[str, Any]) -> str:
    return render_element(spec, spec["root"])


def render_page(spec: dict[str, Any], title: str = "GenUX", banner: str = "") -> str:
    body = render_spec(spec)
    note = f'<div class="caption" style="margin-bottom:8px">{_e(banner)}</div>' if banner else ""
    return (
        f'<!doctype html><html><head><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="{HOST_PAGE_CSP}">'
        f"<title>{_e(title)}</title><style>{CSS}</style></head>"
        f'<body><div class="page">{note}{body}</div><script>{HOST_LISTENER_JS}</script></body></html>'
    )


__all__ = ["render_page", "render_spec", "render_element", "CSS", "FRAME_SDK_JS"]
