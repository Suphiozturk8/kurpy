(function (K) {
  'use strict';

  const KEY = 'kurpy.lang';
  const langs = Object.keys(K.data.langs);

  function detect() {
    const fromUrl = new URLSearchParams(location.search).get('lang');
    if (langs.includes(fromUrl)) return fromUrl;
    const stored = K.store.get(KEY);
    if (langs.includes(stored)) return stored;
    const browser = ((navigator.languages && navigator.languages[0]) || navigator.language || '')
      .toLowerCase()
      .slice(0, 2);
    return langs.includes(browser) ? browser : K.data.default;
  }

  K.lang = {
    current: null,

    get data() {
      return K.data.langs[this.current];
    },
    get ui() {
      return this.data.ui;
    },

    set(lang, { persist = false } = {}) {
      if (!langs.includes(lang)) return;
      this.current = lang;
      document.documentElement.lang = lang;
      if (persist) {
        K.store.set(KEY, lang);
        try {
          const url = new URL(location.href);
          url.searchParams.set('lang', lang);
          history.replaceState(null, '', url);
        } catch (e) {}
      }
      this.applyStatic();
    },

    applyStatic() {
      const ui = this.ui;
      K.$$('[data-i18n]').forEach((el) => (el.textContent = ui[el.dataset.i18n]));
      K.$$('[data-i18n-aria]').forEach((el) => el.setAttribute('aria-label', ui[el.dataset.i18nAria]));
      K.$$('[data-i18n-placeholder]').forEach((el) => el.setAttribute('placeholder', ui[el.dataset.i18nPlaceholder]));
      K.$$('.lang-switch button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === this.current)));
      document.title = K.data.site + ' – ' + ui.docs;
    },

    init() {
      this.set(detect());
    },
  };
})(window.Kurpy);
