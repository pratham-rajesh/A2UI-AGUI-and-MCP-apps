# Recording outline · Part 03 MCP Apps (about 9 minutes)

**Setup before recording:** virtual environment active, repo root. The saved screenshots and wire logs are in `runs/03_mcp_apps/`. Say once that the model is scripted.

## 0:00 Opening (1.5 min)

- An MCP tool can point to a `ui://` view. The host mounts it; the view talks to the host over `postMessage`.
- Open `03_mcp_apps/README.md`: the diagram and the file table.
- Open `common/host.py` and say what the host decides: visibility, which resources to mount, what the model sees.

## 1:30 Static (1.5 min)

- Files: `static/app.py` (`build_server`, `present`).
- Run: `cd 03_mcp_apps/static` then `python demo.py`
- Highlight: `tools/call` then `resources/read`; teardown when a view is closed.
- Say: the views are written ahead of time; the interesting part is the transport.

## 3:00 Declarative (2 min)

- Files: `declarative/app.py` (`check_spec`, `render_dashboard`, `dashboard_action`), `common/catalog_view.js`.
- Run: `cd ../declarative` then `python demo.py`
- Highlight: spec refused then accepted; two refusals by the host and one by the server.
- Say: tool visibility is enforced by the host, action names by the server.

## 5:00 Open-ended (2 min)

- Files: `open_ended/app.py`, `common/generated.js`, `common/proxy.js`.
- Run: `cd ../open_ended` then `python demo.py`
- Highlight: the forged `tools/call` never reaching the host; `blocked` lines; `delete_everything` refused.
- Show: `screenshot_probe.png`.
- Say: two boundaries, the view inside a proxy and the generated frame inside the view. The host's model is told one line.

## 7:00 Mixed (1.5 min)

- Files: `mixed/app.py` (`check_spec`, `generate_region`), `text_host.py`.
- Run: `cd ../mixed` then `python demo.py`
- Highlight: `generated frame was reloaded: False`; the text host's complete answer.
- Say: a host without views still gets everything as text, and nothing is generated for it.

## Close

- Limits: server uses the official `mcp` package; host and bridge are hand-written and not tested against `ext-apps` or a third-party host.
