# AG-UI · Static mode

**Goal.** Three components already exist in the page. The model picks one and fills its props. AG-UI carries the pick as tool-call events.

```mermaid
sequenceDiagram
  participant P as Page
  participant S as POST /agent
  participant M as Model (scripted)
  P->>S: RunAgentInput (messages)
  S-->>P: RUN_STARTED
  S->>M: messages + 3 tools
  M-->>S: show_metric(...), show_chart(...)
  S-->>P: TOOL_CALL_START / ARGS / END
  Note over S: validate props against the catalog
  S-->>P: TOOL_CALL_RESULT ok, or Error
  Note over P: draw only on ok
  S->>M: results (the model fixes errors)
  S-->>P: TEXT_MESSAGE_*, RUN_FINISHED
```

## Four questions

| Question | Answer |
|---|---|
| Representation | A tool name plus props. `show_metric`, `show_chart`, `show_table` map to `MetricCard`, `Chart`, `Table`. |
| Delivery | One `POST /agent` request, one server-sent-event stream of AG-UI events. No shared state. |
| Rendering | Fixed page code, chosen by tool name. Every model string goes in with `textContent`. |
| Authorization | There are no UI actions here. The only tools are the three registered ones; any other name gets an `Error` result. |

## Run it

```bash
python demo.py            # offline; writes ../../runs/02_ag_ui/static/
python -m pytest -q       # 8 offline tests (2 need the browser)
```

The demo starts a server on a free local port, drives the page with a headless browser, and stops the server.

Saved output (`runs/02_ag_ui/static/events.txt`), middle part:

```text
TOOL_CALL_START      show_chart
TOOL_CALL_ARGS       x2: {"kind":"pie","labels":["Mon","Tue","Wed"],"values":[20,35,28]}
TOOL_CALL_END
TOOL_CALL_RESULT     Error: elements.x.props.kind: 'pie' is not one of ['bar', 'line']
```

The scripted model's next reply sends a bar chart, which gets `ok`. Screenshot: `screenshot.png`.

## Read the code in this order

1. `app.py` `STATIC_TOOLS` and `make_tool`: tool to component, and the validation.
2. `scripted.py`: the wrong call and the correction.
3. `../common/agui.py` `run_agent`: how a model reply becomes events.
4. `../common/client.js` `apply` and `onToolResult`: how the page assembles arguments and draws.

## What to point at on camera

- The wire panel: `TOOL_CALL_ARGS` arrives in pieces; the page cannot draw until the call is complete and accepted.
- The pie chart that was streamed, refused, and never drawn.
- The tool schemas are the catalog schemas, so the prompt and the validator cannot drift apart.

## Limits

- The mock model returns each tool call whole, and the server cuts it into pieces to show the event shape. A live model client here is not token-streaming either (`shared/llm.py` `complete`).
- The client is hand-written to show the wire. It is not `@ag-ui/client`.
- AG-UI is a transport. In static mode it adds little beyond a single JSON reply; its value shows up with state and client tools.
