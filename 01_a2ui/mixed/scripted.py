"""Scripted agent replies for the mixed codelab. Each is the model's answer to one user action."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import a2ui  # noqa: E402

SID = "stand"

# answers an iframe action (price_pick) wrongly: it tries to replace the component tree
BAD_PICK = json.dumps([a2ui.update_components(SID, [{"id": "root", "component": "Text", "text": "hijacked"}])])
GOOD_PICK = json.dumps([a2ui.update_data_model(SID, "/order/price", 3.0), a2ui.update_data_model(SID, "/status", "Price set to $3.00.")])
ORDER_DONE = json.dumps([a2ui.update_data_model(SID, "/status", "Order sent to the stand.")])

REPLIES = [BAD_PICK, GOOD_PICK, ORDER_DONE]
