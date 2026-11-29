# Part 02 · AG-UI

AG-UI is the event protocol between an agent and a frontend: one `RunAgentInput` request, one stream of typed events back. It says how things travel (text, tool calls, shared state, custom events). It does not say what the UI looks like.

| Mode | Folder | What carries the UI | Tests |
|---|---|---|---|
| Static | [static](static/) | `TOOL_CALL_*` choosing one of three pre-built components | 8 |
| Declarative | [declarative](declarative/) | `STATE_SNAPSHOT` and `STATE_DELTA` (JSON Patch) over a catalog spec | 8 |
| Open-ended | [open_ended](open_ended/) | a `CUSTOM` event with HTML, into a sandbox | 5 |
| Mixed | [mixed](mixed/) | state-driven catalog, one generated region, a client tool | 14 |

Shared code, 34 tests:

| File | Contents |
|---|---|
| [common/agui.py](common/agui.py) | agent loop that emits events, JSON Patch, stream-order check, action allowlist |
| [common/serve.py](common/serve.py) | FastAPI endpoint, page, helpers |
| [common/client.js](common/client.js) | hand-written browser client: stream reader, patches, catalog renderer, sandbox host |

## Run order of a stream

`RUN_STARTED` comes first and exactly one of `RUN_FINISHED` or `RUN_ERROR` comes last. A text message or tool call must be closed before `RUN_FINISHED`. `verify_stream` in `agui.py` and `Verifier` in `client.js` check this.

## Honest scope

- Events and encoding come from the official Python package `ag-ui-protocol` 1.0.0.
- The client is written by hand. It is not `@ag-ui/client`, and no codelab here was tested against it.
- `forwardedProps.uiAction` (UI clicks) and the `genux.html_artifact` event name are conventions of this repo, not part of AG-UI.
- The servers are local demos: 127.0.0.1, no authentication.
- All saved runs used the scripted model.
