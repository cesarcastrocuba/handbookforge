/* Book sidebar (option A) and phone reading bars (change 0121).
   The script enhances Quarto's own book sidebar and reuses its menu, search and theme controls.
   It never runs on the portal: a book page carries the nav-sidebar body class. */
(() => {
  'use strict';

  const sidebar = document.querySelector('#quarto-sidebar');
  if (!sidebar || !document.body.classList.contains('nav-sidebar')) return;

  const PHONE = window.matchMedia('(max-width: 768px)');
  const MARKS = ['note', 'tip', 'warning', 'important', 'review'];
  const STORE = 'handbook-read:';
  const read = new Set();
  const refreshers = [];
  const moved = [];

  const siteKey = () => STORE + window.location.pathname.slice(0, window.location.pathname.lastIndexOf('/') + 1);

  const pagePath = (href) => {
    try {
      let path = new URL(href, window.location.href).pathname;
      if (path.endsWith('/')) path += 'index.html';
      return path;
    } catch (error) {
      return href;
    }
  };

  const loadRead = () => {
    try {
      const parsed = JSON.parse(window.localStorage.getItem(siteKey()) || '[]');
      if (Array.isArray(parsed)) {
        parsed.forEach((path) => {
          if (typeof path === 'string') read.add(path);
        });
      }
    } catch (error) {
      /* Storage is unavailable: the sidebar renders without marks. */
    }
  };

  const saveRead = () => {
    try {
      window.localStorage.setItem(siteKey(), JSON.stringify([...read]));
    } catch (error) {
      /* Storage is unavailable: the marks stay in this page only. */
    }
  };

  const pageLinks = (scope) => Array.from(scope.querySelectorAll('a.sidebar-link')).filter((link) => {
    try {
      return new URL(link.href, window.location.href).origin === window.location.origin;
    } catch (error) {
      return false;
    }
  });

  const uniquePaths = (links) => [...new Set(links.map((link) => pagePath(link.href)))];

  const sectionKind = (label) => {
    if (/appendi/i.test(label)) return 'appendices';
    if (/front matter|start here|before/i.test(label)) return 'front';
    return 'chapters';
  };

  const appendHidden = (parent, text, className) => {
    const hidden = document.createElement('span');
    hidden.className = 'visually-hidden ' + className;
    hidden.textContent = text;
    parent.append(hidden);
    return hidden;
  };

  const decorateSection = (section, index) => {
    const container = section.querySelector(':scope > .sidebar-item-container');
    const toggle = container && container.querySelector('.sidebar-item-toggle');
    const menu = toggle && toggle.querySelector('.menu-text');
    if (!toggle || !menu) return;
    const label = menu.textContent.trim();
    const kind = sectionKind(label);
    const links = pageLinks(section);
    const paths = uniquePaths(links);

    const mark = document.createElement('span');
    mark.className = 'handbook-nav-mark';
    mark.style.setProperty('--handbook-nav-mark', `var(--callout-${MARKS[index % MARKS.length]}-accent)`);
    mark.setAttribute('aria-hidden', 'true');
    toggle.insertBefore(mark, menu);

    const count = document.createElement('span');
    count.className = 'handbook-nav-count';
    count.setAttribute('aria-hidden', 'true');
    const chevron = toggle.querySelector('.bi');
    toggle.insertBefore(count, chevron || null);
    const hidden = appendHidden(toggle, '', 'handbook-nav-count-label');

    const refresh = () => {
      if (kind === 'appendices') {
        const numbers = links
          .map((link) => (link.querySelector('.chapter-number') || {}).textContent || '')
          .map((text) => text.trim())
          .filter((text) => /^[A-Z]$/.test(text));
        const first = numbers[0] || 'A';
        const last = numbers[numbers.length - 1] || String.fromCharCode(65 + Math.max(0, paths.length - 1));
        count.textContent = first === last ? first : `${first}–${last}`;
        hidden.textContent = `Appendices ${first} to ${last}`;
        return;
      }
      if (kind === 'front') {
        count.textContent = String(paths.length);
        hidden.textContent = `${paths.length} pages`;
        return;
      }
      const done = paths.filter((path) => read.has(path)).length;
      count.textContent = `${done}/${paths.length}`;
      hidden.textContent = `${done} of ${paths.length} read`;
    };
    refreshers.push(refresh);
    refresh();
  };

  const markReadItems = () => {
    pageLinks(sidebar).forEach((link) => {
      const item = link.closest('li.sidebar-item');
      if (!item) return;
      const isRead = read.has(pagePath(link.href));
      item.classList.toggle('handbook-nav-read', isRead);
      let dot = link.querySelector('.handbook-nav-dot');
      let label = link.querySelector('.handbook-nav-read-label');
      if (!dot) {
        dot = document.createElement('span');
        dot.className = 'handbook-nav-dot';
        dot.setAttribute('aria-hidden', 'true');
        link.append(dot);
      }
      if (isRead) {
        if (!label) appendHidden(link, 'read', 'handbook-nav-read-label');
      } else if (label) {
        label.remove();
      }
    });
  };

  const buildProgress = () => {
    const progress = document.createElement('div');
    progress.className = 'handbook-nav-progress';
    const caption = document.createElement('span');
    caption.textContent = 'Progress';
    const bar = document.createElement('span');
    bar.className = 'handbook-nav-bar';
    const fill = document.createElement('i');
    bar.append(fill);
    const count = document.createElement('span');
    count.className = 'handbook-nav-progress-count';
    count.setAttribute('aria-hidden', 'true');
    const hidden = appendHidden(progress, '', 'handbook-nav-progress-label');
    progress.append(caption, bar, count, hidden);
    const menu = sidebar.querySelector('.sidebar-menu-container');
    if (menu) menu.after(progress);
    else sidebar.append(progress);

    const paths = uniquePaths(pageLinks(sidebar));
    const refresh = () => {
      const done = paths.filter((path) => read.has(path)).length;
      count.textContent = `${done} / ${paths.length}`;
      hidden.textContent = `${done} of ${paths.length} pages read`;
      fill.style.width = paths.length ? `${(done / paths.length) * 100}%` : '0%';
    };
    refreshers.push(refresh);
    refresh();
  };

  const refresh = () => {
    markReadItems();
    refreshers.forEach((callback) => callback());
  };

  const atEnd = () => {
    const element = document.documentElement;
    const height = Math.max(element.scrollHeight, document.body.scrollHeight);
    const distance = height - window.innerHeight;
    return distance <= 0 || window.scrollY >= distance * 0.9;
  };

  const markCurrent = () => {
    const path = pagePath(window.location.href);
    if (read.has(path)) return;
    read.add(path);
    saveRead();
    refresh();
  };

  let queued = false;
  const onScroll = () => {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(() => {
      queued = false;
      if (atEnd()) markCurrent();
      updatePhone();
    });
  };

  /* Phone bars: reuse Quarto's own sidebar, search and theme controls. */
  const phoneRoot = document.documentElement;
  let bar = null;
  let line = null;
  let nav = null;
  let lastY = window.scrollY;

  const takeControl = (selector) => {
    const element = document.querySelector(selector);
    if (!element) return null;
    moved.push({ element, parent: element.parentNode, next: element.nextSibling });
    return element;
  };

  const pageTitle = () => {
    const heading = document.querySelector('#title-block-header .title') ||
      document.querySelector('#quarto-document-content .title');
    const text = heading ? heading.textContent.trim() : document.title.split('–')[0].trim();
    return text || document.title;
  };

  const linkTitle = (link) => {
    const clone = link.cloneNode(true);
    clone.querySelectorAll('.chapter-number').forEach((number) => number.remove());
    const text = clone.textContent.replace(/\s+/g, ' ').trim();
    return text || link.getAttribute('aria-label') || 'page';
  };

  const buildPhone = () => {
    if (bar) return;
    phoneRoot.classList.add('handbook-phone');
    bar = document.createElement('div');
    bar.className = 'handbook-phone-bar';
    bar.id = 'handbook-phone-bar';

    const menu = takeControl('.quarto-btn-toggle');
    const search = takeControl('.quarto-search-button');
    const theme = takeControl('.quarto-color-scheme-toggle');
    if (search) {
      search.addEventListener('click', (event) => {
        const host = document.querySelector('#quarto-search');
        const palette = document.getElementById('handbook-search-palette');
        event.preventDefault();
        event.stopImmediatePropagation();
        if (palette && host) host.click();
        else if (typeof window.quartoOpenSearch === 'function') window.quartoOpenSearch();
      }, true);
    }

    const title = document.createElement('span');
    title.className = 'handbook-phone-title';
    title.textContent = pageTitle();
    title.title = pageTitle();

    bar.append(...[menu, title, search, theme].filter(Boolean));

    line = document.createElement('div');
    line.className = 'handbook-phone-progress';
    line.id = 'handbook-phone-progress';
    line.setAttribute('aria-hidden', 'true');

    nav = document.createElement('div');
    nav.className = 'handbook-phone-nav';
    nav.id = 'handbook-phone-nav';
    const source = document.querySelector('.page-navigation');
    const previous = source && source.querySelector('.nav-page-previous a');
    const next = source && source.querySelector('.nav-page-next a');
    if (previous) {
      const back = document.createElement('a');
      back.className = 'handbook-phone-back';
      back.href = previous.href;
      back.textContent = 'Back';
      back.setAttribute('aria-label', `Back: ${linkTitle(previous)}`);
      nav.append(back);
    }
    if (next) {
      const forward = document.createElement('a');
      forward.className = 'handbook-phone-next';
      forward.href = next.href;
      const text = document.createElement('span');
      text.textContent = `Next: ${linkTitle(next)}`;
      forward.append(text);
      forward.setAttribute('aria-label', `Next: ${linkTitle(next)}`);
      nav.append(forward);
    }

    document.body.append(bar, line, nav);
    lastY = window.scrollY;
    updatePhone();
  };

  const destroyPhone = () => {
    if (!bar) return;
    phoneRoot.classList.remove('handbook-phone');
    moved.forEach(({ element, parent, next }) => {
      if (!parent) return;
      if (next && next.parentNode === parent) parent.insertBefore(element, next);
      else parent.append(element);
    });
    moved.length = 0;
    bar.remove();
    line.remove();
    nav.remove();
    bar = line = nav = null;
  };

  const updatePhone = () => {
    if (!bar) return;
    const element = document.documentElement;
    const max = Math.max(1, element.scrollHeight - window.innerHeight);
    const ratio = Math.min(1, Math.max(0, window.scrollY / max));
    line.style.transform = `scaleX(${ratio})`;
    const y = window.scrollY;
    const end = y + window.innerHeight >= element.scrollHeight - 2;
    if (end || y <= 0 || y < lastY - 4) setNavHidden(false);
    else if (y > lastY + 4) setNavHidden(true);
    lastY = y;
  };

  const setNavHidden = (hidden) => {
    nav.classList.toggle('handbook-phone-nav-hidden', hidden);
    if (hidden) {
      nav.setAttribute('inert', '');
      nav.setAttribute('aria-hidden', 'true');
    } else {
      nav.removeAttribute('inert');
      nav.removeAttribute('aria-hidden');
    }
  };

  const syncPhone = () => {
    if (PHONE.matches) buildPhone();
    else destroyPhone();
  };

  sidebar.classList.add('handbook-nav');
  sidebar.querySelectorAll('.chapter-number').forEach((number) => {
    const text = number.textContent.trim();
    if (/^\d+$/.test(text) && text.length < 2) number.textContent = text.padStart(2, '0');
  });
  sidebar.querySelectorAll('.sidebar-link.active').forEach((link) => {
    if (!link.hasAttribute('aria-current')) link.setAttribute('aria-current', 'page');
  });
  sidebar.querySelectorAll(':scope > .sidebar-menu-container > ul > li.sidebar-item-section')
    .forEach(decorateSection);
  buildProgress();
  loadRead();
  refresh();
  if (atEnd()) markCurrent();
  syncPhone();
  PHONE.addEventListener('change', syncPhone);
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', syncPhone);
})();
