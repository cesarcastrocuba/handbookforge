/* Only a table wrapper that overflows on a phone is a tab stop and a region landmark. The build
   emits the attributes so a reader without JavaScript keeps keyboard access; this script removes
   them from wrappers that fit and from every wrapper above the phone breakpoint. */
(() => {
  'use strict';
  const phone = window.matchMedia('(max-width: 600px)');
  const wrappers = () => Array.from(document.querySelectorAll('.handbook-table-scroller'));

  const mark = (wrapper) => {
    const overflowing = phone.matches && wrapper.scrollWidth > wrapper.clientWidth + 1;
    if (overflowing) {
      wrapper.setAttribute('tabindex', '0');
      wrapper.setAttribute('role', 'region');
    } else {
      wrapper.removeAttribute('tabindex');
      wrapper.removeAttribute('role');
    }
  };

  const update = () => wrappers().forEach(mark);

  const observe = () => {
    if (!window.ResizeObserver) return;
    const observer = new ResizeObserver((entries) => {
      entries.forEach((entry) => {
        const wrapper = entry.target.closest('.handbook-table-scroller');
        if (wrapper) mark(wrapper);
      });
    });
    wrappers().forEach((wrapper) => {
      observer.observe(wrapper);
      const table = wrapper.querySelector('table');
      if (table) observer.observe(table);
    });
  };

  const start = () => {
    update();
    observe();
    window.addEventListener('resize', update);
    if (phone.addEventListener) phone.addEventListener('change', update);
    else if (phone.addListener) phone.addListener(update);
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
