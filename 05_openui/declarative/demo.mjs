// node demo.mjs  ->  scripted/offline run of OpenUI declarative mode, plus saved evidence.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { buildApp } from './app.mjs';
import { PROMPT, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { walk } from '../common/stream.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

// The same tree as a flat JSON element map, the form json-render uses.
function asElementMap(tree) {
  const elements = {};
  walk(tree, (n) => { elements[n.id] = { type: n.type, props: n.props, children: n.children.map((c) => c.id) }; });
  return { root: tree.id, elements };
}

function countTokens(texts) {
  const dir = mkdtempSync(join(tmpdir(), 'genux-'));
  const file = join(dir, 'texts.json');
  writeFileSync(file, JSON.stringify(texts), 'utf-8');
  try {
    return execFileSync(process.env.PYTHON ?? 'python', [join(import.meta.dirname, 'tokens.py'), file], { encoding: 'utf-8' }).trimEnd();
  } catch {
    return 'SKIPPED token count: Python is not available';
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const ev = evidence('05_openui', 'declarative');
console.log(`model: ${modelLabel()}`);

const app = buildApp(getLLM(REPLIES, { delayMs: 5 }));
const { url, close } = await listen(app);
const browser = await openPage(url, { height: 1300 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await ask(page, PROMPT);
  console.log('\n== the stream (missing definition first, then corrected)');
  console.log(app.state.log.map((l) => '  ' + l).join('\n'));
  console.log('  trees drawn by the page:', await page.evaluate(() => window.snapshots));
  const { source, tree } = app.state.spec;
  console.log(await ev.shot(page, 'screenshot_react.png'));

  console.log('\n== action round trip (React renderer)');
  await page.getByRole('button', { name: 'Show details' }).click();
  await page.locator('table').waitFor();
  console.log('  table rows now on the page:', await page.locator('tbody tr').count());
  console.log('  the update the server wrote:');
  console.log(app.state.spec.source.split('\n').slice(-2).map((l) => '    ' + l).join('\n'));

  console.log('\n== token comparison for the same dashboard');
  const map = asElementMap(tree);
  const patches = [{ op: 'add', path: '/root', value: map.root }, ...Object.entries(map.elements).map(([id, value]) => ({ op: 'add', path: `/elements/${id}`, value }))];
  console.log(countTokens({
    'OpenUI Lang': source.trimEnd(),
    'JSON element map (compact)': JSON.stringify(map),
    'JSON patch lines': patches.map((p) => JSON.stringify(p)).join('\n'),
  }));
  console.log('  (one small example, not a benchmark)');

  const dom = await browser.page.context().browser().newPage({ viewport: { width: 820, height: 1300 } });
  const second = buildApp(getLLM(REPLIES.slice(1)));
  const other = await listen(second);
  await dom.goto(other.url + '?renderer=dom');
  await ask(dom, PROMPT);
  console.log('\n== the same program in the DOM renderer');
  console.log('  ' + (await dom.locator('#view').innerText()).replace(/\n+/g, ' | '));
  console.log(await ev.shot(dom, 'screenshot_dom.png'));
  await other.close();

  ev.write('events.txt', app.state.log.join('\n'));
  await browser.close();
}
await close();
