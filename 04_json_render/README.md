# Part 04 · json-render

json-render describes a UI as a flat JSON spec (`root` plus `elements`) whose component types come from a catalog. The model can stream the spec as RFC 6902 patches, one per line, and the same spec can be drawn by more than one renderer.

| Mode | Folder | What the model produces | Tests |
|---|---|---|---|
| Static | [static](static/) | one tool call naming a component and its props | 11 |
| Declarative | [declarative](declarative/) | a streamed catalog spec | 22 |
| Open-ended | [open_ended](open_ended/) | a spec with one `HtmlArtifact` element | 9 |
| Mixed | [mixed](mixed/) | catalog elements plus one `HtmlArtifact` | 6 |

Shared code:

| File | Contents |
|---|---|
| [common/catalog.mjs](common/catalog.mjs) | Zod props, the json-render catalog, the validator, the "what is drawable so far" filter |
| [common/stream.mjs](common/stream.mjs) | patch-by-patch parsing and the correction loop |
| [common/registry.mjs](common/registry.mjs) | React renderer |
| [common/terminal.mjs](common/terminal.mjs) | Ink (terminal) renderer for the same spec |
| [common/web.mjs](common/web.mjs) | browser page: reads snapshots, posts actions |
| [../shared/js](../shared/js) | local server, sandbox, `HtmlArtifact` frame, mock model, saved evidence |

```mermaid
flowchart LR
  M[model] -->|patch lines| V[server: check each line]
  V -->|valid snapshots| B[React renderer]
  V -->|final spec| T[Ink renderer]
  B -->|action name| S[server allowlist]
```

## Run it

From the repository root, once: `npm ci`, then `npx playwright install chromium`. Node 22.18 or newer. Then, in a mode folder:

```bash
node demo.mjs     # offline run; writes ../../runs/04_json_render/<mode>/
node --test       # offline tests
node app.mjs      # prints a local URL to open
```

## Honest scope

- Packages: `@json-render/core`, `react` and `ink` 0.23.2, with Zod 4.6.7 and React 19.3.1.
- In this version `catalog.validate()` rejects unknown component types but does not check each component's props. [common/catalog.mjs](common/catalog.mjs) checks them with the same Zod schemas, and a test shows the difference.
- The codelabs do not use json-render's state, expressions, `repeat`, `visible` or `watch`. The validator refuses element fields other than `type`, `props`, `children` and `on`.
- The server page is a local demo: 127.0.0.1, no authentication, one user.
- All saved runs used the scripted model.
