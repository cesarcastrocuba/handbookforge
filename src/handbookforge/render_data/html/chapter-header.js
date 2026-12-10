/* Mark the current section on the built chapter track and the sections already read, and show the
   phone section dots once the chapter card has scrolled away (change 0142). No layout depends on
   this script: without it, every track link still navigates and the dots stay hidden. */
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
    const dots = document.querySelector('.handbook-section-dots');
    const dotLinks = dots ? Array.from(dots.querySelectorAll('a')) : [];
    const dotTitle = dots ? dots.querySelector('.handbook-section-dots-title') : null;
    const bar = document.getElementById('handbook-phone-bar');
    const dotsTop = () => (bar ? bar.getBoundingClientRect().bottom : 0);
    let lastDot = -1;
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
      if (dots) {
        const card = track.closest('.handbook-chapter-card') || track;
        const shown = card.getBoundingClientRect().bottom <= dots.getBoundingClientRect().height + dotsTop();
        dots.classList.toggle('is-shown', shown);
        dotLinks.forEach((link, index) => {
          link.classList.toggle('is-done', index < current);
          if (index === current) link.setAttribute('aria-current', 'step');
          else link.removeAttribute('aria-current');
        });
        if (dotTitle) dotTitle.textContent = links[current].querySelector('span')?.textContent || '';
        if (shown && current !== lastDot) {
          lastDot = current;
          const row = dotLinks[current].closest('ol');
          const item = dotLinks[current];
          const left = item.offsetLeft - row.offsetLeft;
          if (left < row.scrollLeft || left + item.offsetWidth > row.scrollLeft + row.clientWidth) {
            row.scrollLeft = left - (row.clientWidth - item.offsetWidth) / 2;
          }
        }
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
