import { getToken } from '@/utils/auth';
import type { StreamEvent } from './types';

const base = '/erp-assistant';

async function errorMessage(response: Response) {
  const result = await response.json().catch(() => ({}));
  return typeof result.detail === 'string' ? result.detail : `助理请求失败（HTTP ${response.status}）`;
}

export async function assistantRequest<T>(path: string, body?: object, signal?: AbortSignal): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch(base + path, {
    method: body ? 'POST' : 'GET',
    headers,
    body: body ? JSON.stringify(body) : undefined,
    signal
  });
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json();
}

export async function chatEvents(question: string, sessionId: string, signal: AbortSignal,
  handleEvent: (event: StreamEvent) => void) {
  const response = await fetch(base + '/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, sessionId, token: getToken() }),
    signal
  });
  if (!response.ok) throw new Error(await errorMessage(response));
  if (!response.body || !response.headers.get('Content-Type')?.includes('text/event-stream')) {
    throw new Error('助理没有返回事件流');
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let terminal = false;
  try {
    while (!terminal) {
      const { value, done } = await reader.read();
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? '';
      for (const frame of frames) {
        const data = frame.split(/\r?\n/).filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trim()).join('\n');
        if (!data) continue;
        const event = JSON.parse(data) as StreamEvent;
        handleEvent(event);
        if (['done', 'cancelled', 'error'].includes(event.type)) {
          terminal = true;
          break;
        }
      }
      if (done) break;
    }
    if (!terminal) throw new Error('连接已中断。本轮可以重试');
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}
