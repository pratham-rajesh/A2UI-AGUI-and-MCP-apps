// Draws the shared catalog inside a view. Component types and props match shared/catalog.
// Every value from a tool result goes in as a text node or attribute, never as markup.
window.catalogView = (() => {
  'use strict';
  const SVG = 'http://www.w3.org/2000/svg';

  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) el.setAttribute(k, String(v));
    for (const kid of kids.flat()) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return el;
  }
  function svg(tag, attrs, text) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    if (text != null) el.textContent = String(text);
    return el;
  }
  function chartSvg(p) {
    const labels = p.labels || [], values = (p.values || []).map(Number);
    const w = 520, hgt = 180, pad = 24, top = Math.max(1, ...values), step = (w - 2 * pad) / Math.max(values.length, 1);
    const root = svg('svg', { viewBox: `0 0 ${w} ${hgt}`, role: 'img', 'aria-label': p.title || 'chart', width: '100%' });
    const x = (i) => pad + i * step + step / 2, y = (v) => hgt - pad - (hgt - 2 * pad) * (v / top);
    if (p.kind === 'line') root.append(svg('polyline', { points: values.map((v, i) => `${x(i)},${y(v)}`).join(' '), fill: 'none', stroke: '#0f766e', 'stroke-width': 3 }));
    else values.forEach((v, i) => root.append(svg('rect', { x: pad + i * step + step * 0.15, y: y(v), width: step * 0.7, height: Math.max(0, hgt - pad - y(v)), fill: '#0f766e' })));
    labels.forEach((l, i) => root.append(svg('text', { x: x(i), y: hgt - 6, 'font-size': 11, 'text-anchor': 'middle', fill: '#64748b' }, l)));
    return root;
  }

  // One function per catalog component. `ctx` supplies what a component cannot do alone.
  const COMPONENTS = {
    Stack: (p, ctx, kids) => h('div', { class: 'stack' }, kids),
    Text: (p) => p.variant === 'heading' ? h('h2', { class: 'heading' }, p.text) : h('div', { class: p.variant === 'caption' ? 'caption' : 'body' }, p.text),
    MetricCard: (p) => h('div', { class: 'card metric' }, h('div', { class: 'title' }, p.title), h('div', { class: 'value' }, p.value),
      p.delta ? h('div', { class: 'delta' + (String(p.delta).trim().startsWith('-') ? ' neg' : '') }, p.delta) : null),
    Chart: (p) => h('div', { class: 'card' }, p.title ? h('div', { class: 'caption' }, p.title) : null, chartSvg(p)),
    Table: (p) => h('div', { class: 'card' }, h('table', {},
      h('thead', {}, h('tr', {}, p.columns.map((c) => h('th', {}, c)))),
      h('tbody', {}, p.rows.map((r) => h('tr', {}, r.map((c) => h('td', {}, c))))))),
    ButtonRow: (p, ctx) => h('div', { class: 'buttons' }, p.buttons.map((b) => {
      const button = h('button', { type: 'button', 'data-action': b.action }, b.label);
      button.addEventListener('click', () => ctx.action(b.action, {}));
      return button;
    })),
    Form: (p, ctx) => {
      // A plain button, not a submit: the view's sandbox has no allow-forms.
      const inputs = p.fields.map((f) => h('input', { name: f.name }));
      const submit = h('button', { type: 'button', 'data-action': p.submit_action }, p.submit_label || 'Submit');
      submit.addEventListener('click', () => ctx.action(p.submit_action, Object.fromEntries(inputs.map((i) => [i.name, i.value]))));
      return h('div', { class: 'card' }, p.fields.map((f, i) => h('label', {}, f.label, inputs[i])), h('p', {}, submit));
    },
    GeneratedView: (p, ctx) => h('div', { class: 'card' }, h('span', { class: 'badge' }, 'generated, sandboxed'), ctx.generated(p)),
  };

  // Draw one element and its children. Each result is tagged data-id so it can be replaced alone.
  function draw(spec, id, ctx, depth = 0) {
    const el = spec.elements[id];
    const make = el && Object.prototype.hasOwnProperty.call(COMPONENTS, el.type) ? COMPONENTS[el.type] : null;
    if (!make || depth > 8) return h('div', { class: 'card caption', 'data-id': id }, 'cannot draw ' + id);
    const kids = (el.children || []).map((k) => draw(spec, k, ctx, depth + 1));
    const node = make(el.props || {}, ctx, kids);
    node.dataset.id = id;
    return node;
  }

  return { render: (spec, ctx) => draw(spec, spec.root, ctx), draw, h };
})();
