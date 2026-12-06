/* Reading state for the built chrome (changes 0121, 0123 and 0130).
   The build writes the phone bars, the book sidebar marks and counts, and the guide rail into the
   HTML, and CSS decides which of them a width shows. This script keeps only state: the read marks
   and counts, the guide drawer, the scroll-hidden bottom bar, the phone progress line and the guide
   section spy. Without it every link still works. The build appends the bottom bar after this
   script, so the script starts once the document is parsed. */
(() => {
  'use strict';

  const start = () => {

    const root = document.documentElement;
    const bookSidebar = document.querySelector('#quarto-sidebar.handbook-nav');
    const guideSidebar = document.getElementById('handbook-guide-sidebar');
    const phoneNav = document.getElementById('handbook-phone-nav');
    const phoneLine = document.getElementById('handbook-phone-progress');
    const STORE = 'handbook-read:';
    const read = new Set();

    /* Quarto rewrites in-page "#id" links to absolute URLs, so a section link is any link to this
       page with a hash. */
    const inPage = (link) => Boolean(link.hash) && pagePath(link.href) === pagePath(window.location.href);

    /* One key per site, not per folder (change 0150): a page in a subfolder reads and writes the
       marks of the whole site. Quarto names the way back to the site root in quarto:offset; a
       page without it keeps the folder, as before. */
    const folder = () => window.location.pathname.slice(0, window.location.pathname.lastIndexOf('/') + 1);
    const siteRoot = () => {
      const meta = document.querySelector('meta[name="quarto:offset"]');
      if (!meta) return folder();
      try {
        return new URL(meta.getAttribute('content') || './', window.location.href).pathname;
      } catch (error) {
        return folder();
      }
    };
    const siteKey = () => STORE + siteRoot();

    const pagePath = (href) => {
      try {
        let path = new URL(href, window.location.href).pathname;
        if (path.endsWith('/')) path += 'index.html';
        return path;
      } catch (error) {
        return href;
      }
    };

    /* Book read marks: the paths live in localStorage per site folder. */
    const pageLinks = (scope) => Array.from(scope.querySelectorAll('a.sidebar-link')).filter((link) => {
      try {
        return new URL(link.href, window.location.href).origin === window.location.origin;
      } catch (error) {
        return false;
      }
    });
    const uniquePaths = (links) => [...new Set(links.map((link) => pagePath(link.href)))];

    const readKey = (key) => {
      try {
        const parsed = JSON.parse(window.localStorage.getItem(key) || '[]');
        return Array.isArray(parsed) ? parsed.filter((path) => typeof path === 'string') : [];
      } catch (error) {
        /* Storage is unavailable or the entry is not ours: nothing is read from it. */
        return [];
      }
    };

    const loadRead = () => {
      readKey(siteKey()).forEach((path) => read.add(path));
      /* Marks saved before change 0150 sit under this page's folder: they move to the site's key. */
      const legacy = STORE + folder();
      if (legacy === siteKey()) return;
      const before = read.size;
      readKey(legacy).forEach((path) => read.add(path));
      if (read.size > before) saveRead();
    };

    const saveRead = () => {
      try {
        window.localStorage.setItem(siteKey(), JSON.stringify([...read]));
      } catch (error) {
        /* Storage is unavailable: the marks stay in this page only. */
      }
    };

    const refreshBook = () => {
      pageLinks(bookSidebar).forEach((link) => {
        const item = link.closest('li.sidebar-item');
        if (!item) return;
        const isRead = read.has(pagePath(link.href));
        item.classList.toggle('handbook-nav-read', isRead);
        const label = link.querySelector('.handbook-nav-read-label');
        if (isRead && !label) {
          const hidden = document.createElement('span');
          hidden.className = 'visually-hidden handbook-nav-read-label';
          hidden.textContent = 'read';
          link.append(hidden);
        } else if (!isRead && label) {
          label.remove();
        }
      });
      bookSidebar.querySelectorAll('.handbook-nav-count[data-handbook-read-count]').forEach((count) => {
        const section = count.closest('li.sidebar-item-section');
        if (!section) return;
        const paths = uniquePaths(pageLinks(section));
        const done = paths.filter((path) => read.has(path)).length;
        count.textContent = `${done}/${paths.length}`;
        const hidden = section.querySelector('.handbook-nav-count-label');
        if (hidden) hidden.textContent = `${done} of ${paths.length} read`;
      });
      const progress = bookSidebar.querySelector('.handbook-nav-progress');
      if (progress) {
        const paths = uniquePaths(pageLinks(bookSidebar));
        const done = paths.filter((path) => read.has(path)).length;
        const count = progress.querySelector('.handbook-nav-progress-count');
        const hidden = progress.querySelector('.handbook-nav-progress-label');
        const fill = progress.querySelector('.handbook-nav-bar i');
        if (count) count.textContent = `${done} / ${paths.length}`;
        if (hidden) hidden.textContent = `${done} of ${paths.length} pages read`;
        if (fill) fill.style.width = paths.length ? `${(done / paths.length) * 100}%` : '0%';
      }
    };

    const atEnd = () => {
      const height = Math.max(root.scrollHeight, document.body.scrollHeight);
      const distance = height - window.innerHeight;
      return distance <= 0 || window.scrollY >= distance * 0.9;
    };

    const markCurrent = () => {
      const path = pagePath(window.location.href);
      if (read.has(path)) return;
      read.add(path);
      saveRead();
      refreshBook();
    };

    /* Guide drawer: the phone menu opens the built rail over the page. */
    const backdrop = document.querySelector('.handbook-guide-backdrop');
    const drawerButton = document.querySelector('[data-handbook-drawer]');
    const setDrawer = (open) => {
      if (!guideSidebar) return;
      guideSidebar.classList.toggle('handbook-guide-open', open);
      if (backdrop) backdrop.hidden = !open;
      if (drawerButton) drawerButton.setAttribute('aria-expanded', String(open));
      if (!open && drawerButton && guideSidebar.contains(document.activeElement)) {
        drawerButton.focus({ preventScroll: true });
      }
      if (open) {
        const target = guideSidebar.querySelector('a.active, a[aria-current="page"]') || guideSidebar.querySelector('a[href]');
        if (target) target.focus({ preventScroll: true });
      }
    };
    if (drawerButton && guideSidebar) {
      drawerButton.addEventListener('click', () => setDrawer(!guideSidebar.classList.contains('handbook-guide-open')));
      if (backdrop) backdrop.addEventListener('click', () => setDrawer(false));
      document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && guideSidebar.classList.contains('handbook-guide-open')) setDrawer(false);
      });
      guideSidebar.addEventListener('click', (event) => {
        const link = event.target.closest && event.target.closest('a[href]');
        if (link && inPage(link)) setDrawer(false);
      });
    }

    /* Book drawer on a phone (change 0136): Quarto's collapse opens it; opening moves focus to
       the current page's link and Escape closes it and returns focus to the menu button. */
    const bookMenu = document.querySelector('.handbook-phone-menu[data-bs-toggle="collapse"]');
    if (bookSidebar && bookMenu) {
      const drawerOpen = () => bookSidebar.classList.contains('show')
        && window.getComputedStyle(bookMenu).display !== 'none';
      bookSidebar.addEventListener('shown.bs.collapse', () => {
        if (window.getComputedStyle(bookMenu).display === 'none') return;
        const target = bookSidebar.querySelector('a.sidebar-link.active') || bookSidebar.querySelector('a[href]');
        if (target) target.focus({ preventScroll: false });
      });
      document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape' || !drawerOpen()) return;
        bookMenu.click();
        bookMenu.focus({ preventScroll: true });
      });
    }

    /* Guide section spy: the built section list marks the heading being read. */
    const spyLinks = guideSidebar
      ? Array.from(guideSidebar.querySelectorAll('.handbook-guide-sections a[href]')).filter(inPage)
      : [];
    const spyTargets = spyLinks.map((link) => {
      const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      return heading ? (heading.closest('section[id]') || heading) : null;
    });
    const spy = () => {
      if (!spyLinks.length) return;
      let active = spyLinks[0];
      spyTargets.forEach((target, index) => {
        if (target && target.getBoundingClientRect().top <= 140) active = spyLinks[index];
      });
      spyLinks.forEach((link) => link.classList.toggle('active', link === active));
    };

    /* Phone bottom bar: hidden while scrolling down, back on the way up and at both ends. */
    let lastY = window.scrollY;
    const setNavHidden = (hidden) => {
      if (!phoneNav) return;
      phoneNav.classList.toggle('handbook-phone-nav-hidden', hidden);
      if (hidden) {
        phoneNav.setAttribute('inert', '');
        phoneNav.setAttribute('aria-hidden', 'true');
      } else {
        phoneNav.removeAttribute('inert');
        phoneNav.removeAttribute('aria-hidden');
      }
    };
    const updatePhone = () => {
      const max = Math.max(1, root.scrollHeight - window.innerHeight);
      if (phoneLine) phoneLine.style.transform = `scaleX(${Math.min(1, Math.max(0, window.scrollY / max))})`;
      const y = window.scrollY;
      const end = y + window.innerHeight >= root.scrollHeight - 2;
      if (end || y <= 0 || y < lastY - 4) setNavHidden(false);
      else if (y > lastY + 4) setNavHidden(true);
      lastY = y;
    };

    let queued = false;
    const onScroll = () => {
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(() => {
        queued = false;
        if (bookSidebar && atEnd()) markCurrent();
        updatePhone();
        spy();
      });
    };

    /* Portal guide tables become their own scroll box on a phone; one that overflows is a tab
       stop so a keyboard can scroll it (WCAG 2.1.1, change 0136). Book tables have their own
       wrapper script. */
    const guideTables = Array.from(document.querySelectorAll('body.portal-guide #quarto-document-content table'));
    const markTables = () => guideTables.forEach((table) => {
      const scrolls = window.getComputedStyle(table).overflowX !== 'visible' && table.scrollWidth > table.clientWidth + 1;
      if (scrolls) table.setAttribute('tabindex', '0');
      else table.removeAttribute('tabindex');
    });
    if (guideTables.length) {
      markTables();
      window.addEventListener('resize', markTables, { passive: true });
    }

    if (bookSidebar) {
      loadRead();
      refreshBook();
      if (atEnd()) markCurrent();
    }
    updatePhone();
    spy();
    window.addEventListener('scroll', onScroll, { passive: true });
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
})();
