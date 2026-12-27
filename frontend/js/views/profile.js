import { api } from '../api.js?v=4';
import { mountIngredientCombobox } from '../components/ingredientCombobox.js?v=4';
import { escapeHtml, renderAvatarHtml, showToast } from '../utils.js?v=4';

const DIETARY_OPTIONS = ['vegetarian', 'vegan', 'gluten-free', 'dairy-free', 'high-protein'];
const QUICK_ALLERGIES_SEED = ['peanut', 'milk', 'egg', 'fish', 'salmon', 'tuna', 'mozzarella'];

function getSuggestedAllergies(catalog, selected) {
  const ingList = catalog?.ingredients || [];
  const catalogNorms = ingList.map((i) => i.normalized_name);
  const quick = QUICK_ALLERGIES_SEED.filter(
    (name) => catalogNorms.length === 0 || catalogNorms.includes(name) || name === 'fish' || name === 'peanut',
  );
  const categories = ingList
    .map((i) => i.product_category?.toLowerCase())
    .filter((c) => c === 'dairy' || c === 'fish');
  return Array.from(new Set([...quick, ...categories, ...selected]));
}

export async function renderProfileView(container, { catalog, onProfileUpdated } = {}) {
  const profile = await api.getProfile();
  let displayName = profile.display_name || '';
  let avatarUrl = profile.avatar_url || '';
  let dietary = [...(profile.dietary_preferences || [])];
  let allergies = [...(profile.allergies || [])];
  let algCombo = null;

  const draw = () => {
    const allAllergyTags = getSuggestedAllergies(catalog, allergies);
    const catalogIngs = catalog?.ingredients || [];
    algCombo?.destroy();

    container.innerHTML = `
      <h2 style="margin-top:0">Profile &amp; Dietary Preferences</h2>
      <form id="prof-form" class="card" style="max-width:640px">
        <div class="user-chip" style="margin-bottom:1rem">
          <span id="pf-avatar-preview">${renderAvatarHtml(avatarUrl, displayName || 'Chef', true)}</span>
          <div>
            <strong id="pf-name-preview">${escapeHtml(displayName || 'Chef')}</strong>
            <div style="font-size:0.82rem;color:var(--muted)">Preview in header &amp; sidebar</div>
          </div>
        </div>
        <div class="field">
          <label for="pf-name">Display Name</label>
          <input id="pf-name" class="input" value="${escapeHtml(displayName)}" />
        </div>
        <div class="field">
          <label for="pf-avatar">Avatar URL</label>
          <input id="pf-avatar" class="input" type="url" placeholder="https://..." value="${escapeHtml(avatarUrl)}" />
        </div>
        <div class="field">
          <label>Dietary Preferences</label>
          <div style="display:flex;flex-wrap:wrap;gap:0.45rem">
            ${DIETARY_OPTIONS.map(
              (tag) =>
                `<button type="button" class="chip ${dietary.includes(tag) ? 'selected' : ''}" data-diet="${tag}">${tag}</button>`,
            ).join('')}
          </div>
        </div>
        <div class="field">
          <label for="pf-alg-search">Allergies (excluded from recommendations)</label>
          <div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:0.55rem">
            ${allAllergyTags
              .map(
                (alg) =>
                  `<button type="button" class="chip allergy-tag ${allergies.includes(alg) ? 'selected' : ''}" data-alg="${escapeHtml(alg)}">${escapeHtml(alg)}${allergies.includes(alg) ? ' <span class="allergy-tag-remove">&times;</span>' : ''}</button>`,
              )
              .join('')}
          </div>
          <div style="display:flex;gap:0.4rem;align-items:center">
            <div id="pf-alg-host" style="flex:1"></div>
            <button type="button" class="btn" id="pf-add-alg">Add</button>
          </div>
        </div>
        <button type="submit" class="btn btn-primary">Save Profile</button>
      </form>
    `;

    const addAllergyValue = (rawVal) => {
      const val = (rawVal || '').trim().toLowerCase();
      if (val && !allergies.includes(val)) {
        allergies.push(val);
        draw();
      }
    };

    algCombo = mountIngredientCombobox(container.querySelector('#pf-alg-host'), {
      id: 'pf-alg-search',
      ingredients: catalogIngs,
      value: '',
      placeholder: 'Search ingredient or category to exclude (e.g. Shrimp, Milk)...',
      allowCustom: true,
      clearOnSelect: true,
      ariaLabel: 'Search allergy ingredient',
      onSelect: (match, textVal) => {
        addAllergyValue(match ? match.normalized_name : textVal);
      },
    });

    container.querySelector('#pf-name').addEventListener('input', (e) => {
      displayName = e.target.value;
      container.querySelector('#pf-name-preview').textContent = displayName || 'Chef';
      container.querySelector('#pf-avatar-preview').innerHTML = renderAvatarHtml(avatarUrl, displayName || 'Chef', true);
    });
    container.querySelector('#pf-avatar').addEventListener('input', (e) => {
      avatarUrl = e.target.value;
      container.querySelector('#pf-avatar-preview').innerHTML = renderAvatarHtml(avatarUrl, displayName || 'Chef', true);
    });

    container.querySelectorAll('[data-diet]').forEach((btn) =>
      btn.addEventListener('click', () => {
        const tag = btn.dataset.diet;
        dietary = dietary.includes(tag) ? dietary.filter((x) => x !== tag) : [...dietary, tag];
        draw();
      }),
    );

    container.querySelectorAll('[data-alg]').forEach((btn) =>
      btn.addEventListener('click', () => {
        const alg = btn.dataset.alg;
        allergies = allergies.includes(alg) ? allergies.filter((x) => x !== alg) : [...allergies, alg];
        draw();
      }),
    );

    container.querySelector('#pf-add-alg').addEventListener('click', () => {
      addAllergyValue(algCombo?.getValue());
    });

    container.querySelector('#prof-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const updated = await api.updateProfile({
          display_name: displayName,
          avatar_url: avatarUrl,
          dietary_preferences: dietary,
          allergies,
        });
        showToast('Profile preferences saved!');
        if (onProfileUpdated) onProfileUpdated(updated);
      } catch (err) {
        showToast(err.message);
      }
    });
  };

  draw();
}
