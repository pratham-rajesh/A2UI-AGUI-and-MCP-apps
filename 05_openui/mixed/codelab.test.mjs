import assert from 'node:assert/strict';
import test from 'node:test';
import { OPTIONS, buildApp, extraRules, onAction } from './app.mjs';
import { CATALOG_PART, PROGRAM, PROMPT, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { generate, parse } from '../common/stream.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';
const spec = { source: PROGRAM, tree: parse(PROGRAM, OPTIONS).root };

test('the catalog part is drawable before the HtmlArtifact line arrives', () => {
  const early = parse(CATALOG_PART, OPTIONS, { complete: false });
  assert.deepEqual(early.root.children.map((c) => c.id), ['title', 'picked', 'demand', 'clear']);
  assert.deepEqual(early.unresolved, ['explorer']);
});

test('the page needs a Stack root, exactly one HtmlArtifact and the picked card', () => {
  assert.deepEqual(extraRules(spec.tree), []);
  const none = parse('root = Stack([])', OPTIONS).root;
  assert.deepEqual(extraRules(none), ['need exactly one HtmlArtifact, found 0', 'need a MetricCard named picked']);
});

test('a missing region is explained and corrected', async () => {
  const without = CATALOG_PART.replace(', explorer', '');
  const llm = new MockLLM([without, PROGRAM]);
  assert.ok((await generate(llm, [], OPTIONS, () => {}, extraRules)).tree);
  assert.match(llm.calls[1].messages.at(-1).content, /exactly one HtmlArtifact/);
});

test('each source has its own actions and values are checked', () => {
  const picked = onAction('frame', 'price_pick', { price: 2.5 }, spec);
  assert.equal(picked.update, 'picked = MetricCard("Selected price", "$2.5")');
  assert.equal(picked.spec.tree.children[1].props.value, '$2.5');
  assert.equal(onAction('catalog', 'reset_pick', {}, picked.spec).spec.tree.children[1].props.value, 'none yet');
  for (const [from, name, payload] of [['frame', 'reset_pick', {}], ['catalog', 'price_pick', { price: 3 }], ['frame', 'buy', {}], ['frame', 'price_pick', { price: '3' }]]) {
    assert.ok(onAction(from, name, payload, spec).error, `${from} ${name}`);
  }
});

test('a pick changes one card and leaves the frame alone', { skip: noBrowser }, async () => {
  const { url, close } = await listen(buildApp(new MockLLM(REPLIES, { chunkSize: 40 })));
  const browser = await openPage(url, { height: 1200 });
  try {
    const { page } = browser;
    await ask(page, PROMPT);
    assert.match(await page.locator('#source').innerText(), /root = Stack/);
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
