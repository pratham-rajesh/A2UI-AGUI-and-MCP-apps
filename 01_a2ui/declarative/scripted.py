"""Scripted model replies for the declarative codelab (offline). The first reply is wrong on purpose."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import a2ui  # noqa: E402

SID = "survey"


def _jsonl(messages):
    return "\n".join(json.dumps(m) for m in messages)


_good_components = [
    {"id": "root", "component": "Card", "child": "col"},
    {"id": "col", "component": "Column", "children": ["h", "q", "go"]},
    {"id": "h", "component": "Text", "text": "Quick survey", "variant": "h2"},
    {"id": "q", "component": "TextField", "label": "What should we sell next?", "value": {"path": "/answer"}},
    {"id": "go_t", "component": "Text", "text": "Send"},
    {"id": "go", "component": "Button", "child": "go_t", "action": {"event": {"name": "submit_contact", "context": {"name": {"path": "/answer"}}}}},
]

# attempt 1: an unknown component and a Button with no action
_bad_components = [
    {"id": "root", "component": "Card", "child": "col"},
    {"id": "col", "component": "Column", "children": ["h", "q", "go"]},
    {"id": "h", "component": "Text", "text": "Quick survey", "variant": "h2"},
    {"id": "q", "component": "Dropdown", "label": "What should we sell next?"},
    {"id": "go_t", "component": "Text", "text": "Send"},
    {"id": "go", "component": "Button", "child": "go_t"},
]

REPLIES = [
    _jsonl([a2ui.create_surface(SID), a2ui.update_components(SID, _bad_components), a2ui.update_data_model(SID, "/", {"answer": ""})]),
    _jsonl([a2ui.create_surface(SID), a2ui.update_components(SID, _good_components), a2ui.update_data_model(SID, "/", {"answer": ""})]),
]
