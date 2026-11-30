# OpenUI · Open-ended mode

**Goal.** The model writes a whole page as a string argument of `HtmlArtifact`. It runs only in a sandbox.

```mermaid
flowchart LR
  M["model: root = HtmlArtifact(title, document)"] --> P[parser and catalog check]
  P --> F["iframe sandbox=allow-scripts<br/>CSP before all model markup"]
  F -->|genux:event| H[page: shape and source]
  H -->|source=frame| S[server: name and value]
```

## Four questions

| Question | Answer |
|---|---|
| Representation | One statement; the document is a quoted string. |
| Delivery | The same NDJSON stream as declarative mode. |
| Rendering | The React renderer puts the document in `srcdoc` of a sandboxed frame. |
| Authorization | The server accepts only `pick`, from the frame, with a known flavor. |

A half-streamed statement is never drawn, so the frame appears only when the whole document has arrived. The host page sends `frame-src 'none'`, which is what stops the frame from navigating itself away with data in the address.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/05_openui/open_ended/
node --test       # 7 offline tests (2 need the browser)
node app.mjs      # prints a local URL
```

Saved output: a click in the generated page records a vote. A probe page reports host DOM, storage and network as `blocked`, and its `delete_everything` message is refused. Files: `screenshot.png`, `screenshot_probe.png`, `events.txt`.

## Read the code in this order

1. `scripted.mjs`: `artifact`, how a page becomes a string literal.
2. `app.mjs`: `makeOnAction`.
3. `../../shared/js/artifact.mjs` and `../../shared/js/sandbox.mjs`.
4. `../../shared/js/serve.mjs`: `PAGE_CSP`.

## What to point at on camera

- The escaped `\n` inside the program.
- The three `blocked` lines and the refused action.

## What the sandbox does not protect against

- A frame that loops forever can freeze the tab.
- A frame can draw a fake login box or a false number inside its own rectangle.
- A frame can send an allowed action **without any click**, and can keep sending it. There is no rate limit.
- Whatever the server does with a valid message is the server's responsibility.
- `allow-scripts` without `allow-same-origin` lowers risk; it is not a proof against browser bugs.
- Content can be wrong or misleading.

## Limits

- The pages are the ones used in Part 04, written by hand and replayed.
- Writing HTML inside a string literal costs escaping. OpenUI Lang is not shorter than plain HTML for this.
