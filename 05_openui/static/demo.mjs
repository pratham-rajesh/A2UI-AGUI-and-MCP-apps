// node demo.mjs  ->  scripted/offline run of OpenUI static mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPT, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('05_openui', 'static');
console.log(`model: ${modelLabel()}`);

const app = buildApp(getLLM(REPLIES));
const { url, close } = await listen(app);
const browser = await openPage(url + '?renderer=dom', { height: 600 });
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  const { page } = browser;
  await ask(page, PROMPT);
  console.log('\n== ' + PROMPT);
  console.log('  program:', app.state.spec.source);
  console.log('  DOM renderer draws: ' + (await page.locator('#view').innerText()).replace(/\n+/g, ' | '));
  console.log(await ev.shot(page, 'screenshot.png'));
  console.log('\n== server log\n' + app.state.log.map((l) => '  ' + l).join('\n'));
  await browser.close();
}
await close();
