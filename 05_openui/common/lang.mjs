// A small reader for the OpenUI Lang subset these codelabs use, written from scratch.
//
//   root = Stack([title, sales])          one statement per line: name = expression
//   title = Text("Sales", "heading")      arguments are positional
//   sales = MetricCard("Cups", "142")     a name may be used before it is defined
//
// Three steps: split into statements, tokenize and parse each one, then resolve from `root`.
// Defining a name again replaces it, which is how an update is written.

export const MAX_SOURCE = 60_000;
const MAX_DEPTH = 12;

// ---------------------------------------------------------------- 1. statements
// A statement ends at a newline outside any bracket or string. `rest` is the unfinished tail.
export function splitStatements(source) {
  const statements = [];
  let current = '';
  let depth = 0;
  let inString = false;
  for (let i = 0; i < source.length; i++) {
    const c = source[i];
    if (inString) {
      current += c;
      if (c === '\\') current += source[++i] ?? '';
      else if (c === '"') inString = false;
    } else if (c === '/' && source[i + 1] === '/') {
      while (i + 1 < source.length && source[i + 1] !== '\n') i++;
    } else if (c === '\n' && depth <= 0) {
      if (current.trim()) statements.push(current.trim());
      current = '';
      depth = 0;
    } else {
      if (c === '"') inString = true;
      else if ('([{'.includes(c)) depth += 1;
      else if (')]}'.includes(c)) depth -= 1;
      current += c;
    }
  }
  return { statements, rest: current.trim() };
}

// ---------------------------------------------------------------- 2. tokens and syntax
const TOKEN = /\s*(?:("(?:[^"\\]|\\[\s\S])*")|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|([()[\]{},=:]))/y;

export function tokenize(text) {
  const tokens = [];
  TOKEN.lastIndex = 0;
  let end = 0;
  for (let match = TOKEN.exec(text); match; match = TOKEN.exec(text)) {
    end = TOKEN.lastIndex;
    const [, string, number, name, punct] = match;
    if (string !== undefined) tokens.push({ kind: 'string', value: JSON.parse(string.replace(/\n/g, '\\n').replace(/\r/g, '\\r').replace(/\t/g, '\\t')) });
    else if (number !== undefined) tokens.push({ kind: 'number', value: Number(number) });
    else if (name !== undefined) tokens.push({ kind: 'name', value: name });
    else tokens.push({ kind: punct, value: punct });
  }
  if (text.slice(end).trim()) throw new SyntaxError(`unexpected input: ${text.slice(end).trim().slice(0, 30)}`);
  return tokens;
}

const WORDS = { true: true, false: false, null: null };

export function parseStatement(text) {
  const tokens = tokenize(text);
  let at = 0;
  const peek = () => tokens[at]?.kind;
  const take = (kind) => {
    if (peek() !== kind) throw new SyntaxError(`expected ${kind}, got ${tokens[at]?.value ?? 'end of statement'}`);
    return tokens[at++].value;
  };
  // Comma-separated items up to `close`, with an optional trailing comma.
  const list = (close, item) => {
    const items = [];
    while (peek() !== close) {
      items.push(item());
      if (peek() !== close) take(',');
    }
    take(close);
    return items;
  };
  const expression = (depth) => {
    if (depth > MAX_DEPTH) throw new SyntaxError('nested too deeply');
    const token = tokens[at++];
    if (!token) throw new SyntaxError('expression missing');
    if (token.kind === 'string' || token.kind === 'number') return { type: 'value', value: token.value };
    if (token.kind === '[') return { type: 'array', items: list(']', () => expression(depth + 1)) };
    if (token.kind === '{') {
      return { type: 'object', entries: list('}', () => {
        const key = peek() === 'string' ? take('string') : take('name');
        take(':');
        return [key, expression(depth + 1)];
      }) };
    }
    if (token.kind !== 'name') throw new SyntaxError(`unexpected ${token.value}`);
    if (Object.hasOwn(WORDS, token.value)) return { type: 'value', value: WORDS[token.value] };
    if (peek() !== '(') return { type: 'ref', name: token.value };
    take('(');
    return { type: 'call', name: token.value, args: list(')', () => expression(depth + 1)) };
  };
  const name = take('name');
  take('=');
  const value = expression(0);
  if (at !== tokens.length) throw new SyntaxError('text after the expression');
  return { name, value };
}

export function parseProgram(texts) {
  const statements = new Map();
  const errors = [];
  for (const text of texts) {
    try {
      const { name, value } = parseStatement(text);
      statements.set(name, value);
    } catch (err) {
      errors.push(`${err.message} in: ${text.slice(0, 50)}`);
    }
  }
  return { statements, errors };
}

// ---------------------------------------------------------------- 3. resolve
// `build(typeName, args, id)` turns a call into an element, or returns null.
export function resolve(statements, build) {
  const unresolved = new Set();
  const used = new Set();
  const errors = [];

  const evaluate = (node, id, seen) => {
    if (seen.size > MAX_DEPTH) return undefined;
    switch (node.type) {
      case 'value': return node.value;
      case 'array': return node.items.map((item, i) => evaluate(item, `${id}.${i}`, seen)).filter((v) => v !== undefined);
      case 'object': return Object.fromEntries(node.entries.filter(([k]) => k !== '__proto__').map(([k, v]) => [k, evaluate(v, `${id}.${k}`, seen)]));
      case 'call': return build(node.name, node.args.map((arg, i) => evaluate(arg, `${id}.${i}`, seen)), id) ?? undefined;
      default: return follow(node.name, seen);
    }
  };

  const follow = (name, seen) => {
    if (seen.has(name)) {
      errors.push(`cycle through ${name}`);
      return undefined;
    }
    if (!statements.has(name)) {
      unresolved.add(name);
      return undefined;
    }
    used.add(name);
    return evaluate(statements.get(name), name, new Set([...seen, name]));
  };

  const root = statements.has('root') ? follow('root', new Set()) : undefined;
  const orphaned = [...statements.keys()].filter((name) => !used.has(name));
  return { root: root ?? null, unresolved: [...unresolved], orphaned, errors };
}
