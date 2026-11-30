# Recording outline · Part 04 json-render (about 8 minutes)

**Setup before recording:** `npm ci` done, repo root. `node app.mjs` in a mode folder prints an address to open; type anything and press Send. Restart it to replay the script. Say once that the model is scripted.

## 0:00 Opening (1 min)

- A flat spec, `root` plus `elements`, checked against a catalog; streamed as patches; more than one renderer.
- Open `04_json_render/common/catalog.mjs`: `COMPONENTS`, `checkSpec`.
- Say: the library's `catalog.validate()` in this version does not check each component's props, so this file does.

## 1:00 Static (1.5 min)

- Files: `static/app.mjs` (`TOOLS`, `specFor`, `pick`).
- Run: `cd 04_json_render/static` then `node demo.mjs`
- Highlight: the `pie` rejection and the retry; the same card printed in the terminal.
- Say: the tool schema is generated from the Zod props.

## 2:30 Declarative (2.5 min)

- Files: `common/stream.mjs` (`readPatch`, `generateSpec`), `declarative/app.mjs` (`onAction`), `common/registry.mjs`, `common/terminal.mjs`.
- Run: `cd ../declarative` then `node demo.mjs`, then `node app.mjs` for the live page.
- Highlight: rejected then accepted attempt; snapshots drawn; `Show details` adding a table; HTTP 403.
- Say: one spec, two renderers. The prompt comes from the catalog.

## 5:00 Open-ended (1.5 min)

- Files: `open_ended/app.mjs`, `shared/js/artifact.mjs`, `shared/js/serve.mjs` (`PAGE_CSP`).
- Run: `cd ../open_ended` then `node demo.mjs`
- Highlight: the recorded vote; three `blocked` lines; `delete_everything` refused.
- Say: what `frame-src 'none'` on the host page is for, and one thing the sandbox does not stop.

## 6:30 Mixed (1.5 min)

- Files: `mixed/app.mjs` (`extraRules`, `build`, `onAction`).
- Run: `cd ../mixed` then `node demo.mjs`
- Highlight: `first paint: chunk 15 of 159`; `frame was reloaded: false`.
- Say: send catalog patches first and the page is useful early. The milliseconds come from the mock's delay, so quote chunk numbers only.

## Close

- Limits: no state, expressions or `repeat`; local, no authentication.
- Run `node --test` in one folder.
