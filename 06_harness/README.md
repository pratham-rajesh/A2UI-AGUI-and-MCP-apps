# Part 06 · Harness integration

Here the UI is joined to a coding-agent loop. The model calls tools; one of them puts something on screen. What the user does on that screen comes back as the next turn of the same conversation.

| Mode | Folder | The UI tool | Tests |
|---|---|---|---|
| Static | [static](static/) | `render_ui`, one `MetricCard` only | 6 |
| Declarative | [declarative](declarative/) | `render_ui` over six catalog components | 7 |
| Open-ended | [open_ended](open_ended/) | `render_html` into a sandbox | 8 |
| Mixed | [mixed](mixed/) | `render_ui` with exactly one generated region | 4 |

Shared code, 14 tests ([common/test_harness.py](common/test_harness.py)):

| File | Contents |
|---|---|
| [common/harness.py](common/harness.py) | the loop, the workspace tools, the UI tools, the action checks |
| [common/serve.py](common/serve.py) | web page, server-sent events, `/ask` and `/action` |
| [common/draw.py](common/draw.py) | terminal drawing with `rich` |
| [common/page.js](common/page.js) | the browser side |
| [workspace/](workspace/) | the invented files the agent may read |

```mermaid
flowchart LR
  U[user prompt] --> M[model]
  M -->|tool call| T[harness runs the tool]
  T -->|result| M
  T -->|ui event| S[screen: terminal or web]
  S -->|action| A{allowlist}
  A -->|next turn| M
  M -->|text| U
```

The loop allows at most 6 model calls per turn. A tool that draws returns only `ok` or the reasons for refusal, so the UI does not fill up the conversation.

## Run it

From the repository root, once: create and activate a virtual environment, `pip install -r requirements.txt`, then `python -m playwright install chromium`. Then, in a mode folder:

```bash
python demo.py          # offline run; writes ../../runs/06_harness/<mode>/
python -m pytest -q     # offline tests
python app.py --web     # web page; press Enter in the terminal to stop
```

Run the shared tests with `cd common` then `python -m pytest -q`.

## Honest scope

- This is a small local loop written for these codelabs. It is **not** the TrueForge SDK that the reference course uses for its harness lessons.
- The workspace tools only list and read files in [workspace/](workspace/). There is no tool that writes files or runs commands.
- The test log in the workspace is invented sample data, not a real run.
- The web screen reuses the catalog view and nested-frame helper from [Part 03](../03_mcp_apps/common/).
- One harness holds one conversation. Local demo: 127.0.0.1, no authentication, one user.
- All saved runs used the scripted model.
