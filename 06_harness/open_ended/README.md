# Harness · Open-ended mode

**Goal.** A harness tool that emits HTML, shown in a sandboxed page. A choice made there goes back into the loop.

```mermaid
flowchart LR
  M[model] -->|render_html| H[harness event]
  H --> F["iframe sandbox=allow-scripts<br/>CSP before all model markup"]
  F -->|genux:event| P[page: shape and source]
  P -->|source=frame| A{only pick}
  A -->|next turn| M
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A complete HTML document, as a tool argument. |
| Delivery | A harness event over server-sent events. The model is told only `ok: shown in the sandbox`. |
| Rendering | A frame with `sandbox="allow-scripts"` and a Content-Security-Policy written first. |
| Authorization | Only `pick`, from the frame. |

The page's own policy includes `frame-src 'none'`, which is what stops the frame from navigating itself away with data in the address.

## Run it

```bash
python demo.py          # offline; writes ../../runs/06_harness/open_ended/
python -m pytest -q     # 8 offline tests (2 need the browser)
python app.py --web     # web page (the terminal cannot show HTML)
```

Saved output: a click in the generated page becomes a model turn. A probe page reports host DOM, storage and network as `blocked`, and `run_command` is refused without a model call. Files: `screenshot.png`, `screenshot_probe.png`, `events.txt`.

## Read the code in this order

1. `scripted.py`: the picker and the probe.
2. `app.py`.
3. `../common/harness.py`: `html_tool`, `user_action`.
4. `../../03_mcp_apps/common/generated.js` and `../common/serve.py` (`PAGE_CSP`).

## What to point at on camera

- The `ui action (frame)>` line.
- The three `blocked` lines and the `refused>` line.

## What the sandbox does not protect against

- A frame that loops forever can freeze the tab.
- A frame can draw a fake login box or a false number inside its own rectangle.
- A frame can send an allowed action **without any click**, and can keep sending it. There is no rate limit, and in live mode each accepted action is a model call.
- Whatever the harness does with a valid action is the harness's responsibility. Do not give a generated frame an action that changes files or runs commands without asking the user in the host page.
- `allow-scripts` without `allow-same-origin` lowers risk; it is not a proof against browser bugs.
- Content can be wrong or misleading.

## Limits

The HTML is written by hand and replayed by the mock model.
