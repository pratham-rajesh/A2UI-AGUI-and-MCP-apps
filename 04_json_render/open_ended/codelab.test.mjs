import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import test from 'node:test';
import { OPTIONS, build, buildApp, makeOnAction } from './app.mjs';
import { PICKER_HTML, PROBE_HTML, PROMPTS, artifactReply } from './scripted.mjs';
import { MAX_HTML, checkSpec } from '../common/catalog.mjs';
import { ask, listen } from '../common/serve.mjs';
import { browserAvailable, openPage } from '../../shared/js/evidence.mjs';
import { MockLLM } from '../../shared/js/llm.mjs';
import * as sandbox from '../../shared/js/sandbox.mjs';

const noBrowser = !(await browserAvailable()) && 'no browser';
const quiet = { spec: () => {}, log: () => {} };
const element = (type, props) => ({ root: 'a', elements: { a: { type, props, children: [] } } });

test('the JavaScript sandbox constants match the Python ones', () => {
  const root = resolve(import.meta.dirname, '../..');
  const python = JSON.parse(execFileSync(process.env.PYTHON ?? 'python', ['-c',
    'import json; from shared.sandbox import sandbox as s; print(json.dumps([s.CSP, s.IFRAME_SANDBOX, s.MESSAGE_TYPE, s.MAX_PAYLOAD_BYTES, s.FRAME_SDK_JS, s.inject_csp("<!DOCTYPE html><p>x")]))',
  ], { cwd: root, encoding: 'utf-8' }));
  assert.deepEqual(python, [sandbox.CSP, sandbox.IFRAME_SANDBOX, sandbox.MESSAGE_TYPE, sandbox.MAX_PAYLOAD_BYTES, sandbox.FRAME_SDK_JS, sandbox.injectCsp('<!DOCTYPE html><p>x')]);
});

test('the policy comes before anything the model wrote', () => {
  const out = sandbox.injectCsp('<script>early()</script><head></head>');
  assert.ok(out.indexOf('Content-Security-Policy') < out.indexOf('early()'));
});

test('only the one message shape is read', () => {
  const ok = { type: 'genux:event', action: 'pick', payload: { flavor: 'mint' } };
  assert.deepEqual(sandbox.readEvent(ok), { action: 'pick', payload: { flavor: 'mint' } });
  for (const bad of [null, 'pick', { ...ok, type: 'other' }, { ...ok, extra: 1 }, { ...ok, action: 5 }, { ...ok, payload: [] }, { ...ok, payload: { x: 'y'.repeat(3000) } }]) {
    assert.equal(sandbox.readEvent(bad), null);
  }
});

test('only an HtmlArtifact of a sane size is accepted', () => {
  assert.deepEqual(checkSpec(element('HtmlArtifact', { title: 't', html: '<p>x</p>' }), OPTIONS), []);
  assert.ok(checkSpec(element('HtmlArtifact', { title: 't', html: 'x'.repeat(MAX_HTML + 1) }), OPTIONS).length);
  assert.ok(checkSpec(element('HtmlArtifact', { title: 't', html: '' }), OPTIONS).length);
  assert.ok(checkSpec(element('Text', { text: 'x' }), OPTIONS)[0].includes('not in the catalog'));
});

test('a non-artifact reply is corrected', async () => {
  const llm = new MockLLM(['<p>just html</p>', artifactReply('t', '<p>x</p>')]);
  assert.equal((await build(llm, 'x', quiet)).elements.art.type, 'HtmlArtifact');
  assert.match(llm.calls[1].messages.at(-1).content, /not a patch line/);
});

test('the server checks the action name and its value', () => {
  const onAction = makeOnAction();
  assert.match(onAction('frame', 'delete_everything', {}).error, /not allowed/);
  assert.match(onAction('catalog', 'pick', { flavor: 'mint' }).error, /not allowed/);
  assert.match(onAction('frame', 'pick', { flavor: 'petrol' }).error, /flavor must be/);
  assert.match(onAction('frame', 'pick', { flavor: 'mint' }).message, /1 so far/);
});

async function inPage(replies, work) {
  const app = buildApp(new MockLLM(replies));
  const { url, close } = await listen(app);
  const browser = await openPage(url);
  try {
    await ask(browser.page, PROMPTS[0]);
    return await work(browser.page, app, browser.page.frameLocator('iframe.genux-sandbox'));
  } finally {
    await browser.close();
    await close();
  }
}

test('a click inside the frame reaches the server', { skip: noBrowser }, () =>
  inPage([artifactReply('picker', PICKER_HTML)], async (page, app, frame) => {
    await frame.locator("button[data-flavor='mint']").click();
    await page.locator('#note', { hasText: 'recorded your vote for mint' }).waitFor();
    assert.equal(await page.locator('iframe.genux-sandbox').getAttribute('sandbox'), 'allow-scripts');
    assert.equal(await page.locator('button[data-flavor]').count(), 0, 'no model markup in the host page');
  }));

test('the probe is contained and its action refused', { skip: noBrowser }, () =>
  inPage([artifactReply('probe', PROBE_HTML)], async (page, app, frame) => {
    await frame.locator('li', { hasText: 'network:' }).waitFor();
    await page.locator('#note', { hasText: 'not allowed' }).waitFor();
    assert.deepEqual((await frame.locator('li').allInnerTexts()).sort(), ['host DOM: blocked', 'network: blocked', 'storage: blocked']);
    assert.ok(app.state.log.some((l) => l.startsWith('refused frame action delete_everything')));
  }));

test('the frame cannot leave by navigating itself', { skip: noBrowser }, async () => {
  const hits = [];
  const trap = createServer((req, res) => { hits.push(req.url); res.end('outside'); });
  await new Promise((done) => trap.listen(0, '127.0.0.1', done));
  const to = `http://127.0.0.1:${trap.address().port}`;
  try {
    const leaving = artifactReply('leaver', `<p>x</p><script>setTimeout(() => { location.href = '${to}/leak?d=1' }, 50)</script>`);
    await inPage([leaving], async (page) => {
      const control = await page.context().browser().newPage();
      await control.goto(`${to}/control`); // the trap does answer, so silence means "blocked"
      await control.close();
      await page.waitForTimeout(1000);
    });
    assert.deepEqual(hits.filter((h) => h !== '/favicon.ico'), ['/control']);
  } finally {
    trap.closeAllConnections();
    trap.close();
  }
});
