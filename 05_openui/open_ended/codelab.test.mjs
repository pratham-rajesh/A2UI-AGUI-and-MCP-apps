import assert from 'node:assert/strict';
import test from 'node:test';
import { OPTIONS, buildApp, makeOnAction } from './app.mjs';
import { PICKER_HTML, PROBE_HTML, PROMPTS, artifact } from './scripted.mjs';
import { MAX_HTML } from '../common/catalog.mjs';
import { ask, listen } from '../common/serve.mjs';
import { generate, parse } from '../common/stream.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';

test('the page survives the trip through a string literal unchanged', () => {
  const { root, errors } = parse(artifact('t', PICKER_HTML), OPTIONS);
  assert.deepEqual(errors, []);
  assert.equal(root.props.document, PICKER_HTML);
});

test('a half-streamed document is never drawn', () => {
  const source = artifact('t', PICKER_HTML);
  assert.equal(parse(source.slice(0, source.length / 2), OPTIONS, { complete: false }).root, null);
});

test('an oversized or empty document is refused', () => {
  for (const document of ['', 'x'.repeat(MAX_HTML + 1)]) assert.equal(parse(artifact('t', document), OPTIONS).root, null);
});

test('a reply that is not OpenUI Lang is corrected', async () => {
  const llm = new MockLLM(['<p>just html</p>', artifact('t', '<p>x</p>')]);
  assert.equal((await generate(llm, [], OPTIONS)).tree.type, 'HtmlArtifact');
  assert.equal(llm.calls.length, 2);
});

test('the server checks the action name and its value', () => {
  const onAction = makeOnAction();
  assert.match(onAction('frame', 'delete_everything', {}).error, /not allowed/);
  assert.match(onAction('catalog', 'pick', { flavor: 'mint' }).error, /not allowed/);
  assert.match(onAction('frame', 'pick', { flavor: 'petrol' }).error, /flavor must be/);
  assert.match(onAction('frame', 'pick', { flavor: 'mint' }).message, /1 so far/);
});

async function inPage(html, work) {
  const app = buildApp(new MockLLM([artifact('t', html)], { chunkSize: 80 }));
  const { url, close } = await listen(app);
  const browser = await openPage(url);
  try {
    await ask(browser.page, PROMPTS[0]);
    await work(browser.page, app, browser.page.frameLocator('iframe.genux-sandbox'));
  } finally {
    await browser.close();
    await close();
  }
}

test('a click inside the frame reaches the server', { skip: noBrowser }, () =>
  inPage(PICKER_HTML, async (page, app, frame) => {
    await frame.locator("button[data-flavor='mint']").click();
    await page.locator('#note', { hasText: 'recorded your vote for mint' }).waitFor();
    assert.equal(await page.locator('iframe.genux-sandbox').getAttribute('sandbox'), 'allow-scripts');
    assert.equal(await page.locator('button[data-flavor]').count(), 0);
  }));

test('the probe is contained and its action refused', { skip: noBrowser }, () =>
  inPage(PROBE_HTML, async (page, app, frame) => {
    await frame.locator('li', { hasText: 'network:' }).waitFor();
    await page.locator('#note', { hasText: 'not allowed' }).waitFor();
    assert.deepEqual((await frame.locator('li').allInnerTexts()).sort(), ['host DOM: blocked', 'network: blocked', 'storage: blocked']);
    assert.ok(app.state.log.some((l) => l.startsWith('refused frame action delete_everything')));
  }));
