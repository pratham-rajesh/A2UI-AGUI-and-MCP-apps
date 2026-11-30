# MCP Apps · Open-ended mode

**Goal.** The **server's** model writes HTML. A fixed view runs it in a nested sandbox. The host's model never reads it.

```mermaid
flowchart LR
  HM[host model] -->|generate_view request| S[MCP server]
  S --> SM[server model writes HTML]
  S -->|structuredContent.html| V[shell view]
  V --> F["nested iframe sandbox=allow-scripts + CSP"]
  F -->|genux:event| V
  V -->|view_action, app only| S
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A complete HTML document. |
| Delivery | `structuredContent.html` of the tool result; `content` is one line of text. |
| Rendering | Two boundaries: the view inside the proxy, the generated frame inside the view. |
| Authorization | The frame can only say `{action, payload}`. The view chooses the tool; the server accepts only `pick` with a known flavor. |

The model key stays with the server that uses it. The server does not clean the HTML: containment is the sandbox, not a filter.

## Run it

```bash
python demo.py            # offline; writes ../../runs/03_mcp_apps/open_ended/
python -m pytest -q       # 11 offline tests (2 need the browser)
```

Saved output: a click in the generated page records a vote. A probe page sends a forged `tools/call` to three windows (none reaches the host), reports view DOM, host DOM, storage and network as `blocked`, and has `delete_everything` refused by the server. Screenshots: `screenshot.png`, `screenshot_probe.png`.

## What the sandbox does not protect against

- A frame that loops forever can freeze the tab.
- A frame can draw a fake login box or a false number inside its own rectangle.
- A frame can send an allowed action **without any click**, and can keep sending it. There is no rate limit.
- Whatever the view and server do with a valid message is their responsibility.
- `allow-scripts` without `allow-same-origin` lowers risk; it is not a proof against browser bugs.
- Content can be wrong or misleading.

## Read the code in this order

1. `app.py` `generate_view` and `view_action`.
2. `../common/generated.js`: the one message shape.
3. `../common/proxy.js` and `../common/view_bridge.js`: why forged messages are ignored.
4. `scripted.py`: the picker and the probe.

## What to point at on camera

- The one line the host's model was told.
- The `blocked` lines, and the MCP log with no forged calls.

## Limits

- The "generated" documents are written by hand and replayed by the mock model.
