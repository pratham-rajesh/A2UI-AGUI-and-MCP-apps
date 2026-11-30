# MCP Apps · Static mode

**Goal.** Three tools, each tied to one view written ahead of time. The model picks a tool and fills its arguments.

```mermaid
sequenceDiagram
  participant M as Model
  participant H as Host
  participant S as MCP server
  participant V as View
  M->>H: show_metric(title, value, delta)
  H->>S: tools/call
  S-->>H: content (text) + structuredContent
  H->>S: resources/read ui://genux-static/metric.html
  H->>V: mount, then ui/notifications/tool-result
```

## Four questions

| Question | Answer |
|---|---|
| Representation | Tool arguments. No layout and no markup from the model. |
| Delivery | `structuredContent` of the tool result, passed to the view over the bridge. |
| Rendering | A pre-written `ui://` view draws one catalog component with text nodes. |
| Authorization | Nothing to authorize: these views have no actions. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/03_mcp_apps/static/
python -m pytest -q       # 12 offline tests (1 needs the browser)
```

Saved output: three views draw a metric, a chart and a table. The MCP log shows `tools/call` then `resources/read` for each, and closing the first view sends `ui/resource-teardown`. Screenshot: `screenshot.png`.

## Read the code in this order

1. `app.py` `build_server`: `apps.tool(resource_uri=...)` and `add_html_resource`.
2. `app.py` `present`: validate, then return text and data.
3. `../common/host.py` `ask`, `_model_call`, `load_view`.
4. `../common/host.js` `mount` and `handle`.

## What to point at on camera

- The wire panel: the handshake order, ending with `tool-result`.
- The close button, then the teardown request and answer.

## Limits

- Static mode is deliberately thin: the interesting part here is the transport, not the UI.
- Replies are scripted.
