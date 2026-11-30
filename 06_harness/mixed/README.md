# Harness · Mixed mode

**Goal.** Catalog components plus one HTML region on the same harness. The user's action goes back into the loop and the model redraws.

```mermaid
flowchart LR
  M[model] -->|render_ui| V{catalog + exactly one GeneratedView}
  V --> W[web page]
  W -->|reset_pick from catalog| A{per-source allowlist}
  W -->|module_pick from frame| A
  A -->|next turn| M
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A catalog spec with one `GeneratedView` element holding HTML. |
| Delivery | Harness events over server-sent events. |
| Rendering | Catalog components in the page, the generated view in the sandbox. |
| Authorization | The catalog may send `reset_pick`, the frame may send `module_pick`. Neither can send the other's. |

## Run it

```bash
python demo.py          # offline; writes ../../runs/06_harness/mixed/
python -m pytest -q     # 4 offline tests (1 needs the browser)
python app.py --web     # web page
```

Saved output: `inspect` in the generated region changes the card to `renderer`; `Clear` sets it back. Files: `screenshot_picked.png`, `events.txt`.

## Read the code in this order

1. `app.py`: `TYPES`, the two action sets, `one_region`.
2. `scripted.py`: `SPEC` and `picked`.
3. `../common/page.js`: how catalog and frame actions are labelled by source.

## What to point at on camera

- The card changing after a click inside the sandbox.
- The two kinds of `ui action` lines.

## Limits

- The model sends the whole spec again for every change, including the HTML. A large region would make each turn costly.
- Unlike Parts 04 and 05, nothing here keeps the frame from being rebuilt when the report is redrawn.
- The generated region has the same limits as [open-ended mode](../open_ended/README.md#what-the-sandbox-does-not-protect-against).
