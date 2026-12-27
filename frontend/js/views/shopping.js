import { api } from '../api.js?v=4';
import { mountIngredientCombobox } from '../components/ingredientCombobox.js?v=4';
import { escapeHtml, showToast } from '../utils.js?v=4';

const UNITS = ['pcs', 'g', 'kg', 'ml', 'l', 'tbsp', 'tsp', 'slices', 'cloves', 'cup', 'pinch'];
const DEFAULT_CATEGORIES = ['Dairy', 'Vegetables', 'Fruits', 'Meat', 'Fish', 'Grains', 'Pantry', 'Other'];
const SHELF_LIFE_DAYS = {
  Fish: 2,
  Meat: 3,
  Vegetables: 5,
  Fruits: 5,
  Dairy: 7,
  Grains: 90,
  Pantry: 120,
  Other: 7,
};

function defaultDateForCategory(cat) {
  const days = SHELF_LIFE_DAYS[cat] ?? 7;
  return new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);
}

export function renderShoppingView(container, state, { onRefresh }) {
  const resolveFridgeCategory = (item) => {
    const ings = state.catalog?.ingredients || [];
    const match =
      (item.ingredient_id ? ings.find((i) => i.id === item.ingredient_id) : null) ||
      ings.find((i) => i.normalized_name === item.normalized_name);
    if (match?.product_category) return match.product_category;
    if (DEFAULT_CATEGORIES.includes(item.category)) return item.category;
    return 'Other';
  };

  const openMoveToFridgeModal = () => {
    const checkedItems = state.shopping.filter((i) => i.is_checked);
    if (checkedItems.length === 0) return;

    const dlg = document.getElementById('move-fridge-dialog');
    const body = document.getElementById('move-fridge-body');
    const categories = Array.from(
      new Set([
        ...DEFAULT_CATEGORIES,
        ...(state.catalog?.ingredients || []).map((i) => i.product_category).filter(Boolean),
      ]),
    );

    const rows = checkedItems.map((item) => {
      const cat = resolveFridgeCategory(item);
      return {
        id: item.id,
        name: item.name,
        quantity: item.quantity,
        unit: item.unit,
        category: cat,
        expirationDate: defaultDateForCategory(cat),
      };
    });

    body.innerHTML = `
      <form id="mv-fridge-form" style="display:grid;gap:0.85rem">
        <p style="margin:0;color:var(--muted);font-size:0.9rem">
          These <strong>${rows.length}</strong> checked item(s) will be removed from your Smart Shopping List and added to your Virtual Refrigerator.
        </p>
        <div style="display:grid;gap:0.65rem">
          ${rows
            .map(
              (r, idx) => `
            <div style="display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:0.5rem;align-items:center;padding:0.55rem 0.65rem;background:var(--surface-2);border-radius:10px">
              <div>
                <strong>${escapeHtml(r.name)}</strong>
                <div style="font-size:0.8rem;color:var(--muted)">${r.quantity} ${escapeHtml(r.unit)}</div>
              </div>
              <select class="input mv-cat" data-idx="${idx}" aria-label="Category for ${escapeHtml(r.name)}">
                ${categories
                  .map(
                    (c) =>
                      `<option value="${escapeHtml(c)}" ${r.category === c ? 'selected' : ''}>${escapeHtml(c)}</option>`,
                  )
                  .join('')}
              </select>
              <input class="input mv-exp" data-idx="${idx}" type="date" required aria-label="Expiration date for ${escapeHtml(r.name)}" value="${escapeHtml(r.expirationDate)}" />
            </div>
          `,
            )
            .join('')}
        </div>
        <div id="mv-err" style="color:var(--crimson);font-size:0.88rem"></div>
        <div style="display:flex;justify-content:flex-end;gap:0.5rem">
          <button type="button" class="btn" id="mv-cancel">Cancel</button>
          <button type="submit" class="btn btn-success" id="mv-submit">Move ${rows.length} Item(s) to Fridge</button>
        </div>
      </form>
    `;

    body.querySelectorAll('.mv-cat').forEach((sel) =>
      sel.addEventListener('change', (e) => {
        const idx = Number(e.target.dataset.idx);
        const newCat = e.target.value;
        rows[idx].category = newCat;
        const nextDate = defaultDateForCategory(newCat);
        rows[idx].expirationDate = nextDate;
        const expInput = body.querySelector(`.mv-exp[data-idx="${idx}"]`);
        if (expInput) expInput.value = nextDate;
      }),
    );

    body.querySelectorAll('.mv-exp').forEach((inp) =>
      inp.addEventListener('change', (e) => {
        const idx = Number(e.target.dataset.idx);
        rows[idx].expirationDate = e.target.value;
      }),
    );

    body.querySelector('#mv-cancel').addEventListener('click', () => dlg.close());
    body.querySelector('#mv-fridge-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const errEl = body.querySelector('#mv-err');
      const submitBtn = body.querySelector('#mv-submit');
      errEl.textContent = '';
      submitBtn.disabled = true;
      try {
        const payload = {
          items: rows.map((r) => ({
            id: r.id,
            category: r.category,
            expiration_date: r.expirationDate ? `${r.expirationDate}T12:00:00Z` : null,
          })),
        };
        const res = await api.moveCheckedToFridge(payload);
        dlg.close();
        showToast(res.message || `Moved ${res.moved_count} item(s) to Virtual Fridge.`);
        await onRefresh();
      } catch (err) {
        errEl.textContent = err.message;
        submitBtn.disabled = false;
      }
    });

    dlg.showModal();
  };
  const openShareModal = async () => {
    try {
      const data = await api.shareShoppingList(false);
      if (data.empty) {
        showToast(data.message);
        return;
      }
      const dlg = document.getElementById('share-dialog');
      const body = document.getElementById('share-dialog-body');
      body.innerHTML = `
        <div style="display:grid;gap:0.85rem">
          <textarea id="sh-text" class="input" rows="8" readonly>${escapeHtml(data.text)}</textarea>
          <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" id="sh-copy">Copy Text</button>
            ${
              navigator.share
                ? `<button type="button" class="btn" id="sh-native">Share via Device</button>`
                : ''
            }
          </div>
        </div>
      `;
      body.querySelector('#sh-copy').addEventListener('click', async () => {
        await navigator.clipboard.writeText(data.text);
        showToast('Copied shopping list!');
      });
      const nativeBtn = body.querySelector('#sh-native');
      if (nativeBtn) {
        nativeBtn.addEventListener('click', async () => {
          await navigator.share({ title: 'FridgeChef Shopping List', text: data.text });
        });
      }
      dlg.showModal();
    } catch (err) {
      showToast(err.message);
    }
  };

  let addCombo = null;
  let selectedCategory = 'Other';

  const draw = () => {
    const checkedCount = state.shopping.filter((i) => i.is_checked).length;
    const hasChecked = checkedCount > 0;
    const allChecked = state.shopping.length > 0 && checkedCount === state.shopping.length;
    const catalogIngs = state.catalog?.ingredients || [];
    addCombo?.destroy();

    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;margin-bottom:1rem">
        <div>
          <h2 style="margin:0">Smart Shopping List</h2>
          <p style="margin:0;color:var(--muted);font-size:0.9rem">Missing ingredients from recipes and custom grocery items.</p>
        </div>
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
          <button type="button" class="btn" id="btn-select-all" ${state.shopping.length === 0 ? 'disabled' : ''}>
            ${allChecked ? 'Unselect All' : 'Select All'}
          </button>
          <button type="button" class="btn btn-success" id="btn-move-fridge" ${hasChecked ? '' : 'disabled'}>
            Move to Fridge${hasChecked ? ` (${checkedCount})` : ''}
          </button>
          <button type="button" class="btn" id="btn-clear-chk" ${hasChecked ? '' : 'disabled'}>Clear Checked</button>
          <button type="button" class="btn btn-primary" id="btn-share-list" ${state.shopping.length === 0 ? 'disabled' : ''}>Share List</button>
        </div>
      </div>

      <form id="sh-add-form" class="card" style="display:flex;gap:0.6rem;flex-wrap:wrap;margin-bottom:1rem;align-items:center">
        <div id="sh-name-host" style="flex:2 1 220px"></div>
        <input id="sh-qty" class="input" style="width:100px" type="number" min="0.01" step="any" required value="1" />
        <select id="sh-unit" class="input" style="width:110px">
          ${UNITS.map((u) => `<option value="${u}">${u}</option>`).join('')}
        </select>
        <button type="submit" class="btn btn-primary">+ Add Item</button>
      </form>

      ${
        state.shopping.length === 0
          ? `<div class="card" style="text-align:center;padding:2rem;color:var(--muted)">Your shopping list is empty.</div>`
          : `<div class="card" style="display:grid;gap:0.6rem">
              ${state.shopping
                .map(
                  (item) => `
                <div style="display:flex;align-items:center;justify-content:space-between;gap:0.75rem;padding:0.5rem 0;border-bottom:1px solid var(--border)">
                  <label style="display:flex;align-items:center;gap:0.6rem;flex:1;cursor:pointer">
                    <input type="checkbox" class="sh-chk" data-id="${item.id}" ${item.is_checked ? 'checked' : ''} />
                    <span style="text-decoration:${item.is_checked ? 'line-through' : 'none'}">
                      <strong>${escapeHtml(item.name)}</strong> &middot; ${item.quantity} ${escapeHtml(item.unit)}
                    </span>
                  </label>
                  <div style="display:flex;gap:0.35rem">
                    <button type="button" class="btn btn-sm sh-plus" data-id="${item.id}" data-qty="${item.quantity}">+1</button>
                    <button type="button" class="btn btn-sm btn-danger sh-del" data-id="${item.id}">Delete</button>
                  </div>
                </div>
              `,
                )
                .join('')}
            </div>`
      }
    `;

    selectedCategory = 'Other';
    addCombo = mountIngredientCombobox(container.querySelector('#sh-name-host'), {
      id: 'sh-name',
      ingredients: catalogIngs,
      value: '',
      placeholder: 'Search ingredient or type custom (e.g. Olive Oil)...',
      required: true,
      allowCustom: true,
      ariaLabel: 'Add shopping item',
      onInputChange: (val) => {
        const exact = catalogIngs.find((i) => i.name.toLowerCase() === val.trim().toLowerCase());
        selectedCategory = exact ? exact.product_category : 'Other';
      },
      onSelect: (match) => {
        const unitSel = container.querySelector('#sh-unit');
        if (match) {
          selectedCategory = match.product_category || 'Other';
          if (unitSel) {
            if (!Array.from(unitSel.options).some((o) => o.value === match.default_unit)) {
              unitSel.add(new Option(match.default_unit, match.default_unit));
            }
            unitSel.value = match.default_unit;
          }
        } else {
          selectedCategory = 'Other';
        }
      },
    });

    container.querySelector('#btn-select-all').addEventListener('click', async () => {
      await api.setAllShoppingChecked(!allChecked);
      showToast(!allChecked ? 'Selected all shopping items.' : 'Unselected all shopping items.');
      await onRefresh();
    });
    container.querySelector('#btn-move-fridge').addEventListener('click', openMoveToFridgeModal);
    container.querySelector('#btn-share-list').addEventListener('click', openShareModal);
    container.querySelector('#btn-clear-chk').addEventListener('click', async () => {
      await api.clearCheckedShopping();
      showToast('Cleared checked items.');
      await onRefresh();
    });

    container.querySelector('#sh-add-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = (addCombo?.getValue() || '').trim();
      const qty = Number(container.querySelector('#sh-qty').value);
      const unit = container.querySelector('#sh-unit').value.trim() || 'pcs';
      if (!name || !(qty > 0)) return;
      await api.addShoppingItem({ name, quantity: qty, unit, category: selectedCategory });
      showToast('Item added.');
      await onRefresh();
    });

    container.querySelectorAll('.sh-chk').forEach((chk) =>
      chk.addEventListener('change', async () => {
        await api.updateShoppingItem(chk.dataset.id, { is_checked: chk.checked });
        await onRefresh();
      }),
    );

    container.querySelectorAll('.sh-plus').forEach((btn) =>
      btn.addEventListener('click', async () => {
        await api.updateShoppingItem(btn.dataset.id, { quantity: Number(btn.dataset.qty) + 1 });
        await onRefresh();
      }),
    );

    container.querySelectorAll('.sh-del').forEach((btn) =>
      btn.addEventListener('click', async () => {
        await api.deleteShoppingItem(btn.dataset.id);
        await onRefresh();
      }),
    );
  };

  draw();
}
