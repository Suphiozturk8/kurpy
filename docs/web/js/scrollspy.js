(function (K) {
  'use strict';

  let targets = [];
  let links = new Map();
  let activeId = null;
  let queued = false;

  function collect() {
    targets = K.$$('[data-spy]');
    links = new Map(K.$$('.nav-link').map((a) => [a.getAttribute('href').slice(1), a]));
    activeId = null;
  }

  function threshold() {
    return (parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 80) + 8;
  }

  function pick() {
    if (!targets.length) return null;
    const bottom = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
    if (bottom) return targets[targets.length - 1].id;
    const line = threshold();
    let current = targets[0];
    for (const el of targets) {
      if (el.getBoundingClientRect().top <= line) current = el;
      else break;
    }
    return current.id;
  }

  function keepVisible(link) {
    const box = K.$('#sidebar');
    if (!box || box.scrollHeight <= box.clientHeight) return;
    const l = link.getBoundingClientRect();
    const b = box.getBoundingClientRect();
    if (l.top < b.top + 48 || l.bottom > b.bottom - 48) {
      box.scrollTop += l.top - b.top - b.height / 3;
    }
  }

  function paint(id) {
    links.forEach((a) => {
      a.removeAttribute('aria-current');
      a.classList.remove('is-ancestor');
    });
    const link = links.get(id);
    if (!link) return;
    link.setAttribute('aria-current', 'location');
    const parent = link.closest('.nav-sub');
    if (parent) parent.parentElement.querySelector(':scope > .nav-link').classList.add('is-ancestor');
    keepVisible(link);
  }

  function update() {
    queued = false;
    const id = pick();
    if (id === activeId) return;
    activeId = id;
    paint(id);
  }

  function schedule() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(update);
  }

  K.spy = {
    current: () => activeId,
    refresh() {
      collect();
      update();
    },
  };

  addEventListener('scroll', schedule, { passive: true });
  addEventListener('resize', schedule);
})(window.Kurpy);
