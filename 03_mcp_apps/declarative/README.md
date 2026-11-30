# MCP Apps · Declarative mode

**Goal.** The model writes a catalog spec, the server validates it, one generic view draws it.

```mermaid
flowchart LR
  M[Model] -->|render_dashboard spec| C{catalog, actions, root is Stack}
  C -->|isError with reasons| M
  C -->|structuredContent.spec| V[dashboard view]
  V -->|dashboard_action, app only| H{host: visible to apps?}
  H --> S{server: allowed action?}
  S -->|updated spec| V
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A flat element map from the shared catalog. |
| Delivery | `structuredContent.spec`; the model gets the same dashboard as text. |
| Rendering | `../common/catalog_view.js`, from the validated result only, not the model's raw arguments. |
| Authorization | Two checks: the host lets a view call only app-visible tools, and the server allows only `show_details` and `hide_details`. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/03_mcp_apps/declarative/
python -m pytest -q       # 12 offline tests (1 needs the browser)
```

Saved output: the first spec is refused (`'value' is a required property`), the second succeeds. A button adds a table with 3 rows. Then the view tries `render_dashboard` and an unknown tool (the host refuses) and the action `delete_everything` (the server refuses). Screenshots: `screenshot.png`, `screenshot_after_click.png`.

## Read the code in this order

1. `app.py` `check_spec`.
2. `app.py` `render_dashboard` and `dashboard_action`: note the `visibility` of each.
3. `../common/host.py` `app_call`.
4. `../common/catalog_view.js`.

## What to point at on camera

- The `✗` then `✓` lines in the chat.
- The `refused view call` lines in the MCP log.

## Limits

- The server keeps one "current dashboard": one user, one process.
- The invalid first attempt is scripted.
