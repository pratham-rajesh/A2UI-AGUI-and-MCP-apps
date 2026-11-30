import assert from 'node:assert/strict';
import test from 'node:test';
import { ACTIONS, DETAILS_ID, OPTIONS, SYSTEM, build, buildApp, extraRules, onAction } from './app.mjs';
import { GOOD_REPLY, PATCHES, PROMPT, REPLIES, add, lines } from './scripted.mjs';
import { CORE_TYPES, checkSpec, makeCatalog, renderable } from '../common/catalog.mjs';
import { ask, listen } from '../common/serve.mjs';
import { PatchStream, applyPatches, generateSpec, readPatch } from '../common/stream.mjs';
import { renderTerminal } from '../common/terminal.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';
const GOOD = applyPatches({ root: '', elements: {} }, PATCHES);

function collect() {
  const snapshots = [];
  const log = [];
  return { snapshots, log, emit: { spec: (s) => snapshots.push(s), log: (l) => log.push(l) } };
}

test('the prompt is generated from the catalog', () => {
  for (const word of [...CORE_TYPES, ...ACTIONS, 'RFC 6902']) assert.ok(SYSTEM.includes(word), word);
  assert.ok(!SYSTEM.includes('HtmlArtifact'));
});

test('why this codelab checks props itself: catalog.validate lets a wrong prop type through', () => {
  const wrong = { root: 'a', elements: { a: { type: 'MetricCard', props: { title: 1 }, children: [] } } };
  assert.equal(makeCatalog().validate(wrong).success, true);
  assert.ok(checkSpec(wrong).length > 0);
});

test('a patch split across chunks is applied only when its line is complete', () => {
  const stream = new PatchStream();
  const line = JSON.stringify(PATCHES[0]);
  assert.equal(stream.push(line.slice(0, 10)), false);
  assert.equal(stream.push(line.slice(10) + '\n'), true);
  assert.equal(stream.spec.root, 'main');
});

for (const [name, line] of [
  ['a path outside the spec', '{"op":"add","path":"/state/x","value":1}'],
  ['a prototype path', '{"op":"add","path":"/elements/__proto__/polluted","value":1}'],
  ['an operation outside the list', '{"op":"copy","path":"/root","from":"/elements"}'],
  ['a line that is not a patch', 'Sure! Here is your dashboard.'],
]) {
  test(`${name} is refused`, () => {
    assert.ok(readPatch(line).error);
    assert.equal({}.polluted, undefined);
  });
}

test('while streaming only the valid part is drawable', () => {
  const part = renderable({ root: 'main', elements: { ...GOOD.elements, sales: { type: 'MetricCard', props: {} } } }, OPTIONS);
  assert.deepEqual(part.elements.main.children, ['title', 'week', 'show', 'hide']);
  assert.equal(renderable({ root: 'main', elements: {} }, OPTIONS), null);
});

const withElement = (id, element) => ({ ...GOOD, elements: { ...GOOD.elements, [id]: element } });

for (const [name, spec, fragment] of [
  ['an unknown component', withElement('title', { type: 'Iframe', props: {} }), 'not in the catalog'],
  ['an unknown action', withElement('show', { type: 'Button', props: { label: 'x' }, on: { press: { action: 'delete_all' } } }), 'is not allowed'],
  ['extra action settings', withElement('show', { type: 'Button', props: { label: 'x' }, on: { press: { action: 'show_details', onSuccess: {} } } }), 'must be {"action": name}'],
  ['a watcher that would act without a press', withElement('title', { type: 'Text', props: { text: 'x' }, watch: {} }), 'watch is not allowed'],
  ['a state expression', withElement('title', { type: 'Text', props: { text: { $state: '/x' } } }), 'props.text'],
  ['a missing child', withElement('main', { type: 'Stack', props: {}, children: ['gone'] }), 'gone'],
  ['a cycle', withElement('main', { type: 'Stack', props: {}, children: ['main'] }), 'cycle'],
]) {
  test(`${name} is rejected`, () => {
    const errors = checkSpec(spec, OPTIONS);
    assert.ok(errors.join(' ').includes(fragment), errors.join(' '));
  });
}

test('the root rule is checked after the catalog rules', async () => {
  const flat = lines([{ op: 'add', path: '/root', value: 't' }, add('t', 'Text', { text: 'x' })]);
  const { spec, attempts } = await generateSpec(new MockLLM([flat]), [], OPTIONS, () => {}, extraRules, 1);
  assert.equal(spec, null);
  assert.deepEqual(attempts[0].errors, ['the root element must be a Stack']);
});

test('the invalid stream is explained to the model and the second attempt succeeds', async () => {
  const llm = new MockLLM(REPLIES);
  const { snapshots, log, emit } = collect();
  assert.deepEqual(await build(llm, PROMPT, emit), GOOD);
  assert.match(llm.calls[1].messages.at(-1).content, /elements\.sales\.props\.value/);
  assert.match(log[0], /rejected/);
  assert.match(log[1], /accepted/);
  assert.ok(snapshots.length > 5, 'the spec was drawn in steps');
  assert.ok(snapshots.every((s) => s.elements.sales?.props.value !== undefined || !s.elements.sales), 'the bad card was never drawn');
});

test('actions add and remove the table, never twice', () => {
  const shown = onAction('catalog', 'show_details', {}, GOOD);
  assert.equal(shown.patches.length, 2);
  assert.deepEqual(onAction('catalog', 'show_details', {}, shown.spec).patches, []);
  assert.deepEqual(onAction('catalog', 'hide_details', {}, shown.spec).spec, GOOD);
  assert.ok(!Object.hasOwn(GOOD.elements, DETAILS_ID), 'the input spec is not changed');
});

test('the server refuses unknown actions and the wrong source', () => {
  assert.ok(onAction('catalog', 'delete_everything', {}, GOOD).error);
  assert.ok(onAction('frame', 'show_details', {}, GOOD).error);
});

test('the same spec renders in a terminal', () => {
  const text = renderTerminal(GOOD);
  for (const word of ['Lemonade this week', '142', 'Fri', '[ Show details ]']) assert.ok(text.includes(word), word);
});

test('the endpoints refuse bad requests', async () => {
  const { url, close } = await listen(buildApp(new MockLLM([])));
  const post = (path, body, type = 'application/json') => fetch(url + path, { method: 'POST', headers: { 'content-type': type }, body });
  try {
    assert.equal((await post('ask', '{}', 'text/plain')).status, 415);
    assert.equal((await post('ask', 'x'.repeat(30_000))).status, 413);
    assert.equal((await post('action', '[1]')).status, 422);
    assert.equal((await post('action', '{"source":"catalog","name":"show_details"}')).status, 403); // no UI yet
    assert.match(await (await post('ask', '{"prompt":"x"}')).text(), /ScriptExhausted/);
  } finally {
    await close();
  }
});

test('buttons in the page round-trip through the server', { skip: noBrowser }, async () => {
  const app = buildApp(new MockLLM([GOOD_REPLY]));
  const { url, close } = await listen(app);
  const browser = await openPage(url);
  try {
    const { page } = browser;
    await ask(page, PROMPT);
    assert.equal(await page.locator('table').count(), 0);
    await page.getByRole('button', { name: 'Show details' }).click();
    await page.locator('table').waitFor();
    assert.equal(await page.locator('tbody tr').count(), 3);
    await page.getByRole('button', { name: 'Hide details' }).click();
    await page.locator('table').waitFor({ state: 'detached' });
    assert.deepEqual(app.state.log.slice(-2), ['accepted catalog action show_details', 'accepted catalog action hide_details']);
  } finally {
    await browser.close();
    await close();
  }
});
