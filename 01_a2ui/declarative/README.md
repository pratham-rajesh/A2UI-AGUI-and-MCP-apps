# A2UI · Declarative mode

**Goal.** Describe a layout as A2UI messages against a fixed catalog. Validate every message against the official schema. Let a model write the messages and recover from its mistakes. Send a click back and authorize it.

```mermaid
flowchart LR
  A[Agent or hand-written stream] -->|createSurface / updateComponents / updateDataModel| V{validate: official schema + references}
  V -->|errors as text| A
  V -->|ok| S[SurfaceStore: components + data model]
  S --> R[Page]
  R -->|action + resolved context| G{server allowlist}
  G -->|ok| A2[agent: updateDataModel]
  G -->|unknown name| X[Rejected]
```

## Four questions

| Question | Answer in this codelab |
|---|---|
| Representation | Flat component list joined by ids, plus a data model addressed by JSON Pointer. |
| Delivery | Chunks applied in order. Chunk 1 names children that have not arrived; the page shows placeholders. |
| Rendering | Basic Catalog subset in `common/a2ui.py`. A page script resolves action contexts from the live data model. |
| Authorization | `handle_action` checks the action name against `ALLOWED_ACTIONS`. A forged `delete_everything` is rejected. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/01_a2ui/declarative/
python -m pytest -q       # 10 offline tests (1 needs the browser and is skipped without it)
```

Saved output (`runs/01_a2ui/declarative/stdout.txt`): placeholders shrink from `['email','name','send','status']` to nothing over three chunks; attempt 1 fails with 3 errors (unknown `Dropdown`, `Button` without `action`, no `root`), attempt 2 is accepted; the click produces `{"name": "submit_contact", ... "context": {"name": "Ada", "email": "ada@example.com"}}`; the forged action prints `Rejected: ... Allowed: submit_contact`. Screenshots: `screenshot_partial.png`, `screenshot.png`.

## Read the code in this order

1. `app.py` `contact_form_stream` and `play`: the hand-written stream.
2. `app.py` `validate_stream` and `ask_model`: whole-stream checks and the correction loop (`../../shared/correction.py`).
3. `scripted.py`: the deliberately wrong first reply.
4. `app.py` `agent_on_action`: authorization before the answer.

## What to point at on camera

- The placeholder text “waiting for component” in `screenshot_partial.png`.
- The three error lines, then `accepted`.
- The context in the click message: the page resolved `/contact/name` from what was typed.

## Limits

The prompt is built from the official `catalog.json`, but this codelab does not use the `a2ui-agent-sdk` prompt or parser helpers; it is installed and was inspected, not used. The model is scripted. A live run was not done.
