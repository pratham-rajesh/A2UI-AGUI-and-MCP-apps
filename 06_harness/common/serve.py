"""The web screen for a harness: one page, one SSE stream of events, two POST endpoints.

Local demo only: 127.0.0.1, no authentication, one user.
"""

from __future__ import annotations

import asyncio
import html
import json
import socket
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse  # noqa: E402

from shared.render_html import CSS  # noqa: E402
from shared.sandbox import sandbox as sb  # noqa: E402
from shared.shot import wait_until  # noqa: E402

MAX_BODY = 20_000
# The catalog renderer and the nested-frame helper written for Part 03 work in any page.
VIEWS = ROOT / "03_mcp_apps" / "common"

# frame-src 'none' stops a generated frame from navigating itself to another address.
PAGE_CSP = (
    "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
    "connect-src 'self'; frame-src 'none'; base-uri 'none'; form-action 'none'"
)

EXTRA_CSS = """
#composer{display:flex;gap:8px;margin:10px 0}#composer input{flex:1}
#status{font:13px ui-monospace,Consolas,monospace}#status[data-status=error]{color:#b91c1c}#status[data-status=finished]{color:#15803d}
#log{background:#0f172a;color:#cbd5e1;font:12px/1.5 ui-monospace,Consolas,monospace;padding:8px;border-radius:8px;white-space:pre-wrap}
"""


def _script(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("</script", "<\\/script")


def page(title: str, note: str) -> str:
    config = {"csp": sb.CSP, "iframeSandbox": sb.IFRAME_SANDBOX, "messageType": sb.MESSAGE_TYPE, "maxPayload": sb.MAX_PAYLOAD_BYTES}
    scripts = [f"window.GENUX_SANDBOX={json.dumps(config)};", _script(VIEWS / "catalog_view.js"), _script(VIEWS / "generated.js"), _script(HERE / "page.js")]
    return (
        f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title><style>{CSS}{EXTRA_CSS}</style></head>"
        f'<body><div class="page"><h2 class="heading">{html.escape(title)}</h2><div class="caption">{html.escape(note)}</div>'
        '<div id="ui"></div><form id="composer"><input id="prompt" placeholder="Type anything" autocomplete="off"><button id="send">Send</button></form>'
        '<div id="status"></div><pre id="log"></pre></div>' + "".join(f"<script>{s}</script>" for s in scripts) + "</body></html>"
    )


def sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event)}\n\n"


def make_app(harness: Any, title: str, note: str = "Scripted/offline model: it replays a fixed script whatever you type.") -> FastAPI:
    app = FastAPI()
    app.state.harness = harness
    app.state.closing = False
    busy = threading.Lock()

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        return HTMLResponse(page(title, note), headers={"Content-Security-Policy": PAGE_CSP})

    @app.get("/events")
    def events(follow: bool = True) -> StreamingResponse:
        async def stream():
            sent = 0
            while True:
                while sent < len(harness.events):
                    yield sse(harness.events[sent])
                    sent += 1
                if not follow or app.state.closing:
                    return
                await asyncio.sleep(0.05)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})

    async def body(request: Request) -> dict[str, Any] | JSONResponse:
        # Requiring a JSON content type means another web page cannot post here without a CORS
        # preflight, which this server never approves.
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            return JSONResponse({"error": "content-type must be application/json"}, status_code=415)
        raw = await request.body()
        if len(raw) > MAX_BODY:
            return JSONResponse({"error": "request body too large"}, status_code=413)
        try:
            value = json.loads(raw)
        except ValueError:
            value = None
        return value if isinstance(value, dict) else JSONResponse({"error": "body must be a JSON object"}, status_code=422)

    async def run(work) -> JSONResponse:
        def locked():
            with busy:  # one turn of the loop at a time
                return work()

        try:
            refused = await asyncio.to_thread(locked)
        except Exception as exc:  # noqa: BLE001 - the page shows it instead of hanging
            return JSONResponse({"error": f"{type(exc).__name__}: {exc}", "events": len(harness.events)}, status_code=502)
        if refused:
            return JSONResponse({"error": refused, "events": len(harness.events)}, status_code=403)
        return JSONResponse({"events": len(harness.events)})

    @app.post("/ask")
    async def ask(request: Request):
        value = await body(request)
        if isinstance(value, JSONResponse):
            return value
        if not isinstance(value.get("prompt"), str):
            return JSONResponse({"error": "prompt must be a string"}, status_code=422)
        return await run(lambda: harness.ask(value["prompt"]))

    @app.post("/action")
    async def action(request: Request):
        value = await body(request)
        if isinstance(value, JSONResponse):
            return value
        return await run(lambda: harness.user_action(str(value.get("source")), str(value.get("name")), value.get("payload", {})))

    return app


@contextmanager
def running(app: FastAPI) -> Iterator[str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", timeout_graceful_shutdown=2))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while not server.started and thread.is_alive() and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("server did not start")
    try:
        yield f"http://127.0.0.1:{port}/"
    finally:
        app.state.closing = True  # ends the open event streams
        server.should_exit = True
        thread.join(10)


def wait_done(page: Any) -> None:
    """Wait until the last POST has answered and the page has drawn all its events."""
    wait_until(page, "['finished','error'].includes(document.getElementById('status').dataset.status) && window.seen >= window.last")


def send(page: Any, prompt: str) -> None:
    page.fill("#prompt", prompt)
    page.evaluate("document.getElementById('status').dataset.status = ''")
    page.click("#send")
    wait_done(page)


def click(page: Any, target: Any) -> None:
    page.evaluate("document.getElementById('status').dataset.status = ''")
    target.click()
    wait_done(page)
