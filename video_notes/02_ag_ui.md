# Recording outline · Part 02 AG-UI (about 9 minutes)

**Setup before recording:** virtual environment active, repo root. For a live view, start a server in a mode folder with the line below, open http://127.0.0.1:8000, and press Ctrl+C to stop:

```bash
python -c "import app, scripted, uvicorn; from shared import llm; uvicorn.run(app.build_app(llm.MockLLM(scripted.REPLIES)), port=8000)"
```

(In `open_ended/` use `scripted.CALCULATOR_REPLIES`.) Say once that the model is scripted.

## 0:00 Opening (1.5 min)

- AG-UI is delivery: one request, a stream of typed events. It does not say what the UI looks like.
- Open `02_ag_ui/common/agui.py`: `run_agent`, `apply_patch`, `verify_stream`.
- Point at the order rule: `RUN_STARTED` first, one of `RUN_FINISHED` or `RUN_ERROR` last.

## 1:30 Static (1.5 min)

- Files: `static/app.py` (`STATIC_TOOLS`, `make_tool`), `scripted.py`.
- Run: `cd 02_ag_ui/static` then `python demo.py`
- Highlight: `TOOL_CALL_ARGS` for the pie chart, then `Error`, then a bar chart.
- Say: the page draws only after the server says `ok`. The mock returns each call whole and the server cuts it into pieces.

## 3:00 Declarative (2 min)

- Files: `declarative/app.py` (`problems`, `render_ui`, `update_element`).
- Run: `cd ../declarative` then `python demo.py`
- Highlight: two refused specs; six `STATE_DELTA` events; the single `replace` after Refresh.
- Browser console: `aguiClient.sendAction('delete_all_orders', {})`
- Say: the UI is shared state; `delete_all_orders` is a valid button and still not allowed.

## 5:00 Open-ended (1.5 min)

- Files: `open_ended/app.py` (`show_artifact`), `common/client.js` (`sandboxFrame`).
- Run: `cd ../open_ended` then `python demo.py`
- Highlight: the `CUSTOM` event; three `blocked` lines; `wipe_database` gets `RUN_ERROR`.
- In the element inspector: the `sandbox` attribute and the start of `srcdoc`.
- Say: AG-UI has no HTML event, so this repo defines `genux.html_artifact` on `CUSTOM`.

## 6:30 Mixed (2 min)

- Files: `mixed/app.py` (`confirmed_order`, `record_order`).
- Run: `cd ../mixed` then `python demo.py`
- Highlight: `record_order` refused; `confirm_order` with no result; the order recorded only after Confirm.
- Show: `runs/02_ag_ui/mixed/screenshot_confirm.png`.
- Say: the confirm panel is page code, so the generated frame cannot press it. State the limit: the history comes from the browser, so a product would keep pending confirmations on the server.

## Close

- Limits: hand-written client, not `@ag-ui/client`; local, no authentication.
