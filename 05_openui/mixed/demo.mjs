// node demo.mjs  ->  scripted/offline run of OpenUI mixed mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPT, REPLIES } from './scripted.mjs';
import { listen } from '../common/serve.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('05_openui', 'mixed');
console.log(`model: ${modelLabel()}`);
console.log('the mock waits 25 ms per 12-character chunk so the stream can be watched');

const app = buildApp(getLLM(REPLIES, { delayMs: 25 }));
const { url, close } = await listen(app);
const browser = await openPage(url, { height: 1500 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await page.fill('#prompt', PROMPT);
  await page.click('#send');
  await page.locator('.metric').waitFor();
  const midway = {
    status: await page.locator('#status').innerText(),
    frames: await page.locator('iframe.genux-sandbox').count(),
    characters: (await page.locator('#source').innerText()).length,
  };
  console.log('\n== while streaming');
  console.log(`  status ${midway.status}; catalog card drawn; generated frames: ${midway.frames}; raw source so far: ${midway.characters} characters`);
  console.log(await ev.shot(page, 'screenshot_streaming.png'));
  await page.locator('#status[data-status=finished]').waitFor();
  console.log('\n== finished');
  console.log(app.state.log.map((l) => '  ' + l).join('\n'));

  const frame = page.frameLocator('iframe.genux-sandbox');
  await frame.locator('body').evaluate(() => { window.kept = 'same frame'; });
  await frame.locator("button[data-price='3']").click();
  await page.locator('.metric .value', { hasText: '$3' }).waitFor();
  console.log('\n== pick in the generated frame -> server -> one new line');
  console.log('  ' + app.state.spec.source.split('\n').at(-1));
  console.log('  frame was reloaded:', (await frame.locator('body').evaluate(() => window.kept)) !== 'same frame');
  console.log(await ev.shot(page, 'screenshot_picked.png'));

  await page.getByRole('button', { name: 'Clear pick' }).click();
  await page.locator('.metric .value', { hasText: 'none yet' }).waitFor();
  console.log('\n== catalog button -> server -> one new line');
  console.log('  ' + app.state.spec.source.split('\n').at(-1));
  ev.write('events.txt', await page.locator('#log').innerText());
  await browser.close();
}
await close();
