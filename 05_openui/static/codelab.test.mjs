import assert from 'node:assert/strict';
import test from 'node:test';
import { OPTIONS, SYSTEM, buildApp, oneLine } from './app.mjs';
import { BAD, GOOD, PROMPT, REPLIES } from './scripted.mjs';
import { signature } from '../common/catalog.mjs';
import { ask, listen } from '../common/serve.mjs';
import { generate, parse } from '../common/stream.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';

test('the argument order in the prompt comes from the schema', () => {
  assert.equal(signature('MetricCard'), 'MetricCard(title, value, delta?)');
  assert.ok(SYSTEM.includes(signature('MetricCard')) && !SYSTEM.includes('Table('));
});

test('one line becomes one element with named props', () => {
  assert.deepEqual(parse(GOOD, OPTIONS).root, { type: 'MetricCard', id: 'root', props: { title: 'Cups sold this week', value: '142', delta: '+8%' }, children: [] });
});

for (const [name, source, fragment] of [
  ['a wrong type', BAD, 'value'],
  ['too many arguments', 'root = MetricCard("a","b","c","d")', 'takes 3 arguments'],
  ['a component outside this mode', 'root = Text("x")', 'not in the catalog'],
  ['plain prose', 'Here you go!', 'in: Here you go!'],
]) {
  test(`${name} is reported`, () => {
    const { root, errors } = parse(source, OPTIONS);
    assert.equal(root, null);
    assert.ok(errors.join(' ').includes(fragment), errors.join(' '));
  });
}

test('the correction loop sends the reason back and recovers', async () => {
  const llm = new MockLLM(REPLIES);
  const { source, attempts } = await generate(llm, [], OPTIONS, () => {}, oneLine);
  assert.equal(source, GOOD);
  assert.equal(attempts.length, 2);
  assert.match(llm.calls[1].messages.at(-1).content, /expected string/);
});

test('the DOM renderer draws the card and keeps markup as text', { skip: noBrowser }, async () => {
  const hostile = 'root = MetricCard("<img src=x>", "<b>1</b>")';
  const { url, close } = await listen(buildApp(new MockLLM([GOOD, hostile])));
  const browser = await openPage(url + '?renderer=dom');
  try {
    await ask(browser.page, PROMPT);
    assert.match(await browser.page.locator('#view').innerText(), /142/);
    await ask(browser.page, 'again');
    assert.match(await browser.page.locator('#view').innerText(), /<img src=x>/);
    assert.equal(await browser.page.locator('#view img, #view b').count(), 0);
  } finally {
    await browser.close();
    await close();
  }
});
