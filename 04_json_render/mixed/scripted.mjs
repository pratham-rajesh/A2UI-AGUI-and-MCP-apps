// The scripted model: catalog patches first, the one HTML element last.
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';

export const EXPLORER = `<!doctype html><html><head><style>
body{font:14px system-ui;margin:8px;color:#0f172a}.bar{display:inline-block;background:#0f766e;height:14px;vertical-align:middle}
button{margin-left:8px;padding:3px 10px;border:1px solid #0f766e;background:#fff;color:#0f766e;border-radius:6px}div div{margin:6px 0}
</style></head><body><b>Revenue at each price</b><div id="rows"></div>
<script>${FRAME_SDK_JS}
for (const [price, cups] of [[2, 32], [2.5, 24], [3, 14]]) {
  const row = document.createElement('div');
  row.innerHTML = '$' + price + ' <span class="bar" style="width:' + price * cups * 3 + 'px"></span> $' + price * cups;
  const pick = document.createElement('button');
  pick.textContent = 'pick'; pick.dataset.price = price;
  pick.onclick = () => genuxSend('price_pick', {price});
  row.append(pick); document.getElementById('rows').append(row);
}
</script></body></html>`;

const add = (id, type, props, extra = {}) => ({ op: 'add', path: `/elements/${id}`, value: { type, props, children: [], ...extra } });

export const PATCHES = [
  { op: 'add', path: '/root', value: 'main' },
  add('main', 'Stack', {}, { children: ['title', 'picked', 'demand', 'clear', 'explorer'] }),
  add('title', 'Text', { text: 'Plan the price of a cup', variant: 'heading' }),
  add('picked', 'MetricCard', { title: 'Selected price', value: 'none yet' }),
  add('demand', 'Table', { columns: ['Price', 'Cups sold'], rows: [['$2', 32], ['$2.5', 24], ['$3', 14]] }),
  add('clear', 'Button', { label: 'Clear pick' }, { on: { press: { action: 'reset_pick' } } }),
  add('explorer', 'HtmlArtifact', { title: 'revenue explorer', html: EXPLORER }),
];

export const lines = (patches) => patches.map((p) => JSON.stringify(p)).join('\n') + '\n';

export const PROMPT = 'Help me choose a price per cup';
export const REPLIES = [lines(PATCHES)];
