"""The scripted model for the declarative codelab. Two replies are wrong on purpose.

Run 1: an unknown component type (fails validity), then a button naming an action the server does
not allow (passes validity, fails authorization), then a good spec, then a sentence.
Run 2, after the Refresh button: one small update, then a sentence.
"""

import copy

GOOD_SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "total", "chart", "actions"]},
        "title": {"type": "Text", "props": {"text": "Lemonade stand", "variant": "heading"}},
        "total": {"type": "MetricCard", "props": {"title": "Revenue today", "value": "$320", "delta": "+8%"}},
        "chart": {"type": "Chart", "props": {"kind": "line", "title": "Revenue per day", "labels": ["Mon", "Tue", "Wed"], "values": [210, 260, 320]}},
        "actions": {"type": "ButtonRow", "props": {"buttons": [{"label": "Refresh", "action": "refresh_sales"}]}},
    },
}

UNKNOWN_TYPE_SPEC = copy.deepcopy(GOOD_SPEC)
UNKNOWN_TYPE_SPEC["elements"]["chart"] = {"type": "Map", "props": {}}

BAD_ACTION_SPEC = copy.deepcopy(GOOD_SPEC)
BAD_ACTION_SPEC["elements"]["actions"]["props"]["buttons"].append({"label": "Clear", "action": "delete_all_orders"})

NEW_TOTAL = {"title": "Revenue today", "value": "$355", "delta": "+11%"}


def _render(spec):
    return {"tool_calls": [{"name": "render_ui", "arguments": {"spec": spec}}]}


REPLIES = [
    _render(UNKNOWN_TYPE_SPEC),
    _render(BAD_ACTION_SPEC),
    _render(GOOD_SPEC),
    "Here is today's dashboard.",
    {"tool_calls": [{"name": "update_element", "arguments": {"id": "total", "props": NEW_TOTAL}}]},
    "Refreshed the revenue figure.",
]
