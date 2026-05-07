// ── Toast ─────────────────────────────────────────────────────────────────────
const _tc = (() => {
  const c = document.createElement('div');
  c.className = 'toast-container';
  document.body.appendChild(c);
  return c;
})();

export function toast(msg, type = 'info', ms = 3500) {
  const icons = { success: '✓', error: '✕', info: 'ℹ' };
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.innerHTML = `<span style="font-size:14px;flex-shrink:0">${icons[type]||icons.info}</span><span style="flex:1">${msg}</span><button onclick="this.parentElement.remove()" style="background:none;border:none;color:var(--text-3);cursor:pointer;font-size:15px;padding:0;margin-left:4px">×</button>`;
  _tc.appendChild(t);
  setTimeout(() => { t.classList.add('removing'); t.addEventListener('animationend', () => t.remove(), {once:true}); }, ms);
}

// ── Modal ─────────────────────────────────────────────────────────────────────
export function openModal(id) {
  const m = document.getElementById(id);
  if (m) { m.classList.add('open'); document.body.style.overflow = 'hidden'; }
}
export function closeModal(id) {
  const m = document.getElementById(id);
  if (m) { m.classList.remove('open'); document.body.style.overflow = ''; }
}
export function initModals() {
  document.querySelectorAll('[data-modal-close]').forEach(b =>
    b.addEventListener('click', () => closeModal(b.dataset.modalClose)));
  document.querySelectorAll('.modal-overlay').forEach(o =>
    o.addEventListener('click', e => { if (e.target === o) closeModal(o.id); }));
}

// ── Theme ─────────────────────────────────────────────────────────────────────
export function initTheme() {
  const saved = localStorage.getItem('theme');
  const pref  = saved || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  _applyTheme(pref);
}

export function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') || 'dark';
  _applyTheme(cur === 'dark' ? 'light' : 'dark');
}

function _applyTheme(t) {
  document.documentElement.setAttribute('data-theme', t);
  localStorage.setItem('theme', t);
  document.querySelectorAll('.sw-track').forEach(el => el.classList.toggle('on', t === 'light'));
  document.querySelectorAll('[data-theme-toggle]').forEach(b => { b.textContent = t === 'dark' ? '☀️' : '🌙'; });
}

// ── Helpers ───────────────────────────────────────────────────────────────────
export function animateNumber(el, target, dur = 650, dec = 0) {
  if (!el) return;
  const start = parseFloat(el.textContent) || 0;
  const t0 = performance.now();
  const step = now => {
    const p = Math.min((now - t0) / dur, 1);
    const e = 1 - Math.pow(1 - p, 3);
    el.textContent = (start + (target - start) * e).toFixed(dec);
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
export function debounce(fn, ms) {
  let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}
export function formatDuration(s) {
  if (!s) return '0m';
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
}
export function timeAgo(d) {
  const diff = Math.floor((Date.now() - new Date(d)) / 1000);
  if (diff < 60) return 'just now';
  if (diff < 3600)  return `${Math.floor(diff/60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff/3600)}h ago`;
  return `${Math.floor(diff/86400)}d ago`;
}
export function showContent(skelId, contentId) {
  const s = document.getElementById(skelId), c = document.getElementById(contentId);
  if (s) s.style.display = 'none';
  if (c) c.style.display = '';
}

// ── Sidebar ───────────────────────────────────────────────────────────────────
export function buildSidebar(activePage) {
  const links = [
    {href:'dashboard.html',    icon:'📊', label:'Dashboard'},
    {href:'workouts.html',     icon:'💪', label:'Workouts'},
    {href:'nutrition.html',    icon:'🥗', label:'Nutrition'},
    {href:'progress.html',     icon:'📸', label:'Progress'},
    {href:'ai-coach.html',     icon:'🤖', label:'AI Coach'},
    {href:'community.html',    icon:'🏆', label:'Community'},
    {href:'videos.html',       icon:'🎬', label:'Videos'},
    {href:'settings.html',     icon:'⚙️', label:'Settings'},
    {href:'subscription.html', icon:'⭐', label:'Go Pro'},
  ];
  const nav = links.map(l => `
    <a href="${l.href}" class="nav-link ${l.href===activePage?'active':''}">
      <div class="nav-icon">${l.icon}</div>
      <span>${l.label}</span>
    </a>`).join('');

  const tabs = [
    {href:'dashboard.html', icon:'📊', label:'Home'},
    {href:'workouts.html',  icon:'💪', label:'Train'},
    {href:'nutrition.html', icon:'🥗', label:'Eat'},
    {href:'ai-coach.html',  icon:'🤖', label:'AI'},
    {href:'community.html', icon:'🏆', label:'Social'},
  ].map(t => `
    <a href="${t.href}" class="tab-link ${t.href===activePage?'active':''}">
      <span style="font-size:19px">${t.icon}</span>
      <span>${t.label}</span>
    </a>`).join('');

  const html = `
    <div class="sidebar">
      <div class="sb-logo">
        <div class="sb-logo-icon">⚡</div>
        <div class="sb-logo-text">Fit<em>Pro</em></div>
      </div>
      <nav class="sb-nav">${nav}</nav>
      <div class="sb-footer">
        <div class="theme-row" onclick="import('./js/ui.js').then(m=>m.toggleTheme())">
          <span style="font-size:13px">☀️</span>
          <span style="font-size:12.5px;font-weight:500">Light Mode</span>
          <div class="sw-track" id="sw-track-main"><div class="sw-thumb"></div></div>
        </div>
        <div style="margin-top:4px">
          <button onclick="import('./js/auth.js').then(m=>m.logout())" class="btn btn-ghost btn-sm" style="width:100%;color:var(--text-2);font-size:12px">Sign Out</button>
        </div>
      </div>
    </div>
    <div class="bottom-tabs"><div class="bottom-tabs-inner">${tabs}</div></div>`;

  // sync theme switch after DOM injection
  queueMicrotask(() => {
    const t = document.documentElement.getAttribute('data-theme') || 'dark';
    document.querySelectorAll('.sw-track').forEach(el => el.classList.toggle('on', t === 'light'));
  });
  return html;
}

document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  document.querySelectorAll('[data-theme-toggle]').forEach(b => b.addEventListener('click', toggleTheme));
});
