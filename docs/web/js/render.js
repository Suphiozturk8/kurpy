(function (K) {
  'use strict';

  const navLink = (id, title) => `<a class="nav-link" href="#${id}">${K.esc(title)}</a>`;

  function navItem(item) {
    const children = item.children.length
      ? `<ul class="nav-sub">${item.children.map((c) => `<li>${navLink(c.id, c.title)}</li>`).join('')}</ul>`
      : '';
    return `<li>${navLink(item.id, item.title)}${children}</li>`;
  }

  function navGroup(group) {
    return (
      `<div class="nav-group"><p class="nav-title">${K.esc(group.title)}</p>` +
      `<ul>${group.items.map(navItem).join('')}</ul></div>`
    );
  }

  K.render = function () {
    const lang = K.lang.data;
    K.$('#nav').innerHTML = lang.nav.map(navGroup).join('');
    K.$('#article').innerHTML = lang.article;
  };
})(window.Kurpy);
