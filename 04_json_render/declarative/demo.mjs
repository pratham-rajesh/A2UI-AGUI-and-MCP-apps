// node demo.mjs  ->  scripted/offline run of json-render declarative mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPT, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { renderTerminal } from '../common/terminal.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('04_json_render', 'declarative');
console.log(`model: ${modelLabel()}`);

const app = buildApp(getLLM(REPLIES, { delayMs: 5 }));
const { url, close } = await listen(app);
const browser = await openPage(url, { height: 1100 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await ask(page, PROMPT);
  console.log('\n== the stream (invalid first, then corrected)');
  console.log(app.state.log.map((l) => '  ' + l).join('\n'));
  console.log('  snapshots drawn by the page:', await page.evaluate(() => window.jrSnapshots));
  console.log(await ev.shot(page, 'screenshot.png'));

  console.log('\n== the same spec in a terminal');
  console.log(renderTerminal(app.state.spec));

  console.log('\n== action round trip');
  await page.getByRole('button', { name: 'Show details' }).click();
  await page.locator('table').waitFor();
  console.log('  table rows now on the page:', await page.locator('tbody tr').count());
  console.log(await ev.shot(page, 'screenshot_after_click.png'));

  console.log('\n== an action the server does not know');
  const refused = await page.evaluate(async () => {
    const res = await fetch('/action', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source: 'catalog', name: 'delete_everything' }) });
    return `${res.status} ${(await res.json()).error}`;
  });
  console.log('  ' + refused);
  ev.write('events.txt', [...app.state.log, '', ...(await page.locator('#log').innerText()).split('\n')].join('\n'));
  await browser.close();
}
await close();
