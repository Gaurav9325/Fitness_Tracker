import { api, setToken } from './api.js';

let _me = null;

export async function getMe() {
  if (_me) return _me;
  _me = await api('/auth/me');
  return _me;
}

export async function updateMe(body) {
  _me = await api('/auth/me', { method: 'PATCH', body: JSON.stringify(body) });
  return _me;
}

export function requireAuth() {
  // Only redirect if there is definitively no token stored
  // (api.js handles expiry/refresh — don't redirect here to avoid race conditions)
  if (!localStorage.getItem('access_token')) {
    window.location.replace('/index.html');
  }
}

export async function logout() {
  try { await api('/auth/logout', { method: 'POST' }); } catch {}
  setToken('');
  localStorage.removeItem('refresh_token');
  _me = null;
  window.location.replace('/index.html');
}
