# json-render · Open-ended mode

**Goal.** The model writes the whole view as HTML. It travels as one `HtmlArtifact` element and runs only in a sandbox.

```mermaid
flowchart LR
  M[model] -->|patches: one HtmlArtifact| V[catalog check]
  V --> F["iframe sandbox=allow-scripts<br/>CSP before all model markup"]
  F -->|genux:event| P[page: shape and source]
  P -->|source=frame| S[server: name and value]
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A spec whose only element is `HtmlArtifact(title, html)`. |
| Delivery | The same patch stream as declarative mode. |
| Rendering | `srcdoc` of a frame with `sandbox="allow-scripts"` and no `allow-same-origin`, with a Content-Security-Policy written first. |
| Authorization | The server accepts only `pick`, from the frame, with a known flavor. |

The server does not try to clean the HTML. The containment is the sandbox, not a filter. The host page sends `frame-src 'none'`, which is what stops the frame from navigating itself away with data in the address.

## Run it

```bash
node demo.mjs     # offline; writes ../../runs/04_json_render/open_ended/
node --test       # 9 offline tests (3 need the browser)
node app.mjs      # prints a local URL
```

Saved output: a click in the generated page records a vote. A probe page reports host DOM, storage and network as `blocked`, and its `delete_everything` message is refused by the server. Files: `screenshot.png`, `screenshot_probe.png`, `events.txt`.

## Read the code in this order

1. `app.mjs`: `SYSTEM`, `makeOnAction`.
2. `../../shared/js/artifact.mjs`: the frame and its message listener.
3. `../../shared/js/sandbox.mjs`: `injectCsp`, `readEvent`.
4. `../../shared/js/serve.mjs`: `PAGE_CSP`.
5. `scripted.mjs`: the picker and the probe.

## What to point at on camera

- The `sandbox` attribute and the start of `srcdoc` in the element inspector.
- The three `blocked` lines and the refused action.

## What the sandbox does not protect against

- A frame that loops forever can freeze the tab.
- A frame can draw a fake login box or a false number inside its own rectangle.
- A frame can send an allowed action **without any click**, and can keep sending it. There is no rate limit.
- Whatever the server does with a valid message is the server's responsibility.
- `allow-scripts` without `allow-same-origin` lowers risk; it is not a proof against browser bugs.
- Content can be wrong or misleading.

## Limits

The HTML is written by hand and replayed by the mock model.
