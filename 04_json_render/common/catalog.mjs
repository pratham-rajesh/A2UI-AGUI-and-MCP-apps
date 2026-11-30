// The catalog (Zod props), the json-render catalog built from it, and the validator.
//
// catalog.validate() from @json-render/core 0.23.2 rejects unknown component types but does not
// check each component's props, so this file does that itself with the same Zod schemas.

import { defineCatalog, validateSpec } from '@json-render/core';
import { schema } from '@json-render/react/schema';
import { z } from 'zod';

export const MAX_HTML = 20_000;

const cell = z.union([z.string(), z.number()]);

export const COMPONENTS = {
  Stack: { props: z.strictObject({}), slots: ['default'], description: 'Vertical layout container.' },
  Text: { props: z.strictObject({ text: z.string(), variant: z.enum(['heading', 'body', 'caption']).optional() }), description: 'A line of text.' },
  MetricCard: { props: z.strictObject({ title: z.string(), value: z.string(), delta: z.string().optional() }), description: 'One headline number.' },
  Chart: {
    props: z.strictObject({ kind: z.enum(['bar', 'line']), labels: z.array(z.string()).min(1), values: z.array(z.number()).min(1), title: z.string().optional() }),
    description: 'A bar or line chart of one series.',
  },
  Table: { props: z.strictObject({ columns: z.array(z.string()).min(1), rows: z.array(z.array(cell)) }), description: 'A small table.' },
  Button: { props: z.strictObject({ label: z.string() }), events: ['press'], description: 'A button. Bind on.press to an allowed action.' },
  // Only the open-ended and mixed codelabs enable this one.
  HtmlArtifact: { props: z.strictObject({ title: z.string(), html: z.string().min(1).max(MAX_HTML) }), description: 'Model-written HTML, shown only in a sandbox.' },
};

export const CORE_TYPES = Object.keys(COMPONENTS).filter((t) => t !== 'HtmlArtifact');

const ELEMENT_KEYS = new Set(['type', 'props', 'children', 'on']);
const own = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
const isObject = (value) => Boolean(value) && typeof value === 'object' && !Array.isArray(value);

export function makeCatalog(types = CORE_TYPES, actions = []) {
  return defineCatalog(schema, {
    components: Object.fromEntries(types.map((t) => [t, { slots: [], events: [], ...COMPONENTS[t] }])),
    actions: Object.fromEntries(actions.map((a) => [a, { description: a.replaceAll('_', ' ') }])),
  });
}

// The system prompt comes from the catalog, so it cannot drift from what is allowed.
export function catalogPrompt(types, actions, rules = []) {
  return makeCatalog(types, actions).prompt({
    customRules: [
      'Output only patch lines for /root and /elements. Do not use state, $ expressions, repeat, visible or watch.',
      `Button actions allowed: ${actions.join(', ') || 'none'}.`,
      ...rules,
    ],
  });
}

// Problems with one element on its own. Child ids are checked for type here, existence later.
export function elementErrors(id, el, types, actions) {
  const at = `elements.${id}`;
  if (!isObject(el)) return [`${at}: must be an object`];
  if (typeof el.type !== 'string' || !types.includes(el.type) || !own(COMPONENTS, el.type)) {
    return [`${at}.type: ${JSON.stringify(el.type)} is not in the catalog. Allowed: ${types.join(', ')}`];
  }
  const def = COMPONENTS[el.type];
  const errors = Object.keys(el).filter((k) => !ELEMENT_KEYS.has(k)).map((k) => `${at}: the field ${k} is not allowed`);
  const props = def.props.safeParse(el.props ?? {});
  if (!props.success) errors.push(...props.error.issues.map((i) => `${at}.props.${i.path.join('.')}: ${i.message}`));
  const kids = el.children ?? [];
  if (!Array.isArray(kids) || kids.some((k) => typeof k !== 'string')) errors.push(`${at}.children: must be a list of element ids`);
  else if (kids.length && !def.slots) errors.push(`${at}: ${el.type} cannot have children`);
  if (el.on !== undefined) errors.push(...bindingErrors(at, el.on, def.events ?? [], actions));
  return errors;
}

// Authorization of names: only listed events, only listed actions, nothing that chains.
function bindingErrors(at, on, events, actions) {
  if (!isObject(on)) return [`${at}.on: must be an object`];
  return Object.entries(on).flatMap(([event, binding]) => {
    if (!events.includes(event)) return [`${at}.on.${event}: this component has no such event`];
    if (!isObject(binding) || Object.keys(binding).some((k) => k !== 'action')) return [`${at}.on.${event}: must be {"action": name}`];
    return actions.includes(binding.action) ? [] : [`${at}.on.${event}: action ${JSON.stringify(binding.action)} is not allowed. Allowed: ${actions.join(', ') || 'none'}`];
  });
}

export function checkSpec(spec, { types = CORE_TYPES, actions = [] } = {}) {
  if (!isObject(spec) || !isObject(spec.elements) || typeof spec.root !== 'string') return ['spec needs a string root and an elements object'];
  if (!own(spec.elements, spec.root)) return [`root ${JSON.stringify(spec.root)} is not in elements`];
  const errors = Object.entries(spec.elements).flatMap(([id, el]) => elementErrors(id, el, types, actions));
  if (errors.length) return errors;
  // Structure (missing children and the like) is the library's check.
  const structure = validateSpec(spec).issues.filter((i) => i.severity === 'error').map((i) => i.message);
  return structure.length ? structure : cycleErrors(spec);
}

function cycleErrors({ root, elements }) {
  const walk = (id, seen) => {
    if (seen.has(id)) return [`cycle through element ${id}`];
    return (elements[id].children ?? []).flatMap((kid) => walk(kid, new Set([...seen, id])));
  };
  return walk(root, new Set()).slice(0, 1);
}

// While streaming: the part of an unfinished spec that is already safe to draw.
export function renderable(spec, { types = CORE_TYPES, actions = [] } = {}) {
  if (typeof spec.root !== 'string' || !isObject(spec.elements)) return null;
  const elements = {};
  const take = (id, seen) => {
    const el = own(spec.elements, id) ? spec.elements[id] : null;
    if (!el || seen.has(id) || elementErrors(id, el, types, actions).length) return false;
    const next = new Set([...seen, id]);
    elements[id] = { ...el, children: (el.children ?? []).filter((kid) => take(kid, next)) };
    return true;
  };
  return take(spec.root, new Set()) ? { root: spec.root, elements } : null;
}
