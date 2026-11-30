// The DOM renderer: plain browser calls, no framework. Model values become text nodes and
// attributes, never markup. It rebuilds the whole tree on each call, which is fine for catalog
// components but would reload a generated frame, so frames are drawn by the React renderer.

const SVG = 'http://www.w3.org/2000/svg';

export function renderDom(node, { onAction = () => {} } = {}, doc = document) {
  const h = (tag, attrs = {}, ...kids) => {
    const el = doc.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    for (const kid of kids.flat()) if (kid != null) el.append(typeof kid === 'object' ? kid : doc.createTextNode(String(kid)));
    return el;
  };
  const s = (tag, attrs, text) => {
    const el = doc.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    if (text != null) el.textContent = String(text);
    return el;
  };
  const chart = ({ kind, labels, values, title }) => {
    const w = 520, hgt = 180, pad = 24, top = Math.max(1, ...values), step = (w - 2 * pad) / values.length;
    const x = (i) => pad + i * step + step / 2, y = (v) => hgt - pad - (hgt - 2 * pad) * (v / top);
    const svg = s('svg', { viewBox: `0 0 ${w} ${hgt}`, width: '100%', role: 'img', 'aria-label': title ?? 'chart' });
    if (kind === 'line') svg.append(s('polyline', { points: values.map((v, i) => `${x(i)},${y(v)}`).join(' '), fill: 'none', stroke: '#0f766e', 'stroke-width': 3 }));
    else values.forEach((v, i) => svg.append(s('rect', { x: pad + i * step + step * 0.15, y: y(v), width: step * 0.7, height: Math.max(0, hgt - pad - y(v)), fill: '#0f766e' })));
    labels.forEach((label, i) => svg.append(s('text', { x: x(i), y: hgt - 6, 'font-size': 11, 'text-anchor': 'middle', fill: '#64748b' }, label)));
    return h('div', { class: 'card' }, title ? h('div', { class: 'caption' }, title) : null, svg);
  };

  const draw = ({ type, id, props, children }) => {
    let el;
    if (type === 'Stack') el = h('div', { class: 'stack' }, children.map(draw));
    else if (type === 'Text') el = props.variant === 'heading' ? h('h2', { class: 'heading' }, props.text) : h('div', { class: props.variant === 'caption' ? 'caption' : 'body' }, props.text);
    else if (type === 'MetricCard') {
      el = h('div', { class: 'card metric' }, h('div', { class: 'title' }, props.title), h('div', { class: 'value' }, props.value),
        props.delta ? h('div', { class: 'delta' + (props.delta.startsWith('-') ? ' neg' : '') }, props.delta) : null);
    } else if (type === 'Chart') el = chart(props);
    else if (type === 'Table') {
      el = h('div', { class: 'card' }, h('table', {}, h('thead', {}, h('tr', {}, props.columns.map((c) => h('th', {}, c)))),
        h('tbody', {}, props.rows.map((row) => h('tr', {}, row.map((c) => h('td', {}, c)))))));
    } else if (type === 'Button') {
      const button = h('button', { type: 'button' }, props.label);
      button.addEventListener('click', () => onAction(props.action));
      el = h('div', { class: 'buttons' }, button);
    } else el = h('div', { class: 'caption' }, `${type} is not drawn by the DOM renderer`);
    el.dataset.id = id;
    return el;
  };
  return draw(node);
}
