import { api } from './api.js';
import { toast, buildSidebar, initTheme, debounce } from './ui.js';
import { getMe } from './auth.js';

let macroChart;
const today = () => new Date().toISOString().split('T')[0];

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('nutrition.html');
  const user = await getMe();
  document.getElementById('log-date').value = today();
  document.getElementById('log-date')?.addEventListener('change', () => loadMeals(user));
  await Promise.all([loadMeals(user), loadWater(user)]);
  setupFoodSearch(user);
}

async function loadMeals(user) {
  const date = document.getElementById('log-date')?.value || today();
  const [meals, summary] = await Promise.all([
    api(`/nutrition/meals?log_date=${date}`),
    api(`/nutrition/summary?log_date=${date}`)
  ]);
  renderMacroRing(summary, user.daily_calorie_goal);
  renderMacroBars(summary, user.daily_calorie_goal);
  renderMeals(meals, user);
  renderMicronutrients(summary);
}

function renderMacroRing(s, goal) {
  const pct = Math.min(100, Math.round((s.calories / goal) * 100));
  const pctEl = document.getElementById('cal-pct'); if (pctEl) pctEl.textContent = `${pct}%`;
  const numEl = document.getElementById('cal-num'); if (numEl) numEl.textContent = `${Math.round(s.calories)} / ${goal} kcal`;
  const ctx = document.getElementById('cal-ring')?.getContext('2d');
  if (!ctx) return;
  if (macroChart) macroChart.destroy();
  macroChart = new Chart(ctx, {
    type: 'doughnut',
    data: { datasets: [{ data: [s.calories, Math.max(0, goal - s.calories)], backgroundColor: ['var(--violet)', 'rgba(255,255,255,0.05)'], borderWidth: 0 }] },
    options: { cutout: '80%', plugins: { legend: { display: false }, tooltip: { enabled: false } }, animation: { duration: 600 } }
  });
}

function renderMacroBars(s, goal) {
  const proteinGoal = Math.round(goal * 0.3 / 4);
  const carbsGoal = Math.round(goal * 0.4 / 4);
  const fatGoal = Math.round(goal * 0.3 / 9);
  const bars = [
    { key: 'protein', val: s.protein_g, goal: proteinGoal, label: 'Protein' },
    { key: 'carbs', val: s.carbs_g, goal: carbsGoal, label: 'Carbs' },
    { key: 'fat', val: s.fat_g, goal: fatGoal, label: 'Fat' }
  ];
  const el = document.getElementById('macro-bars');
  if (!el) return;
  el.innerHTML = bars.map(b => `
    <div style="margin-bottom:14px">
      <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px">
        <span style="font-weight:500">${b.label}</span>
        <span style="color:var(--text-2)">${Math.round(b.val)}g / ${b.goal}g &nbsp;<span style="color:var(--text-3)">${Math.round((b.val/b.goal)*100)}%</span></span>
      </div>
      <div class="progress-bar" style="height:6px"><div class="progress-fill ${b.key}" style="width:${Math.min(100, (b.val/b.goal)*100)}%"></div></div>
    </div>`).join('');
}

function renderMeals(meals, user) {
  const slots = ['breakfast', 'lunch', 'dinner', 'snacks'];
  slots.forEach(slot => {
    const slotMeals = meals.filter(m => m.meal_type === slot);
    const container = document.getElementById(`meals-${slot}`);
    const totalEl = document.getElementById(`total-${slot}`);
    if (totalEl) totalEl.textContent = `${Math.round(slotMeals.reduce((a, m) => a + m.calories, 0))} kcal`;
    if (!container) return;
    container.innerHTML = slotMeals.length ? slotMeals.map(m => `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border)">
        <div>
          <div style="font-size:14px;font-weight:500">${m.food_name}</div>
          <div style="font-size:12px;color:var(--text-2)">${m.serving_size}${m.serving_unit} · P:${Math.round(m.protein_g)}g C:${Math.round(m.carbs_g)}g F:${Math.round(m.fat_g)}g</div>
        </div>
        <div style="display:flex;align-items:center;gap:8px">
          <span style="font-weight:600;color:var(--violet)">${Math.round(m.calories)} kcal</span>
          <button onclick="window.deleteMeal(${m.id})" style="background:none;border:none;color:#f87171;cursor:pointer;font-size:16px">✕</button>
        </div>
      </div>`).join('')
      : `<div style="font-size:13px;color:var(--text-3);padding:12px 0">No food logged yet</div>`;
  });
}

window.deleteMeal = async (id) => {
  await api(`/nutrition/meals/${id}`, { method: 'DELETE' });
  toast('Removed', 'success');
  const user = await getMe();
  loadMeals(user);
};

function renderMicronutrients(s) {
  const fiberEl = document.getElementById('micro-fiber'); if (fiberEl) fiberEl.textContent = `${(s.fiber_g || 0).toFixed(1)}g`;
  const sodiumEl = document.getElementById('micro-sodium'); if (sodiumEl) sodiumEl.textContent = `${(s.sodium_mg || 0).toFixed(0)}mg`;
}

function setupFoodSearch(user) {
  const input    = document.getElementById('food-search');
  const dropdown = document.getElementById('food-dropdown');
  if (!input || !dropdown) return;
  let currentMealType = 'breakfast';

  document.querySelectorAll('[data-meal-type]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-meal-type]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentMealType = btn.dataset.mealType;
    });
  });

  // ── Search: tries Open Food Facts, falls back to USDA if empty ──────────────
  const search = debounce(async (q) => {
    if (!q || q.length < 2) { dropdown.style.display = 'none'; return; }
    dropdown.innerHTML = `
      <div style="padding:14px 16px;display:flex;align-items:center;gap:10px;color:var(--text-2);font-size:13px">
        <span style="display:inline-block;width:14px;height:14px;border:2px solid var(--violet);border-top-color:transparent;border-radius:50%;animation:spin .7s linear infinite"></span>
        Searching food database…
      </div>
      <style>@keyframes spin{to{transform:rotate(360deg)}}</style>`;
    dropdown.style.display = 'block';

    try {
      // Primary: Open Food Facts (most data, worldwide)
      const r = await Promise.race([
        fetch(`https://world.openfoodfacts.org/cgi/search.pl?search_terms=${encodeURIComponent(q)}&json=1&page_size=10&fields=product_name,brands,nutriments,serving_size`),
        new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), 5000))
      ]);
      const data = await r.json();
      let products = (data.products || []).filter(p => p.product_name && p.product_name.trim());

      if (products.length) {
        renderResults(products.map(p => {
          const n = p.nutriments || {};
          // Try multiple calorie field names
          const cal = Math.round(
            n['energy-kcal_100g'] || n['energy_100g'] / 4.184 ||
            n['energy-kcal']      || n['energy'] / 4.184 || 0
          );
          return {
            name:   p.product_name.trim(),
            brand:  p.brands ? `· ${p.brands.split(',')[0].trim()}` : '',
            cal,
            prot:   +(n['proteins_100g']       || n['proteins']       || 0),
            carbs:  +(n['carbohydrates_100g']   || n['carbohydrates']  || 0),
            fat:    +(n['fat_100g']             || n['fat']            || 0),
            fiber:  +(n['fiber_100g']           || n['fiber']          || 0),
            source: 'Open Food Facts'
          };
        }));
        return;
      }
    } catch (_) {}

    // Fallback: USDA FoodData Central (no key needed for basic foods)
    try {
      const r2 = await Promise.race([
        fetch(`https://api.nal.usda.gov/fdc/v1/foods/search?query=${encodeURIComponent(q)}&dataType=SR%20Legacy,Foundation&pageSize=10&api_key=DEMO_KEY`),
        new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), 5000))
      ]);
      const data2 = await r2.json();
      const foods = (data2.foods || []).slice(0, 10);
      if (foods.length) {
        renderResults(foods.map(f => {
          const getNut = (name) => {
            const n = (f.foodNutrients || []).find(x => x.nutrientName === name);
            return n ? +(n.value || 0) : 0;
          };
          return {
            name:   f.description,
            brand:  f.brandOwner ? `· ${f.brandOwner}` : (f.foodCategory ? `· ${f.foodCategory}` : ''),
            cal:    Math.round(getNut('Energy')),
            prot:   getNut('Protein'),
            carbs:  getNut('Carbohydrate, by difference'),
            fat:    getNut('Total lipid (fat)'),
            fiber:  getNut('Fiber, total dietary'),
            source: 'USDA'
          };
        }));
        return;
      }
    } catch (_) {}

    // Nothing found
    dropdown.innerHTML = `
      <div style="padding:14px 16px">
        <div style="font-size:13px;color:var(--text-2);margin-bottom:8px">No results for "<strong>${q}</strong>"</div>
        <button class="btn btn-sm btn-ghost" onclick="window.openManualEntry()">+ Add manually</button>
      </div>`;
  }, 350);

  function renderResults(items) {
    if (!items.length) {
      dropdown.innerHTML = `<div style="padding:14px 16px;font-size:13px;color:var(--text-2)">No results found. <button class="btn btn-sm btn-ghost" onclick="window.openManualEntry()">Add manually</button></div>`;
      return;
    }
    dropdown.innerHTML = items.map((item, i) => `
      <div
        style="padding:10px 16px;cursor:pointer;border-bottom:1px solid var(--border);transition:background 150ms"
        onmouseenter="this.style.background='var(--bg-2)'"
        onmouseleave="this.style.background=''"
        onclick="window.selectFood(${JSON.stringify(item.name)},${item.cal},${item.prot},${item.carbs},${item.fat},${item.fiber})"
      >
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
          <div style="flex:1;min-width:0">
            <div style="font-size:13.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${item.name}</div>
            <div style="font-size:11.5px;color:var(--text-2);margin-top:2px">${item.brand}</div>
          </div>
          <div style="font-size:13px;font-weight:700;color:var(--violet);flex-shrink:0">${item.cal} kcal</div>
        </div>
        <div style="font-size:11.5px;color:var(--text-2);margin-top:4px;display:flex;gap:10px">
          <span>P: <strong style="color:var(--sky)">${item.prot.toFixed(1)}g</strong></span>
          <span>C: <strong style="color:var(--amber)">${item.carbs.toFixed(1)}g</strong></span>
          <span>F: <strong style="color:var(--rose)">${item.fat.toFixed(1)}g</strong></span>
          ${item.fiber > 0 ? `<span>Fiber: <strong>${item.fiber.toFixed(1)}g</strong></span>` : ''}
        </div>
      </div>`).join('') +
      `<div style="padding:7px 14px;font-size:11px;color:var(--text-3);border-top:1px solid var(--border)">
        Source: ${items[0]?.source || 'Open Food Facts'} · Per 100g unless noted
      </div>`;
  }

  input.addEventListener('input', e => search(e.target.value));
  document.addEventListener('click', e => {
    if (!e.target.closest('#food-search-wrapper')) dropdown.style.display = 'none';
  });

  window.selectFood = async (name, cal, prot, carbs, fat, fiber = 0) => {
    dropdown.style.display = 'none';
    input.value = '';
    const serving = +(document.getElementById('serving-size')?.value || 100);
    const ratio   = serving / 100;
    const date    = document.getElementById('log-date')?.value || today();
    try {
      await api('/nutrition/meals', { method: 'POST', body: JSON.stringify({
        meal_type:    currentMealType,
        food_name:    name,
        serving_size: serving,
        serving_unit: 'g',
        calories:     +(cal   * ratio).toFixed(1),
        protein_g:    +(prot  * ratio).toFixed(1),
        carbs_g:      +(carbs * ratio).toFixed(1),
        fat_g:        +(fat   * ratio).toFixed(1),
        fiber_g:      +(fiber * ratio).toFixed(1),
        log_date:     date
      }) });
      toast(`${name} logged! ✓`, 'success');
      loadMeals(user);
    } catch (e) {
      toast(e.message || 'Failed to log', 'error');
    }
  };

  window.openManualEntry = () => {
    dropdown.style.display = 'none';
    document.getElementById('manual-entry-form').style.display = '';
    document.getElementById('m-name')?.focus();
  };

  document.getElementById('btn-save-manual')?.addEventListener('click', async () => {
    const name  = document.getElementById('m-name').value.trim();
    const cal   = +document.getElementById('m-cal').value;
    const prot  = +document.getElementById('m-prot').value;
    const carbs = +document.getElementById('m-carbs').value;
    const fat   = +document.getElementById('m-fat').value;
    const date  = document.getElementById('log-date')?.value || today();
    if (!name || !cal) { toast('Name and calories are required', 'error'); return; }
    try {
      await api('/nutrition/meals', { method: 'POST', body: JSON.stringify({
        meal_type: currentMealType, food_name: name,
        serving_size: 100, serving_unit: 'g',
        calories: cal, protein_g: prot, carbs_g: carbs, fat_g: fat, log_date: date
      }) });
      toast(`${name} logged! ✓`, 'success');
      document.getElementById('manual-entry-form').style.display = 'none';
      document.getElementById('m-name').value = '';
      document.getElementById('m-cal').value  = '';
      document.getElementById('m-prot').value = '';
      document.getElementById('m-carbs').value= '';
      document.getElementById('m-fat').value  = '';
      loadMeals(user);
    } catch (e) { toast(e.message || 'Failed to save', 'error'); }
  });
}


async function loadWater(user) {
  const w = await api(`/nutrition/water?log_date=${today()}`);
  renderWaterCups(w.cups_filled || 0, user);
}

function renderWaterCups(filled, user) {
  const grid = document.getElementById('water-grid');
  if (!grid) return;
  const mlPerCup = Math.round(user.daily_water_goal_ml / 8);
  grid.innerHTML = Array.from({ length: 8 }, (_, i) => `
    <div onclick="window.toggleCup(${i})" title="Glass ${i+1} (${mlPerCup}ml)" style="
      cursor:pointer;
      aspect-ratio:3/4;
      border-radius:4px 4px 8px 8px;
      border:2px solid ${i < filled ? 'var(--sky)' : 'var(--border)'};
      background:${i < filled ? 'rgba(56,189,248,0.18)' : 'transparent'};
      display:flex;flex-direction:column;align-items:center;justify-content:flex-end;
      padding-bottom:4px;
      transition:all 0.2s;
      position:relative;
      overflow:hidden;
    ">
      ${i < filled ? `<div style="position:absolute;bottom:0;left:0;right:0;height:${30 + (i/7)*50}%;background:rgba(56,189,248,0.25);transition:height 0.4s"></div>` : ''}
      <span style="font-size:14px;position:relative;z-index:1">${i < filled ? '💧' : '🫙'}</span>
      <span style="font-size:9px;color:${i < filled ? 'var(--sky)' : 'var(--text-3)'};font-weight:600;position:relative;z-index:1;margin-top:2px">${i+1}</span>
    </div>`).join('');

  // Update stats
  const amtEl = document.getElementById('water-amount');
  if (amtEl) amtEl.textContent = `${filled * mlPerCup}ml / ${user.daily_water_goal_ml}ml`;
  const bigEl = document.getElementById('water-cups-big');
  if (bigEl) bigEl.textContent = filled;
  const bar = document.getElementById('water-progress-bar');
  if (bar) bar.style.width = `${Math.min(100, (filled/8)*100)}%`;
}

window.toggleCup = async (idx) => {
  const user = await getMe();
  const date = today();
  const w = await api(`/nutrition/water?log_date=${date}`);
  const current = w.cups_filled || 0;
  const newCups = idx < current ? idx : idx + 1;
  await api('/nutrition/water', { method: 'PUT', body: JSON.stringify({ cups_filled: newCups, log_date: date }) });
  renderWaterCups(newCups, user);
};

window.addWaterQuick = async (glasses) => {
  const user = await getMe();
  const date = today();
  const w = await api(`/nutrition/water?log_date=${date}`);
  const newCups = Math.min(8, (w.cups_filled || 0) + glasses);
  await api('/nutrition/water', { method: 'PUT', body: JSON.stringify({ cups_filled: newCups, log_date: date }) });
  renderWaterCups(newCups, user);
  toast(`+${glasses} glass${glasses > 1 ? 'es' : ''} logged 💧`, 'success');
};

window.clearWater = async () => {
  const date = today();
  await api('/nutrition/water', { method: 'PUT', body: JSON.stringify({ cups_filled: 0, log_date: date }) });
  const user = await getMe();
  renderWaterCups(0, user);
  toast('Water log reset', 'info');
};

init().catch(console.error);
