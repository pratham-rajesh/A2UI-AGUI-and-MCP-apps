# json-render · Static mode

**Goal.** The components are written in advance. The model only picks one and fills its props.

```mermaid
flowchart LR
  U[prompt] --> M[model: one tool call]
  M -->|name + props| Z{Zod check}
  Z -->|errors| M
  Z -->|one-element spec| R[React or Ink renderer]
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A tool call (`MetricCard`, `Chart` or `Table` with props), turned into a one-element json-render spec. |
| Delivery | One `spec` line in the response to `POST /ask`. |
| Rendering | Pre-written components in the json-render registry. |
| Authorization | Only the three listed components can be picked. This codelab accepts no actions. |

Each tool's JSON Schema is generated from the component's Zod schema, so the two cannot drift apart.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/04_json_render/static/
node --test       # 11 offline tests (1 needs the browser)
node app.mjs      # prints a local URL
```

Saved output: a metric card, then a chart. The first chart call asks for `pie`, is rejected with the reason, and the second attempt is accepted. Screenshots: `screenshot_1.png`, `screenshot_2.png`.

## Read the code in this order

1. `app.mjs`: `TOOLS`, `specFor`, `pick`.
2. `../common/catalog.mjs`: `COMPONENTS` and `checkSpec`.
3. `scripted.mjs`: the replies, including the bad one.

## What to point at on camera

- `z.toJSONSchema` building the tool schemas.
- The server log lines `rejected` then `accepted`.
- The same spec printed in the terminal.

## Limits

- Static mode barely uses what makes json-render different: there is one element and nothing streams in parts.
- The scripted model replays fixed replies whatever you type.
