// json-render, open-ended mode: the spec holds exactly one HtmlArtifact element.
//
// The model still streams json-render patches, but the one element's html prop is a whole page.
// It runs only in the sandbox, and can send one message shape, which the server checks.
//
//   node app.mjs     starts the page

import { catalogPrompt } from '../common/catalog.mjs';
import { createApp, listen } from '../common/serve.mjs';
import { generateSpec } from '../common/stream.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';
import { REPLIES } from './scripted.mjs';

export const OPTIONS = { types: ['HtmlArtifact'], actions: [] };
export const FLAVORS = ['classic', 'mint', 'strawberry'];

export const SYSTEM = catalogPrompt(OPTIONS.types, [], [
  'The spec is a single HtmlArtifact element, which is the root.',
  'Its html is one self-contained document: no external files, the page has no network.',
  `To report a choice, define and call: ${FRAME_SDK_JS}`,
  `The only action accepted is 'pick' with payload {flavor}, one of: ${FLAVORS.join(', ')}.`,
]);

export async function build(llm, prompt, emit) {
  const messages = [{ role: 'system', content: SYSTEM }, { role: 'user', content: prompt }];
  const { spec, attempts } = await generateSpec(llm, messages, OPTIONS, (part) => emit.spec(part));
  for (const a of attempts) emit.log(`attempt ${a.number}: ${a.errors.length ? 'rejected: ' + a.errors.join('; ') : 'accepted'}`);
  return spec;
}

export function makeOnAction() {
  const votes = {};
  return (source, name, payload) => {
    if (source !== 'frame' || name !== 'pick') return { error: `action '${name}' is not allowed` };
    if (!FLAVORS.includes(payload.flavor)) return { error: `flavor must be one of: ${FLAVORS.join(', ')}` };
    votes[payload.flavor] = (votes[payload.flavor] ?? 0) + 1;
    return { message: `The server recorded your vote for ${payload.flavor} (${votes[payload.flavor]} so far).` };
  };
}

export function buildApp(llm) {
  return createApp({
    title: 'json-render / open-ended mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => build(llm, prompt, emit),
    onAction: makeOnAction(),
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES)));
  console.log(url);
}
