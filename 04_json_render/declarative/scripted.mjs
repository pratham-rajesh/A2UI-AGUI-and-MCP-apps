// The scripted model: an invalid stream first (a missing prop), a corrected one second.

export const add = (id, type, props, extra = {}) => ({ op: 'add', path: `/elements/${id}`, value: { type, props, children: [], ...extra } });
export const lines = (patches) => patches.map((p) => JSON.stringify(p)).join('\n') + '\n';

const press = (action) => ({ on: { press: { action } } });

export const PATCHES = [
  { op: 'add', path: '/root', value: 'main' },
  add('main', 'Stack', {}, { children: ['title', 'sales', 'week', 'show', 'hide'] }),
  add('title', 'Text', { text: 'Lemonade this week', variant: 'heading' }),
  add('sales', 'MetricCard', { title: 'Cups sold', value: '142', delta: '+8%' }),
  add('week', 'Chart', { kind: 'line', labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'], values: [24, 31, 27, 22, 38] }),
  add('show', 'Button', { label: 'Show details' }, press('show_details')),
  add('hide', 'Button', { label: 'Hide details' }, press('hide_details')),
];

const BAD = PATCHES.map((p) => (p.path === '/elements/sales' ? add('sales', 'MetricCard', { title: 'Cups sold' }) : p));

export const PROMPT = "Show me this week's lemonade dashboard";
export const GOOD_REPLY = lines(PATCHES);
export const REPLIES = [lines(BAD), GOOD_REPLY];
