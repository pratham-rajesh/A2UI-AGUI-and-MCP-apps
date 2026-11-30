// The second boundary: model-written HTML in a frame *inside* the view.
//
// The generated frame speaks only the genux:event shape from shared/sandbox, and only to the
// view. It cannot speak MCP: the host and the proxy accept messages only from the window they
// created, and the view's bridge accepts only its parent. GENUX_SANDBOX comes from Python.
window.generatedFrame = (html, title, onEvent) => {
  'use strict';
  const SB = window.GENUX_SANDBOX;
  const meta = '<meta http-equiv="Content-Security-Policy" content="' + SB.csp.replace(/&/g, '&amp;').replace(/"/g, '&quot;') + '">';
  const frame = document.createElement('iframe');
  frame.className = 'genux-sandbox';
  frame.title = title || 'generated view';
  frame.setAttribute('sandbox', SB.iframeSandbox);
  frame.setAttribute('referrerpolicy', 'no-referrer');
  frame.style.cssText = 'width:100%;height:230px;border:1px solid #cbd5e1;border-radius:8px;background:#fff';
  frame.srcdoc = '<!doctype html>' + meta + String(html).replace(/^\s*<!doctype[^>]*>/i, '');

  window.addEventListener('message', (event) => {
    if (event.source !== frame.contentWindow) return; // only this frame
    const m = event.data;
    if (!m || typeof m !== 'object' || m.type !== SB.messageType || typeof m.action !== 'string') return;
    if (Object.keys(m).some((k) => !['type', 'action', 'payload'].includes(k))) return;
    const payload = m.payload === undefined ? {} : m.payload;
    if (payload === null || typeof payload !== 'object' || Array.isArray(payload) || JSON.stringify(payload).length > SB.maxPayload) return;
    onEvent(m.action, payload); // the server decides whether the name is allowed
  });
  return frame;
};
