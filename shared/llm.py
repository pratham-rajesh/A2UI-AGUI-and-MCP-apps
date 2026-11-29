"""Model access for every codelab.

Two implementations share one small interface:

* ``MockLLM``  returns scripted replies. It never touches the network, so every
  codelab and test runs offline and deterministically. This is the default.
* ``OpenAICompatLLM`` calls any OpenAI-compatible endpoint. It is used only when
  ``LIVE=1`` and an API key are both present.

Settings come from environment variables, or from a ``KEY=VALUE`` file at
``~/.genux/env``. The key is read, never printed.

    API_KEY (or OPENAI_API_KEY)   credential, live mode only
    BASE_URL                      default https://api.openai.com/v1
    MODEL                         default gpt-4.1-mini
    LIVE                          set to 1 to allow real calls
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator

SCRIPTED_DIR = Path(__file__).parent / "scripted"
ENV_FILE = Path.home() / ".genux" / "env"


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = "call_0"


@dataclass
class Reply:
    """One model turn: some text, some tool calls, or both."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


def load_env_file(path: Path = ENV_FILE) -> dict[str, str]:
    """Read KEY=VALUE lines. Missing file gives an empty dict."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def setting(name: str, default: str | None = None) -> str | None:
    """Environment first, then the env file."""
    if name in os.environ:
        return os.environ[name]
    return load_env_file().get(name, default)


def live_enabled() -> bool:
    key = setting("API_KEY") or setting("OPENAI_API_KEY")
    return setting("LIVE") == "1" and bool(key)


def _reply_from_item(item: Any) -> Reply:
    """Accept a plain string, or a dict with ``text`` and/or ``tool_calls``."""
    if isinstance(item, Reply):
        return item
    if isinstance(item, str):
        return Reply(text=item)
    calls = [
        ToolCall(name=c["name"], arguments=c.get("arguments", {}), id=c.get("id", f"call_{i}"))
        for i, c in enumerate(item.get("tool_calls", []))
    ]
    return Reply(text=item.get("text", ""), tool_calls=calls)


class ScriptExhausted(RuntimeError):
    """The mock was asked for more turns than the script holds."""


class MockLLM:
    """Replays a fixed list of replies, one per ``complete`` call.

    ``calls`` records every request so a test can assert on what was sent.
    """

    is_live = False

    def __init__(self, replies: Iterable[Any]):
        self._replies = [_reply_from_item(r) for r in replies]
        self._next = 0
        self.calls: list[dict[str, Any]] = []

    @classmethod
    def from_file(cls, name: str) -> "MockLLM":
        """Load ``shared/scripted/<name>.json``: a JSON list of replies."""
        path = SCRIPTED_DIR / f"{name}.json"
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> Reply:
        self.calls.append({"messages": messages, "tools": tools})
        if self._next >= len(self._replies):
            raise ScriptExhausted(f"script has {len(self._replies)} replies; call {self._next + 1} has none")
        reply = self._replies[self._next]
        self._next += 1
        return reply

    def stream(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, chunk_size: int = 12
    ) -> Iterator[str]:
        """Yield the next reply's text in small chunks, like a streaming model."""
        text = self.complete(messages, tools).text
        for i in range(0, len(text), chunk_size):
            yield text[i : i + chunk_size]


class OpenAICompatLLM:
    """Real client for OpenAI-compatible endpoints. Live mode only."""

    is_live = True

    def __init__(self) -> None:
        key = setting("API_KEY") or setting("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("no API_KEY or OPENAI_API_KEY set")
        from openai import OpenAI  # imported lazily so offline runs need no network setup

        self.model = setting("MODEL", "gpt-4.1-mini")
        self._client = OpenAI(api_key=key, base_url=setting("BASE_URL", "https://api.openai.com/v1"))

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> Reply:
        kwargs: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        message = self._client.chat.completions.create(**kwargs).choices[0].message
        calls = [
            ToolCall(name=c.function.name, arguments=json.loads(c.function.arguments or "{}"), id=c.id)
            for c in (message.tool_calls or [])
        ]
        return Reply(text=message.content or "", tool_calls=calls)

    def stream(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, chunk_size: int = 12
    ) -> Iterator[str]:
        response = self._client.chat.completions.create(model=self.model, messages=messages, stream=True)
        for part in response:
            if part.choices and part.choices[0].delta.content:
                yield part.choices[0].delta.content


def get_llm(script: Iterable[Any] | str | None = None) -> MockLLM | OpenAICompatLLM:
    """Return the live client only when explicitly enabled; otherwise the mock.

    ``script`` is a list of replies or the name of a file in ``shared/scripted``.
    """
    if live_enabled():
        return OpenAICompatLLM()
    if script is None:
        raise ValueError("offline mode needs a script of replies")
    if isinstance(script, str):
        return MockLLM.from_file(script)
    return MockLLM(script)
