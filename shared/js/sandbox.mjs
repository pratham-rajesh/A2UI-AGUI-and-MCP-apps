// The same sandbox rules as shared/sandbox/sandbox.py, for the JavaScript codelabs.
// A test checks that the constants match. No imports, so the browser bundle can use it too.

export const CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'";
export const IFRAME_SANDBOX = 'allow-scripts';
export const MESSAGE_TYPE = 'genux:event';
export const MAX_PAYLOAD_BYTES = 2000;

export const FRAME_SDK_JS = "function genuxSend(action, payload) { parent.postMessage({type:'genux:event', action: action, payload: payload || {}}, '*'); }";

// The policy goes before every byte the model wrote (see inject_csp in the Python module).
export function injectCsp(document) {
  const meta = `<meta http-equiv="Content-Security-Policy" content="${CSP.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;')}">`;
  return '<!doctype html>' + meta + String(document).replace(/^\s*<!doctype[^>]*>/i, '');
}

// The single message shape. Whether the action name is allowed is the server's decision.
export function readEvent(message) {
  if (!message || typeof message !== 'object' || Array.isArray(message)) return null;
  if (Object.keys(message).some((k) => !['type', 'action', 'payload'].includes(k))) return null;
  if (message.type !== MESSAGE_TYPE || typeof message.action !== 'string') return null;
  const payload = message.payload === undefined ? {} : message.payload;
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null;
  if (new TextEncoder().encode(JSON.stringify(payload)).length > MAX_PAYLOAD_BYTES) return null;
  return { action: message.action, payload };
}
