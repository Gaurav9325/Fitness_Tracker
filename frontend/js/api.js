export const API_BASE = window.API_BASE || 'http://localhost:8000/api';
let _accessToken = localStorage.getItem('access_token') || '';

export function setToken(t) {
  _accessToken = t;
  if (t) localStorage.setItem('access_token', t);
  else localStorage.removeItem('access_token');
}

export function getToken() { return _accessToken; }

async function refreshToken() {
  const rt = localStorage.getItem('refresh_token');
  if (!rt) return false;
  try {
    const r = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: rt })
    });
    if (!r.ok) return false;
    const d = await r.json();
    setToken(d.access_token);
    localStorage.setItem('refresh_token', d.refresh_token);
    return true;
  } catch { return false; }
}

// Only redirect to login from protected pages, never from index itself
function isPublicPage() {
  const p = window.location.pathname;
  return p === '/' || p.endsWith('/index.html');
}

export async function api(path, opts = {}, retry = true) {
  const headers = { 'Content-Type': 'application/json', ...opts.headers };
  if (_accessToken) headers['Authorization'] = `Bearer ${_accessToken}`;
  const r = await fetch(`${API_BASE}${path}`, { ...opts, headers });
  if (r.status === 401 && retry) {
    const ok = await refreshToken();
    if (ok) return api(path, opts, false);
    setToken('');
    localStorage.removeItem('refresh_token');
    // Only redirect if on a protected page — prevents the infinite loop
    if (!isPublicPage()) {
      window.location.replace('/index.html');
    }
    return null;
  }
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  if (r.status === 204) return null;
  return r.json();
}

export async function apiForm(path, formData, method = 'POST') {
  const headers = {};
  if (_accessToken) headers['Authorization'] = `Bearer ${_accessToken}`;
  const r = await fetch(`${API_BASE}${path}`, { method, body: formData, headers });
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(e.detail || 'Upload failed');
  }
  return r.json();
}

export async function streamPost(path, body, onChunk, onDone) {
  const r = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${_accessToken}`
    },
    body: JSON.stringify(body)
  });
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6));
          if (data.chunk) onChunk(data.chunk);
          if (data.done) { onDone && onDone(); }
        } catch {}
      }
    }
  }
}
