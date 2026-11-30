# Harness · Declarative mode

**Goal.** `render_ui(spec)` validated against a six-component catalog, drawn in the terminal and in a web page, with a button that goes back into the loop.

```mermaid
flowchart LR
  M[model] -->|render_ui| V{catalog, then actions}
  V -->|Error| M
  V -->|ok: drawn| E[events]
  E --> T[terminal: rich]
  E --> W[web: SSE]
  W -->|show_failures| A{allowlist}
  A -->|"[ui action] ..."| M
```

## Four questions

| Question | Answer |
|---|---|
| Representation | `{root, elements}` using `Stack`, `Text`, `MetricCard`, `Chart`, `Table`, `ButtonRow`. |
| Delivery | A tool argument, then a harness event over server-sent events. |
| Rendering | `rich` in the terminal, the catalog view in the browser. |
| Authorization | A button may only name `show_failures`. The server checks again when it is pressed. |

The model receives a fixed wording around checked values for an action, so the UI cannot write free instructions to it.

## Run it

```bash
python demo.py          # offline; writes ../../runs/06_harness/declarative/
python -m pytest -q     # 7 offline tests (1 needs the browser)
python app.py           # terminal; add --web for the page
```

Saved output: a `pie` chart is refused, the corrected report is drawn, `Show failures` adds a table, and `delete_logs` is refused. Files: `screenshot.png`, `screenshot_after_click.png`, `events.txt`.

## Read the code in this order

1. `scripted.py`: the specs.
2. `app.py`.
3. `../common/harness.py`: `spec_tool`, `user_action`.
4. `../../shared/catalog/catalog.py`: `validate_spec`, `check_actions`.
5. `../common/draw.py` and `../common/page.js`: two screens, one event list.

## What to point at on camera

- The refusal message and the corrected call.
- The terminal output beside the browser screenshot.
- The `ui action (catalog)>` line becoming the next model turn.

## Limits

- Each `render_ui` replaces the whole view; there are no incremental patches.
- The terminal draws buttons as text and cannot press them.
- The web server also needs the JSON content type on POST, which blocks simple cross-site forms. It is not authentication.
