import { api, getToken } from './api.js';
import { toast, buildSidebar, initTheme, openModal, closeModal, initModals } from './ui.js';

let metricChart;

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('progress.html');
  initModals();
  await Promise.all([loadEntries(), loadMetricChart('weight_kg')]);
  setupPhotoSlider();
  setupEntryForm();
  document.getElementById('metric-select')?.addEventListener('change', e => loadMetricChart(e.target.value));
}

async function loadEntries() {
  const entries = await api('/progress/entries');
  const el = document.getElementById('entries-list');
  if (!el) return;
  if (!entries.length) {
    el.innerHTML = `<div class="empty-state"><div style="font-size:48px">📸</div><h3>No entries yet</h3><p>Start tracking your progress today!</p><button class="btn btn-primary" onclick="import('./ui.js').then(m=>m.openModal('modal-add-entry'))">Add First Entry</button></div>`;
    return;
  }
  el.innerHTML = entries.map(e => `
    <div class="card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div>
          <div style="font-weight:700;font-size:16px">${new Date(e.entry_date).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}</div>
          <div style="display:flex;gap:16px;margin-top:8px;flex-wrap:wrap">
            ${e.weight_kg ? `<span style="font-size:13px;color:var(--text-2)">⚖️ <strong style="color:var(--text)">${e.weight_kg}kg</strong></span>` : ''}
            ${e.body_fat_pct ? `<span style="font-size:13px;color:var(--text-2)">📊 <strong style="color:var(--text)">${e.body_fat_pct}%</strong></span>` : ''}
            ${e.waist_cm ? `<span style="font-size:13px;color:var(--text-2)">📏 Waist <strong style="color:var(--text)">${e.waist_cm}cm</strong></span>` : ''}
            ${e.arms_cm ? `<span style="font-size:13px;color:var(--text-2)">💪 Arms <strong style="color:var(--text)">${e.arms_cm}cm</strong></span>` : ''}
          </div>
          ${e.notes ? `<div style="font-size:13px;color:var(--text-2);margin-top:8px">${e.notes}</div>` : ''}
        </div>
        <div style="display:flex;gap:6px">
          <button class="btn btn-sm btn-ghost" onclick="window.uploadPhotosFor(${e.id})">📷 Photos</button>
        </div>
      </div>
      ${e.photo_front_url || e.photo_side_url || e.photo_back_url ? `
        <div style="display:flex;gap:8px;margin-top:12px">
          ${e.photo_front_url ? `<img src="${e.photo_front_url}" onclick="window.openPhotoViewer('${e.photo_front_url}','Front')" style="width:80px;height:100px;object-fit:cover;border-radius:6px;cursor:pointer">` : ''}
          ${e.photo_side_url ? `<img src="${e.photo_side_url}" onclick="window.openPhotoViewer('${e.photo_side_url}','Side')" style="width:80px;height:100px;object-fit:cover;border-radius:6px;cursor:pointer">` : ''}
          ${e.photo_back_url ? `<img src="${e.photo_back_url}" onclick="window.openPhotoViewer('${e.photo_back_url}','Back')" style="width:80px;height:100px;object-fit:cover;border-radius:6px;cursor:pointer">` : ''}
        </div>` : ''}
    </div>`).join('');
  populateBADropdowns(entries);
}

async function loadMetricChart(metric) {
  const data = await api(`/progress/chart/${metric}`);
  const ctx = document.getElementById('metric-chart')?.getContext('2d');
  if (!ctx) return;
  if (metricChart) metricChart.destroy();
  const labels = data.data.map(d => d.date);
  const vals = data.data.map(d => d.value);
  const avgs = data.data.map(d => d.rolling_avg || null);
  metricChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        { label: metric.replace(/_/g, ' '), data: vals, borderColor: 'var(--violet)', backgroundColor: 'rgba(108,99,255,0.08)', tension: 0.3, pointBackgroundColor: 'var(--violet)', pointRadius: 4 },
        { label: '7-day avg', data: avgs, borderColor: 'var(--sky)', borderDash: [5, 5], tension: 0.3, pointRadius: 0 }
      ]
    },
    options: {
      responsive: true,
      plugins: { legend: { labels: { color: '#7a87a3' } } },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#7a87a3', maxTicksLimit: 10 } },
        y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#7a87a3' } }
      }
    }
  });
}

function setupEntryForm() {
  document.getElementById('btn-add-entry')?.addEventListener('click', () => openModal('modal-add-entry'));
  document.getElementById('form-add-entry')?.addEventListener('submit', async e => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const body = {};
    fd.forEach((v, k) => { if (v) body[k] = isNaN(+v) || k === 'notes' ? v : +v; });
    if (!body.entry_date) { toast('Date is required', 'error'); return; }
    await api('/progress/entries', { method: 'POST', body: JSON.stringify(body) });
    toast('Entry saved! ✓', 'success');
    closeModal('modal-add-entry');
    e.target.reset();
    loadEntries();
    loadMetricChart(document.getElementById('metric-select')?.value || 'weight_kg');
  });
}

window.uploadPhotosFor = function(entryId) {
  document.getElementById('photo-entry-id').value = entryId;
  openModal('modal-upload-photo');
};

window.openPhotoViewer = function(url, label) {
  const o = document.createElement('div');
  o.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.9);z-index:9999;display:flex;align-items:center;justify-content:center;cursor:zoom-out;';
  o.innerHTML = `<div style="max-width:90vw;max-height:90vh;text-align:center"><img src="${url}" style="max-width:100%;max-height:85vh;border-radius:8px"><div style="color:white;margin-top:8px;font-size:14px">${label}</div></div>`;
  o.addEventListener('click', () => o.remove());
  document.body.appendChild(o);
};

document.getElementById('form-upload-photo')?.addEventListener('submit', async e => {
  e.preventDefault();
  const eid = document.getElementById('photo-entry-id').value;
  const position = document.getElementById('photo-position').value;
  const file = document.getElementById('photo-file').files[0];
  if (!file) { toast('Select a photo', 'error'); return; }
  const fd = new FormData(); fd.append('file', file); fd.append('position', position);
  const token = getToken();
  const r = await fetch(`${window.API_BASE || 'http://localhost:8000/api'}/progress/entries/${eid}/photos`, { method: 'POST', body: fd, headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) { toast('Upload failed', 'error'); return; }
  toast('Photo uploaded! 📸', 'success');
  closeModal('modal-upload-photo');
  loadEntries();
});

function populateBADropdowns(entries) {
  const withPhotos = entries.filter(e => e.photo_front_url || e.photo_side_url || e.photo_back_url);
  ['ba-date-a', 'ba-date-b'].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = '<option value="">Select date</option>' + withPhotos.map(e => `<option value="${e.id}">${new Date(e.entry_date).toLocaleDateString()}</option>`).join('');
  });
}

function setupPhotoSlider() {
  document.getElementById('btn-compare')?.addEventListener('click', async () => {
    const aId = document.getElementById('ba-date-a').value;
    const bId = document.getElementById('ba-date-b').value;
    const pos = document.getElementById('ba-position').value;
    if (!aId || !bId) { toast('Select two dates', 'error'); return; }
    const [ea, eb] = await Promise.all([api(`/progress/entries/${aId}`), api(`/progress/entries/${bId}`)]);
    const urlA = ea[`photo_${pos}_url`], urlB = eb[`photo_${pos}_url`];
    if (!urlA || !urlB) { toast('One or both entries have no photo for this position', 'error'); return; }
    buildBASlider(urlA, urlB, ea.entry_date, eb.entry_date);
  });
}

function buildBASlider(urlA, urlB, dateA, dateB) {
  const c = document.getElementById('ba-slider-container');
  if (!c) return;
  c.innerHTML = `
    <div class="ba-slider" id="ba-slider" style="height:400px;background:var(--bg-2)">
      <img src="${urlA}" style="width:100%;height:400px;object-fit:cover;display:block">
      <div class="ba-after" id="ba-after" style="width:50%"><img src="${urlB}" style="width:100%;height:400px;object-fit:cover;display:block"></div>
      <div class="ba-handle" id="ba-handle" style="left:50%"></div>
      <div style="position:absolute;bottom:8px;left:8px;background:rgba(0,0,0,0.6);color:white;font-size:11px;padding:3px 8px;border-radius:4px">${new Date(dateA).toLocaleDateString()}</div>
      <div style="position:absolute;bottom:8px;right:8px;background:rgba(0,0,0,0.6);color:white;font-size:11px;padding:3px 8px;border-radius:4px">${new Date(dateB).toLocaleDateString()}</div>
    </div>`;
  const slider = document.getElementById('ba-slider');
  const after = document.getElementById('ba-after');
  const handle = document.getElementById('ba-handle');
  let dragging = false;
  function move(clientX) {
    const rect = slider.getBoundingClientRect();
    const pct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
    handle.style.left = `${pct}%`;
    after.style.width = `${pct}%`;
  }
  slider.addEventListener('mousedown', () => dragging = true);
  window.addEventListener('mouseup', () => dragging = false);
  window.addEventListener('mousemove', e => { if (dragging) move(e.clientX); });
  slider.addEventListener('touchstart', () => dragging = true, { passive: true });
  window.addEventListener('touchend', () => dragging = false);
  window.addEventListener('touchmove', e => { if (dragging && e.touches[0]) move(e.touches[0].clientX); }, { passive: true });
}

init().catch(console.error);
