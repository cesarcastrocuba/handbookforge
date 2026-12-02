/* The page transition is CSS only in reading.css. Quarto canonicalizes some in-page hash links to
   the site root (for example index.html#figure becomes /#figure), so the browser sees a
   cross-document navigation even though the reader asked for a place on the same page. Cancel the
   transition for that case; the browser keeps its normal navigation and scroll behavior. */
(() => {
  'use strict';

  const normalise = (path) => path.replace(/\/index\.html$/, '/');

  window.addEventListener('pageswap', (event) => {
    const activation = event.activation;
    if (!event.viewTransition || !activation || !activation.from || !activation.entry) return;
    const from = new URL(activation.from.url);
    const to = new URL(activation.entry.url);
    if (from.origin !== to.origin) return;
    if (normalise(from.pathname) !== normalise(to.pathname) || from.search !== to.search) return;
    if (from.hash !== to.hash) event.viewTransition.skipTransition();
  });
})();
