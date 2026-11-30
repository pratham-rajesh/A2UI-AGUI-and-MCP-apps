// node demo.mjs  ->  scripted/offline run of json-render mixed mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPT, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { renderTerminal } from '../common/terminal.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('04_json_render', 'mixed');
console.log(`model: ${modelLabel()}`);
console.log('the mock waits 10 ms per 12-character chunk: the times below are not model latency');

const app = buildApp(getLLM(REPLIES, { delayMs: 10 }));
const { url, close } = await listen(app);
const browser = await openPage(url, { height: 1200 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await ask(page, PROMPT);
  console.log('\n== stream and first paint');
  console.log(app.state.log.map((l) => '  ' + l).join('\n'));

  const frame = page.frameLocator('iframe.genux-sandbox');
  const picked = page.locator('.metric .value');
  await frame.locator('body').evaluate(() => { window.kept = 'same frame'; });
  await frame.locator("button[data-price='3']").click();
  await page.locator('.metric .value', { hasText: '$3' }).waitFor();
  console.log('\n== pick in the generated frame -> server -> one patch');
  console.log('  selected price:', await picked.innerText());
  console.log('  frame was reloaded:', (await frame.locator('body').evaluate(() => window.kept)) !== 'same frame');
  console.log(await ev.shot(page, 'screenshot_picked.png'));

  await page.getByRole('button', { name: 'Clear pick' }).click();
  await page.locator('.metric .value', { hasText: 'none yet' }).waitFor();
  console.log('\n== catalog button -> server -> one patch');
  console.log('  selected price:', await picked.innerText());

  console.log('\n== the same spec in a terminal');
  console.log(renderTerminal(app.state.spec));
  ev.write('events.txt', (await page.locator('#log').innerText()));
  await browser.close();
}
await close();
