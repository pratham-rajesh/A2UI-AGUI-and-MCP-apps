# Walkthrough

Six technologies, each built in four modes: 24 codelabs. This file goes through them in order. Each codelab folder has its own `README.md` with more detail.

## Before you start

You need Python (tested on 3.14) and Node 22.18 or newer (tested on 26). From the repository root:

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS or Linux:      source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
npm ci
npx playwright install chromium
python run_tests.py
```

Everything runs offline with a **scripted mock model**: it replays fixed replies, whatever you type. All saved output in [runs/](runs/) was produced that way. No live model run was made.

## The four modes

| Mode | The model supplies | The app keeps | Main risk |
|---|---|---|---|
| Static | which component, and its props | the layout and all code | little: wrong props |
| Declarative | a layout built from a fixed catalog | the components and the validator | a valid layout with wrong content, or an action it should not name |
| Open-ended | HTML and script | a sandbox and one message shape | anything the sandbox does not stop |
| Mixed | catalog layout plus one generated region | both of the above, kept apart | the two parts' permissions getting mixed up |

## Four questions to ask of any generative UI

1. **Representation:** what exactly does the model write?
2. **Delivery:** how does it reach the screen?
3. **Rendering:** whose code draws it?
4. **Authorization:** when the user (or the UI itself) asks for something, who decides?

A valid spec is not permission to run an action. In every codelab with actions, the server checks the action name.

## The six technologies side by side

| Technology | Mostly answers | Form used here |
|---|---|---|
| A2UI | representation | component and data-model messages |
| AG-UI | delivery | typed events and shared state |
| MCP Apps | where UI comes from and how a host mounts it | `ui://` resources and a JSON-RPC bridge |
| json-render | representation and rendering | catalog-checked flat spec, streamed as patches |
| OpenUI Lang | representation | one statement per line, positional arguments |
| Harness | how UI joins an agent loop | `render_ui` and `render_html` tools |

## The sandbox, used by every open-ended and mixed codelab

```mermaid
flowchart LR
  H["host page<br/>frame-src 'none'"] --> F["iframe sandbox=allow-scripts<br/>CSP first, no network"]
  F -->|"{type, action, payload}"| H
  H -->|action name| S[server allowlist]
```

- No `allow-same-origin`: the frame cannot read the host's DOM, cookies or storage.
- A Content-Security-Policy is written before every byte of model markup.
- The **host page** also needs `frame-src 'none'` (in Part 03 the proxy's policy is `frame-src 'self'`). Without it the frame can navigate to another address and carry data in it, whatever its own policy says.
- It does not stop endless loops, fake-looking content, or actions sent without a click.

Rules in code: [shared/sandbox/sandbox.py](shared/sandbox/sandbox.py) and [shared/js/sandbox.mjs](shared/js/sandbox.mjs).

---

## 1. A2UI

**Concept.** A UI is a stream of messages: `createSurface`, `updateComponents` (a flat list joined by ids), `updateDataModel` (JSON Pointer paths) and `deleteSurface`. Structure and data travel separately.

```mermaid
flowchart LR
  A[agent] -->|messages| V{official schema}
  V --> S[surface: components + data] --> P[page]
  P -->|action| G{allowlist} --> A
```

**Commands** (in `01_a2ui/<mode>/`): `python demo.py`, then `python -m pytest -q`.

**Read in this order**

1. [common/a2ui.py](01_a2ui/common/a2ui.py): message builders, schema validation, surface state, HTML renderer.
2. [static/app.py](01_a2ui/static/app.py): a tool call becomes a pre-written surface.
3. [declarative/app.py](01_a2ui/declarative/app.py): a hand-written stream, then model messages with a correction loop.
4. [open_ended/app.py](01_a2ui/open_ended/app.py): the custom `HtmlArtifact` component.
5. [mixed/app.py](01_a2ui/mixed/app.py): both in one surface; the agent may answer only with data updates.

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](01_a2ui/static/) | three messages; error for `show_pie_chart` | [runs](runs/01_a2ui/static/) |
| [Declarative](01_a2ui/declarative/) | placeholders filling over three chunks; attempt 1 rejected with 3 errors; forged action rejected | [runs](runs/01_a2ui/declarative/) |
| [Open-ended](01_a2ui/open_ended/) | `blocked` three times; `wipe_database` rejected | [runs](runs/01_a2ui/open_ended/) |
| [Mixed](01_a2ui/mixed/) | a pick in the frame sets a value that the next button sends | [runs](runs/01_a2ui/mixed/) |

**Limits.** The renderer is hand-written for a subset of the Basic Catalog, not `@a2ui/lit`. `a2ui-agent-sdk` is installed but not used. Static mode is thin, because A2UI is a declarative format.

---

## 2. AG-UI

**Concept.** The protocol between agent and frontend: one `RunAgentInput` request, one stream of typed events back. It does not say what the UI looks like.

```mermaid
sequenceDiagram
  participant P as Page
  participant S as Agent
  P->>S: RunAgentInput
  S-->>P: RUN_STARTED
  S-->>P: TOOL_CALL_*, STATE_DELTA, CUSTOM, TEXT_MESSAGE_*
  S-->>P: RUN_FINISHED or RUN_ERROR
```

**Commands** (in `02_ag_ui/<mode>/`): `python demo.py`, then `python -m pytest -q`.

**Read in this order**

1. [common/agui.py](02_ag_ui/common/agui.py): the loop that emits events, JSON Patch, the order check, the action allowlist.
2. [common/serve.py](02_ag_ui/common/serve.py): the endpoint and page.
3. [common/client.js](02_ag_ui/common/client.js): the browser side.
4. Each mode's `app.py` and `scripted.py`.

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](02_ag_ui/static/) | a `pie` chart streamed, refused, never drawn | [runs](runs/02_ag_ui/static/) |
| [Declarative](02_ag_ui/declarative/) | two refused specs, six `STATE_DELTA` events, one patch per click | [runs](runs/02_ag_ui/declarative/) |
| [Open-ended](02_ag_ui/open_ended/) | a `CUSTOM` event; the probe blocked; `wipe_database` refused | [runs](runs/02_ag_ui/open_ended/) |
| [Mixed](02_ag_ui/mixed/) | `record_order` refused until the user presses Confirm | [runs](runs/02_ag_ui/mixed/) |

**Limits.** Events come from the official `ag-ui-protocol` package; the browser client is hand-written, not `@ag-ui/client`. `forwardedProps.uiAction` and `genux.html_artifact` are this repo's conventions. The server keeps nothing between runs.

---

## 3. MCP Apps

**Concept.** An MCP tool points to a `ui://` resource. The host mounts that view in a sandbox, and the view talks to the host in JSON-RPC over `postMessage`.

```mermaid
flowchart LR
  S[MCP server] <--> H[host] <--> P[host page]
  P <--> X[sandbox proxy, other origin] <--> V[view]
```

**Commands** (in `03_mcp_apps/<mode>/`): `python demo.py`, then `python -m pytest -q`. For mixed, also `python text_host.py`.

**Read in this order**

1. [static/app.py](03_mcp_apps/static/app.py): a server with `ui://` resources.
2. [common/host.py](03_mcp_apps/common/host.py): what the host decides.
3. [common/serve.py](03_mcp_apps/common/serve.py), [host.js](03_mcp_apps/common/host.js), [proxy.js](03_mcp_apps/common/proxy.js), [view_bridge.js](03_mcp_apps/common/view_bridge.js): the bridge.
4. The other modes' `app.py`, and [text_host.py](03_mcp_apps/mixed/text_host.py).

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](03_mcp_apps/static/) | `tools/call` then `resources/read`; teardown on close | [runs](runs/03_mcp_apps/static/) |
| [Declarative](03_mcp_apps/declarative/) | spec refused then accepted; refused view calls | [runs](runs/03_mcp_apps/declarative/) |
| [Open-ended](03_mcp_apps/open_ended/) | forged `tools/call` never reaches the host | [runs](runs/03_mcp_apps/open_ended/) |
| [Mixed](03_mcp_apps/mixed/) | one card replaced, frame not reloaded; text-host answer | [runs](runs/03_mcp_apps/mixed/) |

**Limits.** The server uses the official `mcp` package. The host and both sides of the bridge are hand-written and cover only what these codelabs need. They were not tested against `ext-apps` or a third-party host. The host, not the server, enforces tool visibility.

---

## 4. json-render

**Concept.** A flat spec (`root`, `elements`) against a catalog, streamed as RFC 6902 patches, drawn by more than one renderer.

```mermaid
flowchart LR
  M[model] -->|patch lines| V[check] -->|snapshots| R[React]
  V -->|final spec| T[Ink terminal]
  R -->|action| S[server]
```

**Commands** (in `04_json_render/<mode>/`): `node demo.mjs`, then `node --test`.

**Read in this order**

1. [common/catalog.mjs](04_json_render/common/catalog.mjs): Zod props, validator, drawable-part filter.
2. [common/stream.mjs](04_json_render/common/stream.mjs): patches and correction loop.
3. [common/registry.mjs](04_json_render/common/registry.mjs) and [terminal.mjs](04_json_render/common/terminal.mjs): two renderers.
4. Each mode's `app.mjs` and `scripted.mjs`.

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](04_json_render/static/) | `pie` rejected, `bar` accepted; same spec in a terminal | [runs](runs/04_json_render/static/) |
| [Declarative](04_json_render/declarative/) | invalid stream, corrected stream, button round trip, HTTP 403 | [runs](runs/04_json_render/declarative/) |
| [Open-ended](04_json_render/open_ended/) | a vote from inside the frame; probe blocked | [runs](runs/04_json_render/open_ended/) |
| [Mixed](04_json_render/mixed/) | `first paint: chunk 15 of 159`; frame not reloaded | [runs](runs/04_json_render/mixed/) |

**Limits.** In `@json-render/core` 0.23.2, `catalog.validate()` does not check each component's props, so this repo does. State, expressions and `repeat` are not used. Millisecond figures come from the mock's artificial delay.

---

## 5. OpenUI (OpenUI Lang)

**Concept.** `name = Component(arguments)`, one per line, with forward references, so the layout can arrive before its parts.

```mermaid
flowchart LR
  S[stream] --> A[statements] --> B[tokens and syntax] --> C[resolve from root] --> D[DOM or React]
```

**Commands** (in `05_openui/<mode>/`): `node demo.mjs`, then `node --test`.

**Read in this order**

1. [common/lang.mjs](05_openui/common/lang.mjs): split, tokenize, parse, resolve.
2. [common/catalog.mjs](05_openui/common/catalog.mjs): argument order comes from the Zod schema.
3. [common/stream.mjs](05_openui/common/stream.mjs): partial parsing and correction loop.
4. [common/dom.mjs](05_openui/common/dom.mjs) and [react.mjs](05_openui/common/react.mjs).
5. Each mode's `app.mjs` and `scripted.mjs`.

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](05_openui/static/) | a number rejected where a string belongs | [runs](runs/05_openui/static/) |
| [Declarative](05_openui/declarative/) | missing `days` reported; both renderers; token table | [runs](runs/05_openui/declarative/) |
| [Open-ended](05_openui/open_ended/) | a page inside a string literal; probe blocked | [runs](runs/05_openui/open_ended/) |
| [Mixed](05_openui/mixed/) | catalog drawn before the frame exists; one appended line per change | [runs](runs/05_openui/mixed/) |

The token comparison for one small dashboard was 105 tokens (OpenUI Lang), 172 (compact JSON element map) and 242 (JSON patch lines), counted with tiktoken `o200k_base`. It is one example, not a benchmark.

**Limits.** The parser and renderers are written from scratch for a subset of the language. One test compares trees with the official `@openuidev/lang-core` parser. Static mode is thin.

---

## 6. Harness integration

**Concept.** UI as a tool in a coding-agent loop. The model reads files, calls a UI tool, gets back only `ok` or errors, and receives user actions as new turns.

```mermaid
flowchart LR
  M[model] -->|tool call| H[harness] -->|result| M
  H -->|event| S[terminal or web] -->|checked action| M
```

**Commands** (in `06_harness/<mode>/`): `python demo.py`, `python -m pytest -q`, `python app.py --web`.

**Read in this order**

1. [common/harness.py](06_harness/common/harness.py): the loop, tools, action checks.
2. [common/draw.py](06_harness/common/draw.py): terminal screen.
3. [common/serve.py](06_harness/common/serve.py) and [page.js](06_harness/common/page.js): web screen.
4. Each mode's `app.py` and `scripted.py`.

**Expected output**

| Mode | Look for | Saved |
|---|---|---|
| [Static](06_harness/static/) | two cards refused, one accepted | [runs](runs/06_harness/static/) |
| [Declarative](06_harness/declarative/) | same report in terminal and web; `delete_logs` refused | [runs](runs/06_harness/declarative/) |
| [Open-ended](06_harness/open_ended/) | frame click becomes a turn; `run_command` refused | [runs](runs/06_harness/open_ended/) |
| [Mixed](06_harness/mixed/) | `inspect` redraws the card; `Clear` resets it | [runs](runs/06_harness/mixed/) |

**Limits.** A small local loop, not the TrueForge SDK. The workspace is invented sample data and the tools are read-only. The whole view is redrawn on each change.

---

## Running with a live model (optional, not done here)

Set `LIVE=1` and `API_KEY` (or `OPENAI_API_KEY`), with `BASE_URL` and `MODEL` if needed. The Python codelabs also read these from `~/.genux/env`; the JavaScript ones read environment variables only. Live calls cost money. This path has not been run, so expect to debug it. A live run of a demo writes over the files in `runs/`, and its output will differ from what is saved.

## What these codelabs are not

Local teaching demos: bound to 127.0.0.1, no authentication, one user, no rate limits. The reference course that shaped the lesson plan is credited in the [README](README.md#credit).
