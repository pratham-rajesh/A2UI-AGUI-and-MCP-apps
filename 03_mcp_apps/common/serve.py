"""The browser host: two small web servers on two ports, so two origins.

* the **host page** holds the chat, the bridge (``host.js``) and one MCP client connection
* the **sandbox proxy** (``proxy.js``) is a page on another origin that holds each view

The 2026-01-26 spec requires a web host to put views behind such a proxy. A view's own frame
never shares an origin with the page that holds the MCP connection.

Local demo only: 127.0.0.1, no authentication, one user.
"""

from __future__ import annotations

import html
import json
import socket
import sys
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))

import host as mcp_host  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import HTMLResponse, JSONResponse  # noqa: E402

from shared.render_html import CSS  # noqa: E402

MAX_BODY = 20_000


@dataclass
class Codelab:
    title: str
    note: str
    server: Any  # StdioServerParameters (a subprocess) or an MCPServer (in process, for tests)
    llm: Any  # the host's model
    system: str


EXTRA_CSS = """
.bubble{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin:6px 0}
.bubble.you{background:#e0f2fe;margin-left:20%}
.call{font:12px ui-monospace,Consolas,monospace;color:#475569;margin:4px 0;white-space:pre-wrap}.call.bad,.err{color:#b91c1c}
.tile{border:1px solid #cbd5e1;border-radius:10px;background:#fff;margin:8px 0;overflow:hidden}
.tile header{display:flex;justify-content:space-between;align-items:center;padding:4px 10px;background:#f8fafc;font-size:12px;color:#475569}
.tile header button{padding:2px 8px;font-size:12px;background:#64748b}
iframe.mcp-proxy{width:100%;height:120px;border:0;display:block}
#status{font:13px ui-monospace,Consolas,monospace;margin:8px 0}#status[data-status=error]{color:#b91c1c}#status[data-status=finished]{color:#15803d}
#composer{display:flex;gap:8px;margin-top:10px}#composer input{flex:1}
#wire{background:#0f172a;color:#cbd5e1;font:11px/1.45 ui-monospace,Consolas,monospace;padding:8px;border-radius:8px;max-height:230px;overflow:auto;white-space:pre-wrap;word-break:break-all}
summary{cursor:pointer;color:#475569;font-size:13px;margin-top:10px}
"""

PAGE = """<!doctype html><html><head><meta charset=utf-8><title>{title}</title><style>{css}</style></head>
<body><div class="page">
<h2 class="heading">{title}</h2><div class="caption">{note}</div>
<div id="chat"></div>
<form id="composer"><input id="prompt" placeholder="Type anything" autocomplete="off"><button id="send">Send</button></form>
<div id="status"></div>
<details open><summary>wire: messages between host and view</summary><div id="wire"></div></details>
</div>
<script>window.MCP_HOST={config};</script>
<script>{script}</script></body></html>"""

PROXY_PAGE = """<!doctype html><html><head><meta charset=utf-8><title>sandbox proxy</title>
<style>html,body{{margin:0;height:100%}}iframe{{width:100%;height:100%;border:0;display:block}}</style></head>
<body><script>window.MCP_PROXY={config};</script>
<script>{script}</script></body></html>"""


def _json_for_script(value: Any) -> str:
    return json.dumps(value).replace("</", "<\\/")


def _script(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8").replace("</script", "<\\/script")


def make_host_app(lab: Codelab, proxy_origin: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with mcp_host.connected(lab.server, lab.llm, lab.system) as host:
            app.state.host = host
            yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        config = {"proxyOrigin": proxy_origin, "protocolVersion": mcp_host.UI_PROTOCOL}
        return PAGE.format(
            title=html.escape(lab.title), note=html.escape(lab.note), css=CSS + EXTRA_CSS,
            config=_json_for_script(config), script=_script("host.js"),
        )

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

    @app.post("/ask")
    async def ask(request: Request):
        value = await body(request)
        if isinstance(value, JSONResponse):
            return value
        if not isinstance(value.get("prompt"), str):
            return JSONResponse({"error": "prompt must be a string"}, status_code=422)
        try:
            return await app.state.host.ask(value["prompt"])
        except Exception as exc:  # noqa: BLE001 - the page shows it instead of hanging
            return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=502)

    @app.post("/app-call")
    async def app_call(request: Request):
        value = await body(request)
        if isinstance(value, JSONResponse):
            return value
        try:
            return await app.state.host.app_call(str(value.get("name")), value.get("arguments", {}))
        except mcp_host.Refused as exc:
            return JSONResponse({"error": str(exc)}, status_code=403)

    return app


def make_proxy_app(host_origin: str) -> FastAPI:
    app = FastAPI()
    config = {"hostOrigin": host_origin, "viewCsp": mcp_host.VIEW_CSP}
    # The view is an srcdoc document inside this page, so it inherits this header and adds its own
    # <meta> policy on top. frame-src 'self' is what stops a view from navigating itself elsewhere.
    policy = (
        "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        f"img-src 'self' data:; media-src 'self' data:; frame-src 'self'; frame-ancestors {host_origin}"
    )

    @app.get("/proxy.html", response_class=HTMLResponse)
    def proxy() -> HTMLResponse:
        page = PROXY_PAGE.format(config=_json_for_script(config), script=_script("proxy.js"))
        return HTMLResponse(page, headers={"Content-Security-Policy": policy})

    return app


# --------------------------------------------------------------------------- running both

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def _serve(app: FastAPI, port: int) -> Iterator[None]:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while not server.started and thread.is_alive() and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("server did not start")
    try:
        yield
    finally:
        server.should_exit = True
        thread.join(10)


@contextmanager
def running(lab: Codelab) -> Iterator[tuple[str, FastAPI]]:
    """Serve the host page and the proxy on two free ports. Yields (page URL, host app)."""
    host_port, proxy_port = _free_port(), _free_port()
    host_origin, proxy_origin = f"http://127.0.0.1:{host_port}", f"http://127.0.0.1:{proxy_port}"
    app = make_host_app(lab, proxy_origin)
    with _serve(make_proxy_app(host_origin), proxy_port), _serve(app, host_port):
        yield host_origin, app


# --------------------------------------------------------------------------- helpers for demos and browser tests

def view_frame(page: Any, number: int = 1) -> Any:
    """The view's own document: host page -> proxy frame -> view frame."""
    return page.frame_locator(f".tile[data-view='{number}'] iframe.mcp-proxy").frame_locator("iframe")


def ask(page: Any, prompt: str, views: int) -> None:
    """Send a prompt and wait until ``views`` views are ready and have drawn something."""
    page.fill("#prompt", prompt)
    page.click("#send")
    page.wait_for_function("['finished','error'].includes(document.getElementById('status').dataset.status)")
    status = page.inner_text("#status")
    if status != "finished":
        raise RuntimeError(status)
    page.wait_for_function(f"document.querySelectorAll('.tile[data-phase=ready]').length === {int(views)}")
    for n in range(1, views + 1):
        settle(page, n)


def settle(page: Any, number: int) -> None:
    """Wait until a view has drawn and been resized.

    A browser holds back rendering in a cross-origin frame that is off screen, so scroll to it first.
    """
    page.locator(f".tile[data-view='{number}']").scroll_into_view_if_needed()
    view_frame(page, number).locator("#root > *").first.wait_for()
    page.wait_for_function(f"document.querySelector(\".tile[data-view='{int(number)}'] iframe.mcp-proxy\").style.height !== ''")
    page.wait_for_timeout(200)


def wire_lines(page: Any) -> list[str]:
    return page.evaluate("window.mcpWire.map(e => 'view ' + e.view + ' ' + e.direction + ' ' + e.text + (e.id === null ? '' : ' #' + e.id))")
