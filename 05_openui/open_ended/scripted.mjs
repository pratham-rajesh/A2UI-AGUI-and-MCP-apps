// The scripted model: a flavor picker, then a probe. The same two pages as in Part 04.
import { PICKER_HTML, PROBE_HTML } from '../../04_json_render/open_ended/scripted.mjs';

export { PICKER_HTML, PROBE_HTML };

// A JSON string literal is a valid OpenUI Lang string, so newlines and quotes survive.
export const artifact = (title, document) => `root = HtmlArtifact(${JSON.stringify(title)}, ${JSON.stringify(document)})`;

export const PROMPTS = ['Let me pick a new flavor', 'Now generate a page that tries to break out'];
export const REPLIES = [artifact('flavor picker', PICKER_HTML), artifact('sandbox probe', PROBE_HTML)];
