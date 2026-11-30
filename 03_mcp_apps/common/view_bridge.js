// The view side of the bridge, inlined into every ui:// document. About what the ext-apps
// App class does, reduced to what these codelabs use.
window.mcpApp = (() => {
  'use strict';
  const waiting = new Map();
  let handlers = {};
  let nextId = 1;

  const send = (message) => window.parent.postMessage({ jsonrpc: '2.0', ...message }, '*');
  const notify = (method, params) => send({ method, params });
  const request = (method, params) => new Promise((resolve, reject) => {
    const id = nextId++;
    waiting.set(id, { resolve, reject });
    send({ id, method, params });
  });

  window.addEventListener('message', (event) => {
    if (event.source !== window.parent) return; // not from the host: a nested frame cannot pose as it
    const m = event.data;
    if (!m || typeof m !== 'object' || m.jsonrpc !== '2.0') return;
    if (m.method === undefined) {
      const call = waiting.get(m.id);
      if (!call) return;
      waiting.delete(m.id);
      if (m.error) call.reject(new Error(m.error.message));
      else call.resolve(m.result);
    } else if (m.id !== undefined) {
      if (m.method === 'ui/resource-teardown' || m.method === 'ping') send({ id: m.id, result: {} });
      else send({ id: m.id, error: { code: -32601, message: 'not supported by this view' } });
    } else if (handlers[m.method]) {
      handlers[m.method](m.params);
    }
  });

  function reportSize() {
    const box = document.documentElement.getBoundingClientRect();
    notify('ui/notifications/size-changed', { width: Math.ceil(box.width), height: Math.ceil(box.height) });
  }

  async function connect(newHandlers) {
    handlers = newHandlers;
    const init = await request('ui/initialize', {
      protocolVersion: '2026-01-26',
      appInfo: { name: document.title, version: '1.0.0' },
      appCapabilities: { availableDisplayModes: ['inline'] },
    });
    notify('ui/notifications/initialized', {});
    new ResizeObserver(reportSize).observe(document.documentElement);
    return init;
  }

  // The view cannot reach the MCP server. It asks the host, and the host decides.
  const callTool = (name, args) => request('tools/call', { name, arguments: args });

  return { connect, callTool, request };
})();
