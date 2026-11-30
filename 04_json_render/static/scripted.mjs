// The scripted model: one good call per prompt, and a bad chart that gets corrected.
export const METRIC = { title: 'Cups sold this week', value: '142', delta: '+8%' };
export const CHART = { title: 'Cups sold per day', kind: 'bar', labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'], values: [24, 31, 27, 22, 38] };

export const call = (name, args) => ({ toolCalls: [{ name, arguments: args }] });

export const PROMPTS = ['How many cups did we sell this week?', 'Show me the days as a chart'];
export const REPLIES = [
  call('MetricCard', METRIC),
  call('Chart', { ...CHART, kind: 'pie' }), // not an allowed kind
  call('Chart', CHART),
];
