const API_BASE = '/api';

async function request(method, path, body = null) {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json' },
  };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(`${API_BASE}${path}`, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || err.detail || 'Request failed');
  }
  return res.json();
}

export const api = {
  health: () => request('GET', '/health'),
  languages: () => request('GET', '/languages'),
  analyze: (code, language, file_name) =>
    request('POST', '/analyze', { code, language, file_name }),
  chat: (message, code, language, file_name, session_id) =>
    request('POST', '/chat', { message, code, language, file_name, session_id }),
  uploadAndAnalyze: async (file) => {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${API_BASE}/upload-and-analyze`, { method: 'POST', body: form });
    if (!res.ok) throw new Error('Upload failed');
    return res.json();
  },
};

export function createWebSocket() {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = window.location.host;
  return new WebSocket(`${protocol}//${host}/ws`);
}

export const LANG_COLORS = {
  python: '#3572A5',
  javascript: '#f1e05a',
  typescript: '#3178c6',
  java: '#b07219',
  cpp: '#f34b7d',
  c: '#555555',
  go: '#00ADD8',
  rust: '#dea584',
  ruby: '#701516',
  php: '#4F5D95',
  shell: '#89e051',
  sql: '#e38c00',
  html: '#e34c26',
  css: '#563d7c',
  json: '#292929',
  yaml: '#cb171e',
  markdown: '#083fa1',
};

export const SEVERITY_COLORS = {
  critical: '#ef4444',
  error: '#f97316',
  warning: '#eab308',
  info: '#3b82f6',
  style: '#8b5cf6',
  hint: '#6b7280',
};

export const SEVERITY_BG = {
  critical: '#fef2f2',
  error: '#fff7ed',
  warning: '#fefce8',
  info: '#eff6ff',
  style: '#f5f3ff',
  hint: '#f9fafb',
};
