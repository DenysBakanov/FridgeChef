const THEME_KEY = 'fc_b_theme';

export function getTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  if (saved === 'dark' || saved === 'light') return saved;
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function applyTheme(theme) {
  const normalized = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = normalized;
  localStorage.setItem(THEME_KEY, normalized);
  return normalized;
}

export function initTheme() {
  return applyTheme(getTheme());
}

export function toggleTheme() {
  return applyTheme(getTheme() === 'dark' ? 'light' : 'dark');
}

export function escapeHtml(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function showToast(message) {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const el = document.createElement('div');
  el.className = 'toast-msg';
  el.textContent = message;
  root.appendChild(el);
  window.setTimeout(() => {
    el.remove();
  }, 3400);
}

export function initDialogSystem() {
  document.querySelectorAll('[data-close-dialog]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const dlg = document.getElementById(btn.getAttribute('data-close-dialog'));
      if (dlg) dlg.close();
    });
  });

  document.querySelectorAll('dialog').forEach((dlg) => {
    dlg.addEventListener('close', () => {
      dlg.returnValue = '';
    });
  });

  // Fallback light dismiss when browser lacks native dialog.closedBy
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      let pressedOutside = false;
      dialog.addEventListener('pointerdown', (e) => {
        pressedOutside = outside(e, dialog);
      });
      dialog.addEventListener('pointerup', (e) => {
        if (pressedOutside && outside(e, dialog)) dialog.close();
      });
    });
  }
}

export function renderMacroDonutSvg(proteins, fats, carbs, calories) {
  const p = Number(proteins) || 0;
  const f = Number(fats) || 0;
  const c = Number(carbs) || 0;
  const total = p + f + c || 1;
  const circ = 2 * Math.PI * 36;
  const pLen = (p / total) * circ;
  const fLen = (f / total) * circ;
  const cLen = (c / total) * circ;

  return `
    <svg width="96" height="96" viewBox="0 0 96 96" aria-label="CPFC macro chart">
      <circle cx="48" cy="48" r="36" fill="none" stroke="var(--surface-2)" stroke-width="12"></circle>
      <circle cx="48" cy="48" r="36" fill="none" stroke="#3a6b4c" stroke-width="12"
        stroke-dasharray="${pLen} ${circ}" stroke-dashoffset="0" transform="rotate(-90 48 48)"></circle>
      <circle cx="48" cy="48" r="36" fill="none" stroke="#d97706" stroke-width="12"
        stroke-dasharray="${fLen} ${circ}" stroke-dashoffset="-${pLen}" transform="rotate(-90 48 48)"></circle>
      <circle cx="48" cy="48" r="36" fill="none" stroke="#c4552d" stroke-width="12"
        stroke-dasharray="${cLen} ${circ}" stroke-dashoffset="-${pLen + fLen}" transform="rotate(-90 48 48)"></circle>
      <text x="48" y="46" text-anchor="middle" font-size="13" font-weight="800" fill="var(--text)">${Math.round(calories)}</text>
      <text x="48" y="60" text-anchor="middle" font-size="10" fill="var(--muted)">kcal</text>
    </svg>
  `;
}

export function formatTimer(sec) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function isSafeImageUrl(url) {
  const v = String(url ?? '').trim();
  return v.startsWith('https://') || v.startsWith('http://') || v.startsWith('data:image/');
}

export function getInitials(name) {
  const parts = String(name ?? '').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'FC';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[1][0]).toUpperCase();
}

export function renderAvatarHtml(avatarUrl, name, large = false) {
  const sizeClass = large ? 'avatar avatar-lg' : 'avatar';
  const initials = escapeHtml(getInitials(name));
  if (isSafeImageUrl(avatarUrl)) {
    return `<img class="${sizeClass}" src="${escapeHtml(avatarUrl.trim())}" alt="${escapeHtml(name || 'User avatar')}" onerror="this.style.display='none';this.nextElementSibling.style.display='inline-flex';" /><span class="${sizeClass} avatar-fallback" style="display:none">${initials}</span>`;
  }
  return `<span class="${sizeClass} avatar-fallback">${initials}</span>`;
}
