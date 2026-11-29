# AG-UI · Mixed mode

**Goal.** Catalog components from shared state, one generated region, and a client tool that asks the user before anything is recorded.

```mermaid
sequenceDiagram
  participant U as User
  participant P as Page
  participant S as Agent
  P->>S: run 1 (declares confirm_order)
  S-->>P: STATE_DELTA: catalog elements + one GeneratedView
  U->>P: "pick" inside the sandboxed frame
  P->>S: run 2, uiAction price_pick
  S--xS: record_order refused, nothing confirmed
  S-->>P: STATE_DELTA, then TOOL_CALL confirm_order, RUN_FINISHED
  P->>U: Confirm or Cancel (page code)
  U->>P: Confirm
  P->>S: run 3, tool message {confirmed: true}
  S-->>P: STATE_DELTA add /orders/-
```

## Four questions

| Question | Answer |
|---|---|
| Representation | `state.ui` with catalog elements plus exactly one `GeneratedView`; `state.orders`. |
| Delivery | State events for the UI; `TOOL_CALL_*` with no result for the client tool; the answer is a `role: tool` message in the next run. |
| Rendering | Catalog parts and the confirm panel are page code. Only the `GeneratedView` is model HTML, in the sandbox. |
| Authorization | `price_pick` is the only frame action. `record_order` runs only when this run was started by the user's `confirmed: true` for the same item and price, and only once. |

The confirm panel is drawn by the page, never by the model's HTML, so the frame cannot fake the user's answer. This closes the gap the open-ended codelab points out: a frame can send an action without a click, but it cannot press Confirm.

## Run it

```bash
python demo.py            # offline; writes ../../runs/02_ag_ui/mixed/
python -m pytest -q       # 14 offline tests (2 need the browser)
```

Saved output: five elements and `/orders` arrive as deltas. After a pick, the model's early `record_order` gets `Error: ... needs the user's confirmation first`, the card updates, and `confirm_order` ends the run with no result. After Confirm, `record_order` adds the order. Screenshots: `screenshot_confirm.png`, `screenshot_recorded.png`.

## Read the code in this order

1. `app.py` `render_ui`: one generated region, no more.
2. `app.py` `confirmed_order` and `record_order`: permission comes from the history of this request.
3. `../common/agui.py` `run_agent`: the `client_tools` branch.
4. `../common/client.js` `askClientTools`, `showConfirm`, `sendToolResult`, `drawUi`.

## What to point at on camera

- `confirm_order` in the wire panel with no `TOOL_CALL_RESULT`, then `RUN_FINISHED`.
- The refused `record_order` just before it.
- The card changes while the generated region keeps its state: only changed elements are redrawn.

## Limits

- The history comes from the browser. This proves the **model** cannot record without a confirmation in the request. It does not stop a user who forges their own request, and the server remembers nothing between runs: a replayed request would record again. A product would store pending confirmations on the server.
- Replies are scripted, including the model's too-eager first attempt.
