(function (K) {
  'use strict';

  async function copy(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }

    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    if (!ok) throw new Error('copy failed');
  }

  K.$('#article').addEventListener('click', async (e) => {
    const button = e.target.closest('.code-copy');
    if (!button) return;
    const code = button.closest('.code').querySelector('pre code');
    try {
      await copy(code.textContent);
    } catch (err) {
      return;
    }
    const label = button.dataset.label || button.textContent;
    button.dataset.label = label;
    button.textContent = button.dataset.done;
    button.classList.add('is-done');
    clearTimeout(button._timer);
    button._timer = setTimeout(() => {
      button.textContent = label;
      button.classList.remove('is-done');
    }, 1600);
  });
})(window.Kurpy);
