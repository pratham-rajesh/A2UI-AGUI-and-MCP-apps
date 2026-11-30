"""The scripted model: for each prompt, one tool call and one closing sentence."""


def call(name: str, arguments: dict) -> dict:
    return {"name": name, "arguments": arguments}


METRIC = {"title": "Cups sold this week", "value": "142", "delta": "+8%"}
CHART = {"title": "Cups sold per day", "kind": "bar", "labels": ["Mon", "Tue", "Wed", "Thu", "Fri"], "values": [24, 31, 27, 22, 38]}
TABLE = {"columns": ["Supply", "In stock"], "rows": [["Lemons", "60"], ["Sugar (kg)", "4"], ["Cups", "210"]]}

PROMPTS = ["How many cups did we sell this week?", "Show me the days as a chart", "What supplies are left?"]

REPLIES = [
    {"tool_calls": [call("show_metric", METRIC)]},
    "142 cups this week, up 8%.",
    {"tool_calls": [call("show_chart", CHART)]},
    "Friday was the best day.",
    {"tool_calls": [call("show_table", TABLE)]},
    "Sugar is the one running low.",
]
