// The browser page. It draws element trees the server has already parsed and checked, with the
// React renderer, or with the DOM renderer when the address ends in ?renderer=dom.

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { renderDom } from './dom.mjs';
import { Node } from './react.mjs';

const h = React.createElement;
const config = window.JR;
const useDom = new URLSearchParams(location.search).get('renderer') === 'dom';

function DomView({ tree, onAction }) {
  const box = useRef(null);
  useEffect(() => { box.current.replaceChildren(...(tree ? [renderDom(tree, { onAction })] : [])); }, [tree, onAction]);
  return h('div', { ref: box });
}

function App() {
  const [tree, setTree] = useState(null);
  const [source, setSource] = useState('');
  const [status, setStatus] = useState('idle');
  const [note, setNote] = useState('');
  const [log, setLog] = useState([]);
  const [prompt, setPrompt] = useState('');
  const say = useCallback((line) => setLog((lines) => [...lines, line]), []);
  window.snapshots ??= 0;

  const post = useCallback(async (from, name, payload) => {
    say(`action ${from}: ${name}`);
    const res = await fetch('/action', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source: from, name, payload }) });
    const body = await res.json();
    if (!res.ok) { say(`refused: ${body.error}`); setNote(body.error); return; }
    if (body.spec) { setTree(body.spec.tree); setSource(body.spec.source); }
    if (body.update) say(`server update: ${body.update}`);
    setNote(body.message ?? '');
  }, [say]);
  const onAction = useCallback((name) => post('catalog', name, {}), [post]);
  const onFrameEvent = useCallback((name, payload) => post('frame', name, payload), [post]);

  const ask = async (event) => {
    event.preventDefault();
    setStatus('running');
    setTree(null);
    setSource('');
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
          if (message.kind === 'spec') { window.snapshots += 1; setTree(message.spec.tree); }
          else if (message.kind === 'source') setSource(message.text);
          else if (message.kind === 'log') say(message.text);
          else if (message.kind === 'error') failed = message.text;
        }
      }
      if (failed) throw new Error(failed);
      setStatus('finished');
    } catch (err) {
      setTree(null);
      setStatus('error: ' + err.message);
    }
  };

  const view = useDom ? h(DomView, { tree, onAction }) : tree ? h(Node, { key: tree.id, node: tree, onAction, onFrameEvent }) : null;
  return h('div', { className: 'page' },
    h('h2', { className: 'heading' }, config.title),
    h('div', { className: 'caption' }, `${config.note} Renderer: ${useDom ? 'DOM' : 'React'}.`),
    h('div', { id: 'view' }, view),
    h('div', { id: 'note' }, note),
    h('form', { onSubmit: ask, id: 'composer' },
      h('input', { id: 'prompt', value: prompt, placeholder: 'Type anything', onChange: (e) => setPrompt(e.target.value) }),
      h('button', { id: 'send' }, 'Send')),
    h('div', { id: 'status', 'data-status': status.split(':')[0] }, status),
    h('details', { open: true }, h('summary', null, 'raw OpenUI Lang'), h('pre', { id: 'source' }, source.length > 1500 ? source.slice(0, 1500) + ' …' : source)),
    h('pre', { id: 'log' }, log.join('\n')));
}

createRoot(document.getElementById('app')).render(h(App));
