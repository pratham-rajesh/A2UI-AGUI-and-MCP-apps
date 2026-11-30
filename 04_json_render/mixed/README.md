# json-render · Mixed mode

**Goal.** Catalog components for the parts that should look and behave the same every time, plus one generated region. Catalog content streams first, so something is on screen before the large HTML element is complete.

```mermaid
flowchart LR
  M[model] -->|catalog patches first| B[page paints]
  M -->|HtmlArtifact last| F[sandboxed frame]
  B -->|Clear pick| S[server]
  F -->|price_pick| S
  S -->|one replace patch| B
```

## Four questions

| Question | Answer |
|---|---|
| Representation | One spec: catalog elements and exactly one `HtmlArtifact`. |
| Delivery | A patch stream; later changes are patches returned by `POST /action`. |
| Rendering | Catalog elements in the page, the artifact in the sandbox. |
| Authorization | The catalog may send `reset_pick`; the frame may send `price_pick` with a listed price. Neither can send the other's action. |

Extra rules checked after the catalog: exactly one artifact, a `Stack` root, and a `MetricCard` with id `picked`.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/04_json_render/mixed/
node --test       # 6 offline tests (1 needs the browser)
node app.mjs      # prints a local URL
```

Saved output: the log line `first paint: chunk 15 of 159` shows that the page could draw after about a tenth of the stream. A pick in the frame changes one card and **does not reload the frame**. The same spec in a terminal says the artifact needs a browser. Files: `screenshot_picked.png`, `events.txt`.

The millisecond figures in the log come from the mock model, which waits 10 ms per 12-character chunk. They are not model latency. The chunk numbers are the meaningful part.

## Read the code in this order

1. `app.mjs`: `SYSTEM`, `extraRules`, `build` (the timing), `onAction`.
2. `scripted.mjs`: the patch order.
3. `../common/web.mjs`: why the registry is kept stable, so the frame is not rebuilt.

## What to point at on camera

- The card, table and button appearing before the generated chart.
- `frame was reloaded: false`.

## Limits

- First paint depends on the model sending catalog patches first. The prompt asks for it; the validator does not enforce the order.
- The generated region has the same limits as [open-ended mode](../open_ended/README.md#what-the-sandbox-does-not-protect-against).
