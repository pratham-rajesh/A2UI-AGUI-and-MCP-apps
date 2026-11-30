import assert from 'node:assert/strict';
import test from 'node:test';
import { OPTIONS, build, buildApp, extraRules, onAction } from './app.mjs';
import { PATCHES, PROMPT, REPLIES, lines } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { applyPatches, generateSpec } from '../common/stream.mjs';
import { renderTerminal } from '../common/terminal.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';
const SPEC = applyPatches({ root: '', elements: {} }, PATCHES);

test('catalog content is drawable before the HTML element has arrived', async () => {
  const seen = [];
  const log = [];
  await build(new MockLLM(REPLIES), PROMPT, { spec: (s) => seen.push(Object.keys(s.elements)), log: (l) => log.push(l) });
  const firstWithFrame = seen.findIndex((ids) => ids.includes('explorer'));
  assert.ok(firstWithFrame > 3 && seen[firstWithFrame - 1].includes('picked'));
  const [, first, total] = log.at(-1).match(/chunk (\d+) of (\d+)/);
  assert.ok(Number(first) < Number(total) / 4, log.at(-1));
});

test('the page needs exactly one HtmlArtifact and the picked card', () => {
  assert.deepEqual(extraRules(SPEC), []);
  const none = { root: 'main', elements: { main: { type: 'Stack', props: {}, children: [] } } };
  assert.deepEqual(extraRules(none), ['need exactly one HtmlArtifact, found 0', 'need a MetricCard with id picked']);
  const two = { ...SPEC, elements: { ...SPEC.elements, second: SPEC.elements.explorer } };
  assert.match(extraRules(two)[0], /found 2/);
});

test('a missing region is explained and corrected', async () => {
  const without = lines(PATCHES.slice(0, -1).map((p) => (p.path === '/elements/main' ? { ...p, value: { ...p.value, children: ['title', 'picked', 'demand', 'clear'] } } : p)));
  const llm = new MockLLM([without, ...REPLIES]);
  const { spec } = await generateSpec(llm, [], OPTIONS, () => {}, extraRules);
  assert.ok(spec);
  assert.match(llm.calls[1].messages.at(-1).content, /exactly one HtmlArtifact/);
});

test('each source has its own actions and values are checked', () => {
  assert.deepEqual(onAction('frame', 'price_pick', { price: 2.5 }, SPEC).patches, [{ op: 'replace', path: '/elements/picked/props/value', value: '$2.5' }]);
  assert.equal(onAction('catalog', 'reset_pick', {}, SPEC).spec.elements.picked.props.value, 'none yet');
  for (const [source, name, payload] of [['frame', 'reset_pick', {}], ['catalog', 'price_pick', { price: 3 }], ['frame', 'buy', {}], ['frame', 'price_pick', { price: '3' }], ['frame', 'price_pick', { price: 99 }]]) {
    assert.ok(onAction(source, name, payload, SPEC).error, `${source} ${name}`);
  }
});

test('a terminal shows the catalog part and says what it cannot show', () => {
  const text = renderTerminal(SPEC, 90);
  assert.ok(text.includes('Selected price') && text.includes('needs a browser') && !text.includes('<'));
});

test('a pick changes one card and leaves the frame alone', { skip: noBrowser }, async () => {
  const { url, close } = await listen(buildApp(new MockLLM(REPLIES)));
  const browser = await openPage(url, { height: 1200 });
  try {
    const { page } = browser;
    await ask(page, PROMPT);
    const frame = page.frameLocator('iframe.genux-sandbox');
    await frame.locator('body').evaluate(() => { window.kept = 'same frame'; });
    await frame.locator("button[data-price='3']").click();
    await page.locator('.metric .value', { hasText: '$3' }).waitFor();
    assert.equal(await frame.locator('body').evaluate(() => window.kept), 'same frame');
    await page.getByRole('button', { name: 'Clear pick' }).click();
    await page.locator('.metric .value', { hasText: 'none yet' }).waitFor();
  } finally {
    await browser.close();
    await close();
  }
});
