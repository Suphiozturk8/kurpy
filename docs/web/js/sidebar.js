(function (K) {
  'use strict';

  const sidebar = K.$('#sidebar');
  const toggle = K.$('#nav-toggle');
  const scrim = K.$('#scrim');
  const toTop = K.$('#to-top');
  const mobile = matchMedia('(max-width: 960px)');

  const isOpen = () => sidebar.classList.contains('is-open');

  function setOpen(open) {
    sidebar.classList.toggle('is-open', open);
    scrim.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    document.documentElement.classList.toggle('is-locked', open && mobile.matches);
  }

  toggle.addEventListener('click', () => setOpen(!isOpen()));
  scrim.addEventListener('click', () => setOpen(false));
  sidebar.addEventListener('click', (e) => {
    if (e.target.closest('a')) setOpen(false);
  });
  mobile.addEventListener('change', () => setOpen(false));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isOpen() && K.$('#search').hidden) {
      setOpen(false);
      toggle.focus();
    }
  });

  toTop.addEventListener('click', () => scrollTo({ top: 0 }));
  addEventListener(
    'scroll',
    () => {
      toTop.hidden = scrollY < 800;
    },
    { passive: true }
  );
})(window.Kurpy);
