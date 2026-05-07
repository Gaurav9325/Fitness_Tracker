import { api } from './api.js';
import { toast, animateNumber, buildSidebar, initTheme, formatDuration } from './ui.js';
import { getMe } from './auth.js';

let macroChart, activityChart;

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('dashboard.html');
  const user = await getMe();

  document.getElementById('user-name').textContent = `Hey, ${(user.full_name || 'Athlete').split(' ')[0]} 👋`;
  document.getElementById('today-date').textContent = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  document.getElementById('streak-count').textContent = user.streak_count || 0;
  const sc2 = document.getElementById('streak-count-2');
  if (sc2) sc2.textContent = user.streak_count || 0;

  await Promise.all([loadSummary(user), loadWeeklyActivity(), loadRecentWorkouts(), loadRecentMeals(user)]);
  document.getElementById('skel-summary').style.display = 'none';
  document.getElementById('summary-content').style.display = '';
  if (user.is_premium) checkAdjustmentNote();
}

async function loadSummary(user) {
  const today = new Date().toISOString().split('T')[0];
  const [nutrition, water, sessions] = await Promise.all([
    api(`/nutrition/summary?log_date=${today}`),
    api(`/nutrition/water?log_date=${today}`),
    api('/workouts/sessions?limit=50')
  ]);

  const calPct = Math.min(100, Math.round((nutrition.calories / user.daily_calorie_goal) * 100));
  animateNumber(document.getElementById('cal-consumed'), Math.round(nutrition.calories), 800);
  animateNumber(document.getElementById('cal-goal'), user.daily_calorie_goal, 800);
  document.getElementById('cal-bar').style.width = `${calPct}%`;

  const todayWorkouts = sessions.filter(s => s.created_at?.startsWith(today) && s.completed);
  const weekSessions  = sessions.filter(s => {
    const d = new Date(s.created_at); const now = new Date();
    return s.completed && (now - d) < 7 * 86400000;
  });
  animateNumber(document.getElementById('workouts-done'), todayWorkouts.length, 400);
  animateNumber(document.getElementById('water-cups'), water.cups_filled || 0, 400);

  // Weekly workouts count
  const wkEl = document.getElementById('week-workouts');
  if (wkEl) animateNumber(wkEl, weekSessions.length, 600);

  renderMacroChart(nutrition, user.daily_calorie_goal);

  const macroEl = document.getElementById('macro-stats');
  if (macroEl) {
    macroEl.innerHTML = `
      <div style="display:flex;justify-content:space-around;font-size:13px;margin-top:4px">
        <div style="text-align:center">
          <div style="font-size:16px;font-weight:800;color:var(--sky)">${Math.round(nutrition.protein_g)}g</div>
          <div style="font-size:10px;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em">Protein</div>
        </div>
        <div style="text-align:center">
          <div style="font-size:16px;font-weight:800;color:var(--amber)">${Math.round(nutrition.carbs_g)}g</div>
          <div style="font-size:10px;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em">Carbs</div>
        </div>
        <div style="text-align:center">
          <div style="font-size:16px;font-weight:800;color:var(--rose)">${Math.round(nutrition.fat_g)}g</div>
          <div style="font-size:10px;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em">Fat</div>
        </div>
      </div>`;
  }
}

async function loadWeeklyActivity() {
  const sessions = await api('/workouts/sessions?limit=100');
  const last7 = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const ds = d.toISOString().split('T')[0];
    const daySessions = sessions.filter(s => s.created_at?.startsWith(ds) && s.completed);
    const mins = daySessions.reduce((a, s) => a + Math.round((s.duration_seconds || 0) / 60), 0);
    last7.push({ date: d.toLocaleDateString('en-US', { weekday: 'short' }), mins, count: daySessions.length });
  }
  const ctx = document.getElementById('activity-chart')?.getContext('2d');
  if (!ctx) return;
  if (activityChart) activityChart.destroy();
  activityChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: last7.map(d => d.date),
      datasets: [{
        data: last7.map(d => d.mins),
        backgroundColor: last7.map(d => d.mins > 0 ? 'rgba(124,106,247,0.75)' : 'rgba(124,106,247,0.12)'),
        borderRadius: 6, borderSkipped: false
      }]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => `${c.raw} min (${last7[c.dataIndex].count} workout${last7[c.dataIndex].count !== 1 ? 's' : ''})` } } },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#7a87a3', font: { size: 11 } } },
        y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#7a87a3', stepSize: 30, font: { size: 11 } }, beginAtZero: true }
      }
    }
  });
}

function renderMacroChart(nut, goal) {
  const ctx = document.getElementById('macro-chart')?.getContext('2d');
  if (!ctx) return;
  if (macroChart) macroChart.destroy();
  const remaining = Math.max(0, goal - nut.calories);
  macroChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['Protein', 'Carbs', 'Fat', 'Remaining'],
      datasets: [{ data: [nut.protein_g * 4, nut.carbs_g * 4, nut.fat_g * 4, remaining], backgroundColor: ['#38bdf8', '#f59e0b', '#f43f5e', 'rgba(255,255,255,0.05)'], borderWidth: 0 }]
    },
    options: {
      cutout: '74%', responsive: true, maintainAspectRatio: false,
      animation: { animateRotate: true, duration: 900 },
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => `${Math.round(c.raw)} kcal` } } }
    }
  });
  const center = document.getElementById('macro-center');
  if (center) {
    center.innerHTML = `<div style="font-size:20px;font-weight:800;color:var(--text)">${Math.round(nut.calories)}</div><div style="font-size:10px;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em">kcal today</div>`;
  }
}

async function loadRecentWorkouts() {
  const el = document.getElementById('recent-workouts');
  if (!el) return;
  const sessions = await api('/workouts/sessions?limit=5');
  const completed = sessions.filter(s => s.completed);
  if (!completed.length) {
    el.innerHTML = `<div style="text-align:center;padding:20px;color:var(--text-2);font-size:13px">No workouts yet — <a href="workouts.html" style="color:var(--violet)">start your first one!</a></div>`;
    return;
  }
  el.innerHTML = completed.map(s => `
    <div style="display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--border)">
      <div>
        <div style="font-size:13.5px;font-weight:600">${s.name}</div>
        <div style="font-size:12px;color:var(--text-2);margin-top:2px">${new Date(s.created_at).toLocaleDateString('en-US',{month:'short',day:'numeric'})} · ${formatDuration(s.duration_seconds)}</div>
      </div>
      <div style="text-align:right">
        <div style="font-size:14px;font-weight:700;color:var(--violet)">${(s.total_volume_kg||0).toFixed(0)} kg</div>
        <div style="font-size:11px;color:var(--text-2)">volume</div>
      </div>
    </div>`).join('').replace(/border-bottom.*last-child/,'');
}

async function loadRecentMeals(user) {
  const el = document.getElementById('recent-meals');
  if (!el) return;
  const today = new Date().toISOString().split('T')[0];
  const meals = await api(`/nutrition/meals?log_date=${today}`);
  if (!meals.length) {
    el.innerHTML = `<div style="text-align:center;padding:20px;color:var(--text-2);font-size:13px">Nothing logged yet — <a href="nutrition.html" style="color:var(--violet)">log your first meal!</a></div>`;
    return;
  }
  const bySlot = { breakfast: [], lunch: [], dinner: [], snacks: [] };
  meals.forEach(m => { if (bySlot[m.meal_type]) bySlot[m.meal_type].push(m); });
  const slotIcons = { breakfast: '🌅', lunch: '☀️', dinner: '🌙', snacks: '🍎' };
  el.innerHTML = Object.entries(bySlot).filter(([, v]) => v.length).map(([slot, items]) => {
    const kcal = items.reduce((a, m) => a + m.calories, 0);
    return `
      <div style="padding:8px 0;border-bottom:1px solid var(--border)">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
          <span style="font-size:12px;font-weight:700;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em">${slotIcons[slot]} ${slot}</span>
          <span style="font-size:13px;font-weight:700;color:var(--violet)">${Math.round(kcal)} kcal</span>
        </div>
        ${items.slice(0,3).map(m => `<div style="font-size:12.5px;color:var(--text-2);padding:1px 0">${m.food_name} <span style="color:var(--text-3)">· ${Math.round(m.calories)} kcal</span></div>`).join('')}
        ${items.length > 3 ? `<div style="font-size:11.5px;color:var(--text-3)">+${items.length-3} more</div>` : ''}
      </div>`;
  }).join('');
}

async function checkAdjustmentNote() {
  try {
    const plan = await api('/workouts/plan');
    if (plan?.adjustment_note) {
      const banner = document.getElementById('adjustment-banner');
      if (banner) {
        banner.innerHTML = `<div class="card" style="border-color:var(--violet);background:var(--violet-soft);margin-bottom:16px">
          <div style="display:flex;align-items:center;gap:10px">
            <span style="font-size:24px">🤖</span>
            <div>
              <div style="font-weight:700;color:var(--violet);margin-bottom:2px">AI Plan Update</div>
              <div style="font-size:13px">${plan.adjustment_note}</div>
            </div>
            <button onclick="this.closest('.card').remove()" style="margin-left:auto;background:none;border:none;color:var(--text-3);cursor:pointer;font-size:18px">×</button>
          </div>
        </div>`;
      }
    }
  } catch {}
}

document.getElementById('btn-log-meal')?.addEventListener('click', () => window.location.href = 'nutrition.html');
document.getElementById('btn-start-workout')?.addEventListener('click', () => window.location.href = 'workouts.html');
document.getElementById('btn-log-water')?.addEventListener('click', async () => {
  const today = new Date().toISOString().split('T')[0];
  const w = await api(`/nutrition/water?log_date=${today}`);
  const cups = Math.min(8, (w.cups_filled || 0) + 1);
  await api('/nutrition/water', { method: 'PUT', body: JSON.stringify({ cups_filled: cups, log_date: today }) });
  toast('Water logged! 💧', 'success');
  animateNumber(document.getElementById('water-cups'), cups, 300);
});

init().catch(console.error);
