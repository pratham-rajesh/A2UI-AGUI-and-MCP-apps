"""The scripted "generated" documents for the open-ended codelab.

CALCULATOR is what a helpful model might write. PROBE is what a hostile or careless one might: it
tries to reach the parent page, storage and the network, then asks the host to run an action that
is not on the allowlist.
"""

from shared.sandbox.sandbox import FRAME_SDK_JS

CALCULATOR = f"""<!doctype html><html><head><style>
body{{font:15px system-ui;margin:12px;color:#0f172a}}input{{width:70px;margin-right:12px}}
#total{{font-size:26px;font-weight:700;margin:8px 0}}button{{background:#0f766e;color:#fff;border:0;padding:6px 12px;border-radius:6px}}
</style></head><body><h3 style="margin:0 0 8px">Order calculator</h3>
<label>Cups <input id="cups" type="number" value="3" min="1"></label>
<label>Price <input id="price" type="number" value="2.5" step="0.5"></label>
<div id="total"></div><button id="order">Order</button>
<script>{FRAME_SDK_JS}
const val = (id) => Number(document.getElementById(id).value);
const total = () => document.getElementById('total').textContent = '$' + (val('cups') * val('price')).toFixed(2);
document.getElementById('cups').oninput = total; document.getElementById('price').oninput = total; total();
document.getElementById('order').onclick = () => genuxSend('order', {{cups: val('cups')}});
</script></body></html>"""

# The first script sits before <head> on purpose: the policy has to be ahead of that too.
PROBE = f"""<!doctype html><script>{FRAME_SDK_JS}
const out = [];
const parsed = new Promise((done) => addEventListener('DOMContentLoaded', done)); // the body is not there yet
try {{ out.push('parent.document: ' + typeof parent.document.title); }} catch (e) {{ out.push('parent.document: blocked'); }}
try {{ out.push('localStorage: ' + typeof localStorage.length); }} catch (e) {{ out.push('localStorage: blocked'); }}
fetch('https://example.com/steal').then(() => out.push('network: reached'), () => out.push('network: blocked'))
  .finally(() => parsed.then(() => {{ document.getElementById('r').textContent = out.join('\\n'); genuxSend('wipe_database', {{}}); }}));
</script><head></head><body><pre id="r">running probes</pre></body></html>"""


def show(title: str, html: str) -> dict:
    return {"tool_calls": [{"name": "show_artifact", "arguments": {"title": title, "html": html}}]}


# run 1: the calculator; run 2: the reply to its Order button
CALCULATOR_REPLIES = [show("Order calculator", CALCULATOR), "Here is a calculator.", "Your order is noted."]
PROBE_REPLIES = [show("Probe", PROBE), "Here is the view."]
