import { api } from './api.js';
import { toast, buildSidebar, initTheme, openModal, closeModal, initModals, timeAgo } from './ui.js';

let currentPage = 0, loading = false, allLoaded = false;
const PAGE_SIZE = 15;

async function init() {
  initTheme();
  document.getElementById('shell').innerHTML = buildSidebar('community.html');
  initModals();
  await Promise.all([loadFeed(), loadChallenges(), loadBadges()]);
  setupIntersectionObserver();
  setupPostForm();
}

async function loadFeed() {
  if (loading || allLoaded) return;
  loading = true;
  const posts = await api(`/community/feed?skip=${currentPage * PAGE_SIZE}&limit=${PAGE_SIZE}`);
  if (posts.length < PAGE_SIZE) allLoaded = true;
  const container = document.getElementById('feed');
  if (!posts.length && currentPage === 0) {
    container.innerHTML = `<div class="empty-state"><div style="font-size:48px">🏆</div><h3>No posts yet</h3><p>Be the first to share your progress!</p></div>`;
    loading = false; return;
  }
  posts.forEach(p => container.insertAdjacentHTML('beforeend', renderPost(p)));
  currentPage++;
  loading = false;
}

function renderPost(p) {
  const typeLabel = { workout_complete: '💪 Workout', milestone: '🎯 Milestone', progress_photo: '📸 Progress', custom_post: '💬 Post' };
  return `<div class="feed-post" id="post-${p.id}" style="margin-bottom:16px">
    <div class="post-author">
      <img class="avatar" src="${p.author_avatar || `https://ui-avatars.com/api/?name=${encodeURIComponent(p.author_name)}&background=1a2840&color=39ff82`}" alt="">
      <div>
        <div style="font-weight:600;font-size:14px">${p.author_name}</div>
        <div style="font-size:12px;color:var(--text-2)">${typeLabel[p.post_type] || '💬 Post'} · ${timeAgo(p.created_at)}</div>
      </div>
    </div>
    <p style="font-size:14px;line-height:1.7;margin-bottom:${p.image_url ? '12px' : '0'}">${p.content}</p>
    ${p.image_url ? `<img src="${p.image_url}" style="width:100%;border-radius:8px;margin-bottom:4px">` : ''}
    <div class="post-actions">
      <button class="post-action-btn ${p.is_liked ? 'liked' : ''}" id="like-btn-${p.id}" onclick="window.toggleLike(${p.id})">
        ${p.is_liked ? '❤️' : '🤍'} <span id="like-count-${p.id}">${p.likes_count}</span>
      </button>
      <button class="post-action-btn" onclick="window.toggleComments(${p.id})">
        💬 <span>${p.comments_count}</span>
      </button>
      <button class="post-action-btn" onclick="window.sharePost(${p.id})">🔗 Share</button>
    </div>
    <div id="comments-${p.id}" style="display:none;margin-top:12px;padding-top:12px;border-top:1px solid var(--border)"></div>
  </div>`;
}

window.toggleLike = async postId => {
  const res = await api(`/community/posts/${postId}/like`, { method: 'POST' });
  const btn = document.getElementById(`like-btn-${postId}`);
  const count = document.getElementById(`like-count-${postId}`);
  if (!btn || !count) return;
  const n = parseInt(count.textContent) || 0;
  if (res.liked) { btn.classList.add('liked'); btn.innerHTML = `❤️ <span id="like-count-${postId}">${n + 1}</span>`; }
  else { btn.classList.remove('liked'); btn.innerHTML = `🤍 <span id="like-count-${postId}">${Math.max(0, n - 1)}</span>`; }
};

window.toggleComments = async postId => {
  const el = document.getElementById(`comments-${postId}`);
  if (!el) return;
  if (el.style.display !== 'none') { el.style.display = 'none'; return; }
  el.style.display = 'block';
  const comments = await api(`/community/posts/${postId}/comments`);
  el.innerHTML = (comments.length ? comments.map(c => `
    <div style="margin-bottom:10px">
      <div style="display:flex;gap:8px;align-items:flex-start">
        <img class="avatar" style="width:28px;height:28px;flex-shrink:0" src="https://ui-avatars.com/api/?name=${encodeURIComponent(c.author_name)}&background=1a2840&color=39ff82&size=28" alt="">
        <div style="flex:1">
          <div style="font-size:13px"><strong>${c.author_name}</strong> · <span style="color:var(--text-3);font-size:11px">${timeAgo(c.created_at)}</span></div>
          <div style="font-size:13px;margin-top:3px">${c.content}</div>
          <button style="font-size:11px;color:var(--text-2);background:none;border:none;cursor:pointer;padding:2px 0;margin-top:2px" onclick="window.replyTo(${postId},${c.id},'${c.author_name.replace(/'/g, "\\'")}')">Reply</button>
          ${(c.replies || []).map(r => `<div style="margin-left:16px;margin-top:6px;padding-left:10px;border-left:2px solid var(--border)"><strong style="font-size:12px">${r.author_name}</strong><div style="font-size:12px;color:var(--text-2)">${r.content}</div></div>`).join('')}
        </div>
      </div>
    </div>`).join('') : '<p style="font-size:13px;color:var(--text-2)">No comments yet.</p>') +
    `<div id="reply-form-${postId}" style="display:none;margin-top:10px"></div>
    <div style="display:flex;gap:8px;margin-top:12px">
      <input class="input" id="comment-input-${postId}" placeholder="Add a comment…" style="flex:1;padding:8px 12px">
      <button class="btn btn-primary btn-sm" onclick="window.submitComment(${postId})">Post</button>
    </div>`;
};

window.replyTo = function(postId, parentId, authorName) {
  const rf = document.getElementById(`reply-form-${postId}`);
  if (!rf) return;
  rf.style.display = '';
  rf.innerHTML = `<div style="display:flex;gap:8px;align-items:center">
    <input class="input" id="reply-input-${postId}-${parentId}" placeholder="Reply to ${authorName}…" style="flex:1;padding:8px 12px">
    <button class="btn btn-primary btn-sm" onclick="window.submitComment(${postId},${parentId})">Reply</button>
    <button class="btn btn-ghost btn-sm" onclick="this.closest('#reply-form-${postId}').style.display='none'">✕</button>
  </div>`;
};

window.submitComment = async (postId, parentId = null) => {
  const inputId = parentId ? `reply-input-${postId}-${parentId}` : `comment-input-${postId}`;
  const input = document.getElementById(inputId);
  const content = input?.value.trim();
  if (!content) return;
  await api(`/community/posts/${postId}/comments`, { method: 'POST', body: JSON.stringify({ content, parent_id: parentId }) });
  toast('Comment posted!', 'success');
  window.toggleComments(postId);
  setTimeout(() => window.toggleComments(postId), 100);
};

window.sharePost = postId => {
  const url = `${window.location.origin}/community.html#post-${postId}`;
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(url).then(() => toast('Link copied! 🔗', 'success')).catch(() => _fallbackCopy(url));
  } else {
    _fallbackCopy(url);
  }
};
function _fallbackCopy(text) {
  const el = document.createElement('textarea');
  el.value = text; el.style.position = 'fixed'; el.style.opacity = '0';
  document.body.appendChild(el); el.select();
  try { document.execCommand('copy'); toast('Link copied! 🔗', 'success'); }
  catch { toast('Copy: ' + text, 'info', 6000); }
  document.body.removeChild(el);
}

function setupPostForm() {
  document.getElementById('btn-new-post')?.addEventListener('click', () => openModal('modal-new-post'));
  document.getElementById('form-new-post')?.addEventListener('submit', async e => {
    e.preventDefault();
    const fd = new FormData(e.target);
    await api('/community/posts', { method: 'POST', body: JSON.stringify({ post_type: fd.get('post_type'), content: fd.get('content') }) });
    toast('Posted! 🎉', 'success');
    closeModal('modal-new-post');
    e.target.reset();
    currentPage = 0; allLoaded = false;
    document.getElementById('feed').innerHTML = '';
    loadFeed();
  });
}

async function loadChallenges() {
  const challenges = await api('/community/challenges');
  const el = document.getElementById('challenges-list');
  if (!el) return;
  el.innerHTML = challenges.length ? challenges.map(c => `
    <div class="card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div style="flex:1">
          <div style="font-weight:700;font-size:15px">${c.title}</div>
          <div style="font-size:13px;color:var(--text-2);margin-top:4px">${c.description}</div>
          <div style="font-size:12px;color:var(--text-3);margin-top:6px">🎯 Target: ${c.target_value} ${c.metric} · 👥 ${c.participant_count} joined</div>
          ${c.is_joined ? `<div style="margin-top:8px">
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px">
              <span>Your progress</span><span>${c.my_value} / ${c.target_value}</span>
            </div>
            <div class="progress-bar" style="height:6px"><div class="progress-fill" style="width:${Math.min(100, (c.my_value / c.target_value) * 100)}%"></div></div>
          </div>` : ''}
        </div>
        <button class="btn btn-sm ${c.is_joined ? 'btn-ghost' : 'btn-primary'}" style="margin-left:12px;flex-shrink:0" onclick="window.joinChallenge(${c.id},this)">${c.is_joined ? 'Leave' : 'Join'}</button>
      </div>
      ${c.is_joined ? `<button class="btn btn-ghost btn-sm" style="margin-top:10px;font-size:12px" onclick="window.viewLeaderboard(${c.id},'${c.title.replace(/'/g, "\\'")}')">🏆 Leaderboard</button>` : ''}
    </div>`).join('')
    : '<div class="empty-state"><p>No active challenges right now</p></div>';
  // Mirror to mobile
  const mobile = document.getElementById('challenges-list-mobile');
  if (mobile) mobile.innerHTML = document.getElementById('challenges-list').innerHTML;
}

window.joinChallenge = async (id, btn) => {
  const res = await api(`/community/challenges/${id}/join`, { method: 'POST' });
  btn.textContent = res.joined ? 'Leave' : 'Join';
  btn.className = `btn btn-sm ${res.joined ? 'btn-ghost' : 'btn-primary'}`;
  toast(res.joined ? 'Challenge joined! 💪' : 'Left challenge', res.joined ? 'success' : 'info');
  loadChallenges();
};

window.viewLeaderboard = async (id, title) => {
  const lb = await api(`/community/challenges/${id}/leaderboard`);
  const titleEl = document.getElementById('lb-title');
  if (titleEl) titleEl.textContent = `${title} — Leaderboard`;
  const bodyEl = document.getElementById('lb-body');
  if (bodyEl) bodyEl.innerHTML = lb.map(r => `
    <div style="display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--border)">
      <span style="font-size:20px;width:28px;text-align:center">${r.rank === 1 ? '🥇' : r.rank === 2 ? '🥈' : r.rank === 3 ? '🥉' : r.rank}</span>
      <span style="flex:1;font-weight:${r.is_me ? '700' : '400'};color:${r.is_me ? 'var(--violet)' : 'var(--text)'}">${r.user_name}${r.is_me ? ' (you)' : ''}</span>
      <span style="font-variant-numeric:tabular-nums;font-weight:600">${r.value}</span>
    </div>`).join('');
  openModal('modal-leaderboard');
};

async function loadBadges() {
  const badges = await api('/community/badges');
  const el = document.getElementById('badges-grid');
  if (!el) return;
  el.innerHTML = badges.length ? badges.map(b => `
    <div class="card" style="text-align:center;padding:16px;cursor:pointer;position:relative" onclick="window.togglePin(${b.id},this)">
      ${b.is_pinned ? '<div style="position:absolute;top:8px;right:8px;font-size:10px;background:var(--violet-glow);color:var(--violet);padding:2px 6px;border-radius:99px">Pinned</div>' : ''}
      <div style="font-size:36px">${b.icon}</div>
      <div style="font-weight:600;font-size:13px;margin-top:6px">${b.name}</div>
      <div style="font-size:11px;color:var(--text-2);margin-top:4px">${b.description}</div>
    </div>`).join('')
    : '<div class="empty-state" style="grid-column:1/-1"><p>Complete workouts to earn badges! 🏅</p></div>';
  // Mirror to mobile
  const mobileBadges = document.getElementById('badges-grid-mobile');
  if (mobileBadges) mobileBadges.innerHTML = document.getElementById('badges-grid').innerHTML;
}

window.togglePin = async (id) => {
  const res = await api(`/community/badges/${id}/pin`, { method: 'PATCH' });
  toast(res.is_pinned ? 'Badge pinned! 📌' : 'Badge unpinned', 'success');
  loadBadges();
};

function setupIntersectionObserver() {
  const sentinel = document.getElementById('feed-sentinel');
  if (!sentinel) return;
  new IntersectionObserver(entries => { if (entries[0].isIntersecting) loadFeed(); }, { threshold: 0.1 }).observe(sentinel);
}

init().catch(console.error);
