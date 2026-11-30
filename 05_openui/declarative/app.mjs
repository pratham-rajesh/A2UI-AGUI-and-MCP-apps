// OpenUI, declarative mode: a whole layout in OpenUI Lang, parsed as it streams.
//
// The root is written first and refers to names that have not arrived yet, so the page fills in
// top down. The same tree is drawn by a DOM renderer and a React renderer. An update is written
// in the same language: defining a name again replaces it.
//
//   node app.mjs     starts the page (add ?renderer=dom for the DOM renderer)

import { CORE_TYPES, catalogPrompt } from '../common/catalog.mjs';
import { build, createApp, listen } from '../common/serve.mjs';
import { parse } from '../common/stream.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { REPLIES } from './scripted.mjs';

export const ACTIONS = ['show_details', 'hide_details'];
export const OPTIONS = { types: CORE_TYPES, actions: ACTIONS };
export const SYSTEM = catalogPrompt(CORE_TYPES, ACTIONS, ['The root must be a Stack.']);
export const DETAILS = 'server_details = Table(["Day", "Cups"], [["Mon", 24], ["Tue", 31], ["Wed", 27]])';

export const extraRules = (root) => (root.type === 'Stack' ? [] : ['the root must be a Stack']);

const REF = /^[A-Za-z_]\w*$/;

// The server writes the update: new lines appended to the program, then parsed and checked again.
export function onAction(from, name, _payload, spec) {
  if (from !== 'catalog' || !ACTIONS.includes(name)) return { error: `action ${name} is not allowed` };
  const names = spec.tree.children.map((c) => c.id).filter((id) => REF.test(id) && id !== 'server_details');
  const children = name === 'show_details' ? [...names, 'server_details'] : names;
  const update = (name === 'show_details' ? DETAILS + '\n' : '') + `root = Stack([${children.join(', ')}])`;
  const source = `${spec.source.trimEnd()}\n${update}`;
  const { root, errors } = parse(source, OPTIONS);
  return errors.length ? { error: errors.join('; ') } : { spec: { source, tree: root }, update };
}

export function buildApp(llm) {
  return createApp({
    title: 'OpenUI / declarative mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => build(llm, SYSTEM, prompt, OPTIONS, emit, extraRules),
    onAction,
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES, { delayMs: 20 })));
  console.log(url);
}
