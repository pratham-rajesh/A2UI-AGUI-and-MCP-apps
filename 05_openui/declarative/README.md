# OpenUI · Declarative mode

**Goal.** A whole layout in OpenUI Lang, drawn while it streams, by two renderers.

```mermaid
flowchart LR
  C[catalog] -->|prompt| M[model]
  M -->|stream| P[parser: finished statements only]
  P -->|tree| R[React or DOM renderer]
  P -->|final check fails| M
  R -->|button: action name| S[server]
  S -->|more OpenUI Lang| P
```

## Four questions

| Question | Answer |
|---|---|
| Representation | One statement per line; `root` first, with forward references. |
| Delivery | NDJSON lines: the raw source as it grows, and a new tree when it changes. |
| Rendering | The same element tree in React and in plain DOM (`?renderer=dom`). |
| Authorization | `Button` can only name `show_details` or `hide_details`, checked at parse time and again on `POST /action`. |

An update is written in the same language: the server appends lines, and defining a name again replaces it.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/05_openui/declarative/
node --test       # 17 offline tests (2 need the browser)
node app.mjs      # prints a local URL
```

Saved output: the first program uses `days` without defining it and is rejected; the second is accepted. `Show details` adds a table. Files: `screenshot_react.png`, `screenshot_dom.png`, `events.txt`.

## Token comparison

The demo counts tokens for the same dashboard written three ways, with tiktoken's `o200k_base` encoding. From the saved run:

| Form | Tokens | Characters |
|---|---|---|
| OpenUI Lang | 105 | 322 |
| JSON element map (compact) | 172 | 632 |
| JSON patch lines | 242 | 874 |

This is **one small example, not a benchmark**. It says nothing about model accuracy, latency or cost for any particular model. tiktoken downloads the encoding once; without it the demo prints `SKIPPED`.

## Read the code in this order

1. `../common/lang.mjs`: `splitStatements`, `parseStatement`, `resolve`.
2. `../common/stream.mjs`: `parse` with `complete: false`, `generate`.
3. `app.mjs`: `onAction`.
4. `../common/dom.mjs` and `../common/react.mjs`.

## What to point at on camera

- The raw source growing while the page fills in top down.
- The rejected attempt naming `days`.
- The two lines the server wrote for `Show details`.

## Limits

- A name that is never defined is reported only when the stream ends.
- The DOM renderer rebuilds the whole tree on each change.
- Chunk counts come from the scripted model, not a real one.
