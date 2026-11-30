"""The sandbox every open-ended and mixed codelab reuses.

Model-written HTML never enters the host page. It goes in an iframe with:

1. ``sandbox="allow-scripts"`` and nothing else: no ``allow-same-origin``, so the
   frame gets an opaque origin and cannot read the host's cookies, storage or DOM;
   no forms, popups, top navigation or downloads.
2. A Content-Security-Policy ``<meta>`` injected as the very first thing in the document,
   so generated markup cannot place anything before it (see ``inject_csp``): no network (``default-src
   'none'``), inline script and style only, images from ``data:`` only.
3. ``frame-src 'none'`` on the **host** page (``HOST_PAGE_CSP``). Nothing inside the frame can
   stop the frame from navigating itself, for example ``location = 'https://x/?data'``, which
   would carry data out despite item 2. Only the embedding page's policy can refuse that.
4. One message shape out. The frame reports user actions with
   ``parent.postMessage({"type": "genux:event", "action": <str>, "payload": <object>}, "*")``.
   The host validates the shape and the action name, and ignores everything else.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'"
# The policy for a page that embeds a generated frame. A page that also talks to its own server
# adds "connect-src 'self'". The srcdoc frame inherits this and then tightens it with CSP above.
HOST_PAGE_CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
    "frame-src 'none'; base-uri 'none'; form-action 'none'"
)
IFRAME_SANDBOX = "allow-scripts"
MESSAGE_TYPE = "genux:event"
MAX_PAYLOAD_BYTES = 2000

# What the sandbox does NOT protect against. Shown in every open-ended README.
LIMITATIONS = [
    "CPU and memory: an infinite loop in the frame can freeze the tab. Nothing here limits it.",
    "Visual deception: the frame can draw a fake login box or a misleading number inside its own rectangle.",
    "Clickjacking and layout abuse inside the frame's box; the host must size and label it.",
    "Anything the host chooses to do with a valid message. The host must check the action name itself.",
    "Side channels and browser bugs. 'allow-scripts' without 'allow-same-origin' lowers risk; it is not a proof.",
    "Content that is wrong, rude or misleading. A sandbox restricts capability, not truthfulness.",
]


_LEADING_DOCTYPE = re.compile(r"^\s*<!doctype[^>]*>", re.I)


def inject_csp(document: str) -> str:
    """Put the CSP meta before every byte the model wrote.

    A policy applies only to what the parser sees after it. Inserting the meta "inside <head>"
    is not enough: ``<script>...</script><head>`` runs the script first, outside the policy.
    So the output always starts ``<!doctype html><meta CSP>`` and then the model's markup. A
    doctype the model wrote is dropped, because it would otherwise sit ahead of the policy.
    """
    meta = f'<meta http-equiv="Content-Security-Policy" content="{html.escape(CSP, quote=True)}">'
    return "<!doctype html>" + meta + _LEADING_DOCTYPE.sub("", document, count=1)


def sandbox_iframe(document: str, title: str = "generated view", height: int = 260) -> str:
    """Return the iframe element for ``document``. The page it goes in must apply ``HOST_PAGE_CSP``."""
    srcdoc = html.escape(inject_csp(document), quote=True)
    return (
        f'<iframe class="genux-sandbox" title="{html.escape(title, quote=True)}" '
        f'sandbox="{IFRAME_SANDBOX}" referrerpolicy="no-referrer" '
        f'style="width:100%;height:{int(height)}px;border:1px solid #cbd5e1;border-radius:8px;background:#fff" '
        f'srcdoc="{srcdoc}"></iframe>'
    )


def validate_event(message: Any, allowed_actions: set[str]) -> tuple[bool, str]:
    """The single message shape. Returns (ok, reason)."""
    if not isinstance(message, dict):
        return False, "message must be an object"
    if set(message) - {"type", "action", "payload"}:
        return False, "unexpected keys: " + ", ".join(sorted(set(message) - {"type", "action", "payload"}))
    if message.get("type") != MESSAGE_TYPE:
        return False, f"type must be {MESSAGE_TYPE!r}"
    action = message.get("action")
    if not isinstance(action, str):
        return False, "action must be a string"
    if action not in allowed_actions:
        return False, f"action {action!r} is not allowed"
    payload = message.get("payload", {})
    if not isinstance(payload, dict):
        return False, "payload must be an object"
    if len(json.dumps(payload)) > MAX_PAYLOAD_BYTES:
        return False, f"payload larger than {MAX_PAYLOAD_BYTES} bytes"
    return True, "ok"


# Host-side listener, for pages that embed sandbox_iframe(). The host must also
# compare event.source with the iframe's contentWindow before trusting a message.
HOST_LISTENER_JS = """
window.addEventListener('message', (event) => {
  const frames = [...document.querySelectorAll('iframe.genux-sandbox')];
  if (!frames.some((f) => f.contentWindow === event.source)) return;   // only our frames
  const m = event.data;
  if (!m || m.type !== 'genux:event' || typeof m.action !== 'string') return;
  if (Object.keys(m).some((k) => !['type', 'action', 'payload'].includes(k))) return;
  window.genuxEvents = (window.genuxEvents || []).concat([m]);          // host would POST this to the server
  document.dispatchEvent(new CustomEvent('genux-action', { detail: m }));
});
"""

# Snippet generated documents can use to talk to the host.
FRAME_SDK_JS = "function genuxSend(action, payload) { parent.postMessage({type:'genux:event', action: action, payload: payload || {}}, '*'); }"
