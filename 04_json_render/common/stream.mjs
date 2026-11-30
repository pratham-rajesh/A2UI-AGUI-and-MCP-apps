// Streaming: one RFC 6902 patch per line. Each complete line is checked, applied, and the part
// that is already valid is handed on to be drawn. At the end the whole spec is checked, and a
// failure goes back to the model (the correction loop).

import { applySpecStreamPatch, parseSpecStreamLine } from '@json-render/core';
import { checkSpec, renderable } from './catalog.mjs';

const OPS = new Set(['add', 'replace', 'remove']);
const PATH = /^\/(root|elements\/[A-Za-z0-9_-]+(\/[A-Za-z0-9_-]+)*)$/;
const FORBIDDEN = new Set(['__proto__', 'prototype', 'constructor']);

export function readPatch(line) {
  const patch = parseSpecStreamLine(line);
  if (!patch) return { error: `not a patch line: ${line.slice(0, 60)}` };
  if (!OPS.has(patch.op)) return { error: `op ${patch.op} is not allowed` };
  if (typeof patch.path !== 'string' || !PATH.test(patch.path) || patch.path.split('/').some((s) => FORBIDDEN.has(s))) {
    return { error: `path ${patch.path} is not allowed` };
  }
  return { patch };
}

export function applyPatches(spec, patches) {
  const next = structuredClone(spec);
  for (const patch of patches) applySpecStreamPatch(next, structuredClone(patch));
  return next;
}

export class PatchStream {
  buffer = '';
  spec = { root: '', elements: {} };
  errors = [];
  patches = [];

  // Returns true when at least one more patch was applied.
  push(chunk) {
    this.buffer += chunk;
    const lines = this.buffer.split('\n');
    this.buffer = lines.pop();
    return lines.map((line) => this.line(line)).some(Boolean);
  }

  end() {
    const last = this.buffer;
    this.buffer = '';
    return this.line(last);
  }

  line(text) {
    const line = text.trim();
    if (!line || line.startsWith('```')) return false;
    const { patch, error } = readPatch(line);
    if (error) {
      this.errors.push(error);
      return false;
    }
    try {
      this.spec = applyPatches(this.spec, [patch]);
    } catch (err) {
      this.errors.push(`patch ${patch.path} failed: ${err.message}`);
      return false;
    }
    this.patches.push(patch);
    return true;
  }
}

// onSnapshot receives only validated, drawable parts. `extra` adds a codelab's own rules.
export async function generateSpec(llm, messages, options, onSnapshot = () => {}, extra = () => [], maxAttempts = 3) {
  const history = [...messages];
  const attempts = [];
  for (let number = 1; number <= maxAttempts; number++) {
    const stream = new PatchStream();
    let text = '';
    let chunks = 0;
    let last = '';
    const publish = () => {
      const part = renderable(stream.spec, options);
      const key = JSON.stringify(part);
      if (part && key !== last) {
        last = key;
        onSnapshot(part, { attempt: number, chunk: chunks });
      }
    };
    for await (const chunk of llm.stream(history)) {
      chunks += 1;
      text += chunk;
      if (stream.push(chunk)) publish();
    }
    if (stream.end()) publish();
    let errors = [...stream.errors, ...checkSpec(stream.spec, options)];
    if (!errors.length) errors = extra(stream.spec);
    attempts.push({ number, errors, chunks, patches: stream.patches.length });
    if (!errors.length) return { spec: stream.spec, attempts };
    history.push({ role: 'assistant', content: text });
    history.push({ role: 'user', content: 'Your reply was rejected. Fix these errors and send the whole spec again:\n- ' + errors.join('\n- ') });
  }
  return { spec: null, attempts };
}
