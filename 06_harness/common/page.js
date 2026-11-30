// The web screen: read the harness's events over SSE and draw them. It decides nothing; every
// action is posted to the server, which checks it before the loop sees it.
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const { h, render } = window.catalogView;
  window.seen = 0;

  async function post(path, body) {
    $('status').textContent = $('status').dataset.status = 'running';
    const res = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
    const answer = await res.json();
    window.last = answer.events;
    $('status').dataset.status = res.ok ? 'finished' : 'error';
    $('status').textContent = res.ok ? 'finished' : 'error: ' + answer.error;
  }

  const act = (source) => (name, payload) => post('/action', { source, name, payload: payload || {} });
  const generated = (title, html) => window.generatedFrame(html, title, act('frame'));
  const ctx = { action: act('catalog'), generated: (props) => generated(props.title, props.html) };

  // The UI panel holds the latest drawing. The log keeps the conversation.
  let drawn = '';
  function show(e) {
    if (e.kind === 'ui' || e.kind === 'html') {
      const key = JSON.stringify(e.kind === 'ui' ? e.spec : e.html);
      if (key !== drawn) {
        drawn = key;
        $('ui').replaceChildren(e.kind === 'ui' ? render(e.spec, ctx) : h('div', { class: 'card' }, h('span', { class: 'badge' }, 'generated, sandboxed'), generated(e.title, e.html)));
      }
      return;
    }
    const text = {
      user: () => 'you> ' + e.text,
      text: () => 'agent> ' + e.text,
      tool: () => `  [${e.ok ? 'ok' : 'refused'}] ${e.name}: ${e.text}`,
      action: () => `ui action (${e.source})> ${e.name} ${JSON.stringify(e.payload)}`,
    }[e.kind];
    $('log').append((text ? text() : `${e.kind}> ${e.text}`) + '\n');
  }

  new EventSource('/events').onmessage = (message) => {
    const e = JSON.parse(message.data);
    if (e.n < window.seen) return; // a reconnect replays from the start
    window.seen = e.n + 1;
    show(e);
  };

  $('composer').addEventListener('submit', (event) => {
    event.preventDefault();
    post('/ask', { prompt: $('prompt').value });
  });
})();
