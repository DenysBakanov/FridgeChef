import { escapeHtml } from '../utils.js?v=4';

function levenshtein(a, b) {
  const m = a.length;
  const n = b.length;
  if (Math.abs(m - n) > 2) return 3;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 0; i <= m; i += 1) dp[i][0] = i;
  for (let j = 0; j <= n; j += 1) dp[0][j] = j;
  for (let i = 1; i <= m; i += 1) {
    for (let j = 1; j <= n; j += 1) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost);
    }
  }
  return dp[m][n];
}

export function smartSearchIngredients(query, ingredients, { maxResults = 16 } = {}) {
  const list = Array.isArray(ingredients) ? ingredients : [];
  const q = (query || '').trim().toLowerCase();
  if (!q) {
    return [...list]
      .sort((a, b) => a.name.localeCompare(b.name))
      .slice(0, maxResults);
  }

  const tokens = q.split(/\s+/).filter(Boolean);
  const scored = [];

  for (const item of list) {
    const name = item.name.toLowerCase();
    const norm = (item.normalized_name || name).toLowerCase();
    const cat = (item.product_category || '').toLowerCase();
    const words = name.split(/[\s\-/]+/);
    let score = 0;

    if (name === q || norm === q) score = 150;
    else if (name.startsWith(q) || norm.startsWith(q)) score = 120;
    else if (words.some((w) => w.startsWith(q))) score = 95;
    else if (name.includes(q) || norm.includes(q)) score = 70;
    else if (cat.startsWith(q)) score = 50;
    else if (cat.includes(q)) score = 40;
    else if (
      tokens.length > 1 &&
      tokens.every((t) => name.includes(t) || norm.includes(t) || cat.includes(t))
    ) {
      score = 35;
    } else if (q.length >= 3) {
      const maxDist = q.length >= 5 ? 2 : 1;
      const dist = Math.min(
        levenshtein(q, name),
        ...words.map((w) => levenshtein(q, w)),
      );
      if (dist <= maxDist) {
        score = 25 - dist * 5;
      }
    }

    if (score > 0) {
      scored.push({ item, score });
    }
  }

  scored.sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name));
  return scored.slice(0, maxResults).map((entry) => entry.item);
}

function highlightMatch(text, query) {
  const q = (query || '').trim();
  if (!q) return escapeHtml(text);
  const idx = text.toLowerCase().indexOf(q.toLowerCase());
  if (idx === -1) return escapeHtml(text);
  const before = escapeHtml(text.slice(0, idx));
  const match = escapeHtml(text.slice(idx, idx + q.length));
  const after = escapeHtml(text.slice(idx + q.length));
  return `${before}<mark class="combobox-mark">${match}</mark>${after}`;
}

export function mountIngredientCombobox(
  hostEl,
  {
    ingredients = [],
    value = '',
    placeholder = 'Search ingredient...',
    required = false,
    autofocus = false,
    allowCustom = true,
    clearOnSelect = false,
    maxResults = 16,
    id = '',
    ariaLabel = 'Search ingredient',
    onSelect = null,
    onInputChange = null,
  } = {},
) {
  if (!hostEl) return null;

  const listId = id ? `${id}-listbox` : `cb-list-${Math.random().toString(36).slice(2, 9)}`;
  const inputIdAttr = id ? `id="${escapeHtml(id)}"` : '';
  hostEl.innerHTML = `
    <div class="combobox">
      <div class="combobox-input-wrap">
        <input
          ${inputIdAttr}
          type="text"
          class="input combobox-input"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded="false"
          aria-controls="${listId}"
          aria-label="${escapeHtml(ariaLabel)}"
          autocomplete="off"
          placeholder="${escapeHtml(placeholder)}"
          ${required ? 'required' : ''}
          ${autofocus ? 'autofocus' : ''}
          value="${escapeHtml(value)}"
        />
        <button type="button" class="combobox-chevron" tabindex="-1" aria-label="Toggle ingredients list">&#9662;</button>
      </div>
      <div id="${listId}" class="combobox-menu" role="listbox" hidden></div>
    </div>
  `;

  const root = hostEl.querySelector('.combobox');
  const input = hostEl.querySelector('.combobox-input');
  const chevron = hostEl.querySelector('.combobox-chevron');
  const menu = hostEl.querySelector('.combobox-menu');

  let open = false;
  let activeIdx = -1;
  let visibleItems = [];
  let showCustomOption = false;

  const positionMenu = () => {
    const rect = input.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const menuHeight = Math.min(260, Math.max(120, spaceBelow));
    menu.style.width = `${Math.max(rect.width, 220)}px`;
    menu.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - rect.width - 8))}px`;
    if (spaceBelow < 180 && rect.top > 220) {
      menu.style.top = 'auto';
      menu.style.bottom = `${window.innerHeight - rect.top + 4}px`;
      menu.style.maxHeight = `${Math.min(260, rect.top - 16)}px`;
    } else {
      menu.style.bottom = 'auto';
      menu.style.top = `${rect.bottom + 4}px`;
      menu.style.maxHeight = `${menuHeight}px`;
    }
  };

  const closeMenu = () => {
    open = false;
    activeIdx = -1;
    menu.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  };

  const renderMenu = () => {
    const query = input.value;
    const trimmed = query.trim();
    visibleItems = smartSearchIngredients(query, ingredients, { maxResults });
    const exactExists =
      trimmed.length > 0 &&
      ingredients.some(
        (i) =>
          i.name.toLowerCase() === trimmed.toLowerCase() ||
          (i.normalized_name || '').toLowerCase() === trimmed.toLowerCase(),
      );
    showCustomOption = Boolean(allowCustom && trimmed.length > 0 && !exactExists);

    const totalCount = visibleItems.length + (showCustomOption ? 1 : 0);
    if (activeIdx >= totalCount) activeIdx = totalCount > 0 ? 0 : -1;

    if (totalCount === 0) {
      menu.innerHTML = `<div class="combobox-empty">No matching ingredients found.</div>`;
    } else {
      const rows = visibleItems.map((item, idx) => {
        const optId = `${listId}-opt-${idx}`;
        const activeClass = idx === activeIdx ? 'active' : '';
        return `
          <button
            type="button"
            id="${optId}"
            class="combobox-item ${activeClass}"
            role="option"
            aria-selected="${idx === activeIdx ? 'true' : 'false'}"
            data-cb-idx="${idx}"
          >
            <span class="combobox-item-main">${highlightMatch(item.name, query)}</span>
            <span class="combobox-item-meta">
              <span class="combobox-cat-pill">${escapeHtml(item.product_category)}</span>
              <span>${escapeHtml(item.default_unit)}</span>
            </span>
          </button>
        `;
      });

      if (showCustomOption) {
        const cIdx = visibleItems.length;
        const activeClass = cIdx === activeIdx ? 'active' : '';
        rows.push(`
          <button
            type="button"
            id="${listId}-opt-${cIdx}"
            class="combobox-item combobox-custom ${activeClass}"
            role="option"
            aria-selected="${cIdx === activeIdx ? 'true' : 'false'}"
            data-cb-custom="1"
          >
            <span>+ Use custom "${escapeHtml(trimmed)}"</span>
          </button>
        `);
      }
      menu.innerHTML = rows.join('');
    }

    if (activeIdx >= 0) {
      input.setAttribute('aria-activedescendant', `${listId}-opt-${activeIdx}`);
      const activeEl = menu.querySelector(`#${listId}-opt-${activeIdx}`);
      if (activeEl) activeEl.scrollIntoView({ block: 'nearest' });
    } else {
      input.removeAttribute('aria-activedescendant');
    }
    positionMenu();
  };

  const openMenu = () => {
    open = true;
    menu.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    renderMenu();
  };

  const chooseIndex = (idx) => {
    if (idx >= 0 && idx < visibleItems.length) {
      const picked = visibleItems[idx];
      input.value = clearOnSelect ? '' : picked.name;
      closeMenu();
      if (onInputChange) onInputChange(input.value);
      if (onSelect) onSelect(picked, picked.name);
      return true;
    }
    if (showCustomOption && idx === visibleItems.length) {
      const customVal = input.value.trim();
      if (clearOnSelect) input.value = '';
      closeMenu();
      if (onInputChange) onInputChange(input.value);
      if (onSelect) onSelect(null, customVal);
      return true;
    }
    return false;
  };

  input.addEventListener('focus', () => {
    openMenu();
  });

  input.addEventListener('input', () => {
    activeIdx = 0;
    if (!open) openMenu();
    else renderMenu();
    if (onInputChange) onInputChange(input.value);
  });

  input.addEventListener('keydown', (e) => {
    const total = visibleItems.length + (showCustomOption ? 1 : 0);
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!open) openMenu();
      if (total > 0) {
        activeIdx = (activeIdx + 1) % total;
        renderMenu();
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) openMenu();
      if (total > 0) {
        activeIdx = (activeIdx - 1 + total) % total;
        renderMenu();
      }
    } else if (e.key === 'Enter') {
      if (open && total > 0 && activeIdx >= 0) {
        e.preventDefault();
        chooseIndex(activeIdx);
      } else if (clearOnSelect && input.value.trim()) {
        e.preventDefault();
        const raw = input.value.trim();
        const exact = ingredients.find((i) => i.name.toLowerCase() === raw.toLowerCase()) || null;
        input.value = '';
        closeMenu();
        if (onSelect) onSelect(exact, exact ? exact.name : raw);
      }
    } else if (e.key === 'Escape') {
      if (open) {
        e.stopPropagation();
        closeMenu();
      }
    } else if (e.key === 'Tab') {
      closeMenu();
    }
  });

  chevron.addEventListener('click', (e) => {
    e.preventDefault();
    if (open) {
      closeMenu();
    } else {
      input.focus();
      openMenu();
    }
  });

  menu.addEventListener('mousedown', (e) => {
    // Prevent input blur before click handler runs
    e.preventDefault();
  });

  menu.addEventListener('click', (e) => {
    const opt = e.target.closest('[data-cb-idx], [data-cb-custom]');
    if (!opt) return;
    if (opt.hasAttribute('data-cb-custom')) {
      chooseIndex(visibleItems.length);
    } else {
      chooseIndex(Number(opt.getAttribute('data-cb-idx')));
    }
  });

  const handleDocPointerDown = (e) => {
    if (!open) return;
    if (!root.contains(e.target)) closeMenu();
  };
  const handleReposition = () => {
    if (open) positionMenu();
  };

  document.addEventListener('pointerdown', handleDocPointerDown);
  window.addEventListener('resize', handleReposition);
  window.addEventListener('scroll', handleReposition, true);

  return {
    input,
    getValue: () => input.value,
    setValue: (v) => {
      input.value = v || '';
      if (open) renderMenu();
    },
    focus: () => input.focus(),
    destroy: () => {
      document.removeEventListener('pointerdown', handleDocPointerDown);
      window.removeEventListener('resize', handleReposition);
      window.removeEventListener('scroll', handleReposition, true);
    },
  };
}
