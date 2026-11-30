"""The scripted model: an invalid report, a corrected one, then an answer to the button."""

import copy


def call(name: str, **arguments) -> dict:
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


SPEC = {
    "root": "main",
    "elements": {
        "main": {"type": "Stack", "props": {}, "children": ["title", "failed", "chart", "buttons"]},
        "title": {"type": "Text", "props": {"text": "Test report", "variant": "heading"}},
        "failed": {"type": "MetricCard", "props": {"title": "Failed tests", "value": "2"}},
        "chart": {"type": "Chart", "props": {"kind": "bar", "title": "Passed per module", "labels": ["parser", "renderer", "server"], "values": [18, 12, 9]}},
        "buttons": {"type": "ButtonRow", "props": {"buttons": [{"label": "Show failures", "action": "show_failures"}]}},
    },
}

BAD_SPEC = copy.deepcopy(SPEC)
BAD_SPEC["elements"]["chart"]["props"]["kind"] = "pie"

DETAILED = copy.deepcopy(SPEC)
DETAILED["elements"]["main"]["children"].append("failures")
DETAILED["elements"]["failures"] = {
    "type": "Table",
    "props": {"columns": ["Module", "Test"], "rows": [["renderer", "test_empty_table"], ["renderer", "test_long_label"]]},
}

PROMPT = "Give me a report of the last test log"
REPLIES = [
    call("read_file", path="test_log.txt"),
    call("render_ui", spec=BAD_SPEC),
    call("render_ui", spec=SPEC),
    "Here is the report.",
    call("render_ui", spec=DETAILED),
    "The two failures are listed below.",
]
