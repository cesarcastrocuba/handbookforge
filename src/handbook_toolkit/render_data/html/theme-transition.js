/* Reveal a theme change in a circle that grows from the toggle button. Quarto owns the stored
   preference, the toggle icon and the two stylesheets; this script only wraps its toggle so the
   whole theme change becomes one root view transition. A browser without View Transitions, or a
   reader who asks for reduced motion, gets Quarto's normal instant switch. The content-only
   cross-document page transition is CSS in reading.css; the theme class keeps the content in the
   root snapshot for this same-document reveal. */
(() => {
  'use strict';

  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const duration = 450;
  const easing = 'ease-in-out';
  const themeClass = 'handbook-theme-transition';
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
    document.documentElement.classList.add(themeClass);
    let transition;
    try {
      transition = document.startViewTransition(applyTheme);
    } catch (error) {
      document.documentElement.classList.remove(themeClass);
      applyTheme();
      return;
    }
    switching = true;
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
    transition.finished.finally(() => {
      document.documentElement.classList.remove(themeClass);
      switching = false;
    });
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
    reveal(target);
  }, true);
})();
