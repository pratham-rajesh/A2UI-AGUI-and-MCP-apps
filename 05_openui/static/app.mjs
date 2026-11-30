// OpenUI, static mode: one pre-written component, written by the model as one line.
//
//   node app.mjs     starts the page

import { catalogPrompt } from '../common/catalog.mjs';
import { build, createApp, listen } from '../common/serve.mjs';
import { getLLM } from '../../shared/js/llm.mjs';
import { REPLIES } from './scripted.mjs';

export const OPTIONS = { types: ['MetricCard'], actions: [] };
export const SYSTEM = catalogPrompt(OPTIONS.types, [], ['Reply with exactly one line: root = MetricCard(...).']);

export const oneLine = (root) => (root.type === 'MetricCard' ? [] : ['root must be a MetricCard']);

export function buildApp(llm) {
  return createApp({
    title: 'OpenUI / static mode',
    note: 'Scripted/offline model: it replays a fixed script whatever you type.',
    generate: (prompt, emit) => build(llm, SYSTEM, prompt, OPTIONS, emit, oneLine),
  });
}

if (import.meta.main) {
  const { url } = await listen(buildApp(getLLM(REPLIES)));
  console.log(url + '?renderer=dom');
}
