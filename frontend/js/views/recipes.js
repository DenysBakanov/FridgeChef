import { api } from '../api.js?v=4';
import { mountIngredientCombobox } from '../components/ingredientCombobox.js?v=4';
import { escapeHtml, showToast } from '../utils.js?v=4';
import { collectUniqueExpiredProducts, openCookConfirmModal } from './recipeDetail.js?v=4';

const UNITS = ['pcs', 'g', 'kg', 'ml', 'l', 'tbsp', 'tsp', 'slices', 'cloves', 'cup', 'pinch'];

export function renderRecipesView(container, state, { onOpenRecipe, onClearFocus, onWorkspaceChanged }) {
  let tab = state.recipesTab || 'fridge';
  let recipes = [];
  let loading = true;

  const setTab = (nextTab) => {
    tab = nextTab;
    state.recipesTab = nextTab;
  };

  let search = '';
  let cuisine = '';
  let category = '';
  let difficulty = '';
  let maxPrep = '';
  let maxCal = '';

  const openCreateModal = () => {
    const dlg = document.getElementById('recipe-create-dialog');
    const body = document.getElementById('recipe-create-body');
    const catalog = state.catalog || { cuisines: [], categories: [], ingredients: [] };
    const cuisines = catalog.cuisines.length ? catalog.cuisines : [{ name: 'Ukrainian' }, { name: 'Italian' }];
    const categories = catalog.categories.length ? catalog.categories : [{ name: 'Dinner' }, { name: 'Breakfast' }];

    let titleVal = '';
    let descVal = '';
    let cuisineVal = cuisines[0]?.name || 'Ukrainian';
    let categoryVal = categories.find((c) => c.name === 'Dinner')?.name || categories[0]?.name || 'Dinner';
    let diffVal = 'EASY';
    let minsVal = '20';
    let kcalVal = '350';
    let protVal = '20';
    let fatVal = '12';
    let carbVal = '36';

    let ingRows = [
      {
        name: '',
        quantity: '1',
        unit: 'pcs',
      },
    ];
    let stepRows = [{ instruction: '', timer_seconds: '' }];
    let rowCombos = [];

    const destroyRowCombos = () => {
      rowCombos.forEach((c) => c?.destroy());
      rowCombos = [];
    };

    const drawForm = () => {
      destroyRowCombos();
      body.innerHTML = `
        <form id="rc-form">
          <div class="field">
            <label for="rc-title">Dish Name *</label>
            <input id="rc-title" class="input" required autofocus value="${escapeHtml(titleVal)}" />
          </div>
          <div class="field">
            <label for="rc-desc">Description *</label>
            <textarea id="rc-desc" class="input" rows="2" required>${escapeHtml(descVal)}</textarea>
          </div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.6rem">
            <div class="field">
              <label for="rc-cuis">Cuisine</label>
              <select id="rc-cuis" class="input" required>
                ${cuisines
                  .map(
                    (c) =>
                      `<option value="${escapeHtml(c.name)}" ${cuisineVal === c.name ? 'selected' : ''}>${escapeHtml(c.name)}</option>`,
                  )
                  .join('')}
              </select>
            </div>
            <div class="field">
              <label for="rc-cat">Category</label>
              <select id="rc-cat" class="input" required>
                ${categories
                  .map(
                    (c) =>
                      `<option value="${escapeHtml(c.name)}" ${categoryVal === c.name ? 'selected' : ''}>${escapeHtml(c.name)}</option>`,
                  )
                  .join('')}
              </select>
            </div>
            <div class="field">
              <label for="rc-diff">Difficulty</label>
              <select id="rc-diff" class="input">
                <option value="EASY" ${diffVal === 'EASY' ? 'selected' : ''}>Easy</option>
                <option value="MEDIUM" ${diffVal === 'MEDIUM' ? 'selected' : ''}>Medium</option>
                <option value="HARD" ${diffVal === 'HARD' ? 'selected' : ''}>Hard</option>
              </select>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:0.5rem">
            <div class="field"><label>Mins</label><input id="rc-mins" class="input" type="number" min="1" required value="${escapeHtml(minsVal)}" /></div>
            <div class="field"><label>kcal</label><input id="rc-kcal" class="input" type="number" min="0" required value="${escapeHtml(kcalVal)}" /></div>
            <div class="field"><label>Prot</label><input id="rc-p" class="input" type="number" min="0" step="any" required value="${escapeHtml(protVal)}" /></div>
            <div class="field"><label>Fat</label><input id="rc-f" class="input" type="number" min="0" step="any" required value="${escapeHtml(fatVal)}" /></div>
            <div class="field"><label>Carb</label><input id="rc-c" class="input" type="number" min="0" step="any" required value="${escapeHtml(carbVal)}" /></div>
          </div>

          <div style="margin-bottom:0.85rem">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem">
              <strong>Ingredients</strong>
              <button type="button" class="btn btn-sm" id="rc-add-ing">+ Ingredient</button>
            </div>
            <div id="rc-ings">
              ${ingRows
                .map(
                  (ing, idx) => `
                  <div style="display:grid;grid-template-columns:2fr 0.85fr 0.95fr auto;gap:0.4rem;margin-bottom:0.4rem;align-items:start">
                    <div class="rc-ing-host" data-idx="${idx}"></div>
                    <input class="input rc-ing-qty" data-idx="${idx}" type="number" min="0.01" step="any" value="${escapeHtml(ing.quantity)}" />
                    <select class="input rc-ing-unit" data-idx="${idx}">
                      ${Array.from(new Set([...UNITS, ing.unit]))
                        .map((u) => `<option value="${escapeHtml(u)}" ${ing.unit === u ? 'selected' : ''}>${escapeHtml(u)}</option>`)
                        .join('')}
                    </select>
                    <button type="button" class="btn btn-sm btn-danger rc-del-ing" data-idx="${idx}" ${ingRows.length === 1 ? 'disabled' : ''}>&times;</button>
                  </div>
                `,
                )
                .join('')}
            </div>
          </div>

          <div style="margin-bottom:0.85rem">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem">
              <strong>Preparation Steps</strong>
              <button type="button" class="btn btn-sm" id="rc-add-step">+ Step</button>
            </div>
            <div id="rc-steps">
              ${stepRows
                .map(
                  (st, idx) => `
                  <div style="display:grid;grid-template-columns:1fr 100px auto;gap:0.4rem;margin-bottom:0.4rem">
                    <input class="input rc-st-inst" data-idx="${idx}" placeholder="Step ${idx + 1}" value="${escapeHtml(st.instruction)}" />
                    <input class="input rc-st-sec" data-idx="${idx}" type="number" min="0" placeholder="Timer (s)" value="${escapeHtml(st.timer_seconds)}" />
                    <button type="button" class="btn btn-sm btn-danger rc-del-st" data-idx="${idx}" ${stepRows.length === 1 ? 'disabled' : ''}>&times;</button>
                  </div>
                `,
                )
                .join('')}
            </div>
          </div>

          <div id="rc-err" style="color:var(--crimson);font-size:0.88rem;margin-bottom:0.6rem"></div>
          <div style="display:flex;justify-content:flex-end;gap:0.5rem">
            <button type="button" class="btn" id="rc-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Publish / Save</button>
          </div>
        </form>
      `;

      const syncRows = () => {
        titleVal = body.querySelector('#rc-title').value;
        descVal = body.querySelector('#rc-desc').value;
        cuisineVal = body.querySelector('#rc-cuis').value;
        categoryVal = body.querySelector('#rc-cat').value;
        diffVal = body.querySelector('#rc-diff').value;
        minsVal = body.querySelector('#rc-mins').value;
        kcalVal = body.querySelector('#rc-kcal').value;
        protVal = body.querySelector('#rc-p').value;
        fatVal = body.querySelector('#rc-f').value;
        carbVal = body.querySelector('#rc-c').value;

        rowCombos.forEach((cb, i) => {
          if (ingRows[i]) ingRows[i].name = cb.getValue();
        });
        body.querySelectorAll('.rc-ing-qty').forEach((el) => (ingRows[el.dataset.idx].quantity = el.value));
        body.querySelectorAll('.rc-ing-unit').forEach((el) => (ingRows[el.dataset.idx].unit = el.value));
        body.querySelectorAll('.rc-st-inst').forEach((el) => (stepRows[el.dataset.idx].instruction = el.value));
        body.querySelectorAll('.rc-st-sec').forEach((el) => (stepRows[el.dataset.idx].timer_seconds = el.value));
      };

      body.querySelectorAll('.rc-ing-host').forEach((host) => {
        const idx = Number(host.dataset.idx);
        const cb = mountIngredientCombobox(host, {
          ingredients: catalog.ingredients,
          value: ingRows[idx].name,
          placeholder: 'Search ingredient (e.g. Egg, Butter)...',
          allowCustom: true,
          required: idx === 0,
          ariaLabel: `Ingredient ${idx + 1}`,
          onInputChange: (val) => {
            ingRows[idx].name = val;
          },
          onSelect: (match, val) => {
            ingRows[idx].name = val;
            if (match && match.default_unit) {
              ingRows[idx].unit = match.default_unit;
              const unitSel = body.querySelector(`.rc-ing-unit[data-idx="${idx}"]`);
              if (unitSel) {
                if (!Array.from(unitSel.options).some((o) => o.value === match.default_unit)) {
                  unitSel.add(new Option(match.default_unit, match.default_unit));
                }
                unitSel.value = match.default_unit;
              }
            }
          },
        });
        rowCombos.push(cb);
      });

      body.querySelector('#rc-add-ing').addEventListener('click', () => {
        syncRows();
        ingRows.push({
          name: '',
          quantity: '1',
          unit: 'pcs',
        });
        drawForm();
      });
      body.querySelector('#rc-add-step').addEventListener('click', () => {
        syncRows();
        stepRows.push({ instruction: '', timer_seconds: '' });
        drawForm();
      });
      body.querySelectorAll('.rc-del-ing').forEach((btn) =>
        btn.addEventListener('click', () => {
          syncRows();
          ingRows.splice(Number(btn.dataset.idx), 1);
          drawForm();
        }),
      );
      body.querySelectorAll('.rc-del-st').forEach((btn) =>
        btn.addEventListener('click', () => {
          syncRows();
          stepRows.splice(Number(btn.dataset.idx), 1);
          drawForm();
        }),
      );
      dlg.addEventListener('close', destroyRowCombos, { once: true });
      body.querySelector('#rc-cancel').addEventListener('click', () => {
        destroyRowCombos();
        dlg.close();
      });

      body.querySelector('#rc-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        syncRows();
        const errEl = body.querySelector('#rc-err');
        const validIngs = ingRows
          .map((i) => ({
            name: (i.name || '').trim(),
            quantity: Number(i.quantity),
            unit: i.unit.trim() || 'pcs',
          }))
          .filter((i) => i.name && i.quantity > 0);
        const validSteps = stepRows.filter((s) => s.instruction.trim());
        if (validIngs.length === 0 || validSteps.length === 0) {
          errEl.textContent = 'Add at least one ingredient and one preparation step.';
          return;
        }
        try {
          await api.createRecipe({
            title: titleVal.trim(),
            description: descVal.trim(),
            cuisine: cuisineVal,
            category: categoryVal,
            difficulty: diffVal,
            prep_time_minutes: Number(minsVal),
            servings: 2,
            calories: Number(kcalVal),
            proteins: Number(protVal),
            fats: Number(fatVal),
            carbs: Number(carbVal),
            dietary_tags: [],
            is_public: true,
            ingredients: validIngs.map((i) => ({
              name: i.name,
              quantity: i.quantity,
              unit: i.unit,
              is_optional: false,
            })),
            steps: validSteps.map((s, idx) => ({
              step_number: idx + 1,
              instruction: s.instruction.trim(),
              timer_seconds: s.timer_seconds ? Number(s.timer_seconds) : null,
            })),
          });
          showToast('Custom recipe created!');
          destroyRowCombos();
          dlg.close();
          setTab('mine');
          draw();
          await load();
        } catch (err) {
          errEl.textContent = err.message;
        }
      });
    };

    drawForm();
    dlg.showModal();
  };

  let searchCombo = null;
  let searchDebounce = null;

  const drawResults = () => {
    const slot = container.querySelector('#r-results-slot');
    if (!slot) return;
    slot.innerHTML = loading
      ? `<div class="card">Loading recipes...</div>`
      : recipes.length === 0
        ? `<div class="card" style="text-align:center;padding:2rem;color:var(--muted)">
             <p style="margin:0 0 0.85rem">
               ${
                 tab === 'fridge'
                   ? 'Insufficient ingredients for selection. Add products to your fridge or browse All Recipes!'
                   : tab === 'planned'
                     ? 'No planned recipes yet. Click "+ Plan" on any recipe card to add it to your cooking plan!'
                     : 'No recipes found matching your criteria.'
               }
             </p>
             ${
               tab === 'fridge' || tab === 'planned'
                 ? '<button type="button" class="btn btn-primary btn-sm" id="r-go-all">Browse All Recipes</button>'
                 : tab === 'all'
                   ? '<button type="button" class="btn btn-sm" id="r-empty-reset">Reset Filters</button>'
                   : ''
             }
           </div>`
        : `<div class="grid">
            ${recipes
              .map(
                (r) => {
                  const tierBadgeClass =
                    r.tier === 'Ready to cook'
                      ? 'badge-fresh'
                      : r.tier === 'Missing 1-2 ingredients'
                        ? 'badge-warning'
                        : '';
                  const tierStyle =
                    r.tier && !tierBadgeClass ? ' style="background:var(--surface-2)"' : '';
                  const expiringLabel =
                    r.expiring_matches?.length
                      ? `Uses expiring: ${r.expiring_matches.join(', ')}`
                      : 'Uses expiring item!';
                  return `
              <article class="card" style="display:flex;flex-direction:column;gap:0.6rem">
                <div style="display:flex;justify-content:space-between;align-items:start;gap:0.5rem">
                  <h3 style="margin:0;font-size:1.05rem">${escapeHtml(r.title)}</h3>
                  <div style="display:flex;gap:0.3rem;flex-shrink:0">
                    <button type="button" class="btn btn-sm ${r.is_planned ? 'btn-primary' : ''}" data-plan="${r.id}" data-isplanned="${r.is_planned ? '1' : '0'}">
                      ${r.is_planned ? '✓ Planned' : '+ Plan'}
                    </button>
                    <button type="button" class="btn btn-sm" data-fav="${r.id}" data-isfav="${r.is_favorite ? '1' : '0'}">
                      ${r.is_favorite ? '★ Saved' : '☆ Save'}
                    </button>
                  </div>
                </div>
                <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
                  ${
                    r.match_percent !== undefined
                      ? `<span class="badge ${r.match_percent === 100 ? 'badge-fresh' : 'badge-warning'}">${r.match_percent}% match</span>`
                      : ''
                  }
                  ${
                    r.tier
                      ? `<span class="badge ${tierBadgeClass}"${tierStyle}>${escapeHtml(r.tier)}</span>`
                      : ''
                  }
                  ${r.uses_expiring_items ? `<span class="badge badge-expiring_soon">${escapeHtml(expiringLabel)}</span>` : ''}
                  <span class="badge badge-accent">${escapeHtml(r.cuisine)}</span>
                  <span class="badge" style="background:var(--surface-2)">${escapeHtml(r.category)} &middot; ${r.prep_time_minutes}m &middot; ${r.calories} kcal</span>
                </div>
                <p style="margin:0;font-size:0.88rem;color:var(--muted)">${escapeHtml(r.description)}</p>
                ${
                  r.missing_ingredients?.length
                    ? `<div style="font-size:0.8rem;color:var(--amber)">Missing: ${escapeHtml(r.missing_ingredients.join(', '))}</div>`
                    : ''
                }
                <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;flex-wrap:wrap;margin-top:auto">
                  <span style="font-size:0.85rem;color:var(--muted)">★ ${Number(r.average_rating).toFixed(1)} (${r.ratings_count})</span>
                  <div style="display:flex;gap:0.35rem;flex-wrap:wrap">
                    ${
                      tab === 'planned'
                        ? `<button type="button" class="btn btn-success btn-sm" data-cook-recipe="${r.id}">Cook</button>
                           <button type="button" class="btn btn-danger btn-sm" data-cancel-plan="${r.id}">Cancel</button>`
                        : ''
                    }
                    <button type="button" class="btn btn-primary btn-sm" data-open="${r.id}">Open &amp; Cook</button>
                  </div>
                </div>
              </article>
            `;
                },
              )
              .join('')}
          </div>`;

    const goAllBtn = slot.querySelector('#r-go-all');
    if (goAllBtn) {
      goAllBtn.addEventListener('click', () => {
        setTab('all');
        draw();
        void load();
      });
    }

    const emptyResetBtn = slot.querySelector('#r-empty-reset');
    if (emptyResetBtn) {
      emptyResetBtn.addEventListener('click', () => {
        search = '';
        cuisine = '';
        category = '';
        difficulty = '';
        maxPrep = '';
        maxCal = '';
        draw();
        void load();
      });
    }

    slot.querySelectorAll('[data-plan]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const id = btn.getAttribute('data-plan');
        const isPlanned = btn.getAttribute('data-isplanned') === '1';
        if (isPlanned) {
          await api.removePlannedRecipe(id);
          showToast('Removed from planned recipes.');
        } else {
          await api.addPlannedRecipe(id);
          showToast('Added to planned recipes!');
        }
        if (onWorkspaceChanged) await onWorkspaceChanged();
        else await load();
      }),
    );

    slot.querySelectorAll('[data-cancel-plan]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const id = btn.getAttribute('data-cancel-plan');
        await api.removePlannedRecipe(id);
        showToast('Plan canceled (fridge items unchanged).');
        if (onWorkspaceChanged) await onWorkspaceChanged();
        else await load();
      }),
    );

    slot.querySelectorAll('[data-cook-recipe]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const id = btn.getAttribute('data-cook-recipe');
        try {
          const detail = await api.getRecipeDetail(id);
          const expiredMatches = collectUniqueExpiredProducts(detail);
          const runCook = async (useExpiredIds) => {
            const res = await api.cookRecipe(id, { use_expired_product_ids: useExpiredIds });
            showToast(res.message);
            if (onWorkspaceChanged) await onWorkspaceChanged();
            else await load();
          };
          if (expiredMatches.length > 0) {
            openCookConfirmModal(detail, [], runCook);
          } else {
            await runCook([]);
          }
        } catch (err) {
          showToast(err.message);
        }
      }),
    );

    slot.querySelectorAll('[data-fav]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const id = btn.getAttribute('data-fav');
        const isFav = btn.getAttribute('data-isfav') === '1';
        if (isFav) {
          await api.removeFavorite(id);
          showToast('Removed from favorites.');
        } else {
          await api.addFavorite(id);
          showToast('Added to favorites!');
        }
        await load();
      }),
    );

    slot.querySelectorAll('[data-open]').forEach((btn) =>
      btn.addEventListener('click', () => onOpenRecipe(btn.getAttribute('data-open'))),
    );
  };

  const load = async () => {
    loading = true;
    drawResults();
    try {
      if (tab === 'fridge') {
        recipes = await api.getRecommendations(
          state.focusIngredient ? { ingredient: state.focusIngredient } : {},
        );
      } else if (tab === 'planned') {
        recipes = await api.getPlannedRecipes();
      } else if (tab === 'favorites') {
        recipes = await api.getFavorites();
      } else if (tab === 'mine') {
        recipes = await api.getMyRecipes();
      } else {
        recipes = await api.getRecipes({
          search,
          cuisine,
          category,
          difficulty,
          max_prep_time: maxPrep,
          max_calories: maxCal,
        });
      }
    } catch (err) {
      showToast(err.message);
      recipes = [];
    } finally {
      loading = false;
      drawResults();
    }
  };

  const draw = () => {
    const catalog = state.catalog || { cuisines: [], categories: [], ingredients: [] };
    searchCombo?.destroy();
    searchCombo = null;

    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;margin-bottom:1rem">
        <div>
          <h2 style="margin:0">Recipes &amp; Smart Matching</h2>
          <p style="margin:0;color:var(--muted);font-size:0.9rem">Matched by fridge ingredients, dietary preferences, allergies &amp; expiration priority.</p>
        </div>
        <button type="button" class="btn btn-primary" id="btn-new-recipe">+ Create New Recipe</button>
      </div>

      <div class="tabs">
        <button type="button" class="tab-btn ${tab === 'fridge' ? 'active' : ''}" data-tab="fridge">From My Fridge</button>
        <button type="button" class="tab-btn ${tab === 'planned' ? 'active' : ''}" data-tab="planned">Planned (${state.plannedRecipes?.length ?? 0})</button>
        <button type="button" class="tab-btn ${tab === 'all' ? 'active' : ''}" data-tab="all">All Recipes</button>
        <button type="button" class="tab-btn ${tab === 'favorites' ? 'active' : ''}" data-tab="favorites">Favorites</button>
        <button type="button" class="tab-btn ${tab === 'mine' ? 'active' : ''}" data-tab="mine">My Recipes</button>
      </div>

      ${
        tab === 'planned'
          ? `<div class="card" style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;margin-bottom:1rem">
               <div>
                 <strong>Planned Recipes (${state.plannedRecipes?.length ?? 0})</strong>
                 <div style="font-size:0.84rem;color:var(--muted)">
                   Ingredients required across multiple planned recipes are summed automatically against your non-expired fridge stock.
                 </div>
               </div>
               <button type="button" class="btn btn-primary" id="btn-planned-shop" ${(state.plannedRecipes?.length ?? 0) === 0 ? 'disabled' : ''}>
                 Generate Shopping List for All Planned
               </button>
             </div>`
          : ''
      }

      ${
        tab === 'fridge' && state.focusIngredient
          ? `<div class="banner">
               <span>Showing recipes containing: <strong>${escapeHtml(state.focusIngredient)}</strong></span>
               <button type="button" class="btn btn-sm" id="btn-clear-focus">Show All Matches</button>
             </div>`
          : ''
      }

      ${
        tab === 'all'
          ? `<div class="card" style="display:flex;gap:0.6rem;flex-wrap:wrap;margin-bottom:1rem;align-items:center">
               <div id="r-search-host" style="flex:1 1 220px"></div>
               <select id="r-cuis" class="input" style="width:auto">
                 <option value="">All cuisines</option>
                 ${catalog.cuisines
                   .map((c) => `<option value="${escapeHtml(c.name)}" ${cuisine === c.name ? 'selected' : ''}>${escapeHtml(c.name)}</option>`)
                   .join('')}
               </select>
               <select id="r-cat" class="input" style="width:auto">
                 <option value="">All categories</option>
                 ${catalog.categories
                   .map((c) => `<option value="${escapeHtml(c.name)}" ${category === c.name ? 'selected' : ''}>${escapeHtml(c.name)}</option>`)
                   .join('')}
               </select>
               <select id="r-diff" class="input" style="width:auto">
                 <option value="">Any difficulty</option>
                 <option value="EASY" ${difficulty === 'EASY' ? 'selected' : ''}>Easy</option>
                 <option value="MEDIUM" ${difficulty === 'MEDIUM' ? 'selected' : ''}>Medium</option>
                 <option value="HARD" ${difficulty === 'HARD' ? 'selected' : ''}>Hard</option>
               </select>
               <input id="r-prep" class="input" style="width:110px" type="number" min="1" placeholder="Max mins" value="${escapeHtml(maxPrep)}" />
               <input id="r-cal" class="input" style="width:110px" type="number" min="0" placeholder="Max kcal" value="${escapeHtml(maxCal)}" />
               <button type="button" class="btn" id="r-reset">Reset</button>
             </div>`
          : ''
      }

      <div id="r-results-slot"></div>
    `;

    container.querySelector('#btn-new-recipe').addEventListener('click', openCreateModal);
    container.querySelectorAll('[data-tab]').forEach((b) =>
      b.addEventListener('click', () => {
        setTab(b.getAttribute('data-tab'));
        draw();
        void load();
      }),
    );

    const plannedShopBtn = container.querySelector('#btn-planned-shop');
    if (plannedShopBtn) {
      plannedShopBtn.addEventListener('click', async () => {
        try {
          const res = await api.generateShoppingFromPlanned();
          showToast(res.message);
          if (onWorkspaceChanged) await onWorkspaceChanged();
        } catch (err) {
          showToast(err.message);
        }
      });
    }

    const clearBtn = container.querySelector('#btn-clear-focus');
    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        onClearFocus();
        draw();
        void load();
      });
    }

    if (tab === 'all') {
      searchCombo = mountIngredientCombobox(container.querySelector('#r-search-host'), {
        id: 'r-search',
        ingredients: catalog.ingredients,
        value: search,
        placeholder: 'Search recipe title or ingredient...',
        allowCustom: false,
        ariaLabel: 'Search recipes by title or ingredient',
        onInputChange: (val) => {
          search = val;
          clearTimeout(searchDebounce);
          searchDebounce = setTimeout(() => void load(), 180);
        },
        onSelect: (match, val) => {
          search = match ? match.name : val;
          clearTimeout(searchDebounce);
          void load();
        },
      });
      container.querySelector('#r-cuis').addEventListener('change', (e) => {
        cuisine = e.target.value;
        void load();
      });
      container.querySelector('#r-cat').addEventListener('change', (e) => {
        category = e.target.value;
        void load();
      });
      container.querySelector('#r-diff').addEventListener('change', (e) => {
        difficulty = e.target.value;
        void load();
      });
      container.querySelector('#r-prep').addEventListener('change', (e) => {
        maxPrep = e.target.value;
        void load();
      });
      container.querySelector('#r-cal').addEventListener('change', (e) => {
        maxCal = e.target.value;
        void load();
      });
      container.querySelector('#r-reset').addEventListener('click', () => {
        search = '';
        cuisine = '';
        category = '';
        difficulty = '';
        maxPrep = '';
        maxCal = '';
        draw();
        void load();
      });
    }

    drawResults();
  };

  draw();
  void load();
}
