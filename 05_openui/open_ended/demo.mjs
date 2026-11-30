// node demo.mjs  ->  scripted/offline run of OpenUI open-ended mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPTS, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('05_openui', 'open_ended');
console.log(`model: ${modelLabel()}`);

const app = buildApp(getLLM(REPLIES, { chunkSize: 60 }));
const { url, close } = await listen(app);
const browser = await openPage(url, { height: 1100 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await ask(page, PROMPTS[0]);
  console.log('\n== the program (start)');
  console.log('  ' + app.state.spec.source.slice(0, 100) + ' …');
  await page.frameLocator('iframe.genux-sandbox').locator("button[data-flavor='mint']").click();
  await page.locator('#note', { hasText: 'recorded' }).waitFor();
  console.log('\n== a click inside the generated page');
  console.log('  ' + (await page.locator('#note').innerText()));
  console.log(await ev.shot(page, 'screenshot.png'));

  await ask(page, PROMPTS[1]);
  const frame = page.frameLocator('iframe.genux-sandbox');
  await frame.locator('li', { hasText: 'network:' }).waitFor();
  await page.locator('#note', { hasText: 'not allowed' }).waitFor();
  console.log("\n== the probe's own report");
  for (const line of await frame.locator('li').allInnerTexts()) console.log('  ' + line);
  console.log('  page says:', await page.locator('#note').innerText());
  console.log(await ev.shot(page, 'screenshot_probe.png'));

  console.log('\n== server log\n' + app.state.log.map((l) => '  ' + l).join('\n'));
  ev.write('events.txt', app.state.log.join('\n'));
  await browser.close();
}
await close();
