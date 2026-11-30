"""Build the static site from the saved runs.  python site/build.py

Writes site/data.js and site/shots/. Open site/index.html afterwards: no server, no key, no
network. The site replays recorded text and screenshots; it does not run any codelab.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
PARTS = {
    "01_a2ui": "A2UI", "02_ag_ui": "AG-UI", "03_mcp_apps": "MCP Apps",
    "04_json_render": "json-render", "05_openui": "OpenUI", "06_harness": "Harness",
}
MODES = {"static": "Static", "declarative": "Declarative", "open_ended": "Open-ended", "mixed": "Mixed"}


def goal(readme: Path) -> str:
    match = re.search(r"^\*\*Goal\.\*\*\s*(.+)$", readme.read_text(encoding="utf-8"), re.M)
    if not match:
        raise SystemExit(f"{readme} has no **Goal.** line")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", match[1])
    return text.replace("**", "").replace("`", "")


def codelab(part: str, mode: str) -> dict:
    runs = ROOT / "runs" / part / mode
    log = runs / "stdout.txt"
    if not log.is_file():
        raise SystemExit(f"missing saved run: {log.relative_to(ROOT)}")
    shots = sorted(p.name for p in runs.glob("*.png"))
    target = SITE / "shots" / part / mode
    target.mkdir(parents=True, exist_ok=True)
    for name in shots:
        shutil.copyfile(runs / name, target / name)
    tests = (runs / "tests.txt").read_text(encoding="utf-8")
    return {
        "id": f"{part}/{mode}",
        "part": PARTS[part],
        "mode": MODES[mode],
        "goal": goal(ROOT / part / mode / "README.md"),
        "log": log.read_text(encoding="utf-8").rstrip().split("\n"),
        "shots": shots,
        "tests": tests.rstrip(),
    }


def main() -> None:
    shutil.rmtree(SITE / "shots", ignore_errors=True)
    labs = [codelab(part, mode) for part in PARTS for mode in MODES]
    data = "window.LABS = " + json.dumps(labs, ensure_ascii=False, indent=1) + ";\n"
    (SITE / "data.js").write_text(data, encoding="utf-8", newline="\n")
    print(f"{len(labs)} codelabs, {sum(len(lab['shots']) for lab in labs)} screenshots")


if __name__ == "__main__":
    main()
