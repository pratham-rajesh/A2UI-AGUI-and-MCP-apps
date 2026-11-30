# Part 01 · A2UI

A2UI describes a UI as a stream of messages: `createSurface`, `updateComponents` (a flat list joined by ids), `updateDataModel` (JSON Pointer paths) and `deleteSurface`. Structure and data travel separately. It describes the UI; it does not say how the messages are delivered.

| Mode | Folder | What the model does | Tests |
|---|---|---|---|
| Static | [static](static/) | picks one fixed component | 7 |
| Declarative | [declarative](declarative/) | writes A2UI messages against the Basic Catalog | 10 |
| Open-ended | [open_ended](open_ended/) | writes HTML for a custom `HtmlArtifact` component | 8 |
| Mixed | [mixed](mixed/) | catalog components plus one `HtmlArtifact` region | 6 |

Shared code: [common/a2ui.py](common/a2ui.py) (builders, official-schema validation, surface state, renderer) and [../shared](../shared) (catalog, sandbox, correction loop, mock model).

`schema/` holds the three official v0.9.1 JSON schemas downloaded from a2ui.org (Apache-2.0).

Honest scope: the renderer is a hand-written Python HTML renderer for a subset of the Basic Catalog, not the official `@a2ui/lit` renderer. `a2ui-agent-sdk` is installed but not used by these codelabs. All saved runs used the scripted model.
