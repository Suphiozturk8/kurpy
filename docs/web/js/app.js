(function (K) {
  'use strict';

  function draw() {
    K.render();
    K.search.rebuild();
    K.spy.refresh();
  }

  K.lang.init();
  draw();

  const initial = decodeURIComponent(location.hash.slice(1));
  if (initial) K.jumpTo(document.getElementById(initial));

  K.$('.lang-switch').addEventListener('click', (e) => {
    const button = e.target.closest('[data-lang]');
    if (!button || button.dataset.lang === K.lang.current) return;
    const keep = K.spy.current();
    K.lang.set(button.dataset.lang, { persist: true });
    draw();
    if (keep) K.jumpTo(document.getElementById(keep));
  });
})(window.Kurpy);
