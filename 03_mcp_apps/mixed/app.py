"""MCP Apps, mixed mode: catalog components plus one generated region, and a text-host fallback.

* the **host's** model writes the catalog part and says what the interactive region should do
* the **server's** model writes that region's HTML; the server adds it as one ``GeneratedView``
* the view draws the catalog itself and puts the region in a nested sandbox: two boundaries deep
* a host that did not advertise MCP Apps gets the whole answer as text, and no region is generated

If generating the region fails, a hand-written stand-in is used and labelled as one. The tool
does not fail because the optional part failed.

Run as a script, this file is the MCP server (stdio).
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mcp.server.apps import Apps, client_supports_apps  # noqa: E402
from mcp.server.mcpserver import Context, MCPServer  # noqa: E402
from mcp_types import CallToolResult  # noqa: E402
from mcpview import fail, ok, spec_to_text, view_document  # noqa: E402

from shared.catalog.catalog import CORE_TYPES, catalog_prompt, check_actions, validate_spec  # noqa: E402
from shared.sandbox.sandbox import FRAME_SDK_JS  # noqa: E402

VIEW_URI = "ui://genux-mixed/planner.html"
PRICES = (2, 2.5, 3)
CATALOG_ACTIONS = {"reset_pick"}  # what a catalog button may name
VIEW_ACTIONS = CATALOG_ACTIONS | {"price_pick"}  # price_pick comes from the generated region
PICKED_ID, REGION_ID = "picked", "region"
MAX_HTML = 20_000
MAX_REQUEST = 500

SYSTEM = "\n".join(
    [
        "You plan lemonade pricing. Call price_planner once with a spec and a short region_request.",
        f"The spec's root must be a Stack, and it must have a MetricCard with id '{PICKED_ID}' for the chosen price. "
        "The only button action allowed is reset_pick.",
        *catalog_prompt(CORE_TYPES).splitlines()[1:-1],
        "Then answer in one short sentence.",
    ]
)

GENERATOR_SYSTEM = (
    "Reply with one self-contained HTML document and nothing else. No external files: the page has no network. "
    "To report a choice, define this function and call it: " + FRAME_SDK_JS +
    " The only action accepted is 'price_pick' with payload {price}, where price is one of: " +
    ", ".join(str(p) for p in PRICES) + "."
)

STAND_IN = (
    "<!doctype html><body style='font:14px system-ui;margin:10px'><b>Pick a price</b><p id=b></p>"
    "<script>" + FRAME_SDK_JS +
    f"for (const price of {list(PRICES)}) {{ const x = document.createElement('button'); x.textContent = '$' + price; "
    "x.dataset.price = price; x.onclick = () => genuxSend('price_pick', {price}); document.getElementById('b').append(x, ' '); }"
    "</script></body>"
)

VIEW_SCRIPT = """
const root = document.getElementById('root');
const note = document.getElementById('status');
let spec = null;

// Catalog buttons and the generated region end up in the same app-only tool.
async function send(action, payload) {
  try {
    const result = await mcpApp.callTool('planner_action', { action, payload });
    note.textContent = result.content[0].text;
    if (result.isError) return;
    const { id, element } = result.structuredContent.update;
    spec.elements[id] = element;
    // Replace that one element. Redrawing everything would reload the generated frame.
    root.querySelector('[data-id="' + CSS.escape(id) + '"]').replaceWith(catalogView.draw(spec, id, ctx));
  } catch (err) {
    note.textContent = 'The host refused: ' + err.message;
  }
}
const ctx = { action: send, generated: (props) => generatedFrame(props.html, props.title, send) };

mcpApp.connect({
  'ui/notifications/tool-result': (result) => {
    spec = result.structuredContent.spec;
    root.replaceChildren(catalogView.render(spec, ctx));
    if (result.structuredContent.region_source === 'stand-in') note.textContent = 'The interactive region is a built-in stand-in, not model-written.';
  },
});
"""


def check_spec(spec: dict) -> list[str]:
    """The host model's part: catalog types only, so it cannot add a generated region itself."""
    errors = validate_spec(spec, CORE_TYPES) or check_actions(spec, CATALOG_ACTIONS)
    if errors:
        return errors
    elements = spec["elements"]
    if elements[spec["root"]]["type"] != "Stack":
        errors.append("the root element must be a Stack")
    if elements.get(PICKED_ID, {}).get("type") != "MetricCard":
        errors.append(f"the spec needs a MetricCard with id {PICKED_ID!r}")
    if REGION_ID in elements:
        errors.append(f"the id {REGION_ID!r} is reserved for the generated region")
    return errors


def generate_region(llm, request: str) -> tuple[str, str]:
    """(html, source). Any failure gives the stand-in, so the rest of the page still works."""
    try:
        text = llm.complete([{"role": "system", "content": GENERATOR_SYSTEM}, {"role": "user", "content": request}]).text
    except Exception:  # noqa: BLE001
        return STAND_IN, "stand-in"
    fence = re.search(r"```(?:html)?\s*(.*?)```", text, re.S)
    document = (fence.group(1) if fence else text).strip()
    if not document.startswith("<") or len(document) > MAX_HTML:
        return STAND_IN, "stand-in"
    return document, "model"


def picked_card(value: str) -> dict:
    return {"type": "MetricCard", "props": {"title": "Selected price", "value": value}}


def build_server(llm) -> MCPServer:
    apps = Apps()

    @apps.tool(resource_uri=VIEW_URI, visibility=["model"], description="Show a price planner.")
    def price_planner(spec: dict, region_request: str, ctx: Context) -> CallToolResult:
        errors = check_spec(spec)
        if len(region_request) > MAX_REQUEST:
            errors.append(f"region_request is longer than {MAX_REQUEST} characters")
        if errors:
            return fail("; ".join(errors))
        if not client_supports_apps(ctx):  # a text host: say it all in words, generate nothing
            prices = ", ".join(f"${p}" for p in PRICES)
            return ok(f"{spec_to_text(spec)}\nPrices on offer: {prices}. (An interactive picker needs a host that shows views.)")
        document, source = generate_region(llm, region_request)
        page = copy.deepcopy(spec)
        page["elements"][REGION_ID] = {"type": "GeneratedView", "props": {"title": region_request, "html": document}}
        page["elements"][page["root"]].setdefault("children", []).append(REGION_ID)
        return ok(
            f"Planner shown: {len(spec['elements'])} catalog elements and one interactive region ({source}).",
            {"spec": page, "region_source": source},
        )

    @apps.tool(resource_uri=VIEW_URI, visibility=["app"], description="Something was chosen in the planner.")
    def planner_action(action: str, payload: dict) -> CallToolResult:
        if action not in VIEW_ACTIONS:
            return fail(f"action {action!r} is not allowed. Allowed: {', '.join(sorted(VIEW_ACTIONS))}")
        if action == "reset_pick":
            return ok("Selection cleared.", {"update": {"id": PICKED_ID, "element": picked_card("none yet")}})
        price = payload.get("price")
        if price not in PRICES:
            return fail(f"price must be one of: {', '.join(str(p) for p in PRICES)}")
        return ok(f"The server accepted ${price}.", {"update": {"id": PICKED_ID, "element": picked_card(f"${price}")}})

    apps.add_html_resource(VIEW_URI, view_document("Price planner", VIEW_SCRIPT, generated=True))
    return MCPServer("genux-mixed", extensions=[apps])


def build_lab(llm, server=None):
    from host import server_params
    from serve import Codelab

    return Codelab(
        title="MCP Apps / mixed mode",
        note="Scripted/offline model: it replays a fixed script whatever you type.",
        server=server or server_params(Path(__file__)),
        llm=llm,
        system=SYSTEM,
    )


if __name__ == "__main__":
    import scripted

    from shared.llm import get_llm

    build_server(get_llm(scripted.SERVER_REPLIES)).run("stdio")
