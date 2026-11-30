# OpenUI · Static mode

**Goal.** One pre-written component, expressed as one OpenUI Lang line.

```mermaid
flowchart LR
  U[prompt] --> M["model: root = MetricCard(...)"]
  M --> P{parse and Zod check}
  P -->|errors| M
  P -->|element| D[DOM renderer]
```

## Four questions

| Question | Answer |
|---|---|
| Representation | `root = MetricCard("Cups sold this week", "142", "+8%")`. |
| Delivery | `source` and `spec` lines in the response to `POST /ask`. |
| Rendering | A pre-written card; model values become text nodes. |
| Authorization | Only `MetricCard` is in this catalog. This codelab accepts no actions. |

Arguments are positional. Their order is the key order of the Zod schema, and the system prompt is generated from the same schema.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/05_openui/static/
node --test       # 8 offline tests (1 needs the browser)
node app.mjs      # prints a local URL
```

Saved output: the first line passes a number where a string belongs and is rejected with the reason; the second is accepted. Screenshot: `screenshot.png`.

## Read the code in this order

1. `app.mjs`: `OPTIONS`, `oneLine`.
2. `../common/catalog.mjs`: `buildElement` and `signature`.
3. `scripted.mjs`: the bad and good lines.

## What to point at on camera

- The one-line program in the "raw OpenUI Lang" box.
- The rejected attempt and the reason.

## Limits

- Static mode is **thin** in OpenUI: the language exists to describe layouts, and one fixed component does not use that. It is here for comparison.
- The scripted model replays fixed replies whatever you type.
