// The JavaScript twin of shared/llm.py: a scripted mock by default, a live client only when
// LIVE=1 and a key are both set in the environment. The key is read, never printed.

export class ScriptExhausted extends Error {
  name = 'ScriptExhausted';
}

const asReply = (item) => {
  if (typeof item === 'string') return { text: item, toolCalls: [] };
  const toolCalls = (item.toolCalls ?? []).map((c, i) => ({ id: c.id ?? `call_${i}`, name: c.name, arguments: c.arguments ?? {} }));
  return { text: item.text ?? '', toolCalls };
};

export class MockLLM {
  isLive = false;
  calls = [];

  constructor(replies, { chunkSize = 12, delayMs = 0 } = {}) {
    this.replies = replies.map(asReply);
    this.next = 0;
    this.chunkSize = chunkSize;
    this.delayMs = delayMs;
  }

  async complete(messages, tools) {
    this.calls.push({ messages: structuredClone(messages), tools });
    if (this.next >= this.replies.length) throw new ScriptExhausted(`script has ${this.replies.length} replies; call ${this.next + 1} has none`);
    return this.replies[this.next++];
  }

  // Yields the next reply's text in small chunks, like a streaming model.
  async *stream(messages) {
    const { text } = await this.complete(messages);
    for (let i = 0; i < text.length; i += this.chunkSize) {
      if (this.delayMs) await new Promise((resolve) => setTimeout(resolve, this.delayMs));
      yield text.slice(i, i + this.chunkSize);
    }
  }
}

export class OpenAICompatLLM {
  isLive = true;

  constructor(env = process.env) {
    this.key = env.API_KEY || env.OPENAI_API_KEY;
    this.base = env.BASE_URL || 'https://api.openai.com/v1';
    this.model = env.MODEL || 'gpt-4.1-mini';
  }

  async request(body) {
    const res = await fetch(`${this.base}/chat/completions`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: `Bearer ${this.key}` },
      body: JSON.stringify({ model: this.model, ...body }),
    });
    if (!res.ok) throw new Error(`model request failed with HTTP ${res.status}`);
    return res;
  }

  async complete(messages, tools) {
    const res = await this.request({ messages, ...(tools ? { tools } : {}) });
    const message = (await res.json()).choices[0].message;
    const toolCalls = (message.tool_calls ?? []).map((c) => ({ id: c.id, name: c.function.name, arguments: JSON.parse(c.function.arguments || '{}') }));
    return { text: message.content ?? '', toolCalls };
  }

  async *stream(messages) {
    const res = await this.request({ messages, stream: true });
    let buffer = '';
    for await (const chunk of res.body.pipeThrough(new TextDecoderStream())) {
      buffer += chunk;
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.startsWith('data: ') || line.includes('[DONE]')) continue;
        const text = JSON.parse(line.slice(6)).choices[0]?.delta?.content;
        if (text) yield text;
      }
    }
  }
}

export const liveEnabled = (env = process.env) => env.LIVE === '1' && Boolean(env.API_KEY || env.OPENAI_API_KEY);

export const getLLM = (replies, options) => (liveEnabled() ? new OpenAICompatLLM() : new MockLLM(replies, options));

export const modelLabel = () => (liveEnabled() ? 'live model' : 'scripted/offline model');
