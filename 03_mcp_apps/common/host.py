"""The host side of MCP Apps, with no browser or HTTP code.

A host connects to an MCP server, offers the server's tools to its model, and mounts the
``ui://`` view a tool points to. Everything the host must *decide* is in this file, so it can be
tested without a page:

* which tools the model may see and call (``_meta.ui.visibility`` includes ``"model"``)
* which tools a view may call (visibility includes ``"app"``)
* which resources may be mounted (``ui://`` URI and the MCP Apps MIME type)
* what the model is shown: the tool result's ``content`` text, never ``structuredContent``

The server does not enforce visibility. It lists app-only tools like any other, so a host that
skips these checks exposes them.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

import anyio.to_thread
from mcp import Client
from mcp.client import advertise
from mcp.client.stdio import StdioServerParameters
from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID

UI_PROTOCOL = "2026-01-26"  # the MCP Apps revision spoken between host and view
MAX_VIEW_BYTES = 500_000
MAX_APP_ARGS_BYTES = 4_000

# The policy this host puts on every view. A resource may ask for extra domains in
# ``_meta.ui.csp``; the spec lets a host be stricter, and this one grants none.
VIEW_CSP = (
    "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; media-src 'self' data:; object-src 'none'; connect-src 'none'; "
    "frame-src 'none'; base-uri 'self'; form-action 'none'"
)

# A stdio server gets only a safe subset of the environment, so its model settings are passed on
# by name. The host never reads them: the key stays with the server that uses it.
SERVER_SETTINGS = ("LIVE", "API_KEY", "OPENAI_API_KEY", "BASE_URL", "MODEL")


class Refused(Exception):
    """The host will not do this. The message is safe to show."""


def ui_extension():
    """What a client advertises to say it can mount MCP Apps views."""
    return advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})


def server_params(script: Path) -> StdioServerParameters:
    """Launch a codelab's server as a subprocess that speaks MCP on stdin and stdout."""
    env = {name: os.environ[name] for name in SERVER_SETTINGS if name in os.environ}
    return StdioServerParameters(command=sys.executable, args=[str(script)], env=env)


def ui_meta(tool: Any) -> dict[str, Any]:
    meta = (tool.meta or {}).get("ui")
    return meta if isinstance(meta, dict) else {}


def visibility(tool: Any) -> list[str]:
    """Default is both. Anything present but malformed means neither."""
    declared = ui_meta(tool).get("visibility", ["model", "app"])
    return declared if isinstance(declared, list) else []


def result_dict(result: Any) -> dict[str, Any]:
    """A ``CallToolResult`` as the JSON a view receives."""
    return result.model_dump(by_alias=True, mode="json", exclude_none=True)


def result_text(result: Any) -> str:
    return "\n".join(block.text for block in result.content if block.type == "text")


class Host:
    """One connected MCP server plus the model that uses it.

    ``shows_views=False`` makes a text host: it never reads ``ui://`` resources.
    """

    def __init__(self, client: Any, llm: Any, system: str, shows_views: bool = True, max_turns: int = 4):
        self.client, self.llm, self.system = client, llm, system
        self.shows_views, self.max_turns = shows_views, max_turns
        self.tools: dict[str, Any] = {}
        self.log: list[str] = []  # what crossed the MCP connection, for tests and saved evidence

    async def start(self) -> None:
        self.tools = {t.name: t for t in (await self.client.list_tools()).tools}
        names = [n + ("" if "model" in visibility(t) else " (app only)") for n, t in self.tools.items()]
        self.log.append("tools/list -> " + ", ".join(names))

    def model_tools(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {"name": name, "description": t.description or "", "parameters": t.input_schema}}
            for name, t in self.tools.items()
            if "model" in visibility(t)
        ]

    async def call(self, name: str, arguments: dict[str, Any], who: str) -> Any:
        result = await self.client.call_tool(name, arguments)
        self.log.append(f"tools/call {name} [{who}] -> {'isError' if result.is_error else 'ok'}")
        return result

    async def load_view(self, uri: str) -> dict[str, Any]:
        """``resources/read`` a view and refuse anything that is not one."""
        if not uri.startswith("ui://"):
            raise Refused(f"{uri!r} is not a ui:// resource")
        contents = (await self.client.read_resource(uri)).contents
        if not contents:
            raise Refused(f"{uri} has no content")
        item = contents[0]
        if item.mime_type != APP_MIME_TYPE:
            raise Refused(f"{uri} is {item.mime_type!r}, not {APP_MIME_TYPE!r}")
        html = getattr(item, "text", None)
        if html is None:
            html = base64.b64decode(item.blob).decode("utf-8")
        if len(html.encode("utf-8")) > MAX_VIEW_BYTES:
            raise Refused(f"{uri} is larger than {MAX_VIEW_BYTES} bytes")
        self.log.append(f"resources/read {uri} -> {len(html)} characters")
        return {"uri": uri, "html": html}

    async def app_call(self, name: str, arguments: Any) -> dict[str, Any]:
        """A ``tools/call`` that came from a view."""
        tool = self.tools.get(name)
        if tool is None:
            self._refuse(f"there is no tool {name!r}")
        if "app" not in visibility(tool):
            self._refuse(f"tool {name!r} is not visible to apps")
        if not isinstance(arguments, dict):
            self._refuse("arguments must be an object")
        if len(json.dumps(arguments).encode("utf-8")) > MAX_APP_ARGS_BYTES:
            self._refuse(f"arguments are larger than {MAX_APP_ARGS_BYTES} bytes")
        return result_dict(await self.call(name, arguments, "from view"))

    def _refuse(self, why: str) -> None:
        self.log.append(f"refused view call: {why}")
        raise Refused(why)

    async def ask(self, prompt: str) -> dict[str, Any]:
        """One user prompt: let the model call tools until it answers in text.

        Returns the steps in order: ``{"kind": "call" | "view" | "text" | "error", ...}``.
        """
        steps: list[dict[str, Any]] = []
        messages: list[dict[str, Any]] = [{"role": "system", "content": self.system}, {"role": "user", "content": prompt}]
        for _turn in range(self.max_turns):
            reply = await anyio.to_thread.run_sync(self.llm.complete, messages, self.model_tools())
            if reply.text:
                steps.append({"kind": "text", "text": reply.text})
            if not reply.tool_calls:
                return {"steps": steps}
            messages.append(
                {
                    "role": "assistant",
                    "content": reply.text,
                    "tool_calls": [
                        {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                        for c in reply.tool_calls
                    ],
                }
            )
            for call in reply.tool_calls:
                answer = await self._model_call(call.name, call.arguments, steps)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": answer})
        steps.append({"kind": "error", "text": f"turn limit of {self.max_turns} reached without a final answer"})
        return {"steps": steps}

    async def _model_call(self, name: str, arguments: dict[str, Any], steps: list[dict[str, Any]]) -> str:
        """Run one tool call for the model. Returns the text the model gets back."""
        tool = self.tools.get(name)
        if tool is None or "model" not in visibility(tool):
            text = f"Error: there is no tool {name!r}"
            steps.append({"kind": "call", "name": name, "ok": False, "text": text})
            return text
        result = await self.call(name, arguments, "from model")
        text = result_text(result)
        steps.append({"kind": "call", "name": name, "ok": not result.is_error, "text": text})
        uri = ui_meta(tool).get("resourceUri")
        if self.shows_views and uri and not result.is_error:
            try:
                view = await self.load_view(uri)
            except Refused as exc:
                steps.append({"kind": "error", "text": str(exc)})
            else:
                steps.append({"kind": "view", "tool": name, "arguments": arguments, "result": result_dict(result), **view})
        return text


@asynccontextmanager
async def connected(server: Any, llm: Any, system: str, shows_views: bool = True) -> AsyncIterator[Host]:
    """Connect to ``server`` and yield a ready host. Only a view-capable host advertises the extension."""
    extensions = [ui_extension()] if shows_views else None
    async with Client(server, extensions=extensions) as client:
        host = Host(client, llm, system, shows_views=shows_views)
        await host.start()
        yield host
