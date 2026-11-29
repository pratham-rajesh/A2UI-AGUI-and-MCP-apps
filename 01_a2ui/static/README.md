# A2UI · Static mode

**Goal.** The model chooses one fixed component and supplies its values. The server wraps the choice in a small A2UI surface.

**Honest note.** A2UI is a declarative format, so static mode is thin here. The only A2UI part is that each fixed component is a pre-written surface. The model never writes A2UI.

```mermaid
flowchart LR
  U[User prompt] --> M[Model: tool call]
  M -->|show_metric title,value,delta| S[Server: fixed surface template]
  S -->|createSurface, updateComponents, updateDataModel| R[Renderer]
  R --> P[Page]
```

## Four questions

| Question | Answer in this codelab |
|---|---|
| Representation | Three A2UI messages built from a template. Structure and data are separate: the Text components read `/metric/value` by path. |
| Delivery | A Python list handed to the renderer. Parts 02 and 03 carry the same messages over AG-UI and MCP. |
| Rendering | `common/a2ui.py` draws a subset of the Basic Catalog (Card, Column, Text, TextField, Button). |
| Authorization | The tool name must match a fixed template. An unknown tool is an error result, not a crash. |

## Run it

```bash
python demo.py                 # offline, scripted model; writes ../../runs/01_a2ui/static/
python -m pytest -q            # 7 offline tests
```

Expected output (from `runs/01_a2ui/static/stdout.txt`): the three messages, the surface state (`5 components, data model {...}`), and the error result `no fixed component for tool 'show_pie_chart'`. Screenshot: `runs/01_a2ui/static/screenshot.png`.

## Read the code in this order

1. `../common/a2ui.py`: `create_surface`, `update_components`, `update_data_model`, `validate` (official schema), `SurfaceStore`.
2. `app.py`: `TOOLS` (what the model may pick), `surface_for` (the fixed templates), `run` (one model turn).
3. `test_codelab.py`: every template passes the official schema; unknown tool; escaped text.

## What to point at on camera

- The model's reply is a tool call, not UI. The three messages come from `surface_for`.
- `"text": {"path": "/metric/value"}`: structure and data are separate messages.
- The unknown-tool error.

## Limits

Scripted/offline model by default. `LIVE=1` plus a key switches to a real endpoint, which was not used for the saved run.
