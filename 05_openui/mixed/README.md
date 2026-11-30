# OpenUI · Mixed mode

**Goal.** Catalog components plus one generated region, with the raw program visible while it streams.

```mermaid
flowchart LR
  M[model] -->|catalog lines first| B[page paints]
  M -->|HtmlArtifact line last| F[sandboxed frame]
  B -->|Clear pick| S[server]
  F -->|price_pick| S
  S -->|"picked = MetricCard(...)"| B
```

## Four questions

| Question | Answer |
|---|---|
| Representation | One program: catalog statements and exactly one `HtmlArtifact`. |
| Delivery | The streamed source; later changes are single appended lines. |
| Rendering | React, keyed by statement name, with the artifact in the sandbox. |
| Authorization | The catalog may send `reset_pick`; the frame may send `price_pick` with a listed price. |

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/05_openui/mixed/
node --test       # 5 offline tests (1 needs the browser)
node app.mjs      # prints a local URL
```

Saved output: midway through the stream the catalog card is drawn and there is no frame yet. After a pick in the frame, one line is appended and the frame is **not reloaded**. Files: `screenshot_streaming.png`, `screenshot_picked.png`, `events.txt`.

The mock model waits 25 ms per 12-character chunk so the stream can be watched. Timing here is not model latency.

## Read the code in this order

1. `scripted.mjs`: the statement order.
2. `app.mjs`: `extraRules`, `onAction`.
3. `../common/react.mjs`: `Node` and its keys.

## What to point at on camera

- The raw source box and the page side by side while streaming.
- The one new `picked = ...` line and `frame was reloaded: false`.

## Limits

- Early catalog paint depends on the model writing the artifact last. The prompt asks for it; the validator does not enforce the order.
- Each update appends to the program, so it grows with every action.
- The generated region has the same limits as [open-ended mode](../open_ended/README.md#what-the-sandbox-does-not-protect-against).
