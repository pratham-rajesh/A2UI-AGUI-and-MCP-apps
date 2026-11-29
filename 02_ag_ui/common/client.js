// Hand-written AG-UI client, shared by the four codelabs. No libraries: the point is to see the wire.
//
// It does five jobs, in this order of the file:
//   1. read the event stream      (readEvents)
//   2. check event order          (Verifier)          -- same rules as verify_stream() in agui.py
//   3. keep state with JSON Patch (applyPatch)        -- same rules as apply_patch() in agui.py
//   4. draw the catalog           (renderElement)     -- every model string goes in with textContent
//   5. host the sandbox           (sandboxFrame, host listener)
// Everything the model controls is data. Nothing from the stream is ever assigned to innerHTML.
(() => {
  'use strict';
  const SB = window.GENUX_SANDBOX;
  const cfg = window.GENUX_CONFIG;
  const $ = (id) => document.getElementById(id);
  const clone = (v) => JSON.parse(JSON.stringify(v));
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) el.setAttribute(k, String(v));
    for (const kid of kids.flat()) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return el;
  }

  // ---------------------------------------------------------------- 1. read the stream
  function parseBlock(block) {
    const data = block.split('\n').filter((l) => l.startsWith('data:')).map((l) => l.slice(5).replace(/^ /, '')).join('\n');
    return data ? JSON.parse(data) : null; // comment lines (": keepalive") and empty blocks give null
  }
  async function* readEvents(res) {
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf = (buf + dec.decode(value, { stream: true })).replace(/\r\n/g, '\n');
      let i;
      while ((i = buf.indexOf('\n\n')) !== -1) {
        const ev = parseBlock(buf.slice(0, i));
        buf = buf.slice(i + 2);
        if (ev) yield ev;
      }
    }
    if (buf.trim()) { const ev = parseBlock(buf); if (ev) yield ev; }
  }

  // ---------------------------------------------------------------- 2. check event order
  class Verifier {
    constructor() { this.first = true; this.text = new Set(); this.tools = new Set(); this.seenText = new Set(); this.seenTools = new Set(); this.done = false; }
    step(e) {
      const t = e.type;
      if (this.first && t !== 'RUN_STARTED') return 'first event must be RUN_STARTED, got ' + t;
      this.first = false;
      if (this.done) return t + ' after the terminal event';
      if (t === 'TEXT_MESSAGE_START') { if (this.seenText.has(e.messageId)) return 'message id reused'; this.seenText.add(e.messageId); this.text.add(e.messageId); }
      else if (t === 'TEXT_MESSAGE_CONTENT' || t === 'TEXT_MESSAGE_END') { if (!this.text.has(e.messageId)) return t + ' for a message that is not open'; if (t === 'TEXT_MESSAGE_END') this.text.delete(e.messageId); }
      else if (t === 'TOOL_CALL_START') { if (this.text.size) return 'TOOL_CALL_START inside an open text message'; if (this.seenTools.has(e.toolCallId)) return 'tool call id reused'; this.seenTools.add(e.toolCallId); this.tools.add(e.toolCallId); }
      else if (t === 'TOOL_CALL_ARGS' || t === 'TOOL_CALL_END') { if (!this.tools.has(e.toolCallId)) return t + ' for a tool call that is not open'; if (t === 'TOOL_CALL_END') this.tools.delete(e.toolCallId); }
      else if (t === 'RUN_FINISHED') { this.done = true; if (this.text.size || this.tools.size) return 'RUN_FINISHED while a text message or tool call is open'; }
      else if (t === 'RUN_ERROR') this.done = true;
      return null;
    }
  }

  // ---------------------------------------------------------------- 3. JSON Patch (add, replace, remove)
  const FORBIDDEN = new Set(['__proto__', 'constructor', 'prototype']);
  function split(path) {
    if (path === '') return [];
    if (path[0] !== '/') throw new Error('path must be empty or start with /');
    const parts = path.slice(1).split('/').map((p) => p.replace(/~1/g, '/').replace(/~0/g, '~'));
    if (parts.some((p) => FORBIDDEN.has(p))) throw new Error('forbidden key in path ' + path);
    return parts;
  }
  function index(arr, key, allowEnd) {
    if (key === '-' && allowEnd) return arr.length;
    if (!/^(0|[1-9][0-9]*)$/.test(key)) throw new Error(key + ' is not an array index');
    const i = Number(key);
    if (i > arr.length || (i === arr.length && !allowEnd)) throw new Error('index out of range: ' + i);
    return i;
  }
  function applyPatch(doc, ops) {
    let out = clone(doc);
    for (const op of ops) {
      if (!['add', 'replace', 'remove'].includes(op.op) || typeof op.path !== 'string') throw new Error('unsupported patch op');
      if (op.op !== 'remove' && !has(op, 'value')) throw new Error(op.op + ' needs a value');
      const parts = split(op.path);
      if (!parts.length) { if (op.op === 'remove') throw new Error('cannot remove root'); out = clone(op.value); continue; }
      let parent = out;
      for (const key of parts.slice(0, -1)) {
        if (Array.isArray(parent)) parent = parent[index(parent, key, false)];
        else if (parent && typeof parent === 'object' && has(parent, key)) parent = parent[key];
        else throw new Error('path ' + op.path + ' does not exist');
      }
      const last = parts[parts.length - 1];
      if (Array.isArray(parent)) {
        if (op.op === 'add') parent.splice(index(parent, last, true), 0, clone(op.value));
        else if (op.op === 'replace') parent[index(parent, last, false)] = clone(op.value);
        else parent.splice(index(parent, last, false), 1);
      } else if (parent && typeof parent === 'object') {
        if (op.op !== 'add' && !has(parent, last)) throw new Error(op.path + ' does not exist');
        if (op.op === 'remove') delete parent[last]; else parent[last] = clone(op.value);
      } else throw new Error('cannot go inside a scalar at ' + op.path);
    }
    return out;
  }

  // ---------------------------------------------------------------- 5. sandbox (declared early: renderElement uses it)
  function injectCsp(doc) {
    // The policy must precede every byte the model wrote (see inject_csp in shared/sandbox/sandbox.py).
    const meta = '<meta http-equiv="Content-Security-Policy" content="' + SB.csp.replace(/&/g, '&amp;').replace(/"/g, '&quot;') + '">';
    return '<!doctype html>' + meta + doc.replace(/^\s*<!doctype[^>]*>/i, '');
  }
  function sandboxFrame(doc, title, height) {
    const f = h('iframe', { class: 'genux-sandbox', title: title || 'generated view', sandbox: SB.iframeSandbox, referrerpolicy: 'no-referrer' });
    f.style.cssText = 'width:100%;height:' + (height || 260) + 'px;border:1px solid #cbd5e1;border-radius:8px;background:#fff';
    f.srcdoc = injectCsp(String(doc));
    return f;
  }

  // ---------------------------------------------------------------- 4. draw the catalog
  const SVG = 'http://www.w3.org/2000/svg';
  function svg(tag, attrs, text) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    if (text != null) el.textContent = String(text);
    return el;
  }
  function chart(p) {
    const labels = Array.isArray(p.labels) ? p.labels : [], values = (Array.isArray(p.values) ? p.values : []).map(Number);
    const w = 520, hgt = 180, pad = 24, top = Math.max(1, ...values), step = (w - 2 * pad) / Math.max(values.length, 1);
    const root = svg('svg', { viewBox: `0 0 ${w} ${hgt}`, role: 'img', 'aria-label': p.title || 'chart', width: '100%' });
    if (p.kind === 'line') {
      root.append(svg('polyline', { points: values.map((v, i) => `${pad + i * step + step / 2},${hgt - pad - (hgt - 2 * pad) * (v / top)}`).join(' '), fill: 'none', stroke: '#0f766e', 'stroke-width': 3 }));
    } else {
      values.forEach((v, i) => { const bh = (hgt - 2 * pad) * (v / top); root.append(svg('rect', { x: pad + i * step + step * 0.15, y: hgt - pad - bh, width: step * 0.7, height: bh, fill: '#0f766e' })); });
    }
    labels.forEach((l, i) => root.append(svg('text', { x: pad + i * step + step / 2, y: hgt - 6, 'font-size': 11, 'text-anchor': 'middle', fill: '#64748b' }, l)));
    return root;
  }
  function button(label, action, payloadOf) {
    const b = h('button', { 'data-action': action }, label);
    b.addEventListener('click', () => client.sendAction(action, payloadOf ? payloadOf() : {}));
    return b;
  }
  function renderElement(spec, id, seen, depth) {
    const el = spec && spec.elements && has(spec.elements, id) ? spec.elements[id] : null;
    if (!el) return h('div', { class: 'skeleton', 'data-id': id }, 'loading ' + id + ' ...'); // not streamed yet
    if (seen.has(id) || depth > 8) return h('div', { class: 'caption' }, 'element ' + id + ' skipped (cycle or too deep)');
    try {
      return renderBody(spec, id, el, new Set(seen).add(id), depth);
    } catch (err) { // one bad element must not take the page down
      return h('div', { class: 'card err' }, 'could not draw ' + id + ': ' + String(err && err.message));
    }
  }
  function renderBody(spec, id, el, next, depth) {
    const p = el.props && typeof el.props === 'object' ? el.props : {};
    switch (el.type) {
      case 'Stack': return h('div', { class: 'stack', 'data-id': id }, (Array.isArray(el.children) ? el.children : []).map((k) => renderElement(spec, k, next, depth + 1)));
      case 'Text': return p.variant === 'heading' ? h('h2', { class: 'heading', 'data-id': id }, p.text) : h('div', { class: p.variant === 'caption' ? 'caption' : 'body', 'data-id': id }, p.text);
      case 'MetricCard': return h('div', { class: 'card metric', 'data-id': id }, h('div', { class: 'title' }, p.title), h('div', { class: 'value' }, p.value), p.delta ? h('div', { class: 'delta' + (String(p.delta).trim().startsWith('-') ? ' neg' : '') }, p.delta) : null);
      case 'Chart': return h('div', { class: 'card', 'data-id': id }, p.title ? h('div', { class: 'caption' }, p.title) : null, chart(p));
      case 'Table': return h('div', { class: 'card', 'data-id': id }, h('table', {}, h('thead', {}, h('tr', {}, (p.columns || []).map((c) => h('th', {}, c)))), h('tbody', {}, (p.rows || []).map((r) => h('tr', {}, (Array.isArray(r) ? r : []).map((c) => h('td', {}, c)))))));
      case 'ButtonRow': return h('div', { class: 'buttons', 'data-id': id }, (p.buttons || []).map((b) => button(b.label, b.action)));
      case 'Form': {
        const form = h('form', { class: 'card', 'data-id': id }, (p.fields || []).map((f) => h('label', {}, f.label, h('input', { name: f.name }))));
        form.addEventListener('submit', (ev) => ev.preventDefault());
        form.append(h('p', {}, button(p.submit_label || 'Submit', p.submit_action, () => Object.fromEntries([...form.querySelectorAll('input')].map((i) => [i.name, i.value])))));
        return form;
      }
      case 'GeneratedView': return h('div', { class: 'card', 'data-id': id }, h('span', { class: 'badge' }, 'generated, sandboxed'), sandboxFrame(p.html, p.title));
      default: return h('div', { class: 'card err' }, 'unknown component type: ' + String(el.type));
    }
  }
  const renderSpec = (spec) => renderElement(spec, spec.root, new Set(), 0);

  // ---------------------------------------------------------------- the client
  const client = {
    threadId: 'thread-' + Math.random().toString(36).slice(2, 8),
    messages: [], state: {}, runCount: 0, busy: false, calls: {}, drawn: null,

    async run(action) {
      // A generated frame can act while a run is still streaming. Keep one action, so it is neither
      // lost nor able to pile up runs.
      if (this.busy) { if (action && !this.queued) this.queued = action; return; }
      this.busy = true;
      const before = { messages: clone(this.messages), state: clone(this.state) };
      const input = { threadId: this.threadId, runId: 'run-' + (++this.runCount), state: this.state, messages: this.messages, tools: cfg.clientTools || [], context: [], forwardedProps: action ? { uiAction: action } : {} };
      this.setStatus('running');
      const check = new Verifier();
      let failure = null;
      try {
        const res = await fetch('/agent', { method: 'POST', headers: { 'content-type': 'application/json', accept: 'text/event-stream' }, body: JSON.stringify(input) });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        for await (const event of readEvents(res)) {
          window.aguiWire.push(event);
          this.wire(event);
          const problem = check.step(event);
          if (problem) throw new Error('protocol: ' + problem);
          if (event.type === 'RUN_ERROR') failure = event.message;
          else this.apply(event);
        }
        if (!check.done) throw new Error('stream ended without RUN_FINISHED or RUN_ERROR');
      } catch (err) { failure = String((err && err.message) || err); }
      if (failure) { this.messages = before.messages; this.state = before.state; this.setStatus('error: ' + failure); }
      else { this.setStatus('finished'); this.askClientTools(); }
      this.busy = false;
      const next = this.queued;
      this.queued = null;
      if (next) await this.run(next);
    },

    apply(e) {
      switch (e.type) {
        case 'TEXT_MESSAGE_START': {
          const bubble = h('div', { class: 'bubble', 'data-id': e.messageId });
          $('chat').append(bubble);
          this.messages.push({ id: e.messageId, role: 'assistant', content: '' });
          break;
        }
        case 'TEXT_MESSAGE_CONTENT': {
          const m = this.messages.find((x) => x.id === e.messageId);
          m.content += e.delta;
          $('chat').querySelector('[data-id="' + CSS.escape(e.messageId) + '"]').textContent = m.content;
          break;
        }
        case 'TOOL_CALL_START': {
          // Tool calls belong to the assistant message just before them; otherwise start a new one.
          let last = this.messages[this.messages.length - 1];
          if (!last || last.role !== 'assistant' || last.toolCalls) { last = { id: e.toolCallId + '-msg', role: 'assistant', content: null }; this.messages.push(last); }
          last.toolCalls = [];
          const call = { id: e.toolCallId, type: 'function', function: { name: e.toolCallName, arguments: '' } };
          last.toolCalls.push(call);
          this.calls[e.toolCallId] = call;
          break;
        }
        case 'TOOL_CALL_ARGS': this.calls[e.toolCallId].function.arguments += e.delta; break;
        case 'TOOL_CALL_END': break;
        case 'TOOL_CALL_RESULT': {
          this.messages.push({ id: e.messageId, role: 'tool', toolCallId: e.toolCallId, content: e.content });
          this.onToolResult(this.calls[e.toolCallId], e.content);
          break;
        }
        case 'STATE_SNAPSHOT': this.state = clone(e.snapshot); this.renderState(); break;
        case 'STATE_DELTA': this.state = applyPatch(this.state, e.delta); this.renderState(); break;
        case 'CUSTOM': this.onCustom(e); break;
        default: break; // RUN_STARTED, TEXT_MESSAGE_END, RUN_FINISHED need no bookkeeping here
      }
    },

    // ---- what each mode does with the stream
    onToolResult(call, content) {
      const component = cfg.staticTools && cfg.staticTools[call.function.name];
      if (!component || content !== 'ok') return;
      const props = JSON.parse(call.function.arguments);
      const spec = { root: 'x', elements: { x: { type: component, props } } };
      $('stage').append(h('div', { class: 'tile' }, h('div', { class: 'caption' }, call.function.name + ' → ' + component), renderSpec(spec)));
    },
    onCustom(e) {
      if (e.name !== cfg.customEvent) return;
      const v = e.value;
      if (!v || typeof v.html !== 'string') return; // the server shapes this; the page still checks
      $('stage').replaceChildren(h('div', { class: 'card' }, h('span', { class: 'badge' }, 'generated, sandboxed'), sandboxFrame(v.html, v.title)));
    },
    // Replace only the elements that changed. Redrawing everything would reload a sandboxed frame
    // (and lose whatever the user did inside it) every time some other element changed.
    drawUi(ui) {
      const prev = this.drawn;
      this.drawn = clone(ui);
      if (prev && prev.root === ui.root && Object.keys(prev.elements).every((id) => has(ui.elements, id))) {
        const changed = Object.keys(ui.elements).filter((id) => !has(prev.elements, id) || JSON.stringify(prev.elements[id]) !== JSON.stringify(ui.elements[id]));
        const find = (id) => $('stage').querySelector('[data-id="' + CSS.escape(id) + '"]');
        if (changed.every(find)) { for (const id of changed) find(id).replaceWith(renderElement(ui, id, new Set(), 1)); return; }
      }
      $('stage').replaceChildren(renderSpec(ui));
    },
    renderState() {
      const ui = this.state && this.state.ui;
      if (ui && ui.root && ui.elements) this.drawUi(ui);
      const orders = Array.isArray(this.state.orders) ? this.state.orders : [];
      $('orders').replaceChildren(...orders.map((o) => h('li', {}, String(o.item) + ' — $' + String(o.price))));
    },
    askClientTools() {
      // A client tool is a call in the history with no tool message answering it yet.
      const answered = new Set(this.messages.filter((m) => m.role === 'tool').map((m) => m.toolCallId));
      for (const m of this.messages) {
        for (const call of m.toolCalls || []) {
          if (!answered.has(call.id) && (cfg.clientTools || []).some((t) => t.name === call.function.name)) this.showConfirm(call);
        }
      }
    },
    showConfirm(call) {
      let args = {};
      try { args = JSON.parse(call.function.arguments); } catch (_) { /* shown as empty */ }
      const answer = (ok) => { $('confirm').replaceChildren(); this.sendToolResult(call.id, JSON.stringify({ confirmed: ok })); };
      const yes = h('button', { id: 'confirm-yes' }, 'Confirm'), no = h('button', { id: 'confirm-no', class: 'secondary' }, 'Cancel');
      yes.addEventListener('click', () => answer(true)); no.addEventListener('click', () => answer(false));
      $('confirm').replaceChildren(h('div', { class: 'card confirm' }, h('div', { class: 'caption' }, 'The agent called a tool that runs in this page: ' + call.function.name), h('div', {}, 'Order ' + String(args.item) + ' for $' + String(args.price) + '?'), h('p', {}, yes, ' ', no)));
    },

    // ---- things the user can do
    sendText(text) {
      if (this.busy) return Promise.resolve();
      this.messages.push({ id: 'u' + (this.messages.length + 1), role: 'user', content: text });
      $('chat').append(h('div', { class: 'bubble you' }, text));
      return this.run();
    },
    sendAction(name, payload) { return this.run({ name, payload: payload || {} }); },
    sendToolResult(callId, content) { this.messages.push({ id: 'tool-' + callId, role: 'tool', toolCallId: callId, content }); return this.run(); },

    setStatus(s) { $('status').textContent = s; $('status').dataset.status = s.split(':')[0]; },
    wire(e) {
      const line = JSON.stringify(e);
      $('wire').append(document.createTextNode(line.length > 150 ? line.slice(0, 147) + '...' : line), document.createElement('br'));
      $('wire').scrollTop = $('wire').scrollHeight;
    },
  };

  // ---------------------------------------------------------------- host side of the sandbox
  window.addEventListener('message', (event) => {
    if (![...document.querySelectorAll('iframe.genux-sandbox')].some((f) => f.contentWindow === event.source)) return; // only our frames
    const m = event.data;
    if (!m || typeof m !== 'object' || m.type !== SB.messageType || typeof m.action !== 'string') return;
    if (Object.keys(m).some((k) => !['type', 'action', 'payload'].includes(k))) return;
    const payload = m.payload === undefined ? {} : m.payload;
    if (payload === null || typeof payload !== 'object' || Array.isArray(payload) || JSON.stringify(payload).length > 2000) return;
    client.sendAction(m.action, payload); // the server decides whether the name is allowed
  });

  window.aguiWire = [];
  window.aguiClient = client;
  window.aguiTools = { applyPatch, injectCsp, Verifier, parseBlock }; // exported so tests can compare them with the Python versions
  $('composer').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const text = $('prompt').value.trim();
    if (text) { $('prompt').value = ''; client.sendText(text); }
  });
  client.setStatus('idle');
})();
