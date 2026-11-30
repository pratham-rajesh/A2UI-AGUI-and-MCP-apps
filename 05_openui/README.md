# Part 05 · OpenUI (OpenUI Lang)

OpenUI Lang is a compact, line-based UI language: `name = Component(arguments)`. A statement may use a name that has not been defined yet, so a model can write the layout first and fill it in while it streams.

| Mode | Folder | What the model writes | Tests |
|---|---|---|---|
| Static | [static](static/) | one line with one fixed component | 8 |
| Declarative | [declarative](declarative/) | a whole layout, parsed as it streams | 17 |
| Open-ended | [open_ended](open_ended/) | `root = HtmlArtifact(title, document)` | 7 |
| Mixed | [mixed](mixed/) | catalog lines plus one `HtmlArtifact` | 5 |

Shared code:

| File | Contents |
|---|---|
| [common/lang.mjs](common/lang.mjs) | splitting into statements, tokenizer, parser, reference resolver |
| [common/catalog.mjs](common/catalog.mjs) | Zod catalog; the key order is the positional argument order |
| [common/stream.mjs](common/stream.mjs) | whole and partial parsing, correction loop |
| [common/dom.mjs](common/dom.mjs) | plain-DOM renderer |
| [common/react.mjs](common/react.mjs) | React renderer |
| [common/web.mjs](common/web.mjs) | browser page, with the raw program visible |

```mermaid
flowchart LR
  M[model] -->|characters| S[split into statements]
  S --> P[tokenize and parse]
  P --> R[resolve from root]
  R -->|Zod check| T[element tree]
  T --> D[DOM or React renderer]
```

## Run it

From the repository root, once: `npm ci`, then `npx playwright install chromium`. Node 22.18 or newer. Then, in a mode folder:

```bash
node demo.mjs     # offline run; writes ../../runs/05_openui/<mode>/
node --test       # offline tests
node app.mjs      # prints a local URL; add ?renderer=dom for the DOM renderer
```

## Honest scope

- The parser and both renderers are written from scratch for a **subset** of OpenUI Lang. This is not the `@openuidev` runtime or its React renderer.
- One test compares trees with the official parser (`@openuidev/lang-core` 1.2.0, a development dependency). It covers the programs in that test only. `run_tests.py` and `capture_runs.py` set `OPENUI_TELEMETRY_DISABLED=1`; set it yourself if you run `node --test` directly.
- The subset has no state, queries, expressions or built-in functions.
- The server page is a local demo: 127.0.0.1, no authentication, one user.
- All saved runs used the scripted model.
