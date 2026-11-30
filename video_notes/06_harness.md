# Recording outline · Part 06 Harness integration (about 8 minutes)

**Setup before recording:** virtual environment active, repo root. `python app.py --web` prints an address; press Enter in the terminal to stop. The web script replays in order, so use the prompts in `scripted.py` and restart to replay. Say once that the model is scripted.

## 0:00 Opening (1.5 min)

- UI as a tool in a coding-agent loop.
- Open `06_harness/common/harness.py`: `Harness._run` (model, tool, result), `max_turns`, `user_action`.
- Say: a local loop written for this repo, not the TrueForge SDK. Tools can only read the sample workspace.

## 1:30 Static (1 min)

- Files: `static/app.py` (`one_element`).
- Run: `cd 06_harness/static` then `python demo.py`
- Highlight: `[refused]` for two cards, then `[ok]`.
- Say: the model gets back one line, not the UI.

## 2:30 Declarative (2.5 min)

- Files: `common/harness.py` (`spec_tool`), `common/draw.py`, `common/page.js`.
- Run: `cd ../declarative` then `python demo.py`, then `python app.py --web`
- In the page: send `Give me a report of the last test log`, then press **Show failures**.
- Highlight: the `pie` refusal; the terminal and web showing the same report; `delete_logs` refused.
- Say: one list of events, two screens.

## 5:00 Open-ended (1.5 min)

- Files: `common/harness.py` (`html_tool`), `open_ended/scripted.py`.
- Run: `cd ../open_ended` then `python demo.py`
- Highlight: `ui action (frame)>`; three `blocked` lines; `refused> action 'run_command'`.
- Say: why a harness that can run commands must never take that request from generated HTML.

## 6:30 Mixed (1.5 min)

- Files: `mixed/app.py` (the two action sets).
- Run: `cd ../mixed` then `python app.py --web`
- In the page: send `Show me where the failures are`, press **inspect** on `renderer`, then **Clear**.
- Highlight: the card changing; `ui action (frame)` and `ui action (catalog)` lines.
- Say: each source has its own allowed names.

## Close

- Limits: invented test log, read-only tools, the whole view redraws, local with no authentication.
