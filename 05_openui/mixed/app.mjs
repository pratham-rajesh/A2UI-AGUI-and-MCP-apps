// OpenUI, mixed mode: catalog components plus exactly one HtmlArtifact, with the raw program
// visible while it streams.
//
//   node app.mjs     starts the page

import { CORE_TYPES, catalogPrompt } from '../common/catalog.mjs';
import { build, createApp, listen } from '../common/serve.mjs';
import { parse, walk } from '../common/stream.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';
import { REPLIES } from './scripted.mjs';

export const PRICES = [2, 2.5, 3];
export const ACTIONS = ['reset_pick'];
export const OPTIONS = { types: [...CORE_TYPES, 'HtmlArtifact'], actions: ACTIONS };
export const SYSTEM = catalogPrompt(OPTIONS.types, ACTIONS, [
  'The root must be a Stack. Name a MetricCard picked for the chosen price.',
  'Include exactly one HtmlArtifact, and define it last so the rest appears first.',
  `Inside it, report a choice with: ${FRAME_SDK_JS}`,
  `The only action it may send is 'price_pick' with payload {price}, one of: ${PRICES.join(', ')}.`,
]);

export function extraRules(root) {
  const nodes = [];
  walk(root, (n) => nodes.push(n));
  const errors = [];
  const artifacts = nodes.filter((n) => n.type === 'HtmlArtifact').length;
  if (root.type !== 'Stack') errors.push('the root must be a Stack');
  if (artifacts !== 1) errors.push(`need exactly one HtmlArtifact, found ${artifacts}`);
  if (!nodes.some((n) => n.id === 'picked' && n.type === 'MetricCard')) errors.push('need a MetricCard named picked');
  return errors;
}

export function onAction(from, name, payload, spec) {
  let value;
  if (from === 'catalog' && name === 'reset_pick') value = 'none yet';
  else if (from === 'frame' && name === 'price_pick') {
    if (!PRICES.includes(payload.price)) return { error: `price must be one of: ${PRICES.join(', ')}` };
    value = `$${payload.price}`;
  } else return { error: `action '${name}' is not allowed` };
  const update = `picked = MetricCard("Selected price", ${JSON.stringify(value)})`;
  const source = `${spec.source.trimEnd()}\n${update}`;
  const { root, errors } = parse(source, OPTIONS);
  return errors.length ? { error: errors.join('; ') } : { spec: { source, tree: root }, update, message: `Selected price: ${value}` };
}

export function buildApp(llm) {
  return createApp({
    title: 'OpenUI / mixed mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => build(llm, SYSTEM, prompt, OPTIONS, emit, extraRules),
    onAction,
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES, { delayMs: 10 })));
  console.log(url);
}
