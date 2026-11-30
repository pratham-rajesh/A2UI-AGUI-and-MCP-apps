# Assignment 4 – Generative UX (GenUX)

## GitHub Repository
[GitHub Repository Link](https://github.com/pratham-rajesh/A2UI-AGUI-and-MCP-apps)

Six generative-UI technologies, each built in four modes (static, declarative, open-ended, mixed): 24 codelabs. Each one runs offline with a scripted mock model and has tests and saved run output.

- [Step-by-step walkthrough](WALKTHROUGH.md)
- [Saved run output](runs/): logs and screenshots from real executions with the scripted model

## 1. A2UI
- [Static UX](01_a2ui/static/)
- [Declarative UX](01_a2ui/declarative/)
- [Open-Ended UX](01_a2ui/open_ended/)
- [Mixed Mode UX](01_a2ui/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## 2. AG-UI
- [Static UX](02_ag_ui/static/)
- [Declarative UX](02_ag_ui/declarative/)
- [Open-Ended UX](02_ag_ui/open_ended/)
- [Mixed Mode UX](02_ag_ui/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## 3. MCP Apps
- [Static UX](03_mcp_apps/static/)
- [Declarative UX](03_mcp_apps/declarative/)
- [Open-Ended UX](03_mcp_apps/open_ended/)
- [Mixed Mode UX](03_mcp_apps/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## 4. JSON Render
- [Static UX](04_json_render/static/)
- [Declarative UX](04_json_render/declarative/)
- [Open-Ended UX](04_json_render/open_ended/)
- [Mixed Mode UX](04_json_render/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## 5. OpenUI
- [Static UX](05_openui/static/)
- [Declarative UX](05_openui/declarative/)
- [Open-Ended UX](05_openui/open_ended/)
- [Mixed Mode UX](05_openui/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## 6. Harness Integration
- [Static UX](06_harness/static/)
- [Declarative UX](06_harness/declarative/)
- [Open-Ended UX](06_harness/open_ended/)
- [Mixed Mode UX](06_harness/mixed/)
- YouTube Code Walkthrough: **TODO** (add link)

## Final Submission
- Live Website: **TODO** (add link)
- [GitHub Repository](https://github.com/pratham-rajesh/A2UI-AGUI-and-MCP-apps)
- YouTube Playlist: **TODO** (add link)

## Install and run

**Prerequisites:** Python (tested on 3.14), Node 22.18 or newer (tested on 26), and Git. No API key is needed.

```bash
git clone https://github.com/pratham-rajesh/A2UI-AGUI-and-MCP-apps.git
cd A2UI-AGUI-and-MCP-apps
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS or Linux:      source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
npm ci
npx playwright install chromium
```

```bash
python run_tests.py                 # all tests: passed, failed and skipped counted separately
python run_tests.py 04_json_render  # one part
python capture_runs.py 01_a2ui      # re-run demos and overwrite that part's saved output
```

One codelab, from its folder:

| Parts | Demo | Tests |
|---|---|---|
| 01, 02, 03, 06 (Python) | `python demo.py` | `python -m pytest -q` |
| 04, 05 (JavaScript) | `node demo.mjs` | `node --test` |

Browser tests are skipped, and reported as skips, if Chromium is not installed.

**Live models are optional and were not run.** Setting `LIVE=1` with an API key switches to an OpenAI-compatible endpoint and costs money. See the [walkthrough](WALKTHROUGH.md#running-with-a-live-model-optional-not-done-here). Never commit a key.

These are local teaching demos: 127.0.0.1, no authentication, one user.

**Static site.** [site/](site/) replays the 24 recorded runs with no server and no key. Open `site/index.html`, and run `python site/build.py` to rebuild it after re-capturing.

## Credit

The lesson structure and ideas follow the [genui theme of dlmastery/simple-coding-harness](https://github.com/dlmastery/simple-coding-harness/tree/main/genui) (MIT). Its lesson folders are not included here. Part 06 uses a small local loop where the reference uses a hosted SDK.

[LICENSE](LICENSE) (MIT) and [NOTICE](NOTICE) (third-party material).
