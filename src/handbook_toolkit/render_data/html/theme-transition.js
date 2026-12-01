/* Reveal a theme change in a circle that grows from the toggle button. Quarto owns the stored
   preference, the toggle icon and the two stylesheets; this script only wraps its toggle so the
   whole theme change becomes one root view transition. A browser without View Transitions, or a
   reader who asks for reduced motion, gets Quarto's normal instant switch. There is no
   cross-document page transition. */
(() => {
  'use strict';

  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const duration = 450;
  const easing = 'ease-in-out';
  let switching = false;

  const applyTheme = () => {
    if (typeof window.quartoToggleColorScheme !== 'function') return false;
    window.quartoToggleColorScheme();
    return true;
  };

  const centre = (button) => {
    const box = button.getBoundingClientRect();
    const x = box.left + box.width / 2;
    const y = box.top + box.height / 2;
    const radius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );
    return { x, y, radius };
  };

  const reveal = (button) => {
    const { x, y, radius } = centre(button);
    let transition;
    try {
      transition = document.startViewTransition(applyTheme);
    } catch (error) {
      applyTheme();
      return;
    }
    transition.ready.then(() => {
      document.documentElement.animate(
        {
          clipPath: [
            `circle(0px at ${x}px ${y}px)`,
            `circle(${radius}px at ${x}px ${y}px)`
          ]
        },
        { duration, easing, pseudoElement: '::view-transition-new(root)' }
      );
    }, () => {});
    transition.finished.finally(() => { switching = false; });
  };

  document.addEventListener('click', (event) => {
    if (event.button !== 0) return;
    const target = event.target instanceof Element
      ? event.target.closest('.quarto-color-scheme-toggle')
      : null;
    if (!target || typeof window.quartoToggleColorScheme !== 'function') return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (switching) return;
    if (reduce.matches || typeof document.startViewTransition !== 'function') {
      applyTheme();
      return;
    }
    switching = true;
    reveal(target);
  }, true);
})();
