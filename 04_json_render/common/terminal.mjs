// The second renderer: the same spec, drawn as text with Ink. No change to the spec.

import { JSONUIProvider, Renderer, defineRegistry } from '@json-render/ink';
import { Box, Text, renderToString } from 'ink';
import React from 'react';
import { CORE_TYPES, makeCatalog } from './catalog.mjs';

const h = React.createElement;
const BAR = 24;

const { registry } = defineRegistry(makeCatalog([...CORE_TYPES, 'HtmlArtifact']), {
  components: {
    Stack: ({ children }) => h(Box, { flexDirection: 'column', gap: 1 }, children),
    Text: ({ props }) => h(Text, { bold: props.variant === 'heading' }, props.text),
    MetricCard: ({ props }) => h(Box, { borderStyle: 'round', flexDirection: 'column', paddingX: 1 },
      h(Text, { dimColor: true }, props.title),
      h(Text, { bold: true }, props.value + (props.delta ? `  (${props.delta})` : ''))),
    Chart: ({ props }) => {
      const top = Math.max(1, ...props.values);
      return h(Box, { flexDirection: 'column' },
        props.title ? h(Text, null, props.title) : null,
        props.labels.map((label, i) => h(Text, { key: i }, `${label.padEnd(6)} ${'#'.repeat(Math.max(0, Math.round((props.values[i] / top) * BAR)))} ${props.values[i]}`)));
    },
    Table: ({ props }) => {
      const widths = props.columns.map((c, i) => Math.max(c.length, ...props.rows.map((r) => String(r[i] ?? '').length)));
      const line = (cells) => cells.map((c, i) => String(c).padEnd(widths[i])).join('  ');
      return h(Box, { flexDirection: 'column' }, h(Text, { bold: true }, line(props.columns)), props.rows.map((r, i) => h(Text, { key: i }, line(r))));
    },
    Button: ({ props }) => h(Text, null, `[ ${props.label} ]`),
    HtmlArtifact: ({ props }) => h(Text, { dimColor: true }, `(HTML artifact "${props.title}": needs a browser, not shown in a terminal)`),
  },
});

export const renderTerminal = (spec, columns = 70) =>
  renderToString(h(JSONUIProvider, { registry }, h(Renderer, { spec, registry })), { columns });
