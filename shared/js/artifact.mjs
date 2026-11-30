// The React component for model-written HTML, shared by the JavaScript codelabs.

import React, { useEffect, useRef } from 'react';
import { IFRAME_SANDBOX, injectCsp, readEvent } from './sandbox.mjs';

const h = React.createElement;

// Model HTML only ever lives in this frame. The one message shape it may send goes to onEvent.
export function HtmlArtifact({ title, html, onEvent }) {
  const frame = useRef(null);
  useEffect(() => {
    const listen = (event) => {
      if (event.source !== frame.current?.contentWindow) return;
      const message = readEvent(event.data);
      if (message) onEvent?.(message.action, message.payload);
    };
    window.addEventListener('message', listen);
    return () => window.removeEventListener('message', listen);
  }, [onEvent]);
  return h('div', { className: 'card' },
    h('span', { className: 'badge' }, 'generated, sandboxed'),
    h('iframe', {
      ref: frame, className: 'genux-sandbox', title, sandbox: IFRAME_SANDBOX, referrerPolicy: 'no-referrer',
      style: { width: '100%', height: 230, border: '1px solid #cbd5e1', borderRadius: 8, background: '#fff' },
      srcDoc: injectCsp(html),
    }));
}
