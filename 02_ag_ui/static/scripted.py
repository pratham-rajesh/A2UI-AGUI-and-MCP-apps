"""The scripted model for the static codelab: three replies, one wrong on purpose.

Reply 1 asks for a metric (fine) and a "pie" chart (not in the catalog). The server answers that call
with an Error result. Reply 2 is the correction. Reply 3 is the closing sentence.
"""

METRIC = {"title": "Cups sold", "value": "128", "delta": "+12%"}
BAD_CHART = {"kind": "pie", "labels": ["Mon", "Tue", "Wed"], "values": [20, 35, 28]}
CHART = {"kind": "bar", "title": "Cups per day", "labels": ["Mon", "Tue", "Wed", "Thu"], "values": [20, 35, 28, 45]}
TABLE = {"columns": ["Flavour", "Cups"], "rows": [["Classic", 70], ["Pink", 38], ["Mint", 20]]}

REPLIES = [
    {"text": "Pulling the numbers.", "tool_calls": [
        {"name": "show_metric", "arguments": METRIC},
        {"name": "show_chart", "arguments": BAD_CHART}]},
    {"tool_calls": [
        {"name": "show_chart", "arguments": CHART},
        {"name": "show_table", "arguments": TABLE}]},
    "Sales are up 12% this week, and Classic leads.",
]
