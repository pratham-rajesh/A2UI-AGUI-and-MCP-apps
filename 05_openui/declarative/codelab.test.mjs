import assert from 'node:assert/strict';
import test from 'node:test';
import { createLibrary, createParser, defineComponent } from '@openuidev/lang-core';
import { z } from 'zod';
import { ACTIONS, OPTIONS, buildApp, extraRules, onAction } from './app.mjs';
import { PROGRAM, PROMPT, REPLIES } from './scripted.mjs';
import { COMPONENTS, CORE_TYPES, catalogPrompt } from '../common/catalog.mjs';
import { splitStatements, tokenize } from '../common/lang.mjs';
import { ask, listen } from '../common/serve.mjs';
import { generate, parse, walk } from '../common/stream.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';
const types = (root) => { const out = []; walk(root, (n) => out.push(n.type)); return out; };

test('the tokenizer reads strings with escapes, numbers and punctuation', () => {
  const kinds = tokenize('a = T("x \\"y\\" (", -2.5, [true])').map((t) => t.kind);
  assert.deepEqual(kinds, ['name', '=', 'name', '(', 'string', ',', 'number', ',', '[', 'name', ']', ')']);
  assert.throws(() => tokenize('a = T(@)'), /unexpected input/);
});

test('a statement ends at a newline outside brackets and strings, and comments are dropped', () => {
  const { statements, rest } = splitStatements('// note\nroot = Stack([\n a,\n b ]) // why\na = Text("one\n// not a comment")\nb = Text("unfin');
  assert.equal(statements.length, 2);
  assert.ok(statements[1].includes('not a comment'));
  assert.equal(rest, 'b = Text("unfin');
});

test('the whole program resolves, including names used before they are defined', () => {
  const { root, errors } = parse(PROGRAM, OPTIONS);
  assert.deepEqual(errors, []);
  assert.deepEqual(types(root), ['Stack', 'Text', 'MetricCard', 'Chart', 'Button', 'Button']);
  assert.deepEqual(root.children[2].props.labels, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']);
});

test('while streaming, forward references fill in and nothing half-written is drawn', () => {
  const cut = (end) => parse(PROGRAM.slice(0, PROGRAM.indexOf(end)), OPTIONS, { complete: false });
  assert.deepEqual(types(cut('title = ').root), ['Stack']);
  assert.deepEqual(types(cut('week = ').root), ['Stack', 'Text', 'MetricCard']);
  assert.ok(!types(cut('days = ').root).includes('Chart'), 'the chart waits for its data');
  const half = parse('root = Stack([a])\na = Text("unfin', OPTIONS, { complete: false });
  assert.deepEqual([types(half.root), half.errors], [['Stack'], []]);
});

for (const [name, source, fragment] of [
  ['a name never defined', 'root = Stack([ghost])', 'ghost is used but never defined'],
  ['a cycle', 'root = Stack([a])\na = Stack([root])', 'cycle'],
  ['an unknown component', 'root = Stack([a])\na = Iframe("x")', 'not in the catalog'],
  ['an unknown action', 'root = Stack([a])\na = Button("x", "delete_all")', 'is not allowed'],
  ['an unclosed bracket', 'root = Stack([a)\n', 'in: root'],
  ['no root', 'a = Text("x")', 'no drawable root'],
  ['very deep nesting', `root = Text(${'['.repeat(40)}${']'.repeat(40)})`, 'nested too deeply'],
]) {
  test(`${name} is reported`, () => {
    const { errors } = parse(source, OPTIONS);
    assert.ok(errors.join(' ').includes(fragment), errors.join(' '));
  });
}

test('an object key cannot reach the prototype', () => {
  parse('root = Text({__proto__: {polluted: 1}})', OPTIONS);
  assert.equal({}.polluted, undefined);
});

// Agreement with the official parser on a few programs. It is not a full conformance suite.
test('the official parser reads the same trees', () => {
  const defined = CORE_TYPES.map((name) => defineComponent({
    name, description: name, component: null,
    props: name === 'Stack' ? z.object({ children: z.array(z.any()) }) : z.object(COMPONENTS[name].props.shape),
  }));
  const official = createParser(createLibrary({ components: defined, root: 'Stack' }).toJSONSchema(), 'Stack');
  const shape = (type, props, children) => ({ type, props, children });
  const mine = (n) => shape(n.type, n.props, n.children.map(mine));
  const theirs = (n) => {
    const { children = [], ...props } = n.props;
    return shape(n.typeName, props, children.map(theirs));
  };
  for (const source of [PROGRAM, 'root = Stack([Text("inline"), t])\nt = Table(["a"], [["b"], [2]])', 'root = Stack([a])\n// c\na = Text("q \\"x\\"", "caption")']) {
    assert.deepEqual(mine(parse(source, OPTIONS).root), theirs(official.parse(source).root));
  }
});

test('the broken program is explained to the model and the second one succeeds', async () => {
  const llm = new MockLLM(REPLIES);
  const { source, attempts } = await generate(llm, [], OPTIONS, () => {}, extraRules);
  assert.equal(source, PROGRAM);
  assert.match(attempts[0].errors.join(' '), /days is used but never defined/);
  assert.match(llm.calls[1].messages.at(-1).content, /days is used but never defined/);
  assert.ok(catalogPrompt(CORE_TYPES, ACTIONS).includes('Chart(kind, labels, values, title?)'));
});

test('an update is more OpenUI Lang, and it never duplicates', () => {
  const spec = { source: PROGRAM, tree: parse(PROGRAM, OPTIONS).root };
  const shown = onAction('catalog', 'show_details', {}, spec).spec;
  assert.equal(types(shown.tree).filter((t) => t === 'Table').length, 1);
  const twice = onAction('catalog', 'show_details', {}, shown).spec;
  assert.equal(types(twice.tree).filter((t) => t === 'Table').length, 1);
  assert.deepEqual(onAction('catalog', 'hide_details', {}, twice).spec.tree, spec.tree);
  assert.ok(onAction('catalog', 'delete_everything', {}, spec).error);
  assert.ok(onAction('frame', 'show_details', {}, spec).error);
});

for (const renderer of ['', '?renderer=dom']) {
  test(`buttons round-trip with the ${renderer ? 'DOM' : 'React'} renderer`, { skip: noBrowser }, async () => {
    const { url, close } = await listen(buildApp(new MockLLM(REPLIES.slice(1))));
    const browser = await openPage(url + renderer);
    try {
      const { page } = browser;
      await ask(page, PROMPT);
      assert.equal(await page.locator('table').count(), 0);
      await page.getByRole('button', { name: 'Show details' }).click();
      await page.locator('table').waitFor();
      assert.equal(await page.locator('tbody tr').count(), 3);
      await page.getByRole('button', { name: 'Hide details' }).click();
      await page.locator('table').waitFor({ state: 'detached' });
    } finally {
      await browser.close();
      await close();
    }
  });
}
