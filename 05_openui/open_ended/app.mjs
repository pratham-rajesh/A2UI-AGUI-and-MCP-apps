// OpenUI, open-ended mode: one line, root = HtmlArtifact(title, document).
//
// The document is a string literal holding a whole page. It runs only in the sandbox, and can
// send one message shape, which the server checks.
//
//   node app.mjs     starts the page

import { catalogPrompt } from '../common/catalog.mjs';
import { build, createApp, listen } from '../common/serve.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { FRAME_SDK_JS } from '../../shared/js/sandbox.mjs';
import { REPLIES } from './scripted.mjs';

export const OPTIONS = { types: ['HtmlArtifact'], actions: [] };
export const FLAVORS = ['classic', 'mint', 'strawberry'];
export const SYSTEM = catalogPrompt(OPTIONS.types, [], [
  'Reply with one line: root = HtmlArtifact(title, document). The document is one self-contained page as a quoted string.',
  `To report a choice, define and call: ${FRAME_SDK_JS}`,
  `The only action accepted is 'pick' with payload {flavor}, one of: ${FLAVORS.join(', ')}.`,
]);

export function makeOnAction() {
  const votes = {};
  return (from, name, payload) => {
    if (from !== 'frame' || name !== 'pick') return { error: `action '${name}' is not allowed` };
    if (!FLAVORS.includes(payload.flavor)) return { error: `flavor must be one of: ${FLAVORS.join(', ')}` };
    votes[payload.flavor] = (votes[payload.flavor] ?? 0) + 1;
    return { message: `The server recorded your vote for ${payload.flavor} (${votes[payload.flavor]} so far).` };
  };
}

export function buildApp(llm) {
  return createApp({
    title: 'OpenUI / open-ended mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => build(llm, SYSTEM, prompt, OPTIONS, emit),
    onAction: makeOnAction(),
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES)));
  console.log(url);
}
