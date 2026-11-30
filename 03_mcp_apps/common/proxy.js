// The sandbox proxy. It runs on its own origin, holds one view, and relays messages.
//
// It makes no requests of its own and understands only two messages: it announces
// sandbox-proxy-ready, and it builds the view when sandbox-resource-ready arrives. The view
// goes in an inner frame with sandbox="allow-scripts" only (stricter than the proxy itself),
// so the view has an opaque origin and cannot reach this page's DOM.
(() => {
  'use strict';
  const { hostOrigin, viewCsp } = window.MCP_PROXY;
  const RESERVED = 'ui/notifications/sandbox-';
  let view = null;

  function withPolicy(html) {
    // The policy must come before every byte of the view (see inject_csp in shared/sandbox).
    const meta = '<meta http-equiv="Content-Security-Policy" content="' + viewCsp.replace(/&/g, '&amp;').replace(/"/g, '&quot;') + '">';
    return '<!doctype html>' + meta + html.replace(/^\s*<!doctype[^>]*>/i, '');
  }

  const reserved = (m) => typeof m.method === 'string' && m.method.startsWith(RESERVED);

  window.addEventListener('message', (event) => {
    const m = event.data;
    if (!m || typeof m !== 'object' || m.jsonrpc !== '2.0') return;
    if (event.source === window.parent && event.origin === hostOrigin) {
      if (m.method === 'ui/notifications/sandbox-resource-ready') {
        if (view || !m.params || typeof m.params.html !== 'string') return;
        view = document.createElement('iframe');
        view.setAttribute('sandbox', 'allow-scripts');
        view.setAttribute('referrerpolicy', 'no-referrer');
        view.srcdoc = withPolicy(m.params.html);
        document.body.append(view);
      } else if (view && !reserved(m)) {
        view.contentWindow.postMessage(m, '*'); // an opaque origin can only be addressed with '*'
      }
    } else if (view && event.source === view.contentWindow) {
      // Only the view itself, not frames nested inside it, and never the proxy's own messages.
      if (!reserved(m)) window.parent.postMessage(m, hostOrigin);
    }
  });

  window.parent.postMessage({ jsonrpc: '2.0', method: 'ui/notifications/sandbox-proxy-ready', params: {} }, hostOrigin);
})();
