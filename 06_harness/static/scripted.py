"""The scripted model: read the log, try two cards (refused), then send one."""


def call(name: str, **arguments) -> dict:
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


def card(value: str) -> dict:
    return {"type": "MetricCard", "props": {"title": "Failed tests", "value": value}}


SPEC = {"root": "failed", "elements": {"failed": card("2")}}
TWO_CARDS = {"root": "failed", "elements": {"failed": card("2"), "extra": card("39")}}

PROMPT = "How many tests failed?"
REPLIES = [
    call("read_file", path="test_log.txt"),
    call("render_ui", spec=TWO_CARDS),
    call("render_ui", spec=SPEC),
    "Two tests failed, both in the renderer.",
]
