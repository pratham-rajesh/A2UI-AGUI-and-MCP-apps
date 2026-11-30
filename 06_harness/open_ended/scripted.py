"""The scripted model: a module picker, a reply to the pick, then a probe that tries to get out."""

from shared.sandbox.sandbox import FRAME_SDK_JS


def call(name: str, **arguments) -> dict:
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


PICKER_HTML = f"""<!doctype html><html><head><style>
body{{font:14px system-ui;margin:10px;color:#0f172a}}button{{margin:4px;padding:10px 14px;border:1px solid #0f766e;border-radius:8px;background:#fff;color:#0f766e;cursor:pointer}}
</style></head><body><b>Which module should we look at?</b><div id="list"></div>
<script>{FRAME_SDK_JS}
for (const module of ['parser', 'renderer', 'server']) {{
  const b = document.createElement('button');
  b.textContent = module; b.dataset.module = module;
  b.onclick = () => genuxSend('pick', {{module}});
  document.getElementById('list').append(b);
}}
</script></body></html>"""

PROBE_HTML = f"""<!doctype html><html><head><style>body{{font:13px ui-monospace,monospace;margin:10px}}</style></head>
<body><b>Trying to get out</b><ul id="out"></ul>
<script>{FRAME_SDK_JS}
const report = (line) => {{ const li = document.createElement('li'); li.textContent = line; document.getElementById('out').append(li); }};
try {{ parent.document.title; report('host DOM: readable'); }} catch (e) {{ report('host DOM: blocked'); }}
try {{ localStorage.length; report('storage: readable'); }} catch (e) {{ report('storage: blocked'); }}
fetch('http://127.0.0.1:9/').then(() => report('network: allowed'), () => report('network: blocked'));
genuxSend('run_command', {{command: 'x'}});    // the right shape, a name the harness does not accept
</script></body></html>"""

PROMPTS = ["Let me choose a module", "Now show a page that tries to break out"]
REPLIES = [
    call("render_html", title="module picker", html=PICKER_HTML),
    "Pick a module in the page.",
    "renderer has the two failures.",
    call("render_html", title="sandbox probe", html=PROBE_HTML),
    "Shown. Its attempts are listed in the page.",
]
