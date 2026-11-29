# AG-UI · Declarative mode

**Goal.** The model describes a layout against the shared catalog. The UI lives in shared state, and AG-UI delivers it as JSON Patch deltas.

```mermaid
flowchart LR
  M[Model] -->|render_ui spec| V{valid?}
  V -->|no: Error result| M
  V -->|yes| A{action names allowed?}
  A -->|no: Error result| M
  A -->|yes| D[STATE_DELTA per element]
  D --> S[page state.ui] --> R[catalog renderer]
  R -->|button: forwardedProps.uiAction| G{allowlist}
  G -->|refused: RUN_ERROR| R
  G -->|allowed| M
```

## Four questions

| Question | Answer |
|---|---|
| Representation | `state.ui = {root, elements}` using the six catalog components. |
| Delivery | `STATE_SNAPSHOT` at the start of a run, then `STATE_DELTA` (add and replace). A button click is a new run. |
| Rendering | The page redraws `state.ui` with its own catalog renderer. An element that has not arrived shows a placeholder. |
| Authorization | Checked twice: action names in a spec are checked before it enters state, and every click is checked again before the model is asked anything. |

Validity and authorization are separate checks. `delete_all_orders` is a perfectly valid button; it is refused because the server does not allow that name.

## Run it

```bash
python demo.py            # offline; writes ../../runs/02_ag_ui/declarative/
python -m pytest -q       # 8 offline tests (1 needs the browser)
```

Saved output (`events.txt`): two `Error` results (`'Map' is not in the catalog`, then `action 'delete_all_orders' is not allowed`), then six `STATE_DELTA` events. The Refresh click returns one `replace /ui/elements/total/props`. A forged action gives `RUN_STARTED`, `RUN_ERROR`, with 0 model calls. Screenshots: `screenshot_partial.png` (placeholders, made by replaying the recorded state events), `screenshot.png`, `screenshot_after_click.png`.

## Read the code in this order

1. `app.py` `problems`: the two checks.
2. `app.py` `render_ui` and `update_element`: how a change becomes a patch.
3. `../common/agui.py` `apply_patch` and `authorize_action`.
4. `../common/client.js` `applyPatch`, `renderState`, `renderBody`.

## What to point at on camera

- Nothing is drawn for either rejected spec: no delta is sent until a spec passes.
- The size of the click's reply: one patch, not a new page.
- Type `aguiClient.sendAction('delete_all_orders', {})` in the browser console.

## Limits

- `state.ui` is held by the browser, so a user can edit it. The server re-validates the whole spec on each change but does not keep its own copy.
- The page replaces only changed elements, by id. Adding or removing structure it cannot place redraws the whole layout.
- The deltas are produced after the model's tool call is complete, so this shows incremental delivery, not token-level model streaming.
