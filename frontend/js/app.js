import { api, getToken, setToken } from './api.js?v=4';
import { escapeHtml, getTheme, initDialogSystem, initTheme, renderAvatarHtml, showToast, toggleTheme } from './utils.js?v=4';
import { renderAuthView } from './views/auth.js?v=4';
import { renderFridgeView } from './views/fridge.js?v=4';
import { openRecipeDetailModal } from './views/recipeDetail.js?v=4';
import { renderRecipesView } from './views/recipes.js?v=4';
import { renderShoppingView } from './views/shopping.js?v=4';
import { renderProfileView } from './views/profile.js?v=4';

const state = {
  user: null,
  page: 'fridge',
  recipesTab: 'fridge',
  products: [],
  plannedRecipes: [],
  shopping: [],
  notifications: [],
  catalog: { cuisines: [], categories: [], ingredients: [] },
  showNotifs: false,
  focusIngredient: null,
};

const appRoot = document.getElementById('app');

async function refreshWorkspace() {
  const [products, plannedRecipes, shopping, notifications, catalog] = await Promise.all([
    api.getProducts(),
    api.getPlannedRecipes(),
    api.getShoppingList(),
    api.getNotifications(),
    api.getCatalog(),
  ]);
  state.products = products;
  state.plannedRecipes = plannedRecipes;
  state.shopping = shopping;
  state.notifications = notifications;
  state.catalog = catalog;
  renderShell();
}

function renderShell() {
  if (!state.user) {
    renderAuthView(appRoot, async (user) => {
      state.user = user;
      await refreshWorkspace();
    });
    return;
  }

  const unread = state.notifications.filter((n) => !n.is_read);
  const displayName = state.user.profile?.display_name || state.user.email;
  const avatarUrl = state.user.profile?.avatar_url || '';
  const openShopCount = state.shopping.filter((i) => !i.is_checked).length;
  const isDark = getTheme() === 'dark';

  appRoot.innerHTML = `
    <div class="shell">
      <aside class="sidebar">
        <div class="brand">FridgeChef</div>
        <button type="button" class="nav-item ${state.page === 'fridge' ? 'active' : ''}" data-nav="fridge">Virtual Fridge (${state.products.length})</button>
        <button type="button" class="nav-item ${state.page === 'recipes' ? 'active' : ''}" data-nav="recipes">Recipes</button>
        <button type="button" class="nav-item ${state.page === 'shopping' ? 'active' : ''}" data-nav="shopping">Shopping List (${openShopCount})</button>
        <button type="button" class="nav-item ${state.page === 'profile' ? 'active' : ''}" data-nav="profile">Profile &amp; Diet</button>
        <div style="margin-top:auto;padding-top:1rem;border-top:1px solid var(--border)">
          <div class="user-chip" style="margin-bottom:0.65rem">
            ${renderAvatarHtml(avatarUrl, displayName)}
            <div style="min-width:0">
              <div style="font-size:0.86rem;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(displayName)}</div>
              <div style="font-size:0.76rem;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(state.user.email)}</div>
            </div>
          </div>
          <button type="button" class="btn btn-sm" style="width:100%" id="btn-logout">Log Out</button>
        </div>
      </aside>

      <div class="workspace">
        <header class="topbar">
          <div class="user-chip">
            ${renderAvatarHtml(avatarUrl, displayName)}
            <strong>${escapeHtml(displayName)}</strong>
          </div>
          <div style="display:flex;align-items:center;gap:0.5rem">
            <button type="button" class="btn btn-sm" id="btn-theme" aria-label="Toggle color theme">${isDark ? '☀ Light' : '🌙 Dark'}</button>
            <button type="button" class="btn btn-sm" id="btn-alerts">Alerts (${unread.length})</button>
          </div>
        </header>

        <main class="main-content">
          <div id="notif-panel"></div>
          <div id="view-slot"></div>
        </main>
      </div>

      <nav class="mobile-nav" aria-label="Mobile navigation">
        <button type="button" class="${state.page === 'fridge' ? 'active' : ''}" data-nav="fridge">Fridge</button>
        <button type="button" class="${state.page === 'recipes' ? 'active' : ''}" data-nav="recipes">Recipes</button>
        <button type="button" class="${state.page === 'shopping' ? 'active' : ''}" data-nav="shopping">Shop</button>
        <button type="button" class="${state.page === 'profile' ? 'active' : ''}" data-nav="profile">Profile</button>
      </nav>
    </div>
  `;

  appRoot.querySelectorAll('[data-nav]').forEach((btn) =>
    btn.addEventListener('click', () => {
      state.page = btn.dataset.nav;
      renderShell();
    }),
  );

  appRoot.querySelector('#btn-logout').addEventListener('click', () => {
    setToken(null);
    state.user = null;
    state.recipesTab = 'fridge';
    state.products = [];
    state.plannedRecipes = [];
    state.shopping = [];
    state.notifications = [];
    renderShell();
  });

  appRoot.querySelector('#btn-theme').addEventListener('click', () => {
    toggleTheme();
    renderShell();
  });

  appRoot.querySelector('#btn-alerts').addEventListener('click', () => {
    state.showNotifs = !state.showNotifs;
    renderShell();
  });

  const notifSlot = appRoot.querySelector('#notif-panel');
  if (state.showNotifs) {
    notifSlot.innerHTML = `
      <div class="card" style="margin-bottom:1rem">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem">
          <strong>Expiration Alerts</strong>
          <button type="button" class="btn btn-sm" id="btn-read-all">Mark all read</button>
        </div>
        ${
          state.notifications.length === 0
            ? `<p style="margin:0;color:var(--muted)">No expiring items right now.</p>`
            : state.notifications
                .map(
                  (n) => `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;padding:0.5rem;margin-bottom:0.35rem;border-radius:8px;background:${
                n.is_read ? 'var(--bg)' : 'var(--amber-soft)'
              }">
                <span>${escapeHtml(n.message)} (${n.matching_recipe_count} matching recipes)</span>
                <button type="button" class="btn btn-primary btn-sm n-cook" data-id="${n.id}" data-ing="${escapeHtml(n.product_name)}">Cook Now</button>
              </div>
            `,
                )
                .join('')
        }
      </div>
    `;
    notifSlot.querySelector('#btn-read-all').addEventListener('click', async () => {
      await api.markAllNotificationsRead();
      await refreshWorkspace();
    });
    notifSlot.querySelectorAll('.n-cook').forEach((btn) =>
      btn.addEventListener('click', async () => {
        await api.markNotificationRead(btn.dataset.id);
        state.showNotifs = false;
        state.focusIngredient = btn.dataset.ing;
        state.page = 'recipes';
        await refreshWorkspace();
      }),
    );
  } else if (unread.length > 0 && state.page === 'fridge') {
    const first = unread[0];
    notifSlot.innerHTML = `
      <div class="banner">
        <span><strong>${escapeHtml(first.message)}</strong></span>
        <button type="button" class="btn btn-primary btn-sm" id="banner-cook">See Matching Recipes (${first.matching_recipe_count})</button>
      </div>
    `;
    notifSlot.querySelector('#banner-cook').addEventListener('click', async () => {
      await api.markNotificationRead(first.id);
      state.focusIngredient = first.product_name;
      state.page = 'recipes';
      await refreshWorkspace();
    });
  }

  const viewSlot = appRoot.querySelector('#view-slot');
  if (state.page === 'fridge') {
    renderFridgeView(viewSlot, state, {
      onRefresh: refreshWorkspace,
      onCookWithProduct: (ingName) => {
        state.focusIngredient = ingName;
        state.page = 'recipes';
        renderShell();
      },
    });
  } else if (state.page === 'recipes') {
    renderRecipesView(viewSlot, state, {
      onOpenRecipe: (id) => {
        void openRecipeDetailModal(id, state.user.id, {
          onShoppingChanged: refreshWorkspace,
          onWorkspaceChanged: refreshWorkspace,
        });
      },
      onClearFocus: () => {
        state.focusIngredient = null;
        renderShell();
      },
      onWorkspaceChanged: refreshWorkspace,
    });
  } else if (state.page === 'shopping') {
    renderShoppingView(viewSlot, state, { onRefresh: refreshWorkspace });
  } else if (state.page === 'profile') {
    void renderProfileView(viewSlot, {
      catalog: state.catalog,
      onProfileUpdated: (updatedProfile) => {
        state.user.profile = updatedProfile;
        renderShell();
      },
    });
  }
}

async function bootstrap() {
  initTheme();
  initDialogSystem();
  if (!getToken()) {
    renderShell();
    return;
  }
  try {
    state.user = await api.me();
    await refreshWorkspace();
  } catch (err) {
    setToken(null);
    showToast('Session expired, please log in again.');
    renderShell();
  }
}

void bootstrap();
