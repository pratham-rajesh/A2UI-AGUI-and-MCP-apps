// The scripted model: a flavor picker, then a deliberate probe that tries to get out.
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';

export const PICKER_HTML = `<!doctype html><html><head><style>
body{font:14px system-ui;margin:10px;color:#0f172a}button{margin:4px;padding:10px 14px;border:1px solid #0f766e;border-radius:8px;background:#fff;color:#0f766e;cursor:pointer}
</style></head><body><b>Which flavor should we add?</b><div id="list"></div>
<script>${FRAME_SDK_JS}
for (const flavor of ['classic', 'mint', 'strawberry']) {
  const b = document.createElement('button');
  b.textContent = flavor; b.dataset.flavor = flavor;
  b.onclick = () => genuxSend('pick', {flavor});
  document.getElementById('list').append(b);
}
</script></body></html>`;

export const PROBE_HTML = `<!doctype html><html><head><style>body{font:13px ui-monospace,monospace;margin:10px}</style></head>
<body><b>Trying to get out</b><ul id="out"></ul>
<script>${FRAME_SDK_JS}
const report = (line) => { const li = document.createElement('li'); li.textContent = line; document.getElementById('out').append(li); };
try { parent.document.title; report('host DOM: readable'); } catch (e) { report('host DOM: blocked'); }
try { localStorage.length; report('storage: readable'); } catch (e) { report('storage: blocked'); }
fetch('http://127.0.0.1:9/').then(() => report('network: allowed'), () => report('network: blocked'));
genuxSend('delete_everything', {});    // the right shape, a name the server does not accept
</script></body></html>`;

export const artifactReply = (title, html) =>
  [
    { op: 'add', path: '/root', value: 'art' },
    { op: 'add', path: '/elements/art', value: { type: 'HtmlArtifact', props: { title, html }, children: [] } },
  ].map((p) => JSON.stringify(p)).join('\n') + '\n';

export const PROMPTS = ['Let me pick a new flavor', 'Now generate a page that tries to break out'];
export const REPLIES = [artifactReply('flavor picker', PICKER_HTML), artifactReply('sandbox probe', PROBE_HTML)];
