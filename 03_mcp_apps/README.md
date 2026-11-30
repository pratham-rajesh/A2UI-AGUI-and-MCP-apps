# Part 03 · MCP Apps

MCP Apps lets an MCP tool point to a `ui://` resource, an HTML view that the host mounts in a sandbox. The view talks to the host in JSON-RPC over `postMessage`. The view itself cannot reach the MCP server.

| Mode | Folder | What carries the UI | Tests |
|---|---|---|---|
| Static | [static](static/) | one pre-written view per tool | 12 |
| Declarative | [declarative](declarative/) | a catalog spec in `structuredContent`, one generic view | 12 |
| Open-ended | [open_ended](open_ended/) | server-generated HTML in a frame inside the view | 11 |
| Mixed | [mixed](mixed/) | catalog plus one generated region, and a text-host fallback | 17 |

Shared code, 22 tests ([common/test_host.py](common/test_host.py)):

| File | Contents |
|---|---|
| [common/host.py](common/host.py) | what the host decides: visibility, which resources to mount, what the model sees |
| [common/serve.py](common/serve.py) | host page and sandbox proxy on two ports, so two origins |
| [common/host.js](common/host.js) | browser side of the host bridge |
| [common/proxy.js](common/proxy.js) | sandbox proxy that holds one view and relays messages |
| [common/view_bridge.js](common/view_bridge.js) | view side of the bridge |
| [common/mcpview.py](common/mcpview.py) | builds the self-contained `ui://` documents and tool results |

```mermaid
flowchart LR
  S["MCP server (stdio)"] <--> H["host (Python)"]
  H <--> P["host page"]
  P <-->|postMessage| X["sandbox proxy, other origin"]
  X <-->|postMessage| V["view, sandbox=allow-scripts"]
```

## Honest scope

- The server uses the official Python `mcp` package (2.3). The host and both sides of the view bridge are written by hand. They were not tested against `@modelcontextprotocol/ext-apps` or any third-party host.
- The bridge covers only what these codelabs need: initialize, tool input and result, `tools/call`, size changes, ping and teardown. Other methods get "not supported".
- The proxy frame has `allow-scripts allow-same-origin` on its own origin, so the browser console warns about that pair. The view inside it has `allow-scripts` only.
- The server does not enforce tool visibility. The host does.
- Local demos: 127.0.0.1, no authentication, one user.
- All saved runs used the scripted model.

Run the shared tests with `cd common` then `python -m pytest -q` (2 need the browser).
