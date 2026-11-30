// The browser half of the host: a hand-written MCP Apps bridge. No SDK, so the wire is visible.
//
// For each view:   host page -> sandbox proxy (other origin) -> view (inner frame)
// Messages are JSON-RPC 2.0 over postMessage. The order is fixed by the spec:
//
//   proxy  -> host   ui/notifications/sandbox-proxy-ready
//   host   -> proxy  ui/notifications/sandbox-resource-ready   {html}
//   view   -> host   ui/initialize                             (request)
//   host   -> view   result: protocolVersion, hostInfo, hostCapabilities, hostContext
//   view   -> host   ui/notifications/initialized
//   host   -> view   ui/notifications/tool-input, then ui/notifications/tool-result
//
// The page decides nothing about permissions. A view's tools/call goes to the Python host,
// which checks visibility (host.py), and the MCP server checks the action itself.
(() => {
  'use strict';
  const cfg = window.MCP_HOST;
  const $ = (id) => document.getElementById(id);
  const views = [];

  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) el.setAttribute(k, String(v));
    for (const kid of kids) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return el;
  }

  function wire(direction, view, message) {
    const what = message.method || (message.error ? 'error ' + message.error.message : 'result');
    const entry = { direction, view: view.number, method: message.method || null, id: message.id ?? null, text: what };
    window.mcpWire.push(entry);
    $('wire').append(document.createTextNode(`view ${view.number} ${direction} ${what}${message.id != null ? ' #' + message.id : ''}`), document.createElement('br'));
    $('wire').scrollTop = $('wire').scrollHeight;
  }

  function send(view, message) {
    const full = { jsonrpc: '2.0', ...message };
    wire('<-', view, full);
    view.frame.contentWindow.postMessage(full, cfg.proxyOrigin); // only ever to the proxy's origin
  }
  const reply = (view, id, result) => send(view, { id, result });
  const fail = (view, id, code, message) => send(view, { id, error: { code, message } });
  const setPhase = (view, phase) => { view.phase = phase; view.tile.dataset.phase = phase; };

  // ---------------------------------------------------------------- mount and unmount
  function mount(step) {
    const number = views.length + 1;
    const frame = h('iframe', { class: 'mcp-proxy', title: step.uri, sandbox: 'allow-scripts allow-same-origin', referrerpolicy: 'no-referrer' });
    const close = h('button', { class: 'close' }, 'close');
    const tile = h('div', { class: 'tile', 'data-view': number }, h('header', {}, h('span', {}, `${step.tool} → ${step.uri}`), close), frame);
    const view = { number, frame, tile, step, phase: 'proxy', pending: new Map(), nextId: 1 };
    views.push(view);
    close.addEventListener('click', () => teardown(view));
    setPhase(view, 'proxy');
    $('chat').append(tile);
    frame.src = cfg.proxyOrigin + '/proxy.html';
    return view;
  }

  // Teardown is a request: the view gets a chance to answer before its frame is removed.
  async function teardown(view) {
    if (view.phase === 'ready') {
      const id = view.nextId++;
      const answered = new Promise((resolve) => view.pending.set(id, resolve));
      send(view, { id, method: 'ui/resource-teardown', params: { reason: 'closed by the user' } });
      await Promise.race([answered, new Promise((resolve) => setTimeout(resolve, 500))]);
    }
    setPhase(view, 'closed');
    view.tile.remove();
  }

  // ---------------------------------------------------------------- the bridge
  window.addEventListener('message', (event) => {
    const view = views.find((v) => v.phase !== 'closed' && v.frame.contentWindow === event.source);
    if (!view || event.origin !== cfg.proxyOrigin) return; // only our proxies, from their origin
    const m = event.data;
    if (!m || typeof m !== 'object' || m.jsonrpc !== '2.0') return;
    wire('->', view, m);
    if (typeof m.method !== 'string') { // a response to a request the host sent
      const done = view.pending.get(m.id);
      if (done) { view.pending.delete(m.id); done(m); }
      return;
    }
    handle(view, m).catch((err) => { if (m.id != null) fail(view, m.id, -32603, String(err.message || err)); });
  });

  async function handle(view, m) {
    const { method, id } = m;
    const params = m.params && typeof m.params === 'object' ? m.params : {};

    if (method === 'ui/notifications/sandbox-proxy-ready' && view.phase === 'proxy') {
      setPhase(view, 'loading');
      send(view, { method: 'ui/notifications/sandbox-resource-ready', params: { html: view.step.html } });
    } else if (method === 'ui/initialize' && view.phase === 'loading' && id != null) {
      setPhase(view, 'initializing');
      reply(view, id, {
        protocolVersion: cfg.protocolVersion,
        hostInfo: { name: 'genux-mini-host', version: '1.0.0' },
        hostCapabilities: { serverTools: {} },
        hostContext: { theme: 'light', displayMode: 'inline', availableDisplayModes: ['inline'], platform: 'web' },
      });
    } else if (method === 'ui/notifications/initialized' && view.phase === 'initializing') {
      setPhase(view, 'ready');
      send(view, { method: 'ui/notifications/tool-input', params: { arguments: view.step.arguments } });
      send(view, { method: 'ui/notifications/tool-result', params: view.step.result });
    } else if (view.phase !== 'ready') {
      if (id != null) fail(view, id, -32600, `${method} is not allowed before ui/notifications/initialized`);
    } else if (method === 'tools/call' && id != null) {
      const res = await fetch('/app-call', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: params.name, arguments: params.arguments || {} }) });
      const body = await res.json().catch(() => ({}));
      if (res.ok) reply(view, id, body);
      else fail(view, id, -32000, body.error || 'HTTP ' + res.status);
    } else if (method === 'ui/notifications/size-changed') {
      const height = Number(params.height);
      if (Number.isFinite(height)) view.frame.style.height = Math.min(900, Math.max(40, Math.ceil(height))) + 'px';
    } else if (method === 'ping' && id != null) {
      reply(view, id, {});
    } else if (id != null) {
      fail(view, id, -32601, 'this host does not support ' + method);
    }
  }

  // ---------------------------------------------------------------- chat
  function setStatus(s) { $('status').textContent = s; $('status').dataset.status = s.split(':')[0]; }

  function show(step) {
    if (step.kind === 'text') $('chat').append(h('div', { class: 'bubble' }, step.text));
    else if (step.kind === 'call') $('chat').append(h('div', { class: 'call' + (step.ok ? '' : ' bad') }, `${step.ok ? '✓' : '✗'} ${step.name}: ${step.text}`));
    else if (step.kind === 'view') mount(step);
    else $('chat').append(h('div', { class: 'call bad' }, step.text));
  }

  let busy = false;
  async function ask(prompt) {
    if (busy) return;
    busy = true;
    setStatus('running');
    $('chat').append(h('div', { class: 'bubble you' }, prompt));
    try {
      const res = await fetch('/ask', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ prompt }) });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || 'HTTP ' + res.status);
      body.steps.forEach(show);
      setStatus('finished');
    } catch (err) {
      setStatus('error: ' + String(err.message || err));
    }
    busy = false;
  }

  window.mcpWire = [];
  window.mcpHost = { ask, mount, views };
  $('composer').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const text = $('prompt').value.trim();
    if (text) { $('prompt').value = ''; ask(text); }
  });
  setStatus('idle');
})();
