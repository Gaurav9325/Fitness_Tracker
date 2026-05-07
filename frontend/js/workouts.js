import { api } from './api.js';
import { toast, openModal, closeModal, initModals, buildSidebar, initTheme, formatDuration, debounce } from './ui.js';
import { getMe } from './auth.js';

let activeSession = null, autoSaveInterval = null, restTimerInterval = null, restEndTime = null;
let dragSrcEl = null, allExercises = [], audioCtx = null;

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('workouts.html');
  initModals();
  await Promise.all([loadExercises(), loadSessions(), loadSchedule(), loadPRs(), loadActivePlan()]);
  setupTabSwitching();
  setupDragDrop();
}

async function loadActivePlan() {
  const el = document.getElementById('active-plan-banner');
  if (!el) return;
  try {
    const plan = await api('/workouts/plan');
    if (!plan) return;
    const data = JSON.parse(plan.plan_json || '{}');
    const today = new Date().toLocaleDateString('en-US', { weekday: 'long' });
    const todayPlan = (data.days || []).find(d => d.day_name === today);
    el.innerHTML = `
      <div class="card ca-v" style="margin-bottom:16px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:${todayPlan ? '12px' : '0'}">
          <div>
            <div style="font-size:13px;font-weight:700;color:var(--violet)">${plan.name}</div>
            <div style="font-size:12px;color:var(--text-2);margin-top:2px">${data.days_per_week || '?'} days/week · ${data.duration_weeks || 8} weeks</div>
          </div>
          <span class="badge-pill badge-v">Active Plan</span>
        </div>
        ${todayPlan ? `
        <div style="background:var(--violet-soft);border-radius:8px;padding:10px 12px">
          <div style="font-size:12px;font-weight:700;color:var(--violet);margin-bottom:6px">TODAY: ${todayPlan.focus || todayPlan.day_name}</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px">
            ${(todayPlan.exercises || []).slice(0,4).map(e => `
              <span style="font-size:12px;background:var(--bg-2);border:1px solid var(--border);border-radius:6px;padding:3px 8px;color:var(--text-2)">
                ${e.name} <span style="color:var(--text-3)">${e.sets}×${e.reps}</span>
              </span>`).join('')}
            ${todayPlan.exercises?.length > 4 ? `<span style="font-size:12px;color:var(--text-3)">+${todayPlan.exercises.length - 4} more</span>` : ''}
          </div>
        </div>` : '<div style="font-size:12px;color:var(--text-2)">Rest day today 😴</div>'}
        ${plan.adjustment_note ? `<div style="margin-top:10px;font-size:12px;color:var(--emerald)">🤖 ${plan.adjustment_note}</div>` : ''}
      </div>`;
  } catch {}
}

function setupTabSwitching() {
  document.querySelectorAll('[data-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-tab]').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('[data-panel]').forEach(p => p.style.display = 'none');
      btn.classList.add('active');
      const panel = document.getElementById(`panel-${btn.dataset.tab}`);
      if (panel) panel.style.display = '';
    });
  });
}

async function loadExercises() {
  allExercises = await api('/workouts/exercises?limit=200');
  const groups = [...new Set(allExercises.map(e => e.muscle_group))];
  const chipsEl = document.getElementById('muscle-chips');
  if (chipsEl) {
    chipsEl.innerHTML = `<button class="chip active" data-mg="">All</button>` +
      groups.map(g => `<button class="chip" data-mg="${g}">${g.charAt(0).toUpperCase()+g.slice(1)}</button>`).join('');
    chipsEl.querySelectorAll('.chip').forEach(c => {
      c.addEventListener('click', () => {
        chipsEl.querySelectorAll('.chip').forEach(x => x.classList.remove('active'));
        c.classList.add('active');
        filterExercises();
      });
    });
  }
  setupExerciseSearchDropdown();
  filterExercises(); // show grid initially
}

function filterExercises() {
  const q  = document.getElementById('ex-search')?.value.toLowerCase() || '';
  const mg = document.querySelector('[data-mg].active')?.dataset.mg || '';
  const eq = document.getElementById('eq-filter')?.value || '';
  const filtered = allExercises.filter(e =>
    (!q  || e.name.toLowerCase().includes(q) || (e.instructions||'').toLowerCase().includes(q)) &&
    (!mg || e.muscle_group === mg) &&
    (!eq || e.equipment === eq)
  );
  renderExerciseGrid(filtered);
}

function setupExerciseSearchDropdown() {
  const input    = document.getElementById('ex-search');
  const dropdown = document.getElementById('ex-dropdown');
  if (!input || !dropdown) return;

  const muscleColors = {
    chest:'#f87171', back:'#60a5fa', legs:'#fbbf24',
    shoulders:'#a78bfa', arms:'#34d399', core:'#fb923c', cardio:'#f472b6'
  };

  function showDropdown(q) {
    if (!q || q.length < 1) { dropdown.style.display = 'none'; filterExercises(); return; }
    filterExercises(); // also update the grid

    const mg = document.querySelector('[data-mg].active')?.dataset.mg || '';
    const eq = document.getElementById('eq-filter')?.value || '';
    const results = allExercises.filter(e =>
      e.name.toLowerCase().includes(q.toLowerCase()) &&
      (!mg || e.muscle_group === mg) &&
      (!eq || e.equipment === eq)
    ).slice(0, 8);

    if (!results.length) { dropdown.style.display = 'none'; return; }

    dropdown.innerHTML = results.map(e => `
      <div
        style="display:flex;align-items:center;gap:12px;padding:10px 14px;cursor:pointer;border-bottom:1px solid var(--border);transition:background 120ms"
        onmouseenter="this.style.background='var(--bg-2)'"
        onmouseleave="this.style.background=''"
        onclick="window.addToSession(${e.id},'${e.name.replace(/'/g,"\'")}');document.getElementById('ex-search').value='';document.getElementById('ex-dropdown').style.display='none';document.querySelector('[data-tab=\"log\"]')?.click()"
      >
        <div style="width:36px;height:36px;border-radius:8px;background:${muscleColors[e.muscle_group]||'#7a87a3'}22;display:flex;align-items:center;justify-content:center;flex-shrink:0">
          <span style="font-size:16px">${e.muscle_group==='chest'?'💪':e.muscle_group==='back'?'🔙':e.muscle_group==='legs'?'🦵':e.muscle_group==='shoulders'?'🏋️':e.muscle_group==='arms'?'💪':e.muscle_group==='core'?'🎯':'🏃'}</span>
        </div>
        <div style="flex:1;min-width:0">
          <div style="font-size:13.5px;font-weight:600">${e.name}</div>
          <div style="font-size:11.5px;color:var(--text-2);margin-top:1px">${e.muscle_group} · ${e.equipment} · ${e.difficulty}</div>
        </div>
        <div style="font-size:11px;padding:3px 8px;border-radius:99px;background:${muscleColors[e.muscle_group]||'#7a87a3'}22;color:${muscleColors[e.muscle_group]||'#7a87a3'};font-weight:600;flex-shrink:0">Add</div>
      </div>`).join('') +
      `<div style="padding:8px 14px;font-size:11.5px;color:var(--text-3);border-top:1px solid var(--border)">
        ${results.length} result${results.length!==1?'s':''} · Click to add to active session
      </div>`;
    dropdown.style.display = 'block';
  }

  input.addEventListener('input', e => showDropdown(e.target.value));
  input.addEventListener('focus', e => { if (e.target.value) showDropdown(e.target.value); });
  document.addEventListener('click', e => {
    if (!e.target.closest('#ex-search-wrapper')) dropdown.style.display = 'none';
  });
}

function renderExerciseGrid(exercises) {
  const grid = document.getElementById('exercise-grid');
  if (!grid) return;
  if (!exercises.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><div style="font-size:48px">🔍</div><h3>No exercises found</h3><p>Try a different filter</p></div>`;
    return;
  }
  const colors = { chest: 'var(--rose)', back: 'var(--sky)', legs: 'var(--yellow)', shoulders: '#a78bfa', arms: '#34d399', core: '#fb923c', cardio: 'var(--rose)' };
  grid.innerHTML = exercises.map(e => `
    <div class="card" style="cursor:pointer;transition:all 220ms" onclick="window.addToSession(${e.id},'${e.name.replace(/'/g,"\\'")}')">
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
        <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${colors[e.muscle_group] || '#7a87a3'}"></span>
        <span style="font-size:11px;font-weight:600;color:var(--text-2);text-transform:uppercase">${e.muscle_group}</span>
      </div>
      <div style="font-weight:600;font-size:14px;margin-bottom:4px">${e.name}</div>
      <div style="font-size:12px;color:var(--text-3)">${e.equipment} · ${e.difficulty}</div>
      <div style="font-size:12px;color:var(--text-2);margin-top:8px;line-height:1.4">${(e.instructions || '').slice(0, 80)}${(e.instructions || '').length > 80 ? '…' : ''}</div>
    </div>`).join('');
}

window.addToSession = function(id, name) {
  if (!activeSession) { toast('Start a workout session first!', 'info'); return; }
  if (!activeSession.exercises.find(e => e.exercise_id === id)) {
    activeSession.exercises.push({ exercise_id: id, exercise_name: name, sets: [{ reps: 10, weight_kg: 0, rpe: 7, notes: '' }] });
    renderActiveSession();
    toast(`${name} added ✓`, 'success');
  } else toast(`${name} already in session`, 'info');
};

document.getElementById('btn-start-session')?.addEventListener('click', async () => {
  const name = document.getElementById('session-name')?.value || 'Workout';
  const res = await api('/workouts/sessions', { method: 'POST', body: JSON.stringify({ name }) });
  activeSession = { id: res.id, name, exercises: [], startTime: Date.now() };
  document.getElementById('active-session').style.display = '';
  document.getElementById('start-session-form').style.display = 'none';
  startAutoSave();
  renderActiveSession();
  toast(`${name} started! 💪`, 'success');
});

function renderActiveSession() {
  const container = document.getElementById('session-exercises');
  if (!container) return;
  if (!activeSession?.exercises.length) {
    container.innerHTML = `<div class="empty-state"><p>Click exercises from the library to add them here</p></div>`;
    return;
  }
  container.innerHTML = activeSession.exercises.map((ex, ei) => `
    <div class="card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <strong style="font-size:15px">${ex.exercise_name}</strong>
        <div style="display:flex;gap:8px">
          <button class="btn btn-sm btn-ghost" onclick="window.addSet(${ei})">+ Set</button>
          <button class="btn btn-sm btn-ghost" onclick="window.removeExercise(${ei})" style="color:#f87171">✕</button>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:32px 1fr 1fr 1fr 70px auto;gap:6px;font-size:12px;color:var(--text-2);margin-bottom:6px;padding:0 4px">
        <span>#</span><span>Reps</span><span>Weight(kg)</span><span>RPE</span><span>Notes</span><span></span>
      </div>
      ${ex.sets.map((set, si) => `
        <div style="display:grid;grid-template-columns:32px 1fr 1fr 1fr 70px auto;gap:6px;margin-bottom:6px;align-items:center">
          <span style="font-size:13px;color:var(--text-2);font-weight:600;text-align:center">${si + 1}</span>
          <input class="input" type="number" min="0" value="${set.reps}" onchange="window.updateSet(${ei},${si},'reps',+this.value)" style="padding:6px 8px;font-size:13px">
          <input class="input" type="number" min="0" step="0.5" value="${set.weight_kg}" onchange="window.updateSet(${ei},${si},'weight_kg',+this.value)" style="padding:6px 8px;font-size:13px">
          <input class="input" type="number" min="1" max="10" value="${set.rpe}" onchange="window.updateSet(${ei},${si},'rpe',+this.value)" style="padding:6px 8px;font-size:13px">
          <input class="input" type="text" value="${set.notes || ''}" placeholder="…" onchange="window.updateSet(${ei},${si},'notes',this.value)" style="padding:6px 8px;font-size:13px">
          <button class="btn btn-icon btn-ghost" onclick="window.removeSet(${ei},${si})" style="color:#f87171;padding:4px">✕</button>
        </div>`).join('')}
      <button class="btn btn-sm btn-ghost" style="margin-top:8px" onclick="window.startRest(90)">⏱ Rest Timer</button>
    </div>`).join('');
}

window.addSet = (ei) => { const last = activeSession.exercises[ei].sets.slice(-1)[0]; activeSession.exercises[ei].sets.push({ ...last }); renderActiveSession(); };
window.removeSet = (ei, si) => { activeSession.exercises[ei].sets.splice(si, 1); if (!activeSession.exercises[ei].sets.length) activeSession.exercises[ei].sets.push({ reps: 10, weight_kg: 0, rpe: 7, notes: '' }); renderActiveSession(); };
window.removeExercise = (ei) => { activeSession.exercises.splice(ei, 1); renderActiveSession(); };
window.updateSet = (ei, si, key, val) => { activeSession.exercises[ei].sets[si][key] = val; };

function startAutoSave() {
  if (autoSaveInterval) clearInterval(autoSaveInterval);
  autoSaveInterval = setInterval(async () => {
    if (!activeSession) return;
    try { await api(`/workouts/sessions/${activeSession.id}`, { method: 'PATCH', body: JSON.stringify({ sets_json: JSON.stringify(flattenSets()) }) }); } catch {}
  }, 30000);
}

function flattenSets() {
  return activeSession.exercises.flatMap(ex => ex.sets.map(s => ({ exercise_id: ex.exercise_id, exercise_name: ex.exercise_name, ...s })));
}

document.getElementById('btn-finish-workout')?.addEventListener('click', async () => {
  if (!activeSession) return;
  if (autoSaveInterval) clearInterval(autoSaveInterval);
  const duration = Math.round((Date.now() - activeSession.startTime) / 1000);
  const sets = flattenSets();
  const totalVol = sets.reduce((a, s) => a + (s.weight_kg || 0) * (s.reps || 0), 0);
  await api(`/workouts/sessions/${activeSession.id}`, { method: 'PATCH', body: JSON.stringify({ sets_json: JSON.stringify(sets), duration_seconds: duration, total_volume_kg: totalVol, completed: true, finished_at: new Date().toISOString() }) });
  document.getElementById('summary-vol').textContent = `${totalVol.toFixed(0)} kg`;
  document.getElementById('summary-dur').textContent = formatDuration(duration);
  document.getElementById('summary-sets').textContent = sets.length;
  openModal('modal-workout-summary');
  activeSession = null;
  document.getElementById('active-session').style.display = 'none';
  document.getElementById('start-session-form').style.display = '';
  loadSessions();
  toast('Workout complete! 🎉', 'success');
});

window.startRest = function(seconds) {
  if (restTimerInterval) clearInterval(restTimerInterval);
  restEndTime = Date.now() + seconds * 1000;
  openModal('modal-rest-timer');
  updateRestTimer();
  restTimerInterval = setInterval(updateRestTimer, 500);
};

function updateRestTimer() {
  const remaining = Math.max(0, Math.round((restEndTime - Date.now()) / 1000));
  const el = document.getElementById('rest-seconds');
  if (el) el.textContent = remaining;
  const r = 52, circ = 2 * Math.PI * r;
  document.getElementById('timer-circle')?.setAttribute('stroke-dashoffset', circ * (1 - remaining / 90));
  if (remaining === 0) { clearInterval(restTimerInterval); beep(); closeModal('modal-rest-timer'); toast('Rest over! Start your next set 💪', 'info'); }
}

function beep() {
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
    osc.connect(gain); gain.connect(audioCtx.destination);
    osc.frequency.value = 880; osc.type = 'sine';
    gain.gain.setValueAtTime(0.3, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.5);
    osc.start(); osc.stop(audioCtx.currentTime + 0.5);
  } catch {}
}

async function loadSessions() {
  const sessions = await api('/workouts/sessions?limit=30');
  const el = document.getElementById('session-history');
  if (!el) return;
  if (!sessions.length) { el.innerHTML = `<div class="empty-state"><div style="font-size:48px">🏋️</div><h3>No workouts yet</h3><p>Start your first session!</p></div>`; return; }
  el.innerHTML = sessions.map(s => `
    <div class="card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <div>
          <div style="font-weight:600;font-size:15px">${s.name}</div>
          <div style="font-size:12px;color:var(--text-2);margin-top:2px">${new Date(s.created_at).toLocaleDateString()} · ${formatDuration(s.duration_seconds)}</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:20px;font-weight:700;color:var(--violet)">${(s.total_volume_kg || 0).toFixed(0)} kg</div>
          ${s.completed ? '<span class="badge-pill badge-green">Done</span>' : '<span class="badge-pill badge-yellow">In Progress</span>'}
        </div>
      </div>
    </div>`).join('');
}

async function loadPRs() {
  const prs = await api('/workouts/records');
  const el = document.getElementById('pr-table-body');
  if (!el) return;
  if (!prs.length) { el.innerHTML = `<tr><td colspan="3" style="text-align:center;color:var(--text-2);padding:32px">No PRs yet. Start lifting!</td></tr>`; return; }
  el.innerHTML = prs.map(r => `
    <tr>
      <td style="font-weight:500">${r.exercise_name}</td>
      <td style="color:var(--violet);font-weight:700">${r.best_weight_kg} kg</td>
      <td style="color:var(--text-2)">${new Date(r.achieved_at).toLocaleDateString()}</td>
    </tr>`).join('');
}

async function loadSchedule() {
  const monday = getMonday();
  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  try {
    const sched = await api(`/workouts/schedule?week_start=${monday.toISOString()}`);
    const data = JSON.parse(sched.week_data || '{}');
    const grid = document.getElementById('planner-grid');
    if (!grid) return;
    grid.innerHTML = days.map((day, i) => `
      <div>
        <div style="font-size:13px;font-weight:600;color:var(--text-2);margin-bottom:8px">${day}</div>
        <div class="drop-zone" id="day-${i}" data-day="${i}" ondragover="window.onDragOver(event)" ondragleave="window.onDragLeave(event)" ondrop="window.onDrop(event,${i})">
          ${(data[i] || []).map(t => t === 'REST' ? '<div style="font-size:12px;color:var(--text-2);text-align:center;padding:8px">Rest Day</div>' : `<div class="card draggable-item" draggable="true" data-tpl="${t}" ondragstart="window.onDragStart(event,'${t}',${i})" style="margin-bottom:4px;padding:8px 12px;font-size:13px">${t}</div>`).join('')}
          ${!(data[i] || []).length ? '<div style="font-size:12px;color:var(--text-3);text-align:center;padding:8px">Drop workout here</div>' : ''}
        </div>
        <label style="display:flex;align-items:center;gap:6px;font-size:12px;color:var(--text-2);margin-top:8px">
          <input type="checkbox" ${(data[i] || []).includes('REST') ? 'checked' : ''} onchange="window.toggleRest(${i},this.checked)"> Rest day
        </label>
      </div>`).join('');
  } catch {}
}

function getMonday() {
  const d = new Date(); const day = d.getDay(); const diff = d.getDate() - day + (day === 0 ? -6 : 1);
  d.setDate(diff); d.setHours(0, 0, 0, 0); return d;
}

function setupDragDrop() {
  window.onDragStart = (e, tpl, fromDay) => { dragSrcEl = { tpl, fromDay }; e.dataTransfer.effectAllowed = 'move'; };
  window.onDragOver = (e) => { e.preventDefault(); e.currentTarget.classList.add('drag-over'); };
  window.onDragLeave = (e) => { e.currentTarget.classList.remove('drag-over'); };
  window.onDrop = async (e, toDay) => {
    e.preventDefault(); e.currentTarget.classList.remove('drag-over');
    if (!dragSrcEl) return;
    const monday = getMonday();
    const sched = await api(`/workouts/schedule?week_start=${monday.toISOString()}`);
    const data = JSON.parse(sched.week_data || '{}');
    data[dragSrcEl.fromDay] = (data[dragSrcEl.fromDay] || []).filter(t => t !== dragSrcEl.tpl);
    data[toDay] = [...(data[toDay] || []), dragSrcEl.tpl];
    await api('/workouts/schedule', { method: 'PUT', body: JSON.stringify({ week_data: JSON.stringify(data), week_start: monday.toISOString() }) });
    dragSrcEl = null; loadSchedule();
  };
  window.toggleRest = async (dayIdx, isRest) => {
    const monday = getMonday();
    const sched = await api(`/workouts/schedule?week_start=${monday.toISOString()}`);
    const data = JSON.parse(sched.week_data || '{}');
    data[dayIdx] = isRest ? ['REST'] : [];
    await api('/workouts/schedule', { method: 'PUT', body: JSON.stringify({ week_data: JSON.stringify(data), week_start: monday.toISOString() }) });
    loadSchedule();
  };
}

document.getElementById('ex-search')?.addEventListener('input', debounce(filterExercises, 300));
document.getElementById('eq-filter')?.addEventListener('change', filterExercises);

init().catch(console.error);
