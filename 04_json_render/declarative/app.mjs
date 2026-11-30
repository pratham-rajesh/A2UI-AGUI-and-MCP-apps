// json-render, declarative mode: catalog -> prompt, validator and registry.
//
// The model streams RFC 6902 patches, one per line. The page redraws as valid parts arrive.
// The same spec also renders in a terminal. A button press goes to the server, which checks
// the action name and answers with its own patches.
//
//   node app.mjs     starts the page

import { CORE_TYPES, catalogPrompt, checkSpec } from '../common/catalog.mjs';
import { createApp, listen } from '../common/serve.mjs';
import { applyPatches, generateSpec } from '../common/stream.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { REPLIES } from './scripted.mjs';

export const ACTIONS = ['show_details', 'hide_details'];
export const OPTIONS = { types: CORE_TYPES, actions: ACTIONS };
export const DETAILS_ID = 'server_details';
const DETAILS = { type: 'Table', props: { columns: ['Day', 'Cups'], rows: [['Mon', 24], ['Tue', 31], ['Wed', 27]] }, children: [] };

export const SYSTEM = catalogPrompt(CORE_TYPES, ACTIONS, ['The root element must be a Stack.']);

// This codelab's one extra rule, checked after the catalog rules.
export const extraRules = (spec) => (spec.elements[spec.root].type === 'Stack' ? [] : ['the root element must be a Stack']);

export async function build(llm, prompt, emit) {
  const messages = [{ role: 'system', content: SYSTEM }, { role: 'user', content: prompt }];
  const { spec, attempts } = await generateSpec(llm, messages, OPTIONS, (part) => emit.spec(part), extraRules);
  for (const a of attempts) {
    emit.log(`attempt ${a.number}: ${a.patches} patches in ${a.chunks} chunks, ${a.errors.length ? 'rejected: ' + a.errors.join('; ') : 'accepted'}`);
  }
  return spec;
}

export function onAction(source, name, _payload, spec) {
  if (source !== 'catalog' || !ACTIONS.includes(name)) return { error: `action ${name} is not allowed` };
  const children = spec.elements[spec.root].children.filter((id) => id !== DETAILS_ID);
  const shown = Object.hasOwn(spec.elements, DETAILS_ID);
  const path = `/elements/${spec.root}/children`;
  let patches = [];
  if (name === 'show_details' && !shown) {
    patches = [{ op: 'add', path: `/elements/${DETAILS_ID}`, value: DETAILS }, { op: 'replace', path, value: [...children, DETAILS_ID] }];
  } else if (name === 'hide_details' && shown) {
    patches = [{ op: 'replace', path, value: children }, { op: 'remove', path: `/elements/${DETAILS_ID}` }];
  }
  const next = applyPatches(spec, patches);
  const errors = checkSpec(next, OPTIONS);
  return errors.length ? { error: errors.join('; ') } : { spec: next, patches };
}

export function buildApp(llm) {
  return createApp({
    title: 'json-render / declarative mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    actions: ACTIONS,
    generate: (prompt, emit) => build(llm, prompt, emit),
    onAction,
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES, { delayMs: 20 })));
  console.log(url);
}
