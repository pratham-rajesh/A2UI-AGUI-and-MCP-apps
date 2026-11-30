// json-render, mixed mode: catalog elements plus exactly one HtmlArtifact, and a first-paint
// measurement.
//
// Catalog patches stream first, so the page has something to show long before the (large)
// HTML element is complete. Catalog buttons and the frame both end at the server.
//
//   node app.mjs     starts the page

import { CORE_TYPES, catalogPrompt, checkSpec } from '../common/catalog.mjs';
import { createApp, listen } from '../common/serve.mjs';
import { applyPatches, generateSpec } from '../common/stream.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';
import { REPLIES } from './scripted.mjs';

export const PRICES = [2, 2.5, 3];
export const ACTIONS = ['reset_pick']; // what a catalog button may name
export const OPTIONS = { types: [...CORE_TYPES, 'HtmlArtifact'], actions: ACTIONS };

export const SYSTEM = catalogPrompt(OPTIONS.types, ACTIONS, [
  'The root element must be a Stack. Include a MetricCard with id picked for the chosen price.',
  'Include exactly one HtmlArtifact, and send its patch last so the rest appears first.',
  `Inside it, report a choice with: ${FRAME_SDK_JS}`,
  `The only action it may send is 'price_pick' with payload {price}, one of: ${PRICES.join(', ')}.`,
]);

export function extraRules(spec) {
  const errors = [];
  const artifacts = Object.values(spec.elements).filter((e) => e.type === 'HtmlArtifact').length;
  if (artifacts !== 1) errors.push(`need exactly one HtmlArtifact, found ${artifacts}`);
  if (spec.elements[spec.root].type !== 'Stack') errors.push('the root element must be a Stack');
  if (spec.elements.picked?.type !== 'MetricCard') errors.push('need a MetricCard with id picked');
  return errors;
}

// Times are from the request to each snapshot, and to the end of the stream.
export async function build(llm, prompt, emit) {
  const messages = [{ role: 'system', content: SYSTEM }, { role: 'user', content: prompt }];
  const start = performance.now();
  let first = null;
  const { spec, attempts } = await generateSpec(llm, messages, OPTIONS, (part, at) => {
    first ??= { ...at, ms: performance.now() - start };
    emit.spec(part);
  }, extraRules);
  const total = performance.now() - start;
  for (const a of attempts) emit.log(`attempt ${a.number}: ${a.patches} patches, ${a.errors.length ? 'rejected: ' + a.errors.join('; ') : 'accepted'}`);
  if (first) {
    emit.log(`first paint: chunk ${first.chunk} of ${attempts[0].chunks} (${Math.round(first.ms)} ms of ${Math.round(total)} ms)`);
  }
  return spec;
}

export function onAction(source, name, payload, spec) {
  let value;
  if (source === 'catalog' && name === 'reset_pick') value = 'none yet';
  else if (source === 'frame' && name === 'price_pick') {
    if (!PRICES.includes(payload.price)) return { error: `price must be one of: ${PRICES.join(', ')}` };
    value = `$${payload.price}`;
  } else return { error: `action '${name}' is not allowed` };
  const patches = [{ op: 'replace', path: '/elements/picked/props/value', value }];
  const next = applyPatches(spec, patches);
  const errors = checkSpec(next, OPTIONS);
  return errors.length ? { error: errors.join('; ') } : { spec: next, patches, message: `Selected price: ${value}` };
}

export function buildApp(llm) {
  return createApp({
    title: 'json-render / mixed mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    actions: ACTIONS,
    generate: (prompt, emit) => build(llm, prompt, emit),
    onAction,
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES, { delayMs: 10 })));
  console.log(url);
}
