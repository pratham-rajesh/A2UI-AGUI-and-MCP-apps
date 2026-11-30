// Saved run evidence (runs/<part>/<mode>/) and the headless browser used to make it.
// If no browser is available, openPage returns null and the caller records a skip.

import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const RUNS = resolve(import.meta.dirname, '../../runs');

export function evidence(part, mode) {
  const dir = join(RUNS, part, mode);
  mkdirSync(dir, { recursive: true });
  return {
    write: (name, text) => writeFileSync(join(dir, name), text, 'utf-8'),
    async shot(page, name) {
      if (!page) return `SKIPPED screenshot ${name} (no browser)`;
      await page.screenshot({ path: join(dir, name), fullPage: true });
      return `saved runs/${part}/${mode}/${name}`;
    },
  };
}

export async function openPage(url, { width = 820, height = 900 } = {}) {
  try {
    const { chromium } = await import('playwright');
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width, height } });
    if (url) await page.goto(url);
    return { page, close: () => browser.close() };
  } catch (err) {
    if (/Executable doesn't exist|Cannot find package/.test(String(err.message))) return null;
    throw err;
  }
}

export async function browserAvailable() {
  const opened = await openPage();
  await opened?.close();
  return Boolean(opened);
}
