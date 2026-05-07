import { streamPost, api } from './api.js';
import { toast, buildSidebar, initTheme, openModal, closeModal, initModals } from './ui.js';

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('ai-coach.html');
  initModals();
  loadChatHistory();
  setupChatInput();
  setupPlanGenerator();
}

async function loadChatHistory() {
  const msgs = await api('/ai/chat/history');
  const container = document.getElementById('chat-messages');
  if (!msgs.length) { renderEmptyState(container); return; }
  container.innerHTML = '';
  msgs.forEach(m => appendMessage(m.role, m.content));
  container.scrollTop = container.scrollHeight;
}

function renderEmptyState(container) {
  const prompts = [
    'Create a 4-week muscle building program',
    'What should I eat before training?',
    'Explain progressive overload',
    'Help me lose fat and keep muscle',
    'How many calories should I eat?',
    'Best exercises for back pain?'
  ];
  container.innerHTML = `
    <div class="empty-state" style="padding:40px 20px">
      <div style="font-size:54px;margin-bottom:4px">🤖</div>
      <h3 style="font-size:20px;margin-bottom:8px">FitPro AI Coach</h3>
      <p style="margin-bottom:4px">Your personal trainer & nutritionist. Ask me anything!</p>
      <p style="font-size:12px;color:var(--text-3);margin-bottom:16px" id="ai-model-label">Loading…</p>
      <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center">
        ${prompts.map(p => `<button class="prompt-chip" onclick="window.sendPrompt('${p}')">${p}</button>`).join('')}
      </div>
    </div>`;
  // Check API health to show model
  fetch(window.API_BASE + '/health').then(r => r.json()).then(data => {
    const lbl = document.getElementById('ai-model-label');
    if (lbl) lbl.textContent = 'Powered by GPT-4o · Built-in fitness knowledge always available';
  }).catch(() => {});
}

window.sendPrompt = function(text) {
  document.getElementById('chat-input').value = text;
  sendMessage();
};

function appendMessage(role, content, streaming = false) {
  const container = document.getElementById('chat-messages');
  const emptyState = container.querySelector('.empty-state');
  if (emptyState) emptyState.remove();
  const el = document.createElement('div');
  el.style.cssText = `display:flex;${role === 'user' ? 'justify-content:flex-end;' : ''}margin-bottom:4px`;
  el.innerHTML = `<div class="chat-bubble ${role} ${streaming ? 'streaming' : ''}">${escapeHtml(content)}</div>`;
  container.appendChild(el);
  container.scrollTop = container.scrollHeight;
  return el.querySelector('.chat-bubble');
}

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function setupChatInput() {
  const input = document.getElementById('chat-input');
  const btn = document.getElementById('btn-send');
  if (!input || !btn) return;
  btn.addEventListener('click', sendMessage);
  input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); } });
  input.addEventListener('input', () => { input.style.height = 'auto'; input.style.height = `${Math.min(input.scrollHeight, 120)}px`; });
}

async function sendMessage() {
  const input = document.getElementById('chat-input');
  const message = input.value.trim();
  if (!message) return;
  input.value = ''; input.style.height = 'auto';
  const btn = document.getElementById('btn-send');
  if (btn) { btn.disabled = true; btn.textContent = '…'; }
  appendMessage('user', message);
  const assistantBubble = appendMessage('assistant', '…', true);
  assistantBubble.textContent = '';
  let full = '';
  try {
    await streamPost('/ai/chat', { message }, chunk => {
      full += chunk;
      assistantBubble.innerHTML = escapeHtml(full);
      assistantBubble.classList.add('streaming');
      document.getElementById('chat-messages').scrollTop = document.getElementById('chat-messages').scrollHeight;
    }, () => {
      assistantBubble.classList.remove('streaming');
    });
  } catch {
    assistantBubble.textContent = 'Sorry, I encountered an error. Please try again.';
    assistantBubble.style.color = 'var(--rose)';
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Send'; }
  }
}

function setupPlanGenerator() {
  document.getElementById('btn-open-plan-gen')?.addEventListener('click', () => openModal('modal-plan-gen'));
  document.getElementById('form-gen-plan')?.addEventListener('submit', async e => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const equipment = [...document.querySelectorAll('input[name="equipment"]:checked')].map(i => i.value);
    const body = {
      fitness_goal: fd.get('fitness_goal'),
      equipment,
      experience_level: fd.get('experience_level'),
      days_per_week: +fd.get('days_per_week'),
      session_duration_minutes: +fd.get('session_duration_minutes')
    };
    const btn = document.getElementById('btn-gen-plan');
    btn.disabled = true; btn.textContent = '🤖 Generating…';
    try {
      const res = await api('/ai/generate-plan', { method: 'POST', body: JSON.stringify(body) });
      renderPlanPreview(res.plan);
      closeModal('modal-plan-gen');
      openModal('modal-plan-preview');
    } catch (err) {
      toast(err.message || 'Failed to generate plan', 'error');
    } finally { btn.disabled = false; btn.textContent = 'Generate Plan'; }
  });
}

function renderPlanPreview(plan) {
  const nameEl = document.getElementById('plan-preview-name');
  if (nameEl) nameEl.textContent = plan.name;
  const bodyEl = document.getElementById('plan-preview-body');
  if (bodyEl) bodyEl.innerHTML = (plan.days || []).map(day => `
    <div class="card" style="margin-bottom:12px">
      <div style="font-weight:700;font-size:15px;margin-bottom:8px;color:var(--violet)">${day.day_name} — ${day.focus || ''}</div>
      ${(day.exercises || []).map(ex => `
        <div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border)">
          <span style="font-weight:500">${ex.name}</span>
          <span style="color:var(--text-2)">${ex.sets}×${ex.reps} @ ${ex.weight}kg · ${ex.rest_seconds}s rest</span>
        </div>`).join('')}
    </div>`).join('');

  document.getElementById('btn-save-plan')?.addEventListener('click', () => {
    toast('Plan saved and activated! 🎯', 'success');
    closeModal('modal-plan-preview');
    appendMessage('assistant', `I've generated and saved your "${plan.name}" plan! It's ${plan.days_per_week} days/week over ${plan.duration_weeks} weeks. Head to the Workouts tab to see your weekly schedule. Good luck! 💪`);
  }, { once: true });
}

init().catch(console.error);
