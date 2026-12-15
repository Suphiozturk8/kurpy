(function () {
  'use strict';

  const K = (window.Kurpy = {});

  K.$ = (selector, root = document) => root.querySelector(selector);
  K.$$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  K.esc = (value) =>
    String(value).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  K.store = {
    get(key) {
      try {
        return localStorage.getItem(key);
      } catch (e) {
        return null;
      }
    },
    set(key, value) {
      try {
        localStorage.setItem(key, value);
      } catch (e) {}
    },
  };

  K.data = JSON.parse(K.$('#kurpy-data').textContent);

  K.goTo = (id) => {
    const el = document.getElementById(id);
    if (!el) return;
    if (location.hash === '#' + id) el.scrollIntoView();
    else location.hash = id;
  };

  K.jumpTo = (el) => {
    const root = document.documentElement;
    root.style.scrollBehavior = 'auto';
    if (el && el.id !== 'intro') el.scrollIntoView();
    else window.scrollTo(0, 0);
    root.style.scrollBehavior = '';
  };
})();
