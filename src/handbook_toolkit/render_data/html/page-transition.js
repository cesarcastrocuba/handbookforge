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

/* Scroll reveal guard (change 0142). A revealed callout, figure or table waits at its first,
   transparent frame until its view trigger fires. A jump (a section link, a resized window) can
   pass it without firing the trigger, which left it invisible until the next resize. After a
   jump, a resize or the end of a scroll, every revealed object that is in or above the viewport
   is finished, so nothing the reader has reached stays hidden. */
(() => {
  'use strict';
  const REVEALED = 'main .callout, main figure, main table:has(caption), .card, #book-grid > .book';
  let pending = false;
  const settle = () => {
    pending = false;
    document.querySelectorAll(REVEALED).forEach((element) => {
      if (element.getBoundingClientRect().top >= window.innerHeight) return;
      element.getAnimations().forEach((animation) => {
        if (animation.playState === 'paused') animation.finish();
      });
    });
  };
  const schedule = () => {
    if (pending) return;
    pending = true;
    window.requestAnimationFrame(settle);
  };
  ['hashchange', 'resize', 'scrollend', 'pageshow'].forEach((name) => window.addEventListener(name, schedule));
})();
