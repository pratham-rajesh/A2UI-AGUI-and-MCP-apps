import assert from 'node:assert/strict';
import test from 'node:test';
import { TOOLS, buildApp, pick, specFor } from './app.mjs';
import { CHART, METRIC, PROMPTS, REPLIES, call } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';

test('each tool takes its JSON Schema from the Zod props', () => {
  assert.deepEqual(TOOLS.map((t) => t.function.name), ['MetricCard', 'Chart', 'Table']);
  assert.deepEqual(TOOLS[0].function.parameters.required, ['title', 'value']);
  assert.equal(TOOLS[0].function.parameters.additionalProperties, false);
});

test('a good call becomes a one-element spec', () => {
  assert.deepEqual(specFor('MetricCard', METRIC).spec.elements.only.props, METRIC);
});

for (const [name, type, props, fragment] of [
  ['an unregistered component', 'Iframe', {}, 'not in the catalog'],
  ['a missing prop', 'MetricCard', { title: 'x' }, 'props.value'],
  ['a wrong type', 'MetricCard', { title: 'x', value: 5 }, 'props.value'],
  ['an extra prop', 'MetricCard', { ...METRIC, onclick: 'x' }, 'Unrecognized key'],
  ['mismatched series', 'Chart', { ...CHART, values: [1] }, '5 labels but 1 values'],
  ['a component outside this mode', 'HtmlArtifact', { title: 'x', html: '<p>' }, 'not in the catalog'],
]) {
  test(`${name} is rejected with a readable reason`, () => {
    const { spec, errors } = specFor(type, props);
    assert.equal(spec, null);
    assert.ok(errors.join(' ').includes(fragment), errors.join(' '));
  });
}

test('the correction loop sends the reason back and recovers', async () => {
  const llm = new MockLLM(REPLIES.slice(1));
  assert.equal((await pick(llm, 'chart')).elements.only.props.kind, 'bar');
  assert.match(llm.calls[1].messages.at(-1).content, /Rejected: elements\.only\.props\.kind/);
});

test('it gives up after three attempts', async () => {
  const llm = new MockLLM(['no', 'no', call('Nope', {})]);
  assert.equal(await pick(llm, 'x'), null);
  assert.equal(llm.calls.length, 3);
});

test('the page draws the picked component and keeps markup as text', { skip: noBrowser }, async () => {
  const hostile = call('MetricCard', { title: '<img src=x>', value: '<b>1</b>' });
  const { url, close } = await listen(buildApp(new MockLLM([REPLIES[0], hostile])));
  const browser = await openPage(url);
  try {
    await ask(browser.page, PROMPTS[0]);
    assert.match(await browser.page.locator('#view').innerText(), /142/);
    await ask(browser.page, 'again');
    assert.match(await browser.page.locator('#view').innerText(), /<img src=x>/);
    assert.equal(await browser.page.locator('#view img, #view b').count(), 0);
  } finally {
    await browser.close();
    await close();
  }
});
