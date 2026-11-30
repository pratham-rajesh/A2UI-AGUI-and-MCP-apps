// Parsing a whole program, parsing one as it streams, and the correction loop.

import { buildElement } from './catalog.mjs';
import { MAX_SOURCE, parseProgram, resolve, splitStatements } from './lang.mjs';

// `complete: false` reads finished statements only, so a half-written line is never drawn and a
// name that has not arrived yet is not an error.
export function parse(source, options = {}, { complete = true } = {}) {
  if (source.length > MAX_SOURCE) return { root: null, errors: [`program is over ${MAX_SOURCE} characters`], unresolved: [], orphaned: [] };
  const { statements: lines, rest } = splitStatements(source.replace(/^```.*$/gm, ''));
  const { statements, errors } = parseProgram(complete && rest ? [...lines, rest] : lines);
  const checks = [];
  const result = resolve(statements, (type, args, id) => {
    const built = buildElement(type, args, id, options);
    if (built.error) checks.push(built.error);
    return built.element;
  });
  errors.push(...result.errors);
  if (complete) {
    errors.push(...checks, ...result.unresolved.map((name) => `${name} is used but never defined`));
    if (!result.root?.type) errors.push('there is no drawable root = ... statement');
  }
  return { root: result.root?.type ? result.root : null, errors, unresolved: result.unresolved, orphaned: result.orphaned };
}

export async function generate(llm, messages, options, onSnapshot = () => {}, extra = () => [], maxAttempts = 3) {
  const history = [...messages];
  const attempts = [];
  for (let number = 1; number <= maxAttempts; number++) {
    let source = '';
    let chunks = 0;
    let last = '';
    for await (const chunk of llm.stream(history)) {
      chunks += 1;
      source += chunk;
      const { root } = parse(source, options, { complete: false });
      const key = JSON.stringify(root);
      onSnapshot({ source, tree: root, changed: Boolean(root) && key !== last, attempt: number, chunk: chunks });
      if (root) last = key;
    }
    const result = parse(source, options);
    const errors = result.errors.length ? result.errors : extra(result.root);
    attempts.push({ number, errors, chunks });
    if (!errors.length) return { source, tree: result.root, attempts };
    history.push({ role: 'assistant', content: source });
    history.push({ role: 'user', content: 'Your program was rejected. Fix these errors and send the whole program again:\n- ' + errors.join('\n- ') });
  }
  return { source: null, tree: null, attempts };
}

export const walk = (node, visit) => {
  if (!node) return;
  visit(node);
  node.children.forEach((child) => walk(child, visit));
};
