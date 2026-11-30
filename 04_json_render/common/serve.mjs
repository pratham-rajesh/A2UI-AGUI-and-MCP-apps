// This part's page for the shared local server: json-render in the browser.

import { join } from 'node:path';
import { createApp as base } from '../../shared/js/serve.mjs';

export { PAGE_CSP, ask, listen } from '../../shared/js/serve.mjs';

export const createApp = (lab) => base({ ...lab, entry: join(import.meta.dirname, 'web.mjs') });
