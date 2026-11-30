# Recording outline · Part 05 OpenUI (about 9 minutes)

**Setup before recording:** `npm ci` done, virtual environment active (the token count calls Python), repo root. `node app.mjs` prints an address; add `?renderer=dom` for the DOM renderer. Say once that the model is scripted.

## 0:00 Opening (1 min)

- Show a program in `05_openui/declarative/scripted.mjs`: one statement per line, positional arguments, names used before they are defined.
- Say: the parser here is written from scratch for a subset of the language.

## 1:00 The parser (2 min)

- `common/lang.mjs`: `splitStatements`, `tokenize`, `parseStatement`, `resolve`.
- `common/catalog.mjs`: key order in each Zod schema is the argument order.
- `common/stream.mjs`: `complete: false` reads only finished lines.

## 3:00 Static (1 min)

- Run: `cd 05_openui/static` then `node demo.mjs`
- Highlight: `value: ... expected string, received number`, then `accepted`.
- Say: static mode is thin for a layout language.

## 4:00 Declarative (2 min)

- Run: `cd ../declarative` then `node demo.mjs`
- Highlight: `days is used but never defined`; the two lines the server wrote for `Show details`; the token table.
- Show: `screenshot_react.png` and `screenshot_dom.png`.
- Say: the token numbers are one small example, not a benchmark.

## 6:00 Open-ended (1.5 min)

- Files: `open_ended/scripted.mjs` (`artifact`), `shared/js/sandbox.mjs`.
- Run: `cd ../open_ended` then `node demo.mjs`
- Highlight: HTML inside a string literal; the recorded vote; `blocked` lines; refused action.
- Say: a half-streamed document is never drawn. Name one thing the sandbox does not stop.

## 7:30 Mixed (1.5 min)

- Files: `mixed/app.mjs` (`extraRules`, `onAction`), `common/react.mjs` (`Node`).
- Run: `cd ../mixed` then `node demo.mjs`
- Highlight: the streaming status line (card drawn, no frame yet); the appended `picked = ...` line; `frame was reloaded: false`.
- Show: `screenshot_streaming.png`.

## Close

- One test compares trees with the official parser. This is not the `@openuidev` runtime or React renderer.
