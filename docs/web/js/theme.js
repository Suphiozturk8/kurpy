(function (K) {
  'use strict';

  const KEY = 'kurpy.theme';
  const root = document.documentElement;
  const button = K.$('#theme-toggle');
  const media = window.matchMedia('(prefers-color-scheme: dark)');

  function apply(theme) {
    root.dataset.theme = theme;
    button.setAttribute('aria-pressed', String(theme === 'dark'));
  }

  apply(root.dataset.theme === 'dark' ? 'dark' : 'light');

  button.addEventListener('click', () => {
    const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
    apply(next);
    K.store.set(KEY, next);
  });

  media.addEventListener('change', (e) => {
    if (!K.store.get(KEY)) apply(e.matches ? 'dark' : 'light');
  });
})(window.Kurpy);
