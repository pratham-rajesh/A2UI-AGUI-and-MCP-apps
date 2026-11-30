# json-render · Declarative mode

**Goal.** The model writes a layout against a fixed catalog, streamed as patches. The page draws the valid part while the rest is still arriving.

```mermaid
flowchart LR
  C[catalog] -->|prompt| M[model]
  M -->|RFC 6902 patch lines| P[PatchStream]
  P -->|valid snapshot| B[React]
  P -->|final check fails| M
  B -->|button: action name| S[server]
  S -->|patches + new spec| B
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A flat spec: `root` and `elements`, built from `add`, `replace` and `remove` patches. |
| Delivery | NDJSON lines in the response to `POST /ask`: `spec` snapshots and log text. |
| Rendering | The same spec in React (browser) and Ink (terminal). |
| Authorization | A button can only name `show_details` or `hide_details`. The server checks the name again on every `POST /action`. |

The system prompt is generated from the catalog. Patch paths are limited to `/root` and `/elements/...`, and `__proto__`, `prototype` and `constructor` are refused.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/04_json_render/declarative/
node --test       # 22 offline tests (1 needs the browser)
node app.mjs      # prints a local URL
```

Saved output: the first stream lacks a required prop and is rejected; the corrected stream is accepted. The log shows how many snapshots the page drew. `Show details` adds a table through server patches, and `delete_everything` gets HTTP 403. Files: `screenshot.png`, `screenshot_after_click.png`, `events.txt`.

## Read the code in this order

1. `../common/catalog.mjs`: `COMPONENTS`, `catalogPrompt`, `checkSpec`, `renderable`.
2. `../common/stream.mjs`: `readPatch`, `PatchStream`, `generateSpec`.
3. `app.mjs`: `extraRules`, `onAction`.
4. `../common/registry.mjs` and `../common/terminal.mjs`: two renderers, one spec.

## What to point at on camera

- A patch line in `scripted.mjs`, then the page filling in.
- The `rejected` and `accepted` attempt lines.
- The browser screenshot beside the terminal output.
- The 403 for an unknown action.

## Limits

- Parts of a rejected first attempt can appear on screen before the final check fails. Each element is checked before it is drawn, but whole-spec rules are checked only at the end.
- The replies are scripted, so chunk counts say nothing about a real model.
