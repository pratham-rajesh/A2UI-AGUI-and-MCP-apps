// The browser page: send a prompt, read spec snapshots line by line, draw each with json-render,
// and post every action to the server, which decides.

import { JSONUIProvider, Renderer } from '@json-render/react';
import React, { useCallback, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { webRegistry } from './registry.mjs';

const h = React.createElement;
const config = window.JR;

function App() {
  const [spec, setSpec] = useState(null);
  const [status, setStatus] = useState('idle');
  const [note, setNote] = useState('');
  const [log, setLog] = useState([]);
  const [prompt, setPrompt] = useState('');
  const say = useCallback((line) => setLog((lines) => [...lines, line]), []);
  window.jrSnapshots ??= 0;

  const act = useCallback(async (source, name, payload) => {
    say(`action ${source}: ${name}`);
    const res = await fetch('/action', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source, name, payload }) });
    const body = await res.json();
    if (!res.ok) { say(`refused: ${body.error}`); setNote(body.error); return; }
    if (body.patches) say(`server patches: ${body.patches.map((p) => `${p.op} ${p.path}`).join(', ') || 'none'}`);
    if (body.spec) setSpec(body.spec);
    setNote(body.message ?? '');
  }, [say]);

  // The registry must stay the same object, or React would rebuild (and reload) the frame.
  const actRef = useRef(act);
  actRef.current = act;
  const registry = useMemo(() => webRegistry({ onFrameEvent: (name, payload) => actRef.current('frame', name, payload) }), []);
  const handlers = useMemo(() => Object.fromEntries(config.actions.map((name) => [name, () => actRef.current('catalog', name, {})])), []);

  const ask = async (event) => {
    event.preventDefault();
    setStatus('running');
    setSpec(null);
    setNote('');
    try {
      const res = await fetch('/ask', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ prompt }) });
      if (!res.ok) throw new Error((await res.json()).error);
      let buffer = '';
      let failed = null;
      for await (const chunk of res.body.pipeThrough(new TextDecoderStream())) {
        buffer += chunk;
        const lines = buffer.split('\n');
        buffer = lines.pop();
        for (const line of lines) {
          const message = JSON.parse(line);
          if (message.kind === 'spec') { window.jrSnapshots += 1; setSpec(message.spec); }
          else if (message.kind === 'log') say(message.text);
          else if (message.kind === 'error') failed = message.text;
        }
      }
      if (failed) throw new Error(failed);
      setStatus('finished');
    } catch (err) {
      setSpec(null);
      setStatus('error: ' + err.message);
    }
  };

  return h('div', { className: 'page' },
    h('h2', { className: 'heading' }, config.title),
    h('div', { className: 'caption' }, config.note),
    h('div', { id: 'view' }, spec ? h(JSONUIProvider, { registry, handlers }, h(Renderer, { spec, registry, loading: status === 'running' })) : null),
    h('div', { id: 'note' }, note),
    h('form', { onSubmit: ask, id: 'composer' },
      h('input', { id: 'prompt', value: prompt, placeholder: 'Type anything', onChange: (e) => setPrompt(e.target.value) }),
      h('button', { id: 'send' }, 'Send')),
    h('div', { id: 'status', 'data-status': status.split(':')[0] }, status),
    h('pre', { id: 'log' }, log.join('\n')));
}

createRoot(document.getElementById('app')).render(h(App));
