export type FocusState = 'focused' | 'neutral' | 'distracting' | 'away';

export interface SessionState {
  active: boolean;
  completed: boolean;
  goal: string;
  target_seconds: number;
  attention_score: number;
  focus_streak_seconds: number;
  focused_seconds: number;
  distracting_seconds: number;
  elapsed_seconds: number;
  application: string;
  title: string;
  state: FocusState;
  reason: string;
  reminder_id: number;
  vision_enabled: boolean;
  vision_status: string;
}

export interface Settings {
  api_key_configured: boolean;
  model: string;
  goal: string;
  duration: number;
  delay: number;
  save_history: boolean;
  vision_enabled: boolean;
  vision_status: string;
  theme_mode: 'light' | 'dark';
}

export class ApiError extends Error {
  constructor(message: string, readonly status = 0) {
    super(message);
    this.name = 'ApiError';
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError('无法连接到本地服务，请确认程序仍在运行');
  }
  const text = await response.text();
  let data: unknown = {};
  try { data = text ? JSON.parse(text) : {}; } catch { /* handled below */ }
  if (!response.ok) {
    const message = typeof data === 'object' && data !== null && 'error' in data
      ? String((data as { error: unknown }).error)
      : text || `请求失败（${response.status}）`;
    throw new ApiError(message, response.status);
  }
  return data as T;
}

export const api = {
  state: (signal?: AbortSignal) => request<SessionState>('/api/state', { signal }),
  settings: (signal?: AbortSignal) => request<Settings>('/api/settings', { signal }),
  start: (payload: { goal: string; duration: number; delay: number; save_history: boolean }) =>
    request<SessionState>('/api/session/start', { method: 'POST', body: JSON.stringify(payload) }),
  stop: () => request<SessionState>('/api/session/stop', { method: 'POST', body: '{}' }),
  saveApiKey: (apiKey: string) =>
    request<{ configured: boolean; available: boolean; message: string }>('/api/settings/api-key', {
      method: 'POST',
      body: JSON.stringify({ api_key: apiKey }),
    }),
  checkApiKey: () =>
    request<{ ok: boolean; message: string }>('/api/settings/check', { method: 'POST', body: '{}' }),
  setVisionEnabled: (enabled: boolean) =>
    request<{ vision_enabled: boolean; vision_status: string }>('/api/settings/vision', {
      method: 'POST', body: JSON.stringify({ enabled }),
    }),
  reportVisionStatus: (status: string) =>
    request<{ vision_enabled: boolean; vision_status: string }>('/api/vision/status', {
      method: 'POST', body: JSON.stringify({ status }),
    }),
  setThemeMode: (mode: 'light' | 'dark') =>
    request<{ theme_mode: 'light' | 'dark' }>('/api/settings/theme', {
      method: 'POST', body: JSON.stringify({ mode }),
    }),
};
