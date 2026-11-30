// A small local server for the JavaScript codelabs. 127.0.0.1 only, no authentication, one user.
//
// A codelab supplies two functions:
//   generate(prompt, emit)          -> resolves to the final spec; emit sends snapshots, source and log lines
// plus entry, the browser module to bundle.
//   onAction(source, name, payload, spec) -> { spec?, patches?, message? } or { error }

import * as esbuild from 'esbuild';
import { createServer } from 'node:http';

const MAX_BODY = 20_000;

// frame-src 'none' also stops a sandboxed frame from navigating itself to another address.
// (The generated frame is an srcdoc document, which this directive does not block.)
export const PAGE_CSP = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-src 'none'; base-uri 'none'; form-action 'none'";

const CSS = `body{font:15px system-ui,sans-serif;background:#f1f5f9;color:#0f172a;margin:0}.page{max-width:760px;margin:0 auto;padding:20px}
.stack{display:flex;flex-direction:column;gap:12px}.heading{margin:4px 0}.caption{color:#64748b;font-size:13px}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:12px}.metric .value{font-size:30px;font-weight:700}.metric .title{color:#64748b;font-size:13px}.delta{color:#15803d}.delta.neg{color:#b91c1c}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:6px;border-bottom:1px solid #e2e8f0}
button{background:#0f766e;color:#fff;border:0;border-radius:8px;padding:8px 14px;cursor:pointer}.badge{display:inline-block;background:#e0f2fe;color:#075985;border-radius:99px;font-size:12px;padding:2px 8px;margin-bottom:8px}
#view{margin:12px 0}#composer{display:flex;gap:8px}#composer input{flex:1;padding:8px;border:1px solid #cbd5e1;border-radius:8px}
#status{font:13px ui-monospace,monospace;margin:8px 0}#status[data-status=error]{color:#b91c1c}#status[data-status=finished]{color:#15803d}#note{color:#475569;font-size:13px;margin:6px 0}
#source{background:#f8fafc;border:1px solid #e2e8f0;font:11px/1.45 ui-monospace,monospace;padding:8px;border-radius:8px;white-space:pre-wrap;word-break:break-all;max-height:200px;overflow:auto}
#log{background:#0f172a;color:#cbd5e1;font:11px/1.45 ui-monospace,monospace;padding:8px;border-radius:8px;white-space:pre-wrap;word-break:break-all}`;

const bundles = new Map();
export async function browserBundle(entry) {
  if (!bundles.has(entry)) bundles.set(entry, esbuild.build({
    entryPoints: [entry], bundle: true, write: false, format: 'iife', minify: true,
    define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'silent',
  }).then((result) => result.outputFiles[0].text));
  return bundles.get(entry);
}

const escapeHtml = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

function page(lab) {
  const config = JSON.stringify({ title: lab.title, note: lab.note, actions: lab.actions ?? [] }).replaceAll('<', '\\u003c');
  return `<!doctype html><html><head><meta charset=utf-8><title>${escapeHtml(lab.title)}</title><style>${CSS}</style></head>` +
    `<body><div id="app"></div><script>window.JR=${config};</script><script src="/app.js"></script></body></html>`;
}

const send = (res, status, type, body, headers = {}) => {
  res.writeHead(status, { 'content-type': type, ...headers });
  res.end(body);
};
const json = (res, status, value) => send(res, status, 'application/json', JSON.stringify(value));

// Requiring a JSON content type means another web page cannot post here without a CORS
// preflight, which this server never approves.
async function readBody(req, res) {
  if ((req.headers['content-type'] ?? '').split(';')[0].trim() !== 'application/json') return void json(res, 415, { error: 'content-type must be application/json' });
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > MAX_BODY) return void json(res, 413, { error: 'request body too large' });
  }
  try {
    const value = JSON.parse(raw);
    if (value && typeof value === 'object' && !Array.isArray(value)) return value;
  } catch { /* reported below */ }
  return void json(res, 422, { error: 'body must be a JSON object' });
}

export function createApp(lab) {
  const state = { spec: null, log: [] };
  const server = createServer(async (req, res) => {
    try {
      const path = req.url.split('?')[0];
      if (req.method === 'GET' && path === '/') return send(res, 200, 'text/html; charset=utf-8', page(lab), { 'content-security-policy': PAGE_CSP });
      if (req.method === 'GET' && req.url === '/app.js') return send(res, 200, 'text/javascript; charset=utf-8', await browserBundle(lab.entry));
      if (req.method !== 'POST' || !['/ask', '/action'].includes(req.url)) return json(res, 404, { error: 'not found' });
      const body = await readBody(req, res);
      if (!body) return;
      if (req.url === '/ask') return await ask(body, res);
      return await action(body, res);
    } catch (err) {
      if (!res.headersSent) json(res, 502, { error: `${err.name}: ${err.message}` });
      else res.end();
    }
  });

  async function ask(body, res) {
    if (typeof body.prompt !== 'string') return json(res, 422, { error: 'prompt must be a string' });
    res.writeHead(200, { 'content-type': 'application/x-ndjson' });
    const line = (message) => res.write(JSON.stringify(message) + '\n');
    state.spec = null;
    try {
      const spec = await lab.generate(body.prompt, {
        spec: (part) => line({ kind: 'spec', spec: part }),
        source: (text) => line({ kind: 'source', text }),
        log: (text) => { state.log.push(text); line({ kind: 'log', text }); },
      });
      if (!spec) line({ kind: 'error', text: 'the model did not produce a valid spec' });
      else { state.spec = spec; line({ kind: 'spec', spec }); }
    } catch (err) {
      line({ kind: 'error', text: `${err.name}: ${err.message}` });
    }
    res.end();
  }

  async function action(body, res) {
    const { source, name, payload = {} } = body;
    const refuse = (why) => { state.log.push(`refused ${source} action ${name}: ${why}`); json(res, 403, { error: why }); };
    if (!['catalog', 'frame'].includes(source) || typeof name !== 'string') return json(res, 422, { error: 'need source and name' });
    if (!state.spec) return refuse('there is no UI yet');
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return refuse('payload must be an object');
    const result = await (lab.onAction?.(source, name, payload, state.spec) ?? { error: 'this codelab accepts no actions' });
    if (result.error) return refuse(result.error);
    if (result.spec) state.spec = result.spec;
    state.log.push(`accepted ${source} action ${name}`);
    return json(res, 200, result);
  }

  return { server, state, entry: lab.entry };
}

export async function listen(app) {
  await browserBundle(app.entry);
  await new Promise((resolve) => app.server.listen(0, '127.0.0.1', resolve));
  return {
    url: `http://127.0.0.1:${app.server.address().port}/`,
    close: () => new Promise((resolve) => { app.server.closeAllConnections(); app.server.close(resolve); }),
  };
}

// Send a prompt in the page and wait for the stream to finish.
export async function ask(page, prompt) {
  await page.fill('#prompt', prompt);
  await page.click('#send');
  await page.waitForFunction(() => ['finished', 'error'].includes(document.getElementById('status').dataset.status));
}
