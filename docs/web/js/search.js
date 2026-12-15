(function (K) {
  'use strict';

  const MAX_RESULTS = 30;
  const EMPTY_RESULTS = 10;

  const root = K.$('#search');
  const input = K.$('#search-input');
  const list = K.$('#search-results');
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform);

  let index = [];
  let shown = [];
  let selected = 0;
  let returnFocus = null;

  K.$('#search-kbd').textContent = isMac ? '⌘K' : 'Ctrl K';

  const fold = (s) =>
    s
      .toLocaleLowerCase(K.lang.current)
      .replace(/ı/g, 'i')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '');

  function rebuild() {
    index = K.lang.data.search.map((r) => ({ ...r, ft: fold(r.t), fx: fold(r.x + ' ' + (r.g || '')) }));
  }

  function score(item, words) {
    let total = 0;
    for (const w of words) {
      const pos = item.ft.indexOf(w);
      if (pos === 0) total += 100;
      else if (pos > 0) total += /[\s.(_-]/.test(item.ft[pos - 1]) ? 70 : 50;
      else if (item.fx.includes(w)) total += 15;
      else return -1;
    }
    return total + (item.k === 'sec' ? 5 : 0);
  }

  function highlight(text, words) {
    const folded = fold(text);
    if (!words.length || folded.length !== text.length) return K.esc(text);
    const ranges = [];
    for (const w of words) {
      for (let i = folded.indexOf(w); i >= 0; i = folded.indexOf(w, i + w.length)) ranges.push([i, i + w.length]);
    }
    ranges.sort((a, b) => a[0] - b[0]);
    let out = '';
    let pos = 0;
    for (const [start, end] of ranges) {
      if (end <= pos) continue;
      const from = Math.max(start, pos);
      out += K.esc(text.slice(pos, from)) + '<mark>' + K.esc(text.slice(from, end)) + '</mark>';
      pos = end;
    }
    return out + K.esc(text.slice(pos));
  }

  function row(item, n, words) {
    const ui = K.lang.ui;
    const isCmd = item.k === 'cmd';
    return (
      `<li id="sr-${n}" class="search-item" role="option" data-i="${n}" aria-selected="${n === selected}">` +
      `<span class="search-title${isCmd ? ' is-code' : ''}">${highlight(item.t, words)}</span>` +
      `<span class="search-kind">${K.esc(isCmd ? ui.cmd : ui.sec)}</span>` +
      (item.x ? `<span class="search-desc">${K.esc(item.x.slice(0, 120))}</span>` : '') +
      '</li>'
    );
  }

  function render() {
    const words = fold(input.value.trim()).split(/\s+/).filter(Boolean);
    shown = words.length
      ? index
          .map((item) => [item, score(item, words)])
          .filter((r) => r[1] >= 0)
          .sort((a, b) => b[1] - a[1])
          .slice(0, MAX_RESULTS)
          .map((r) => r[0])
      : index.slice(0, EMPTY_RESULTS);
    selected = 0;
    list.innerHTML = shown.length
      ? shown.map((item, n) => row(item, n, words)).join('')
      : `<li class="search-empty">${K.esc(K.lang.ui.none)}</li>`;
    input.setAttribute('aria-activedescendant', shown.length ? 'sr-0' : '');
    list.scrollTop = 0;
  }

  function select(n) {
    if (!shown.length) return;
    selected = (n + shown.length) % shown.length;
    K.$$('.search-item', list).forEach((li, i) => li.setAttribute('aria-selected', String(i === selected)));
    input.setAttribute('aria-activedescendant', 'sr-' + selected);
    K.$('#sr-' + selected, list).scrollIntoView({ block: 'nearest' });
  }

  function open() {
    if (!root.hidden) return;
    returnFocus = document.activeElement;
    root.hidden = false;
    document.documentElement.classList.add('is-locked');
    input.value = '';
    render();
    input.focus();
  }

  function close() {
    if (root.hidden) return;
    root.hidden = true;
    document.documentElement.classList.remove('is-locked');
    if (returnFocus && returnFocus.focus) returnFocus.focus();
  }

  function choose(n) {
    const item = shown[n];
    if (!item) return;
    close();
    K.goTo(item.id);
  }

  K.search = { rebuild };

  K.$('#search-open').addEventListener('click', open);
  input.addEventListener('input', render);
  root.addEventListener('mousedown', (e) => {
    if (e.target === root) close();
  });
  list.addEventListener('click', (e) => {
    const li = e.target.closest('.search-item');
    if (li) choose(+li.dataset.i);
  });
  list.addEventListener('mousemove', (e) => {
    const li = e.target.closest('.search-item');
    if (li && +li.dataset.i !== selected) select(+li.dataset.i);
  });

  document.addEventListener('keydown', (e) => {
    const el = document.activeElement;
    const typing = el && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
    const shortcut = (e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing);
    if (shortcut) {
      e.preventDefault();
      root.hidden ? open() : close();
      return;
    }
    if (root.hidden || e.isComposing) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowDown') (e.preventDefault(), select(selected + 1));
    else if (e.key === 'ArrowUp') (e.preventDefault(), select(selected - 1));
    else if (e.key === 'Enter') (e.preventDefault(), choose(selected));
    else if (e.key === 'Tab') e.preventDefault();
  });
})(window.Kurpy);
