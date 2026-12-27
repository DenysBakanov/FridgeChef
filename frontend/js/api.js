const TOKEN_KEY = 'fc_b_token';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function req(path, options = {}) {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`/api${path}`, { ...options, headers });
  const raw = await res.text();
  const data = raw ? JSON.parse(raw) : null;

  if (!res.ok) {
    const detail = data?.detail;
    const msg = Array.isArray(detail)
      ? detail.map((d) => d.msg || String(d)).join(', ')
      : detail || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  register: (body) => req('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login: (body) => req('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  me: () => req('/auth/me'),

  getProfile: () => req('/profile'),
  updateProfile: (body) => req('/profile', { method: 'PATCH', body: JSON.stringify(body) }),

  getCatalog: () => req('/catalog/all'),

  getProducts: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, v); });
    const qs = q.toString();
    return req(`/products${qs ? `?${qs}` : ''}`);
  },
  createProduct: (body) => req('/products', { method: 'POST', body: JSON.stringify(body) }),
  updateProduct: (id, body) => req(`/products/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteProduct: (id) => req(`/products/${id}`, { method: 'DELETE' }),
  deleteExpiredProducts: () => req('/products/expired', { method: 'DELETE' }),

  getRecommendations: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, v); });
    const qs = q.toString();
    return req(`/recipes/recommendations${qs ? `?${qs}` : ''}`);
  },
  getRecipes: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, v); });
    const qs = q.toString();
    return req(`/recipes${qs ? `?${qs}` : ''}`);
  },
  getMyRecipes: () => req('/recipes/my'),
  getRecipeDetail: (id) => req(`/recipes/${id}`),
  createRecipe: (body) => req('/recipes', { method: 'POST', body: JSON.stringify(body) }),
  deleteRecipe: (id) => req(`/recipes/${id}`, { method: 'DELETE' }),
  cookRecipe: (id, body = {}) => req(`/recipes/${id}/cook`, { method: 'POST', body: JSON.stringify(body) }),

  getPlannedRecipes: () => req('/planned-recipes'),
  addPlannedRecipe: (id) => req(`/planned-recipes/${id}`, { method: 'POST' }),
  removePlannedRecipe: (id) => req(`/planned-recipes/${id}`, { method: 'DELETE' }),

  getFavorites: () => req('/favorites'),
  addFavorite: (id) => req(`/favorites/${id}`, { method: 'POST' }),
  removeFavorite: (id) => req(`/favorites/${id}`, { method: 'DELETE' }),

  addReview: (recipeId, body) => req(`/recipes/${recipeId}/reviews`, { method: 'POST', body: JSON.stringify(body) }),
  deleteReview: (recipeId, reviewId) => req(`/recipes/${recipeId}/reviews/${reviewId}`, { method: 'DELETE' }),

  getShoppingList: () => req('/shopping-list'),
  addShoppingItem: (body) => req('/shopping-list', { method: 'POST', body: JSON.stringify(body) }),
  updateShoppingItem: (id, body) => req(`/shopping-list/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteShoppingItem: (id) => req(`/shopping-list/${id}`, { method: 'DELETE' }),
  clearCheckedShopping: () => req('/shopping-list/checked', { method: 'DELETE' }),
  setAllShoppingChecked: (is_checked) =>
    req('/shopping-list/check-all', { method: 'PATCH', body: JSON.stringify({ is_checked }) }),
  moveCheckedToFridge: (body = {}) =>
    req('/shopping-list/move-checked-to-fridge', { method: 'POST', body: JSON.stringify(body) }),
  generateShoppingFromRecipe: (recipeId) => req(`/shopping-list/from-recipe/${recipeId}`, { method: 'POST' }),
  generateShoppingFromPlanned: (body = {}) =>
    req('/shopping-list/from-planned', { method: 'POST', body: JSON.stringify(body) }),
  shareShoppingList: (includeChecked = false) => req(`/shopping-list/share?include_checked=${includeChecked}`),

  getNotifications: () => req('/notifications'),
  markNotificationRead: (id) => req(`/notifications/${id}/read`, { method: 'PATCH' }),
  markAllNotificationsRead: () => req('/notifications/read-all', { method: 'PATCH' }),
};
