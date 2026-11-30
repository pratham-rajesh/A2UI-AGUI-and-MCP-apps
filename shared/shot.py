"""Headless browser helpers (Playwright) used for run evidence and interaction checks.

If Playwright or its browser is missing, ``open_page`` yields None and the caller
records a skip. Nothing here pretends a screenshot was taken.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def open_page(html_text: str | None = None, url: str | None = None, width: int = 820, height: int = 640) -> Iterator[object | None]:
    """Yield a Playwright page showing ``html_text`` (or ``url``), or None if no browser is available."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        yield None
        return
    try:
        pw = sync_playwright().start()
        browser = pw.chromium.launch()
    except Exception:
        yield None
        return
    try:
        page = browser.new_page(viewport={"width": width, "height": height})
        if url:
            page.goto(url)
        else:
            page.set_content(html_text or "")
        yield page
    finally:
        browser.close()
        pw.stop()


def wait_until(page: object, expression: str, timeout: float = 30) -> None:
    """Poll ``expression`` from outside the page until it is true.

    Playwright's ``wait_for_function`` evaluates the string inside the page, which a page CSP without
    'unsafe-eval' refuses. Each ``evaluate`` call is a debugger evaluation, so the page keeps the
    same policy under test as in real use.
    """
    deadline = time.monotonic() + timeout
    while not page.evaluate(expression):  # type: ignore[attr-defined]
        if time.monotonic() > deadline:
            raise TimeoutError(f"page never satisfied: {expression}")
        page.wait_for_timeout(50)  # type: ignore[attr-defined]


def snap(page: object | None, out_png: Path) -> bool:
    """Full-page screenshot of an open page. False if there is no page."""
    if page is None:
        return False
    out_png.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out_png), full_page=True)  # type: ignore[attr-defined]
    return True


def screenshot(html_text: str, out_png: Path, width: int = 820, height: int = 640) -> bool:
    with open_page(html_text, width=width, height=height) as page:
        return snap(page, out_png)


def browser_available() -> bool:
    with open_page("<p>x</p>") as page:
        return page is not None
