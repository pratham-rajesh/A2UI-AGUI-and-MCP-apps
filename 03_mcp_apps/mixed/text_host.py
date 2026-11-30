"""python text_host.py  ->  the same server, driven by a host that cannot show views.

It does not advertise ``io.modelcontextprotocol/ui``, so it never reads a ``ui://`` resource and
the server answers in complete text. Same stdio transport, same tool, no HTML anywhere.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import anyio  # noqa: E402
import app  # noqa: E402
import scripted  # noqa: E402
from host import connected, server_params  # noqa: E402

from shared import llm  # noqa: E402


async def run(model, server) -> tuple[list[dict], list[str]]:
    async with connected(server, model, app.SYSTEM, shows_views=False) as host:
        result = await host.ask(scripted.PROMPT)
        return result["steps"], host.log


def main() -> None:
    steps, log = anyio.run(run, llm.get_llm(scripted.TEXT_REPLIES), server_params(Path(app.__file__)))
    print(f"you> {scripted.PROMPT}")
    for step in steps:
        if step["kind"] == "call":
            print(f"[{step['name']}]")
            print("\n".join("  " + line for line in step["text"].splitlines()))
        else:
            print(f"assistant> {step.get('text', step['kind'])}")
    print("MCP connection:")
    print("\n".join("  " + line for line in log))


if __name__ == "__main__":
    main()
