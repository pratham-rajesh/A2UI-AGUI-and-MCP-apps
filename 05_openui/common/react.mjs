// The React renderer. Elements are keyed by statement name, so React updates only what changed
// and a generated frame is not reloaded when another statement changes.

import React from 'react';
import { HtmlArtifact } from '../../shared/js/artifact.mjs';

const h = React.createElement;

function Chart({ kind, labels, values, title }) {
  const w = 520, hgt = 180, pad = 24, top = Math.max(1, ...values), step = (w - 2 * pad) / values.length;
  const x = (i) => pad + i * step + step / 2;
  const y = (v) => hgt - pad - (hgt - 2 * pad) * (v / top);
  const marks = kind === 'line'
    ? h('polyline', { points: values.map((v, i) => `${x(i)},${y(v)}`).join(' '), fill: 'none', stroke: '#0f766e', strokeWidth: 3 })
    : values.map((v, i) => h('rect', { key: i, x: pad + i * step + step * 0.15, y: y(v), width: step * 0.7, height: Math.max(0, hgt - pad - y(v)), fill: '#0f766e' }));
  return h('div', { className: 'card' },
    title ? h('div', { className: 'caption' }, title) : null,
    h('svg', { viewBox: `0 0 ${w} ${hgt}`, width: '100%', role: 'img', 'aria-label': title ?? 'chart' }, marks,
      labels.map((label, i) => h('text', { key: i, x: x(i), y: hgt - 6, fontSize: 11, textAnchor: 'middle', fill: '#64748b' }, label))));
}

const VIEWS = {
  Stack: ({ kids }) => h('div', { className: 'stack' }, kids),
  Text: ({ props }) => props.variant === 'heading'
    ? h('h2', { className: 'heading' }, props.text)
    : h('div', { className: props.variant === 'caption' ? 'caption' : 'body' }, props.text),
  MetricCard: ({ props }) => h('div', { className: 'card metric' },
    h('div', { className: 'title' }, props.title),
    h('div', { className: 'value' }, props.value),
    props.delta ? h('div', { className: 'delta' + (props.delta.startsWith('-') ? ' neg' : '') }, props.delta) : null),
  Chart: ({ props }) => h(Chart, props),
  Table: ({ props }) => h('div', { className: 'card' }, h('table', null,
    h('thead', null, h('tr', null, props.columns.map((c, i) => h('th', { key: i }, c)))),
    h('tbody', null, props.rows.map((row, i) => h('tr', { key: i }, row.map((c, j) => h('td', { key: j }, c))))))),
  Button: ({ props, onAction }) => h('div', { className: 'buttons' }, h('button', { type: 'button', onClick: () => onAction?.(props.action) }, props.label)),
  HtmlArtifact: ({ props, onFrameEvent }) => h(HtmlArtifact, { title: props.title, html: props.document, onEvent: onFrameEvent }),
};

export function Node({ node, onAction, onFrameEvent }) {
  const kids = node.children.map((child) => h(Node, { key: child.id, node: child, onAction, onFrameEvent }));
  return h('div', { 'data-id': node.id }, h(VIEWS[node.type], { props: node.props, kids, onAction, onFrameEvent }));
}
