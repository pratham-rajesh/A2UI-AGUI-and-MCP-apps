"""Count tokens for the same UI written three ways.  python tokens.py <file.json>

The file holds {"label": "text", ...}. Uses tiktoken's o200k_base encoding, which it downloads
once; without it, this prints SKIPPED and the reason.
"""

import json
import sys
from pathlib import Path


def main() -> None:
    texts = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    try:
        import tiktoken

        encoding = tiktoken.get_encoding("o200k_base")
    except Exception as exc:  # noqa: BLE001
        print(f"SKIPPED token count: {type(exc).__name__}")
        return
    for label, text in texts.items():
        print(f"  {label:<28} {len(encoding.encode(text)):>5} tokens {len(text):>6} characters")


if __name__ == "__main__":
    main()
