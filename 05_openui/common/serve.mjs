// This part's page for the shared local server. A "spec" here is { source, tree }.

import { join } from 'node:path';
import { createApp as base } from '../../shared/js/serve.mjs';
import { generate } from './stream.mjs';

export { PAGE_CSP, ask, listen } from '../../shared/js/serve.mjs';

export const createApp = (lab) => base({ ...lab, entry: join(import.meta.dirname, 'web.mjs') });

// Stream one program to the page: the raw source as it grows, and the tree when it changes.
export async function build(llm, system, prompt, options, emit, extra) {
  const messages = [{ role: 'system', content: system }, { role: 'user', content: prompt }];
  let first = null;
  const result = await generate(llm, messages, options, (snapshot) => {
    emit.source?.(snapshot.source);
    if (!snapshot.changed) return;
    first ??= snapshot.chunk;
    emit.spec({ tree: snapshot.tree });
  }, extra);
  for (const a of result.attempts) emit.log(`attempt ${a.number}: ${a.chunks} chunks, ${a.errors.length ? 'rejected: ' + a.errors.join('; ') : 'accepted'}`);
  if (first) emit.log(`first drawable tree after chunk ${first}`);
  return result.tree ? { source: result.source, tree: result.tree } : null;
}
