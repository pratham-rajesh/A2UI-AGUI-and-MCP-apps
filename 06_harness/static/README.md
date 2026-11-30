# Harness · Static mode

**Goal.** An agent loop with a `render_ui` tool that accepts one fixed component.

```mermaid
flowchart LR
  M[model] -->|read_file| W[workspace]
  W --> M
  M -->|render_ui| V{one MetricCard?}
  V -->|Error| M
  V -->|ok: drawn| S[screen]
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A spec with one `MetricCard` element, as a tool argument. |
| Delivery | A harness event, sent to the web page over server-sent events. |
| Rendering | A pre-written card, in the browser or in the terminal. |
| Authorization | The model can call three tools. This codelab accepts no UI actions. |

## Run it

```bash
python demo.py          # offline; writes ../../runs/06_harness/static/
python -m pytest -q     # 6 offline tests (1 needs the browser)
python app.py           # terminal; add --web for the page
```

Saved output: the model reads the log, tries to send two cards, is refused with `send exactly one MetricCard`, then sends one. Files: `screenshot.png`, `events.txt`.

## Read the code in this order

1. `scripted.py`: the replies, including the refused one.
2. `app.py`: `one_element`, `build`.
3. `../common/harness.py`: `Harness._run`, `Harness._call`, `spec_tool`.

## What to point at on camera

- The `[refused]` line followed by `[ok]`.
- The same card in the terminal and in the browser.

## Limits

- The scripted model replays fixed replies whatever you type.
- The card's number is what the script says. Nothing checks it against the log.
