/* Mark the current section on the built chapter track and the sections already read. No layout
   depends on this script: without it, every track link still navigates. */
(() => {
  'use strict';
  const tracks = Array.from(document.querySelectorAll('.handbook-chapter-track'));
  if (!tracks.length) return;

  tracks.forEach((track) => {
    const links = Array.from(track.querySelectorAll('.handbook-track-item a'));
    const items = links.map((link) => link.closest('.handbook-track-item'));
    const sections = links.map((link) => {
      const id = decodeURIComponent(link.hash.replace(/^#/, ''));
      return document.getElementById(id);
    });
    const position = track.querySelector('[data-current]');
    if (!links.length || sections.some((section) => !section)) return;

    let scheduled = false;
    const update = () => {
      const line = window.scrollY + window.innerHeight * 0.25;
      let current = 0;
      sections.forEach((section, index) => {
        if (section.getBoundingClientRect().top + window.scrollY <= line) current = index;
      });
      items.forEach((item, index) => {
        item.classList.toggle('is-done', index < current);
        item.classList.toggle('is-current', index === current);
      });
      links.forEach((link, index) => {
        if (index === current) link.setAttribute('aria-current', 'step');
        else link.removeAttribute('aria-current');
      });
      if (position) {
        const number = links[current].querySelector('i');
        if (number) position.textContent = number.textContent;
      }
    };
    const schedule = () => {
      if (scheduled) return;
      scheduled = true;
      window.requestAnimationFrame(() => {
        scheduled = false;
        update();
      });
    };
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    update();
  });
})();
