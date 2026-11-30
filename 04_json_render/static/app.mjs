// json-render, static mode: the model picks one registered component and fills its props.
// The component is pre-written; the props are checked with its Zod schema.
//
//   node app.mjs     starts the page

import { z } from 'zod';
import { COMPONENTS, checkSpec } from '../common/catalog.mjs';
import { createApp, listen } from '../common/serve.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { REPLIES } from './scripted.mjs';

export const TYPES = ['MetricCard', 'Chart', 'Table'];

export const TOOLS = TYPES.map((name) => ({
  type: 'function',
  function: { name, description: COMPONENTS[name].description, parameters: z.toJSONSchema(COMPONENTS[name].props) },
}));

const SYSTEM = 'You show numbers to the user. Call exactly one of the tools.';

export function specFor(name, props) {
  const spec = { root: 'only', elements: { only: { type: name, props, children: [] } } };
  const errors = checkSpec(spec, { types: TYPES });
  if (!errors.length && name === 'Chart' && props.labels.length !== props.values.length) {
    errors.push(`${props.labels.length} labels but ${props.values.length} values`);
  }
  return { spec: errors.length ? null : spec, errors };
}

export async function pick(llm, prompt, log = () => {}, maxAttempts = 3) {
  const messages = [{ role: 'system', content: SYSTEM }, { role: 'user', content: prompt }];
  for (let n = 1; n <= maxAttempts; n++) {
    const reply = await llm.complete(messages, TOOLS);
    const call = reply.toolCalls[0];
    const { spec, errors } = call ? specFor(call.name, call.arguments) : { spec: null, errors: ['call one of the tools'] };
    log(`attempt ${n}: ${call?.name ?? 'no tool'} ${errors.length ? 'rejected: ' + errors.join('; ') : 'accepted'}`);
    if (spec) return spec;
    messages.push({ role: 'user', content: 'Rejected: ' + errors.join('; ') });
  }
  return null;
}

export function buildApp(llm) {
  return createApp({
    title: 'json-render / static mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => pick(llm, prompt, emit.log),
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES)));
  console.log(url);
}
