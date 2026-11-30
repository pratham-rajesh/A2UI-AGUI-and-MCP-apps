"""The scripted model: an invalid spec first, a corrected one after reading the error."""

import copy


def call(name: str, arguments: dict) -> dict:
    return {"name": name, "arguments": arguments}


SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "sales", "week", "buttons"]},
        "title": {"type": "Text", "props": {"text": "Lemonade this week", "variant": "heading"}},
        "sales": {"type": "MetricCard", "props": {"title": "Cups sold", "value": "142", "delta": "+8%"}},
        "week": {"type": "Chart", "props": {"kind": "line", "labels": ["Mon", "Tue", "Wed", "Thu", "Fri"], "values": [24, 31, 27, 22, 38]}},
        "buttons": {"type": "ButtonRow", "props": {"buttons": [
            {"label": "Show details", "action": "show_details"},
            {"label": "Hide details", "action": "hide_details"},
        ]}},
    },
}

BAD_SPEC = copy.deepcopy(SPEC)
BAD_SPEC["elements"]["sales"]["props"] = {"title": "Cups sold"}  # forgot the value

PROMPT = "Show me this week's lemonade dashboard"

REPLIES = [
    {"tool_calls": [call("render_dashboard", {"spec": BAD_SPEC})]},
    {"tool_calls": [call("render_dashboard", {"spec": SPEC})]},
    "Here is this week's dashboard.",
]
