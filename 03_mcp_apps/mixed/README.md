# MCP Apps · Mixed mode

**Goal.** Catalog components plus one generated region in the same view, and a text answer for hosts that cannot show views.

```mermaid
flowchart TD
  HM[host model: spec + region_request] --> C{valid?}
  C -->|no| E[isError]
  C -->|yes| X{client advertises MCP Apps?}
  X -->|no| T[complete text, nothing generated]
  X -->|yes| G[server model writes the region]
  G -->|ok| V[view: catalog + one GeneratedView]
  G -->|failure| SI[labelled stand-in]
  SI --> V
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A catalog spec; the server alone appends the one `GeneratedView`. |
| Delivery | `structuredContent` for view hosts; `content` text for text hosts. |
| Rendering | Catalog parts drawn by the view; the region in a nested sandbox. |
| Authorization | Catalog buttons may name `reset_pick` only. `planner_action` accepts `reset_pick`, or `price_pick` with a price on the list. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/03_mcp_apps/mixed/, then runs the text host
python text_host.py       # only the text host
python -m pytest -q       # 17 offline tests (2 need the browser)
```

Saved output: picking `$3` in the generated region replaces only the price card, and the frame is not reloaded. The catalog button clears it. The text host gets the table and prices as text and never reads a `ui://` resource. Screenshot: `screenshot_picked.png`.

## Read the code in this order

1. `app.py` `check_spec` and `price_planner`.
2. `app.py` `generate_region`: the fallback.
3. `app.py` `VIEW_SCRIPT`, function `send`: it replaces one element.
4. `text_host.py`.

## What to point at on camera

- "generated frame was reloaded: False".
- The same tool answering the text host.

## What the sandbox does not protect against

The list in the [open-ended codelab](../open_ended/README.md) applies here too: the region can send a price pick without a click.

## Limits

- The region is written by hand and replayed by the mock model.
- The server keeps no selection state; a pick is checked and echoed back.
