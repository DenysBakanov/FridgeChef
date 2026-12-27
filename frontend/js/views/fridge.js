import { api } from '../api.js?v=4';
import { mountIngredientCombobox } from '../components/ingredientCombobox.js?v=4';
import { escapeHtml, showToast } from '../utils.js?v=4';

const DEFAULT_CATEGORIES = ['Dairy', 'Vegetables', 'Fruits', 'Meat', 'Fish', 'Grains', 'Pantry', 'Other'];
const UNITS = ['pcs', 'g', 'kg', 'ml', 'l', 'tbsp', 'tsp', 'slices', 'cloves', 'cup', 'pinch'];

function getFridgeCategories(catalog) {
  const fromCatalog = (catalog?.ingredients || []).map((i) => i.product_category).filter(Boolean);
  return Array.from(new Set([...DEFAULT_CATEGORIES, ...fromCatalog]));
}

export function renderFridgeView(container, state, { onRefresh, onCookWithProduct }) {
  let search = '';
  let categoryFilter = '';
  let freshnessFilter = '';

  const openProductModal = (product = null) => {
    const dlg = document.getElementById('product-dialog');
    const titleEl = document.getElementById('product-dialog-title');
    const bodyEl = document.getElementById('product-dialog-body');
    const defaultExp = new Date(Date.now() + 3 * 86_400_000).toISOString().slice(0, 10);

    titleEl.textContent = product ? 'Edit Product' : 'Add Product to Fridge';
    const catalogIngs = state.catalog?.ingredients || [];
    const categories = getFridgeCategories(state.catalog);
    const unitsList = Array.from(new Set([...UNITS, ...(product?.unit ? [product.unit] : [])]));
    let selectedName = product?.name || '';
    let matchedCatalog = catalogIngs.find(
      (i) => i.name.toLowerCase() === selectedName.toLowerCase() || i.normalized_name === selectedName.toLowerCase(),
    );

    bodyEl.innerHTML = `
      <form id="prod-modal-form">
        <div class="field">
          <label for="pm-name">Product Name *</label>
          <div id="pm-name-host"></div>
          <div id="pm-catalog-hint" style="font-size:0.78rem;color:var(--muted);margin-top:0.25rem">
            ${matchedCatalog ? `Linked to ingredient catalog (${escapeHtml(matchedCatalog.product_category)} · ${escapeHtml(matchedCatalog.default_unit)})` : 'Search ingredient catalog or type custom name'}
          </div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.75rem">
          <div class="field">
            <label for="pm-cat">Category *</label>
            <select id="pm-cat" class="input">
              ${categories.map(
                (c) => `<option value="${escapeHtml(c)}" ${product?.category === c ? 'selected' : ''}>${escapeHtml(c)}</option>`,
              ).join('')}
            </select>
          </div>
          <div class="field">
            <label for="pm-exp">Expiration Date *</label>
            <input id="pm-exp" class="input" type="date" required value="${
              product ? product.expiration_date.slice(0, 10) : defaultExp
            }" />
          </div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.75rem">
          <div class="field">
            <label for="pm-qty">Quantity *</label>
            <input id="pm-qty" class="input" type="number" step="any" min="0.01" required value="${
              product?.quantity ?? 1
            }" />
          </div>
          <div class="field">
            <label for="pm-unit">Unit *</label>
            <select id="pm-unit" class="input">
              ${unitsList.map(
                (u) => `<option value="${escapeHtml(u)}" ${product?.unit === u ? 'selected' : ''}>${escapeHtml(u)}</option>`,
              ).join('')}
            </select>
          </div>
        </div>
        <div id="pm-err" style="color:var(--crimson);font-size:0.88rem;margin-bottom:0.6rem"></div>
        <div style="display:flex;justify-content:flex-end;gap:0.5rem">
          <button type="button" class="btn" id="pm-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save</button>
        </div>
      </form>
    `;

    const applyCatalogMatch = (match) => {
      const hintEl = bodyEl.querySelector('#pm-catalog-hint');
      if (match) {
        const catSel = bodyEl.querySelector('#pm-cat');
        const unitSel = bodyEl.querySelector('#pm-unit');
        if (categories.includes(match.product_category)) catSel.value = match.product_category;
        if (!Array.from(unitSel.options).some((o) => o.value === match.default_unit)) {
          unitSel.add(new Option(match.default_unit, match.default_unit));
        }
        unitSel.value = match.default_unit;
        hintEl.textContent = `Linked to ingredient catalog (${match.product_category} · default ${match.default_unit})`;
      } else {
        hintEl.textContent = 'Search ingredient catalog or type custom name';
      }
    };

    const nameCombo = mountIngredientCombobox(bodyEl.querySelector('#pm-name-host'), {
      id: 'pm-name',
      ingredients: catalogIngs,
      value: selectedName,
      placeholder: 'Search ingredient (e.g. Milk, Spinach, Salmon)...',
      required: true,
      autofocus: true,
      allowCustom: true,
      ariaLabel: 'Product Name',
      onInputChange: (val) => {
        selectedName = val;
        const exact = catalogIngs.find((i) => i.name.toLowerCase() === val.trim().toLowerCase());
        if (exact) applyCatalogMatch(exact);
      },
      onSelect: (match, val) => {
        selectedName = val;
        applyCatalogMatch(match);
      },
    });

    const closeModal = () => {
      nameCombo?.destroy();
      dlg.close();
    };
    dlg.addEventListener('close', () => nameCombo?.destroy(), { once: true });
    bodyEl.querySelector('#pm-cancel').addEventListener('click', closeModal);
    bodyEl.querySelector('#prod-modal-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const errEl = bodyEl.querySelector('#pm-err');
      const name = (nameCombo?.getValue() || selectedName).trim();
      const category = bodyEl.querySelector('#pm-cat').value;
      const quantity = Number(bodyEl.querySelector('#pm-qty').value);
      const unit = bodyEl.querySelector('#pm-unit').value;
      const exp = bodyEl.querySelector('#pm-exp').value;

      if (!name || !exp || !(quantity > 0)) {
        errEl.textContent = 'Fill in mandatory fields with valid values.';
        return;
      }

      try {
        const payload = {
          name,
          category,
          quantity,
          unit,
          expiration_date: `${exp}T12:00:00Z`,
        };
        if (product) {
          await api.updateProduct(product.id, payload);
          showToast('Product updated.');
        } else {
          await api.createProduct(payload);
          showToast('Product added to fridge.');
        }
        closeModal();
        await onRefresh();
      } catch (err) {
        errEl.textContent = err.message;
      }
    });

    dlg.showModal();
  };

  let searchCombo = null;

  const drawList = () => {
    const slot = container.querySelector('#f-list-slot');
    if (!slot) return;
    const items = state.products.filter((p) => {
      if (search && !p.name.toLowerCase().includes(search.toLowerCase())) return false;
      if (categoryFilter && p.category !== categoryFilter) return false;
      if (freshnessFilter && p.freshness_status !== freshnessFilter) return false;
      return true;
    });

    slot.innerHTML =
      items.length === 0
        ? state.products.length === 0
          ? `<div class="card" style="text-align:center;padding:2rem;color:var(--muted)">Your virtual fridge is empty. Click "+ Add Product" to stock your fridge!</div>`
          : `<div class="card" style="text-align:center;padding:2rem;color:var(--muted)">
               <p style="margin:0 0 0.85rem">No products match your current filters.</p>
               <button type="button" class="btn btn-sm" id="f-reset-filters">Reset Filters</button>
             </div>`
        : `<div class="grid">
            ${items
              .map((p) => {
                const badge =
                  p.freshness_status === 'expired'
                    ? `Expired ${Math.abs(p.days_until_expiration)}d ago`
                    : p.days_until_expiration === 0
                      ? 'Expires today'
                      : `${p.days_until_expiration}d left`;
                return `
                  <article class="card" style="display:flex;flex-direction:column;gap:0.6rem">
                    <div style="display:flex;justify-content:space-between;align-items:start;gap:0.5rem">
                      <div>
                        <h3 style="margin:0;font-size:1.05rem">${escapeHtml(p.name)}</h3>
                        <div style="font-size:0.83rem;color:var(--muted)">${escapeHtml(p.category)} &middot; ${p.quantity} ${escapeHtml(p.unit)}</div>
                      </div>
                      <span class="badge badge-${p.freshness_status}">${escapeHtml(badge)}</span>
                    </div>
                    <div style="font-size:0.82rem;color:var(--muted)">Expires: ${escapeHtml(p.expiration_date.slice(0, 10))}</div>
                    <div style="display:flex;gap:0.4rem;margin-top:auto;flex-wrap:wrap">
                      <button type="button" class="btn btn-sm" data-cook="${escapeHtml(p.name)}">Find Recipes</button>
                      <button type="button" class="btn btn-sm" data-edit="${p.id}">Edit</button>
                      <button type="button" class="btn btn-sm btn-danger" data-del="${p.id}">Delete</button>
                    </div>
                  </article>
                `;
              })
              .join('')}
          </div>`;

    const resetBtn = slot.querySelector('#f-reset-filters');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        search = '';
        categoryFilter = '';
        freshnessFilter = '';
        draw();
      });
    }

    slot.querySelectorAll('[data-cook]').forEach((btn) => {
      btn.addEventListener('click', () => onCookWithProduct(btn.getAttribute('data-cook')));
    });
    slot.querySelectorAll('[data-edit]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const prod = state.products.find((p) => p.id === btn.getAttribute('data-edit'));
        if (prod) openProductModal(prod);
      });
    });
    slot.querySelectorAll('[data-del]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        try {
          await api.deleteProduct(btn.getAttribute('data-del'));
          showToast('Product deleted.');
          await onRefresh();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  };

  const draw = () => {
    const expSoon = state.products.filter((p) => p.freshness_status === 'expiring_soon').length;
    const expired = state.products.filter((p) => p.freshness_status === 'expired').length;
    const catalogIngs = state.catalog?.ingredients || [];
    searchCombo?.destroy();

    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;margin-bottom:1rem">
        <div>
          <h2 style="margin:0">Virtual Refrigerator</h2>
          <p style="margin:0;color:var(--muted);font-size:0.9rem">Sorted ascending by expiration date with freshness badges.</p>
        </div>
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
          <button type="button" class="btn btn-danger" id="btn-del-expired" ${expired === 0 ? 'disabled' : ''}>Delete Expired (${expired})</button>
          <button type="button" class="btn btn-primary" id="btn-add-prod">+ Add Product</button>
        </div>
      </div>

      <div class="kpis">
        <div class="kpi"><div style="font-size:0.8rem;color:var(--muted)">Total Items</div><div class="kpi-num">${state.products.length}</div></div>
        <div class="kpi"><div style="font-size:0.8rem;color:var(--muted)">Expiring Soon (&le;2d)</div><div class="kpi-num" style="color:var(--crimson)">${expSoon}</div></div>
        <div class="kpi"><div style="font-size:0.8rem;color:var(--muted)">Expired</div><div class="kpi-num" style="color:var(--amber)">${expired}</div></div>
      </div>

      <div class="card" style="display:flex;gap:0.7rem;flex-wrap:wrap;margin-bottom:1rem;align-items:center">
        <div id="f-search-host" style="flex:1 1 220px"></div>
        <select id="f-cat" class="input" style="width:auto;min-width:150px">
          <option value="">All categories</option>
          ${getFridgeCategories(state.catalog).map((c) => `<option value="${escapeHtml(c)}" ${categoryFilter === c ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('')}
        </select>
        <select id="f-fresh" class="input" style="width:auto;min-width:160px">
          <option value="">All freshness</option>
          <option value="expiring_soon" ${freshnessFilter === 'expiring_soon' ? 'selected' : ''}>Expiring soon</option>
          <option value="warning" ${freshnessFilter === 'warning' ? 'selected' : ''}>Warning (3-5d)</option>
          <option value="fresh" ${freshnessFilter === 'fresh' ? 'selected' : ''}>Fresh</option>
          <option value="expired" ${freshnessFilter === 'expired' ? 'selected' : ''}>Expired</option>
        </select>
      </div>

      <div id="f-list-slot"></div>
    `;

    container.querySelector('#btn-del-expired').addEventListener('click', async () => {
      if (expired === 0) return;
      if (!window.confirm(`Delete all ${expired} expired product(s) from your Virtual Fridge?`)) return;
      try {
        const res = await api.deleteExpiredProducts();
        showToast(res.message);
        await onRefresh();
      } catch (err) {
        showToast(err.message);
      }
    });
    container.querySelector('#btn-add-prod').addEventListener('click', () => openProductModal(null));
    searchCombo = mountIngredientCombobox(container.querySelector('#f-search-host'), {
      id: 'f-search',
      ingredients: catalogIngs,
      value: search,
      placeholder: 'Search products or ingredients...',
      allowCustom: false,
      ariaLabel: 'Search products or ingredients',
      onInputChange: (val) => {
        search = val;
        drawList();
      },
      onSelect: (match, val) => {
        search = match ? match.name : val;
        drawList();
      },
    });
    container.querySelector('#f-cat').addEventListener('change', (e) => {
      categoryFilter = e.target.value;
      drawList();
    });
    container.querySelector('#f-fresh').addEventListener('change', (e) => {
      freshnessFilter = e.target.value;
      drawList();
    });

    drawList();
  };

  draw();
}
