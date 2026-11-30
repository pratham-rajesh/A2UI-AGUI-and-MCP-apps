// The Zod catalog. The order of the keys in each schema is the order of the positional arguments.

import { z } from 'zod';

export const MAX_HTML = 20_000;
const cell = z.union([z.string(), z.number()]);
const element = z.custom((v) => Boolean(v) && typeof v === 'object' && typeof v.type === 'string', 'expected a component');

export const COMPONENTS = {
  Stack: { props: z.strictObject({ children: z.array(element) }), description: 'Vertical layout.' },
  Text: { props: z.strictObject({ text: z.string(), variant: z.enum(['heading', 'body', 'caption']).optional() }), description: 'A line of text.' },
  MetricCard: { props: z.strictObject({ title: z.string(), value: z.string(), delta: z.string().optional() }), description: 'One headline number.' },
  Chart: {
    props: z.strictObject({ kind: z.enum(['bar', 'line']), labels: z.array(z.string()).min(1), values: z.array(z.number()).min(1), title: z.string().optional() }),
    description: 'A bar or line chart of one series.',
  },
  Table: { props: z.strictObject({ columns: z.array(z.string()).min(1), rows: z.array(z.array(cell)) }), description: 'A small table.' },
  Button: { props: z.strictObject({ label: z.string(), action: z.string() }), description: 'A button that names an action.' },
  HtmlArtifact: { props: z.strictObject({ title: z.string(), document: z.string().min(1).max(MAX_HTML) }), description: 'Model-written HTML, sandboxed.' },
};

export const CORE_TYPES = Object.keys(COMPONENTS).filter((t) => t !== 'HtmlArtifact');

// Positional arguments -> a checked element. Returns { element } or { error }.
export function buildElement(type, args, id, { types = CORE_TYPES, actions = [] } = {}) {
  if (!types.includes(type) || !Object.hasOwn(COMPONENTS, type)) return { error: `${id}: ${type} is not in the catalog. Allowed: ${types.join(', ')}` };
  const schema = COMPONENTS[type].props;
  const names = Object.keys(schema.shape);
  if (args.length > names.length) return { error: `${id}: ${type} takes ${names.length} arguments, got ${args.length}` };
  const props = {};
  args.forEach((value, i) => { if (value !== null && value !== undefined) props[names[i]] = value; }); // null skips an optional one
  const result = schema.safeParse(props);
  if (!result.success) return { error: `${id}: ${type} ${result.error.issues.map((i) => `${i.path.join('.')}: ${i.message}`).join('; ')}` };
  if (type === 'Button' && !actions.includes(props.action)) {
    return { error: `${id}: action ${JSON.stringify(props.action)} is not allowed. Allowed: ${actions.join(', ') || 'none'}` };
  }
  const { children, ...rest } = props;
  return { element: { type, id, props: rest, children: children ?? [] } };
}

export const signature = (type) =>
  `${type}(${Object.entries(COMPONENTS[type].props.shape).map(([name, field]) => name + (field.safeParse(undefined).success ? '?' : '')).join(', ')})`;

// The system prompt is generated from the catalog, so it cannot drift from the checks.
export function catalogPrompt(types, actions, rules = []) {
  return [
    'Reply with OpenUI Lang only: one statement per line, name = Component(arguments).',
    'Arguments are positional. Strings use double quotes. Define root first; other names may be used before they are defined.',
    'Components:',
    ...types.map((t) => `- ${signature(t)}: ${COMPONENTS[t].description}`),
    `Button actions allowed: ${actions.join(', ') || 'none'}.`,
    ...rules,
  ].join('\n');
}
