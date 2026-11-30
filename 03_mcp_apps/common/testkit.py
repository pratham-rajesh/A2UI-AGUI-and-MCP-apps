"""Helpers for the Part 03 tests: drive a server in memory, with no subprocess and no browser."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))

import anyio  # noqa: E402
from host import connected, ui_extension  # noqa: E402
from mcp import Client  # noqa: E402

from shared import llm  # noqa: E402


def call_tool(server: Any, name: str, arguments: dict, views: bool = True) -> Any:
    """One ``tools/call``, as a client that does or does not advertise MCP Apps."""

    async def go():
        async with Client(server, extensions=[ui_extension()] if views else None) as client:
            return await client.call_tool(name, arguments)

    return anyio.run(go)


def with_host(server: Any, replies: list, work, shows_views: bool = True) -> Any:
    """Run ``await work(host)`` against ``server``. Returns (its result, host, model)."""
    model = llm.MockLLM(replies)

    async def go():
        async with connected(server, model, "system", shows_views=shows_views) as host:
            return await work(host), host

    result, host = anyio.run(go)
    return result, host, model


def ask(server: Any, replies: list, prompt: str = "go", shows_views: bool = True) -> Any:
    """One user prompt. Returns (steps, host, model)."""

    async def work(host):
        return (await host.ask(prompt))["steps"]

    return with_host(server, replies, work, shows_views)


def of_kind(steps: list[dict], kind: str) -> list[dict]:
    return [step for step in steps if step["kind"] == kind]


def text(result: Any) -> str:
    return result.content[0].text
