"""The host's decisions, its HTTP endpoints and its two browser boundaries.

The server here is a deliberately awkward one, so refusals can be tested.
"""

import http.server
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from testkit import ask, of_kind, with_host  # noqa: E402  (also sets up the other paths)

import anyio  # noqa: E402
import host as mcp_host  # noqa: E402
import serve  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from mcp.server.apps import APP_MIME_TYPE, Apps  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcpview import ok, view_document  # noqa: E402

from shared import llm  # noqa: E402
from shared.shot import browser_available, open_page  # noqa: E402

URI = "ui://test/view.html"
SECRET = "only-for-the-view"
IDLE_VIEW = "mcpApp.connect({'ui/notifications/tool-result': () => { document.getElementById('root').append(document.createElement('hr')); }});"


def make_server(script: str = IDLE_VIEW, document: str | None = None) -> MCPServer:
    apps = Apps()

    @apps.tool(resource_uri=URI, description="Show the view.")
    def show() -> object:
        return ok("shown", {"hidden": SECRET})

    @apps.tool(resource_uri=URI, visibility=["app"], description="Only a view may call this.")
    def from_view(note: str = "") -> object:
        return ok(f"got {len(note)} characters")

    @apps.tool(resource_uri=URI, visibility=["model"], description="Only the model may call this.")
    def from_model() -> object:
        return ok("model only")

    apps.add_html_resource(URI, document or view_document("test view", script))
    return MCPServer("test", extensions=[apps])


def call(name: str, arguments: dict | None = None) -> dict:
    return {"tool_calls": [{"name": name, "arguments": arguments or {}}]}


# --------------------------------------------------------------------------- what the model gets

def test_the_model_is_offered_only_model_visible_tools():
    _, host, model = ask(make_server(), ["hi"])
    assert [t["function"]["name"] for t in model.calls[0]["tools"]] == ["show", "from_model"]
    assert "tools/list -> show, from_view (app only), from_model" in host.log


def test_the_model_reads_the_text_never_the_structured_content():
    steps, _, model = ask(make_server(), [call("show"), "done"])
    assert of_kind(steps, "view")[0]["result"]["structuredContent"] == {"hidden": SECRET}
    assert model.calls[1]["messages"][-1] == {"role": "tool", "tool_call_id": "call_0", "content": "shown"}
    assert SECRET not in json.dumps(model.calls)


@pytest.mark.parametrize("name", ["from_view", "no_such_tool"])
def test_the_model_cannot_call_an_app_only_or_unknown_tool(name):
    steps, host, _ = ask(make_server(), [call(name), "sorry"])
    assert steps[0]["ok"] is False and "there is no tool" in steps[0]["text"]
    assert not [line for line in host.log if line.startswith("tools/call")]


def test_a_model_that_never_stops_calling_tools_hits_the_turn_limit():
    steps, _, model = ask(make_server(), [call("from_model")] * 4)
    assert len(model.calls) == 4 and steps[-1]["kind"] == "error" and "turn limit" in steps[-1]["text"]


def test_a_text_host_reads_no_resource():
    steps, host, _ = ask(make_server(), [call("show"), "done"], shows_views=False)
    assert not of_kind(steps, "view") and not [line for line in host.log if line.startswith("resources/read")]


# --------------------------------------------------------------------------- what a view may call

@pytest.mark.parametrize("name,arguments,fragment", [
    ("from_model", {}, "not visible to apps"),
    ("no_such_tool", {}, "there is no tool"),
    ("from_view", ["not", "an", "object"], "must be an object"),
    ("from_view", {"note": "x" * 5000}, "larger than"),
])
def test_a_view_call_is_refused_before_it_reaches_the_server(name, arguments, fragment):
    async def work(host):
        with pytest.raises(mcp_host.Refused, match=fragment):
            await host.app_call(name, arguments)

    _, host, _ = with_host(make_server(), [], work)
    assert host.log[-1].startswith("refused view call:")
    assert not [line for line in host.log if line.startswith("tools/call")]


def test_malformed_visibility_means_neither_side():
    tool = SimpleNamespace(meta={"ui": {"visibility": "app"}})
    assert mcp_host.visibility(tool) == [] and mcp_host.visibility(SimpleNamespace(meta=None)) == ["model", "app"]


# --------------------------------------------------------------------------- what may be mounted

def load(uri: str, *contents) -> dict:
    class FakeClient:
        async def read_resource(self, _uri):
            return SimpleNamespace(contents=list(contents))

    return anyio.run(mcp_host.Host(FakeClient(), llm=None, system="").load_view, uri)


def item(text: str = "<p>x</p>", mime: str = APP_MIME_TYPE) -> SimpleNamespace:
    return SimpleNamespace(text=text, mime_type=mime)


@pytest.mark.parametrize("uri,contents,fragment", [
    ("https://example.com/view.html", [item()], "not a ui:// resource"),
    (URI, [], "no content"),
    (URI, [item(mime="text/html")], "not 'text/html;profile=mcp-app'"),
    (URI, [item("x" * (mcp_host.MAX_VIEW_BYTES + 1))], "larger than"),
])
def test_only_a_ui_resource_with_the_apps_mime_type_and_a_sane_size_is_mounted(uri, contents, fragment):
    with pytest.raises(mcp_host.Refused, match=fragment):
        load(uri, *contents)


def test_a_good_resource_is_accepted():
    assert load(URI, item()) == {"uri": URI, "html": "<p>x</p>"}


def test_a_stdio_server_gets_only_the_named_model_settings(monkeypatch):
    monkeypatch.setenv("API_KEY", "placeholder")
    monkeypatch.setenv("UNRELATED_SETTING", "stays-here")
    monkeypatch.delenv("MODEL", raising=False)
    env = mcp_host.server_params(Path("server.py")).env
    assert env["API_KEY"] == "placeholder" and set(env) <= set(mcp_host.SERVER_SETTINGS)


# --------------------------------------------------------------------------- the two web servers

def lab(replies: list, server=None) -> serve.Codelab:
    return serve.Codelab("t", "n", server or make_server(), llm.MockLLM(replies), "system")


JSON_TYPE = {"content-type": "application/json"}


def test_the_endpoints_refuse_bad_requests():
    with TestClient(serve.make_host_app(lab([]), "http://127.0.0.1:1")) as client:
        plain = client.post("/ask", content='{"prompt":"x"}', headers={"content-type": "text/plain"})
        huge = client.post("/ask", content="x" * (serve.MAX_BODY + 1), headers=JSON_TYPE)
        array = client.post("/app-call", content="[1]", headers=JSON_TYPE)
        number = client.post("/ask", json={"prompt": 5})
        forbidden = client.post("/app-call", json={"name": "from_model", "arguments": {}})
        allowed = client.post("/app-call", json={"name": "from_view", "arguments": {"note": "abc"}})
    assert [r.status_code for r in (plain, huge, array, number, forbidden, allowed)] == [415, 413, 422, 422, 403, 200]
    assert "not visible to apps" in forbidden.json()["error"]
    assert allowed.json()["content"][0]["text"] == "got 3 characters"


def test_a_model_failure_is_reported_instead_of_hanging():
    with TestClient(serve.make_host_app(lab([]), "http://127.0.0.1:1")) as client:
        response = client.post("/ask", json={"prompt": "x"})
    assert response.status_code == 502 and "ScriptExhausted" in response.json()["error"]


def test_the_proxy_header_pins_who_may_frame_it_and_where_views_may_navigate():
    policy = TestClient(serve.make_proxy_app("http://127.0.0.1:5")).get("/proxy.html").headers["content-security-policy"]
    assert "frame-src 'self'" in policy and "frame-ancestors http://127.0.0.1:5" in policy
    assert "default-src 'none'" in policy and "connect-src" not in policy  # so default-src covers it


# --------------------------------------------------------------------------- in a browser

needs_browser = pytest.mark.skipif(not browser_available(), reason="Playwright/Chromium not available")


class Trap(http.server.BaseHTTPRequestHandler):
    """Records every request that gets out of a view."""

    hits: list[str] = []

    def do_GET(self):
        self.hits.append(self.path)
        self.send_response(200)
        self.send_header("content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"<p>outside</p>")

    def log_message(self, *args):
        pass


@pytest.fixture
def trap():
    Trap.hits = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Trap)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@needs_browser
def test_neither_a_view_nor_a_frame_inside_it_can_leave_by_navigating(trap):
    with serve.running(lab([call("show"), "done"])) as (url, _), open_page(url=url) as page:
        serve.ask(page, "x", views=1)
        control = page.context.browser.new_page()
        control.goto(trap + "/control")  # the trap does answer, so silence below means "blocked"
        control.close()
        body = serve.view_frame(page).locator("body")
        body.evaluate("""(b, to) => {
          const f = document.createElement('iframe');
          f.setAttribute('sandbox', 'allow-scripts');
          f.srcdoc = '<script>location.href = "' + to + '/nested"</scr' + 'ipt>';
          b.append(f);
        }""", trap)
        page.wait_for_timeout(1000)
        body.evaluate("(b, to) => { setTimeout(() => { location.href = to + '/view'; }, 0); }", trap)
        page.wait_for_timeout(1000)
        host_url = page.url
    assert Trap.hits == ["/control"] and host_url.startswith(url)


# The view skips the handshake, tries things, and writes down what the host answered.
EARLY_VIEW = """
const out = [];
const record = (label) => (p) => p.then(() => out.push(label + ': ok'), (e) => out.push(label + ': ' + e.message));
(async () => {
  await record('early')(mcpApp.callTool('from_view', {}));
  await mcpApp.connect({});
  await record('unknown method')(mcpApp.request('ui/open-link', { url: 'https://example.com' }));
  await record('model tool')(mcpApp.callTool('from_model', {}));
  await record('network')(fetch('https://example.com/'));
  let dom = 'readable';
  try { parent.document.title; } catch (e) { dom = 'blocked'; }
  out.push('proxy DOM: ' + dom);
  document.getElementById('root').textContent = out.join('|');
})();
"""


@needs_browser
def test_the_bridge_refuses_early_and_unsupported_requests_and_the_view_is_contained():
    server = make_server(EARLY_VIEW)
    with serve.running(lab([call("show"), "done"], server)) as (url, app), open_page(url=url) as page:
        page.fill("#prompt", "x")
        page.click("#send")
        root = serve.view_frame(page).locator("#root")
        root.filter(has_text="proxy DOM").wait_for()
        answers = root.inner_text().split("|")
        # A message the page did not get from one of its proxies is ignored.
        before = page.evaluate("window.mcpWire.length")
        page.evaluate("window.postMessage({jsonrpc: '2.0', id: 1, method: 'tools/call', params: {name: 'from_view'}}, '*')")
        page.wait_for_timeout(300)
        after = page.evaluate("window.mcpWire.length")
        log = list(app.state.host.log)
    assert answers[0].startswith("early: tools/call is not allowed before")
    assert answers[1] == "unknown method: this host does not support ui/open-link"
    assert answers[2] == "model tool: tool 'from_model' is not visible to apps"
    assert answers[3].startswith("network: ") and answers[3] != "network: ok"
    assert answers[4] == "proxy DOM: blocked"
    assert after == before and not [line for line in log if line.startswith("tools/call from_view")]
