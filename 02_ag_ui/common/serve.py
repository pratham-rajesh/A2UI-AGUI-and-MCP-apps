"""The HTTP side of an AG-UI codelab: ``POST /agent`` streams events, ``GET /`` serves the page.

The agent (``agui.run_agent``) is a plain generator of events and knows nothing about HTTP. This
file wraps it in FastAPI, records every event it sends (tests and saved evidence read that log),
and checks each finished stream against the ordering rules.

Local demo only: 127.0.0.1, no authentication, one user.
"""

from __future__ import annotations

import html
import json
import socket
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))

import agui  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from shared.render_html import CSS  # noqa: E402
from shared.sandbox import sandbox as sb  # noqa: E402

MAX_BODY = 1_000_000
# frame-src 'none' in here is what stops a generated frame from navigating itself away.
PAGE_CSP = sb.HOST_PAGE_CSP + "; connect-src 'self'"

EXTRA_CSS = """
.bubble{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin:6px 0}
.bubble.you{background:#e0f2fe;margin-left:20%}
.tile{margin-bottom:10px}.skeleton{border:1px dashed #94a3b8;border-radius:8px;padding:10px;color:#64748b;font-size:13px}
.err{border-color:#fca5a5;color:#b91c1c}
#status{font:13px ui-monospace,Consolas,monospace;margin:8px 0}#status[data-status=error]{color:#b91c1c}#status[data-status=finished]{color:#15803d}
#composer{display:flex;gap:8px;margin-top:10px}#composer input{flex:1}
button.secondary{background:#64748b}
#wire{background:#0f172a;color:#cbd5e1;font:11px/1.45 ui-monospace,Consolas,monospace;padding:8px;border-radius:8px;max-height:230px;overflow:auto;white-space:pre-wrap;word-break:break-all}
summary{cursor:pointer;color:#475569;font-size:13px;margin-top:10px}
.confirm{border-color:#0f766e}
"""

PAGE = """<!doctype html><html><head><meta charset=utf-8><title>{title}</title><style>{css}</style></head>
<body><div class="page">
<h2 class="heading">{title}</h2><div class="caption">{note}</div>
<div id="chat"></div><div id="stage"></div><div id="confirm"></div>
<ul id="orders"></ul>
<form id="composer"><input id="prompt" placeholder="Type anything" autocomplete="off"><button id="send">Send</button></form>
<div id="status"></div>
<details open><summary>wire: events as they arrive</summary><div id="wire"></div></details>
</div>
<script>window.GENUX_SANDBOX={sandbox};window.GENUX_CONFIG={config};</script>
<script>{client}</script></body></html>"""


def _json_for_script(value: Any) -> str:
    return json.dumps(value).replace("</", "<\\/")


def page_html(title: str, note: str, config: dict[str, Any]) -> str:
    sandbox = {"csp": sb.CSP, "iframeSandbox": sb.IFRAME_SANDBOX, "messageType": sb.MESSAGE_TYPE}
    return PAGE.format(
        title=html.escape(title), note=html.escape(note), css=CSS + EXTRA_CSS,
        sandbox=_json_for_script(sandbox), config=_json_for_script(config),
        client=(HERE / "client.js").read_text(encoding="utf-8").replace("</script", "<\\/script"),
    )


def make_app(title: str, note: str, llm: Any, cfg: agui.AgentConfig | Callable[[Any], agui.AgentConfig], config: dict[str, Any]) -> FastAPI:
    """``cfg`` is the agent's tools, or a function of the request that builds them (for tools that
    need to see the history). ``config`` is handed to the page (component map, client tools)."""
    app = FastAPI()
    app.state.log = []          # every event sent, as the JSON the browser received
    app.state.runs = []         # one list of events per run
    app.state.violations = []   # ordering problems found by verify_stream, per run

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        return HTMLResponse(page_html(title, note, config), headers={"Content-Security-Policy": PAGE_CSP})

    @app.post("/agent")
    async def agent(request: Request):
        raw = await request.body()
        if len(raw) > MAX_BODY:
            return JSONResponse({"error": "request body too large"}, status_code=413)
        try:
            inp = agui.RunAgentInput.model_validate_json(raw)
        except ValidationError as exc:
            return JSONResponse({"error": "not a RunAgentInput", "detail": exc.errors(include_url=False, include_input=False)}, status_code=422)

        def stream() -> Iterator[str]:
            sent: list[dict[str, Any]] = []
            try:
                for event in agui.run_agent(inp, llm, cfg(inp) if callable(cfg) else cfg):
                    sent.append(agui.event_dict(event))
                    yield agui.encode(event)
            finally:  # also runs when the browser leaves mid-stream
                app.state.log.extend(sent)
                app.state.runs.append(sent)
                app.state.violations.append(agui.verify_stream(sent))

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    return app


# --------------------------------------------------------------------------- helpers for tests and demos

def run_input(messages: list[dict[str, Any]], state: dict[str, Any] | None = None, tools: list[dict[str, Any]] | None = None,
              action: dict[str, Any] | None = None, run: str = "run-1", thread: str = "thread-1") -> dict[str, Any]:
    """A request body as the page would send it."""
    return {"threadId": thread, "runId": run, "state": state or {}, "messages": messages, "tools": tools or [],
            "context": [], "forwardedProps": {"uiAction": action} if action else {}}


def parse_sse(text: str) -> list[dict[str, Any]]:
    events = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        data = "\n".join(line[5:].lstrip(" ") for line in block.split("\n") if line.startswith("data:"))
        if data:
            events.append(json.loads(data))
    return events


def user(text: str, n: int = 1) -> dict[str, Any]:
    return {"id": f"u{n}", "role": "user", "content": text}


@contextmanager
def running(app: FastAPI) -> Iterator[str]:
    """Serve ``app`` on a free local port in a thread; yield its base URL."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("server did not start")
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(5)
