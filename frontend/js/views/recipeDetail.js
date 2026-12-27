import { api } from '../api.js?v=4';
import { escapeHtml, formatTimer, renderMacroDonutSvg, showToast } from '../utils.js?v=4';

let activeTimerInterval = null;

export function collectUniqueExpiredProducts(recipeDetail) {
  const byId = new Map();
  (recipeDetail?.ingredients || []).forEach((ing) => {
    (ing.expired_products || []).forEach((ep) => {
      if (!byId.has(ep.id)) {
        byId.set(ep.id, { ...ep, ingredient_name: ing.name });
      }
    });
  });
  return Array.from(byId.values());
}

export function openCookConfirmModal(recipeDetail, initialSelectedIds, onConfirmed) {
  const dlg = document.getElementById('cook-confirm-dialog');
  const body = document.getElementById('cook-confirm-body');
  const expiredItems = collectUniqueExpiredProducts(recipeDetail);
  const selected = new Set(initialSelectedIds || []);

  body.innerHTML = `
    <div style="display:grid;gap:0.9rem">
      <div class="banner" style="margin:0">
        <span>
          <strong>Expired ingredient(s) detected for "${escapeHtml(recipeDetail.title)}".</strong>
          Choose whether to use each expired product or skip it when cooking.
        </span>
      </div>
      <div style="display:grid;gap:0.5rem">
        ${expiredItems
          .map(
            (ep) => `
          <label style="display:flex;align-items:center;gap:0.65rem;padding:0.6rem 0.75rem;border:1px solid var(--border);border-radius:10px;background:var(--surface-2);cursor:pointer">
            <input type="checkbox" class="cc-exp-chk" value="${escapeHtml(ep.id)}" ${selected.has(ep.id) ? 'checked' : ''} />
            <span style="flex:1">
              <strong>${escapeHtml(ep.name)}</strong> &middot; ${ep.quantity} ${escapeHtml(ep.unit)}
              <div style="font-size:0.8rem;color:var(--crimson)">Expired ${ep.days_expired} day(s) ago (${escapeHtml(String(ep.expiration_date).slice(0, 10))})</div>
            </span>
            <span class="badge badge-expired">Use expired?</span>
          </label>
        `,
          )
          .join('')}
      </div>
      <p style="margin:0;font-size:0.85rem;color:var(--muted)">
        Unchecked expired products will NOT be deducted from your fridge. Checked items will be deducted first.
      </p>
      <div style="display:flex;justify-content:flex-end;gap:0.5rem;flex-wrap:wrap">
        <button type="button" class="btn" id="cc-cancel">Cancel</button>
        <button type="button" class="btn" id="cc-skip-all">Cook (Skip All Expired)</button>
        <button type="button" class="btn btn-success" id="cc-confirm">Cook with Selected</button>
      </div>
    </div>
  `;

  body.querySelector('#cc-cancel').addEventListener('click', () => dlg.close());
  body.querySelector('#cc-skip-all').addEventListener('click', async () => {
    dlg.close();
    await onConfirmed([]);
  });
  body.querySelector('#cc-confirm').addEventListener('click', async () => {
    const ids = Array.from(body.querySelectorAll('.cc-exp-chk:checked')).map((el) => el.value);
    dlg.close();
    await onConfirmed(ids);
  });

  dlg.showModal();
}

export async function openRecipeDetailModal(recipeId, currentUserId, { onShoppingChanged, onWorkspaceChanged } = {}) {
  const dlg = document.getElementById('recipe-detail-dialog');
  const titleEl = document.getElementById('recipe-detail-title');
  const bodyEl = document.getElementById('recipe-detail-body');

  if (activeTimerInterval) {
    window.clearInterval(activeTimerInterval);
    activeTimerInterval = null;
  }

  let selectedRating = 0;
  const doneSteps = {};
  const timers = {};
  const selectedExpiredIds = new Set();

  const notifyWorkspace = async () => {
    if (onWorkspaceChanged) await onWorkspaceChanged();
    else if (onShoppingChanged) await onShoppingChanged();
  };

  const render = async () => {
    const r = await api.getRecipeDetail(recipeId);
    titleEl.textContent = r.title;
    const expiredMatches = collectUniqueExpiredProducts(r);

    r.steps.forEach((s) => {
      if (s.timer_seconds && s.timer_seconds > 0 && !(s.step_number in timers)) {
        timers[s.step_number] = { remaining: s.timer_seconds, running: false, initial: s.timer_seconds };
      }
    });

    const paint = () => {
      bodyEl.innerHTML = `
        <div style="display:flex;flex-direction:column;gap:1.1rem">
          <p style="margin:0;color:var(--muted)">${escapeHtml(r.description)}</p>
          <div style="display:flex;gap:0.45rem;flex-wrap:wrap;align-items:center">
            <span class="badge badge-accent">${escapeHtml(r.cuisine)}</span>
            <span class="badge" style="background:var(--surface-2)">${r.prep_time_minutes} min &middot; ${escapeHtml(r.difficulty)} &middot; ${r.servings} servings</span>
            <span class="badge badge-warning">★ ${Number(r.average_rating).toFixed(1)} (${r.ratings_count})</span>
            <button type="button" class="btn btn-sm" id="rd-fav">${r.is_favorite ? '★ Favorited' : '☆ Add to Favorites'}</button>
            <button type="button" class="btn btn-sm ${r.is_planned ? 'btn-primary' : ''}" id="rd-plan">${r.is_planned ? '✓ Planned' : '+ Plan Recipe'}</button>
            ${r.is_planned ? `<button type="button" class="btn btn-sm btn-danger" id="rd-cancel-plan">Cancel Plan</button>` : ''}
          </div>

          <div class="card cpfc-wrap">
            ${renderMacroDonutSvg(r.proteins, r.fats, r.carbs, r.calories)}
            <div style="display:grid;grid-template-columns:repeat(3,minmax(85px,1fr));gap:0.75rem;flex:1">
              <div><div style="font-size:0.78rem;color:var(--muted)">Proteins</div><strong>${r.proteins} g</strong></div>
              <div><div style="font-size:0.78rem;color:var(--muted)">Fats</div><strong>${r.fats} g</strong></div>
              <div><div style="font-size:0.78rem;color:var(--muted)">Carbs</div><strong>${r.carbs} g</strong></div>
            </div>
          </div>

          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.6rem">
              <h3 style="margin:0">Ingredients</h3>
              <button type="button" class="btn btn-primary btn-sm" id="rd-gen-shop">Generate Shopping List</button>
            </div>
            <ul style="margin:0;padding-left:1.1rem;display:grid;gap:0.35rem">
              ${r.ingredients
                .map(
                  (ing) => `
                <li>
                  <span>${escapeHtml(ing.name)} &mdash; ${ing.quantity} ${escapeHtml(ing.unit)}${ing.is_optional ? ' (optional)' : ''}</span>
                  ${ing.in_fridge ? `<span class="badge badge-fresh">In Fridge</span>` : `<span class="badge badge-warning">Missing</span>`}
                  ${
                    ing.expired_in_fridge && ing.expired_products?.length
                      ? `<span class="badge badge-expired">Expired in Fridge (${ing.expired_products[0].days_expired}d ago)</span>`
                      : ''
                  }
                </li>
              `,
                )
                .join('')}
            </ul>
          </div>

          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.75rem">
              <h3 style="margin:0">Step-by-Step Cooking Mode</h3>
              <div style="display:flex;gap:0.45rem;flex-wrap:wrap">
                <button type="button" class="btn btn-success btn-sm" id="rd-cook">Cook Recipe</button>
                ${r.is_planned ? `<button type="button" class="btn btn-danger btn-sm" id="rd-cook-cancel">Cancel Plan</button>` : ''}
              </div>
            </div>
            ${
              expiredMatches.length > 0
                ? `<div class="banner" style="flex-direction:column;align-items:stretch;gap:0.45rem;margin-bottom:0.85rem">
                     <strong>Expired product(s) found in your fridge for this recipe:</strong>
                     <div style="font-size:0.84rem">Select any expired item you explicitly confirm to use when cooking (unchecked items will be skipped):</div>
                     ${expiredMatches
                       .map(
                         (ep) => `
                       <label style="display:flex;align-items:center;gap:0.5rem;cursor:pointer;font-size:0.88rem">
                         <input type="checkbox" class="rd-exp-chk" value="${escapeHtml(ep.id)}" ${selectedExpiredIds.has(ep.id) ? 'checked' : ''} />
                         <span>Use expired <strong>${escapeHtml(ep.name)}</strong> (${ep.quantity} ${escapeHtml(ep.unit)}, expired ${ep.days_expired}d ago)</span>
                       </label>
                     `,
                       )
                       .join('')}
                   </div>`
                : ''
            }
            <div style="display:grid;gap:0.6rem">
              ${r.steps
                .map((s) => {
                  const isDone = Boolean(doneSteps[s.step_number]);
                  const t = timers[s.step_number];
                  return `
                  <div style="border:1px solid var(--border);border-radius:10px;padding:0.7rem;background:${
                    isDone ? 'var(--olive-soft)' : 'var(--bg)'
                  };display:flex;justify-content:space-between;align-items:center;gap:0.65rem;flex-wrap:wrap">
                    <label style="display:flex;align-items:start;gap:0.55rem;flex:1;cursor:pointer">
                      <input type="checkbox" class="rd-step-chk" data-step="${s.step_number}" ${isDone ? 'checked' : ''} />
                      <span style="text-decoration:${isDone ? 'line-through' : 'none'}">
                        <strong>Step ${s.step_number}:</strong> ${escapeHtml(s.instruction)}
                      </span>
                    </label>
                    ${
                      t
                        ? `<div style="display:flex;align-items:center;gap:0.35rem">
                             <span class="badge badge-accent" id="timer-val-${s.step_number}">${formatTimer(t.remaining)}</span>
                             <button type="button" class="btn btn-sm rd-t-toggle" data-step="${s.step_number}">${t.running ? 'Pause' : 'Start'}</button>
                             <button type="button" class="btn btn-sm rd-t-reset" data-step="${s.step_number}">Reset</button>
                           </div>`
                        : ''
                    }
                  </div>
                `;
                })
                .join('')}
            </div>
          </div>

          <div class="card">
            <h3 style="margin-top:0">Reviews &amp; Ratings</h3>
            <form id="rd-rev-form" style="margin-bottom:1rem">
              <div style="display:flex;gap:0.35rem;margin-bottom:0.5rem;align-items:center">
                <span>Rate:</span>
                ${[1, 2, 3, 4, 5]
                  .map(
                    (star) =>
                      `<button type="button" class="btn btn-sm ${
                        selectedRating >= star ? 'btn-primary' : ''
                      } rd-star" data-star="${star}">★ ${star}</button>`,
                  )
                  .join('')}
              </div>
              <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
                <input id="rd-rev-comment" class="input" style="flex:1" placeholder="Write a comment (optional)..." />
                <button type="submit" class="btn btn-primary">Submit Review</button>
              </div>
              <div id="rd-rev-err" style="color:var(--crimson);font-size:0.85rem;margin-top:0.35rem"></div>
            </form>
            ${
              r.reviews.length === 0
                ? `<p style="color:var(--muted);margin:0">No reviews yet.</p>`
                : r.reviews
                    .map(
                      (rev) => `
                  <div style="border-top:1px solid var(--border);padding-top:0.5rem;margin-top:0.5rem;display:flex;justify-content:space-between;gap:0.5rem">
                    <div>
                      <strong>${escapeHtml(rev.author_name)}</strong> &middot; ${'★'.repeat(rev.rating)}
                      ${rev.comment ? `<p style="margin:0.2rem 0 0;font-size:0.9rem">${escapeHtml(rev.comment)}</p>` : ''}
                    </div>
                    ${
                      rev.user_id === currentUserId
                        ? `<button type="button" class="btn btn-sm btn-danger rd-del-rev" data-rev="${rev.id}">Delete</button>`
                        : ''
                    }
                  </div>
                `,
                    )
                    .join('')
            }
          </div>
        </div>
      `;

      bodyEl.querySelector('#rd-fav').addEventListener('click', async () => {
        if (r.is_favorite) {
          await api.removeFavorite(r.id);
          showToast('Removed from favorites.');
        } else {
          await api.addFavorite(r.id);
          showToast('Added to favorites!');
        }
        await render();
      });

      bodyEl.querySelector('#rd-plan').addEventListener('click', async () => {
        if (r.is_planned) {
          await api.removePlannedRecipe(r.id);
          showToast('Removed from planned recipes.');
        } else {
          await api.addPlannedRecipe(r.id);
          showToast('Added to planned recipes!');
        }
        await notifyWorkspace();
        await render();
      });

      const handleCancelPlan = async () => {
        await api.removePlannedRecipe(r.id);
        showToast('Plan canceled (fridge items unchanged).');
        await notifyWorkspace();
        await render();
      };
      const cancelTopBtn = bodyEl.querySelector('#rd-cancel-plan');
      if (cancelTopBtn) cancelTopBtn.addEventListener('click', handleCancelPlan);
      const cancelCookBtn = bodyEl.querySelector('#rd-cook-cancel');
      if (cancelCookBtn) cancelCookBtn.addEventListener('click', handleCancelPlan);

      bodyEl.querySelectorAll('.rd-exp-chk').forEach((chk) =>
        chk.addEventListener('change', () => {
          if (chk.checked) selectedExpiredIds.add(chk.value);
          else selectedExpiredIds.delete(chk.value);
        }),
      );

      const executeCook = async (useExpiredIds) => {
        try {
          const res = await api.cookRecipe(r.id, { use_expired_product_ids: useExpiredIds });
          showToast(res.message);
          dlg.close();
          await notifyWorkspace();
        } catch (err) {
          showToast(err.message);
        }
      };

      bodyEl.querySelector('#rd-cook').addEventListener('click', async () => {
        if (expiredMatches.length > 0) {
          openCookConfirmModal(r, Array.from(selectedExpiredIds), executeCook);
        } else {
          await executeCook([]);
        }
      });

      bodyEl.querySelector('#rd-gen-shop').addEventListener('click', async () => {
        const res = await api.generateShoppingFromRecipe(r.id);
        showToast(res.message);
        await onShoppingChanged();
      });

      bodyEl.querySelectorAll('.rd-step-chk').forEach((chk) =>
        chk.addEventListener('change', () => {
          doneSteps[chk.dataset.step] = chk.checked;
          paint();
        }),
      );

      bodyEl.querySelectorAll('.rd-t-toggle').forEach((btn) =>
        btn.addEventListener('click', () => {
          const t = timers[btn.dataset.step];
          t.running = !t.running;
          paint();
        }),
      );

      bodyEl.querySelectorAll('.rd-t-reset').forEach((btn) =>
        btn.addEventListener('click', () => {
          const t = timers[btn.dataset.step];
          t.remaining = t.initial;
          t.running = false;
          paint();
        }),
      );

      bodyEl.querySelectorAll('.rd-star').forEach((btn) =>
        btn.addEventListener('click', () => {
          selectedRating = Number(btn.dataset.star);
          paint();
        }),
      );

      bodyEl.querySelector('#rd-rev-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const errEl = bodyEl.querySelector('#rd-rev-err');
        if (selectedRating < 1 || selectedRating > 5) {
          errEl.textContent = 'Please rate the dish (1 to 5 stars).';
          return;
        }
        try {
          await api.addReview(r.id, {
            rating: selectedRating,
            comment: bodyEl.querySelector('#rd-rev-comment').value.trim() || null,
          });
          showToast('Review saved!');
          await render();
        } catch (err) {
          errEl.textContent = err.message;
        }
      });

      bodyEl.querySelectorAll('.rd-del-rev').forEach((btn) =>
        btn.addEventListener('click', async () => {
          await api.deleteReview(r.id, btn.dataset.rev);
          showToast('Review deleted.');
          await render();
        }),
      );
    };

    paint();
  };

  activeTimerInterval = window.setInterval(() => {
    Object.entries(timers).forEach(([stepNum, t]) => {
      if (t.running && t.remaining > 0) {
        t.remaining -= 1;
        if (t.remaining === 0) {
          t.running = false;
          showToast(`Step ${stepNum} timer finished!`);
        }
        const badge = document.getElementById(`timer-val-${stepNum}`);
        if (badge) badge.textContent = formatTimer(t.remaining);
      }
    });
  }, 1000);

  dlg.addEventListener(
    'close',
    () => {
      if (activeTimerInterval) {
        window.clearInterval(activeTimerInterval);
        activeTimerInterval = null;
      }
    },
    { once: true },
  );

  await render();
  dlg.showModal();
}
