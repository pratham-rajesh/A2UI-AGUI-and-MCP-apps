// node demo.mjs  ->  scripted/offline run of json-render static mode, plus saved evidence.
import { buildApp } from './app.mjs';
import { PROMPTS, REPLIES } from './scripted.mjs';
import { ask, listen } from '../common/serve.mjs';
import { renderTerminal } from '../common/terminal.mjs';
import { evidence, openPage } from '../../shared/js/evidence.mjs';
import { getLLM, modelLabel } from '../../shared/js/llm.mjs';

const ev = evidence('04_json_render', 'static');
console.log(`model: ${modelLabel()}`);

const app = buildApp(getLLM(REPLIES));
const { url, close } = await listen(app);
const browser = await openPage(url);
if (!browser) {
  console.log('SKIPPED browser steps (no browser)');
} else {
  for (const [i, prompt] of PROMPTS.entries()) {
    await ask(browser.page, prompt);
    console.log(`\n== ${prompt}`);
    console.log('  page draws: ' + (await browser.page.locator('#view').innerText()).replace(/\n+/g, ' | '));
    console.log(await ev.shot(browser.page, `screenshot_${i + 1}.png`));
    console.log('  same spec in a terminal:');
    console.log(renderTerminal(app.state.spec));
  }
  console.log('\n== server log\n' + app.state.log.map((l) => '  ' + l).join('\n'));
  await browser.close();
}
await close();
