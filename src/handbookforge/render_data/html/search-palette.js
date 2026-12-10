/* Search command palette for the handbook reading site and the hub portal.
   It reads Quarto's own search.json, so the Quarto search index stays the source of results. */
(() => {
  'use strict';

  const rootClass = 'search-palette';
  let root = null;
  let input = null;
  let list = null;
  let status = null;
  let total = null;
  let closeButton = null;
  let opener = null;
  let indexPromise = null;
  let records = [];
  let isBook = false;
  let results = [];
  let active = -1;
  let ready = false;

  const offset = () => {
    const meta = document.querySelector('meta[name="quarto:offset"]');
    return meta ? meta.getAttribute('content') || './' : './';
  };

  const normalize = (value) => (value || '').replace(/\s+/g, ' ').trim();

  const plain = (value) => {
    if (!value) return '';
    const holder = document.createElement('div');
    holder.innerHTML = value;
    return normalize(holder.textContent || '');
  };

  const tokensOf = (query) => normalize(query).toLocaleLowerCase().split(' ').filter(Boolean);

  /* A token matches at the start of a word only, so "adr" finds "ADR" and "ADRs" but not
     "headroom" (change 0136). Letters and digits make up a word in every script. */
  const wordChar = /[\p{L}\p{N}]/u;
  const wordAt = (lower, token, from = 0) => {
    let at = lower.indexOf(token, from);
    while (at > 0 && wordChar.test(lower[at - 1])) at = lower.indexOf(token, at + 1);
    return at;
  };
  const hasWord = (lower, token) => wordAt(lower, token) >= 0;

  const matchScore = (record, tokens) => {
    const title = (record.paletteSection || record.paletteTitle).toLocaleLowerCase();
    const section = record.paletteSection.toLocaleLowerCase();
    const text = record.paletteText.toLocaleLowerCase();
    let score = 0;
    for (const token of tokens) {
      if (hasWord(title, token)) score += 6;
      else if (hasWord(section, token)) score += 4;
      else if (hasWord(text, token)) score += 2;
      else return -1;
    }
    return score;
  };

  const excerptOf = (record, tokens) => {
    let text = record.paletteText;
    const section = record.paletteSection;
    if (section && text.toLocaleLowerCase().startsWith(section.toLocaleLowerCase())) {
      text = text.slice(section.length).trim();
    }
    if (!text) return '';
    const lower = text.toLocaleLowerCase();
    const found = tokens.map((token) => wordAt(lower, token)).filter((index) => index >= 0);
    const at = found.length ? Math.min(...found) : 0;
    // Cut at whole words only, so an excerpt never opens or closes on part of a word (change 0139).
    let start = Math.max(0, at - 36);
    let end = Math.min(text.length, start + 132);
    if (start > 0) {
      const space = text.lastIndexOf(' ', start);
      start = space >= 0 ? space + 1 : 0;
    }
    if (end < text.length) {
      const space = text.lastIndexOf(' ', end);
      if (space > at) end = space;
      else {
        // The match sits in one long token (a URL): keep the whole token.
        const after = text.indexOf(' ', end);
        end = after < 0 ? text.length : after;
      }
    }
    return `${start > 0 ? '… ' : ''}${text.slice(start, end).trim()}${end < text.length ? ' …' : ''}`;
  };

  const appendHighlighted = (parent, text, tokens) => {
    const lower = text.toLocaleLowerCase();
    let position = 0;
    while (position < text.length) {
      let best = -1;
      let length = 0;
      for (const token of tokens) {
        const at = wordAt(lower, token, position);
        if (at >= 0 && (best < 0 || at < best)) {
          best = at;
          length = token.length;
        }
      }
      if (best < 0) {
        parent.append(document.createTextNode(text.slice(position)));
        break;
      }
      if (best > position) parent.append(document.createTextNode(text.slice(position, best)));
      const mark = document.createElement('mark');
      mark.className = 'search-palette-mark';
      mark.textContent = text.slice(best, best + length);
      parent.append(mark);
      position = best + length;
    }
  };

  const kindOf = (record) => {
    if (isBook) return record.href && record.href.includes('#') ? 'Sections' : 'Chapters and appendices';
    return record.paletteSection ? 'Sections' : 'Pages';
  };

  const whereOf = (record) => {
    if (record.paletteSection) return record.paletteTitle || (isBook ? 'Chapter' : 'Page');
    if (isBook && record.paletteCrumbs) return record.paletteCrumbs;
    return isBook ? 'Chapter' : 'Page';
  };

  const targetOf = (record, query) => {
    const [base, hash] = record.href.split('#');
    const url = new URL(offset() + base, document.baseURI);
    url.searchParams.set('q', query);
    return url.href + (hash ? '#' + hash : '');
  };

  const ensure = () => {
    if (root) return;
    root = document.createElement('div');
    root.className = rootClass;
    root.id = 'handbook-search-dialog';
    root.hidden = true;
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-label', 'Search this site');

    const dialog = document.createElement('div');
    dialog.className = 'search-palette-dialog';

    const form = document.createElement('div');
    form.className = 'search-palette-form';
    const icon = document.createElement('span');
    icon.className = 'search-palette-icon';
    icon.setAttribute('aria-hidden', 'true');
    /* The same magnifier as the navbar and phone bar (Bootstrap Icons "search", MIT). */
    icon.innerHTML = '<svg viewBox="0 0 16 16" width="1em" height="1em" fill="currentColor" focusable="false">'
      + '<path d="M11.742 10.344a6.5 6.5 0 1 0-1.397 1.398h-.001q.044.06.098.115l3.85 3.85a1 1 0 0 0 '
      + '1.415-1.414l-3.85-3.85a1 1 0 0 0-.115-.1zM12 6.5a5.5 5.5 0 1 1-11 0 5.5 5.5 0 0 1 11 0"/></svg>';
    input = document.createElement('input');
    input.className = 'search-palette-input';
    input.type = 'search';
    input.placeholder = 'Search chapters, sections and pages';
    input.setAttribute('aria-label', 'Search');
    input.setAttribute('autocomplete', 'off');
    input.setAttribute('spellcheck', 'false');
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-expanded', 'false');
    input.setAttribute('aria-controls', 'search-palette-results');
    closeButton = document.createElement('button');
    closeButton.type = 'button';
    closeButton.className = 'search-palette-close';
    closeButton.setAttribute('aria-label', 'Close search');
    closeButton.textContent = 'esc';
    form.append(icon, input, closeButton);

    const panel = document.createElement('div');
    panel.className = 'search-palette-panel';
    status = document.createElement('p');
    status.className = 'search-palette-status';
    status.textContent = 'Open search to load the index.';
    list = document.createElement('div');
    list.className = 'search-palette-results';
    list.id = 'search-palette-results';
    list.setAttribute('role', 'listbox');
    list.setAttribute('aria-label', 'Search results');
    panel.append(status, list);

    const footer = document.createElement('div');
    footer.className = 'search-palette-footer';
    const hints = document.createElement('span');
    hints.textContent = '↑↓ move · ↵ open · esc close';
    total = document.createElement('span');
    total.className = 'search-palette-total';
    footer.append(hints, total);

    dialog.append(form, panel, footer);
    root.append(dialog);
    document.body.append(root);

    root.addEventListener('mousedown', (event) => {
      if (event.target === root) closePalette();
    });
    closeButton.addEventListener('click', closePalette);
    input.addEventListener('input', render);
    root.addEventListener('keydown', onPaletteKey);
  };

  /* A page opened from disk may not fetch() search.json, but it may load a classic script: the
     build writes the same index as search-index.js next to it (change 0136). */
  const fromScript = () => new Promise((resolve, reject) => {
    if (Array.isArray(window.handbookSearchIndex)) {
      resolve(window.handbookSearchIndex);
      return;
    }
    const script = document.createElement('script');
    script.src = new URL(offset() + 'search-index.js', document.baseURI).href;
    script.onload = () => (Array.isArray(window.handbookSearchIndex)
      ? resolve(window.handbookSearchIndex)
      : reject(new Error('search-index.js has no index')));
    script.onerror = () => reject(new Error('search-index.js did not load'));
    document.head.append(script);
  });

  const fromJson = () => fetch(new URL(offset() + 'search.json', document.baseURI))
    .then((response) => {
      if (!response.ok) throw new Error(`search index returned ${response.status}`);
      return response.json();
    });

  const loadIndex = () => {
    if (!indexPromise) {
      indexPromise = (window.location.protocol === 'file:' ? fromScript() : fromJson())
        .then((rows) => {
          records = (Array.isArray(rows) ? rows : []).map((record) => ({
            ...record,
            paletteTitle: plain(record.title),
            paletteSection: plain(record.section),
            paletteText: plain(record.text),
            paletteCrumbs: Array.isArray(record.crumbs) ? plain(record.crumbs.join(' > ')) : '',
          }));
          isBook = records.some((record) => Array.isArray(record.crumbs));
          ready = true;
          return records;
        });
    }
    return indexPromise;
  };

  const clear = () => {
    list.replaceChildren();
    results = [];
    active = -1;
    input.removeAttribute('aria-activedescendant');
  };

  const setActive = (index) => {
    if (!results.length) return;
    active = (index + results.length) % results.length;
    results.forEach((element, position) => {
      element.setAttribute('aria-selected', position === active ? 'true' : 'false');
      element.classList.toggle('is-active', position === active);
    });
    const current = results[active];
    input.setAttribute('aria-activedescendant', current.id);
    current.scrollIntoView({ block: 'nearest' });
  };

  const render = () => {
    if (!root || root.hidden) return;
    clear();
    const query = normalize(input.value);
    if (!ready) {
      status.textContent = 'Loading search index…';
      total.textContent = '';
      return;
    }
    if (!query) {
      status.textContent = 'Type to search chapters, sections and pages.';
      status.hidden = false;
      total.textContent = '0 results';
      input.setAttribute('aria-expanded', 'false');
      return;
    }
    const tokens = tokensOf(query);
    const matches = records
      .map((record) => ({ record, score: matchScore(record, tokens) }))
      .filter((entry) => entry.score >= 0)
      .sort((left, right) => right.score - left.score
        || (left.record.paletteSection || left.record.paletteTitle)
          .localeCompare(right.record.paletteSection || right.record.paletteTitle))
      .slice(0, 50)
      .map((entry) => entry.record);

    status.hidden = matches.length > 0;
    status.textContent = matches.length ? '' : 'No results.';
    total.textContent = `${matches.length} ${matches.length === 1 ? 'result' : 'results'}`;
    input.setAttribute('aria-expanded', matches.length ? 'true' : 'false');

    const groups = new Map();
    for (const record of matches) {
      const kind = kindOf(record);
      if (!groups.has(kind)) groups.set(kind, []);
      groups.get(kind).push(record);
    }

    for (const [kind, group] of groups) {
      const header = document.createElement('div');
      header.className = 'search-palette-group';
      header.setAttribute('role', 'presentation');
      const label = document.createElement('span');
      label.textContent = kind;
      const count = document.createElement('span');
      count.className = 'search-palette-count';
      count.textContent = String(group.length);
      header.append(label, count);
      list.append(header);

      for (const record of group) {
        const option = document.createElement('a');
        option.className = 'search-palette-result';
        option.id = `search-palette-option-${results.length}`;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', 'false');
        option.href = targetOf(record, query);
        option.dataset.href = record.href;

        const title = document.createElement('span');
        title.className = 'search-palette-title';
        appendHighlighted(title, record.paletteSection || record.paletteTitle, tokens);
        const where = document.createElement('span');
        where.className = 'search-palette-where';
        appendHighlighted(where, whereOf(record), tokens);
        const excerpt = document.createElement('span');
        excerpt.className = 'search-palette-excerpt';
        appendHighlighted(excerpt, excerptOf(record, tokens), tokens);

        option.append(title, where, excerpt);
        option.addEventListener('mouseenter', () => setActive(results.indexOf(option)));
        list.append(option);
        results.push(option);
      }
    }
    if (results.length) setActive(0);
  };

  const openPalette = () => {
    ensure();
    opener = document.activeElement;
    root.hidden = false;
    document.body.classList.add('search-palette-open');
    input.value = '';
    ready = false;
    status.hidden = false;
    status.textContent = 'Loading search index…';
    total.textContent = '';
    clear();
    input.focus();
    loadIndex().then(() => { ready = true; render(); }).catch((error) => {
      status.hidden = false;
      status.textContent = `Search is unavailable: ${error.message}`;
      total.textContent = '';
    });
  };

  const closePalette = () => {
    if (!root || root.hidden) return;
    root.hidden = true;
    document.body.classList.remove('search-palette-open');
    if (opener && document.contains(opener) && typeof opener.focus === 'function') opener.focus();
  };

  const onPaletteKey = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      closePalette();
      return;
    }
    if (event.key === 'Tab') {
      const focusables = [input, closeButton];
      const current = focusables.indexOf(document.activeElement);
      const next = event.shiftKey
        ? (current <= 0 ? focusables.length - 1 : current - 1)
        : (current === focusables.length - 1 ? 0 : current + 1);
      event.preventDefault();
      focusables[next].focus();
      return;
    }
    if (event.target !== input || !results.length) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive(active + 1);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive(active - 1);
    } else if ((event.ctrlKey || event.metaKey) && event.key === 'Home') {
      event.preventDefault();
      setActive(0);
    } else if ((event.ctrlKey || event.metaKey) && event.key === 'End') {
      event.preventDefault();
      setActive(results.length - 1);
    } else if (event.key === 'Enter' && active >= 0) {
      event.preventDefault();
      results[active].click();
    }
  };

  const isTyping = (element) => {
    if (!element) return false;
    const tag = element.tagName.toLowerCase();
    return element.isContentEditable || tag === 'input' || tag === 'textarea' || tag === 'select';
  };

  // Quarto marks the query with <mark> on the page a result opens (?q=). Inside a flex or grid row each text
  // node becomes its own item, so a mark split a word with the row gap ("Licen   sing"). The run
  // of inline nodes around each mark is wrapped in one span, which keeps the word whole (change 0139).
  const inline = (node) => node.nodeType === Node.TEXT_NODE
    || (node.nodeType === Node.ELEMENT_NODE && getComputedStyle(node).display === 'inline');
  const keepMarkedWordsWhole = () => {
    document.querySelectorAll('#quarto-document-content mark').forEach((mark) => {
      const parent = mark.parentElement;
      if (!parent || !/flex|grid/.test(getComputedStyle(parent).display)) return;
      let first = mark;
      let last = mark;
      while (first.previousSibling && inline(first.previousSibling)) first = first.previousSibling;
      while (last.nextSibling && inline(last.nextSibling)) last = last.nextSibling;
      const run = document.createElement('span');
      run.className = 'search-match-run';
      parent.insertBefore(run, first);
      let node = first;
      while (node) {
        const next = node.nextSibling;
        run.append(node);
        if (node === last) break;
        node = next;
      }
    });
  };
  // Quarto drops ?q= from the address once it has read it, so the marks are watched for a few
  // seconds after every load rather than only when the parameter is still there.
  const observer = new MutationObserver(keepMarkedWordsWhole);
  const watchMarks = () => {
    keepMarkedWordsWhole();
    observer.observe(document.body, { childList: true, subtree: true });
    window.setTimeout(() => observer.disconnect(), 3000);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchMarks);
  else watchMarks();
  window.addEventListener('load', keepMarkedWordsWhole);

  document.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLocaleLowerCase() === 'k') {
      event.preventDefault();
      openPalette();
      return;
    }
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey && !isTyping(document.activeElement)) {
      event.preventDefault();
      openPalette();
    }
  }, true);

  document.addEventListener('click', (event) => {
    const search = event.target.closest ? event.target.closest('#quarto-search, [data-handbook-search]') : null;
    if (search) {
      event.preventDefault();
      event.stopImmediatePropagation();
      openPalette();
    }
  }, true);
})();
