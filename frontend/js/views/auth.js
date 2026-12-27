import { api, setToken } from '../api.js?v=4';
import { escapeHtml, getTheme, toggleTheme } from '../utils.js?v=4';

export function renderAuthView(container, onSuccess) {
  let mode = 'login';

  const draw = () => {
    const isDark = getTheme() === 'dark';
    container.innerHTML = `
      <div class="auth-shell">
        <div class="card auth-box">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.85rem">
            <h1 style="margin:0;color:var(--accent)">FridgeChef</h1>
            <button type="button" class="btn btn-sm" id="auth-theme-btn" aria-label="Toggle color theme">${isDark ? '☀ Light' : '🌙 Dark'}</button>
          </div>
          <div class="tabs">
            <button type="button" class="tab-btn ${mode === 'login' ? 'active' : ''}" id="tab-login">Log In</button>
            <button type="button" class="tab-btn ${mode === 'register' ? 'active' : ''}" id="tab-register">Sign Up</button>
          </div>
          <form id="auth-form">
            ${
              mode === 'register'
                ? `<div class="field">
                     <label for="auth-name">Display Name</label>
                     <input id="auth-name" class="input" type="text" placeholder="Alex Chef" />
                   </div>`
                : ''
            }
            <div class="field">
              <label for="auth-email">Email</label>
              <input id="auth-email" class="input" type="email" required placeholder="you@example.com" />
            </div>
            <div class="field">
              <label for="auth-pass">Password</label>
              <input id="auth-pass" class="input" type="password" required minlength="6" placeholder="At least 6 characters" />
            </div>
            <div id="auth-error" style="color:var(--crimson);font-size:0.88rem;margin-bottom:0.75rem"></div>
            <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
              <button type="submit" class="btn btn-primary" style="flex:1">${
                mode === 'login' ? 'Log In' : 'Create Account'
              }</button>
              <button type="button" class="btn" id="btn-demo">Fill Demo</button>
            </div>
          </form>
        </div>
      </div>
    `;

    container.querySelector('#auth-theme-btn').addEventListener('click', () => {
      toggleTheme();
      draw();
    });

    container.querySelector('#tab-login').addEventListener('click', () => {
      mode = 'login';
      draw();
    });
    container.querySelector('#tab-register').addEventListener('click', () => {
      mode = 'register';
      draw();
    });
    container.querySelector('#btn-demo').addEventListener('click', () => {
      if (mode !== 'login') {
        mode = 'login';
        draw();
      }
      container.querySelector('#auth-email').value = 'demo@fridgechef.com';
      container.querySelector('#auth-pass').value = 'Demo1234!';
    });

    container.querySelector('#auth-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const errBox = container.querySelector('#auth-error');
      errBox.textContent = '';
      const email = container.querySelector('#auth-email').value.trim();
      const password = container.querySelector('#auth-pass').value;
      const displayName = container.querySelector('#auth-name')?.value?.trim();

      try {
        const res =
          mode === 'login'
            ? await api.login({ email, password })
            : await api.register({ email, password, display_name: displayName || null });
        setToken(res.access_token);
        await onSuccess(res.user);
      } catch (err) {
        errBox.innerHTML = escapeHtml(err.message);
      }
    });
  };

  draw();
}
