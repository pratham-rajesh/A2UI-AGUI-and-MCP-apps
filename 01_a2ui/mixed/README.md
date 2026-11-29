# A2UI · Mixed mode

**Goal.** One surface holds Basic Catalog components and one `HtmlArtifact` region. Controls in both send actions to the agent. The agent may only answer with data updates.

```mermaid
flowchart TB
  subgraph Surface
    H[Text h2] --- T[Text caption] --- X[HtmlArtifact: price explorer]
    X --- F[TextField /order/note] --- B[Button submit_order]
  end
  X -->|price_pick via postMessage| A{allowlist}
  B -->|submit_order + context from data model| A
  A --> L[agent turn]
  L -->|only updateDataModel| V{validate}
  V --> Surface
```

## Four questions

| Question | Answer |
|---|---|
| Representation | Basic Catalog components plus the custom `HtmlArtifact`, in one flat component list. |
| Delivery | Messages applied in order; action replies applied to the live page with `a2uiApply`. |
| Rendering | Catalog parts are fixed code. The artifact goes through `shared/sandbox`. |
| Authorization | Allowlist `{submit_order, price_pick}` is checked before the model is asked anything. A reply that tries `updateComponents` is rejected. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/01_a2ui/mixed/
python -m pytest -q       # 6 offline tests (1 needs the browser)
```

Saved output: the surface lists `Button, Card, Column, HtmlArtifact, Text, TextField`. A click inside the frame sends `price_pick` with `{"price": 3}`. The first scripted agent reply tries to replace the component tree and is rejected (`an action reply may only contain updateDataModel messages`); the second is applied. Then `submit_order` carries `{"note": "no ice please", "price": 3}`: the price came from the data model that the first action had updated. Screenshots: `screenshot_before.png`, `screenshot_after.png`.

## Read the code in this order

1. `app.py` `surface_messages`: catalog components and the artifact in one list.
2. `app.py` `agent_turn` and `_only_data_updates`: authorization, then a validated reply.
3. `scripted.py`: the wrong reply and the right ones.
4. `../common/a2ui.py` `PAGE_JS`: how a click resolves its context and how `a2uiApply` updates the page.

## What to point at on camera

- The “custom component, sandboxed” badge on the generated region only.
- The second action's context showing `price: 3`, set by the first.
- The rejection line, with the model shown the error.

## Limits

Scripted agent replies; the status texts are fixed. The frame can fake a convincing price chart: the sandbox restricts capability, not truth.
