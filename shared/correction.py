"""The correction loop: validation errors are results, not crashes.

Ask the model, parse, validate. If anything fails, send the errors back as the next
user message and ask again, up to ``max_attempts``. The log shows each attempt, so
a README can show the failure and the recovery.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Attempt:
    number: int
    raw: str
    errors: list[str]


@dataclass
class Outcome:
    value: Any | None
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.value is not None


def extract_json(text: str) -> Any:
    """Parse JSON from a reply, tolerating a ```json fence or prose around the object."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def generate_validated(
    llm: Any,
    messages: list[dict[str, Any]],
    validate: Callable[[Any], list[str]],
    parse: Callable[[str], Any] = extract_json,
    max_attempts: int = 3,
) -> Outcome:
    """Run the loop. ``validate`` returns a list of errors; empty means accept."""
    history = list(messages)
    outcome = Outcome(value=None)
    for n in range(1, max_attempts + 1):
        raw = llm.complete(history).text
        try:
            value = parse(raw)
            errors = validate(value)
        except (json.JSONDecodeError, ValueError) as exc:
            value, errors = None, [f"reply is not valid JSON: {exc}"]
        outcome.attempts.append(Attempt(n, raw, errors))
        if not errors:
            outcome.value = value
            return outcome
        history.append({"role": "assistant", "content": raw})
        history.append(
            {"role": "user", "content": "Your reply was rejected. Fix these errors and reply again:\n- " + "\n- ".join(errors)}
        )
    return outcome
