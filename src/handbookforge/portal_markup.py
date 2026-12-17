"""Bind validated catalog data to packaged, non-executable library templates."""
from html import escape
import re
from importlib.resources import files
from string import Template
from typing import Any

from designforge.sitechrome import ICONS, icon  # noqa: F401  (ICONS re-exported)

from . import stars


ICON = re.compile(r'\{\{icon:([a-z]+)\}\}')


def resource(name: str) -> str:
    text = files('handbookforge').joinpath('render_data/portal', name).read_text(encoding='utf-8')
    return ICON.sub(lambda match: icon(match.group(1)), text)


def text(value: Any) -> str:
    # Prevent untrusted newlines from ending a Pandoc raw-HTML fence. The HTML reader restores them.
    return escape(str(value), quote=True).replace('\r', '&#13;').replace('\n', '&#10;')


def template(name: str, **values: str) -> str:
    return Template(resource(name)).substitute(values)


def link(url: str, label: str, *, css: str = '', accessible: str | None = None) -> str:
    return template('link.html', url=text(url), text=text(label),
                    label=text(accessible or label), **{'class': text(css)})


def series_order(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Catalog order, except that a series is shown together, in position order, where its
    first book would be (schema 1.3)."""
    members: dict[str, list[dict[str, Any]]] = {}
    for book in books:
        if book.get('series'):
            members.setdefault(book['series']['id'], []).append(book)
    ordered: list[dict[str, Any]] = []
    placed: set[str] = set()
    for book in books:
        series = book.get('series')
        if not series:
            ordered.append(book)
        elif series['id'] not in placed:
            placed.add(series['id'])
            ordered.extend(sorted(members[series['id']], key=lambda item: item['series']['position']))
    return ordered


def library_cards(books: list[dict[str, Any]], sizes: dict[str, int] | None = None) -> str:
    """The library's cards in series order; the books of a series of two or more sit in one
    ``series-row`` so a trilogy is one row on a desktop (DesignForge DF-DEC-009)."""
    sizes = series_sizes_of(books) if sizes is None else sizes
    parts: list[str] = []
    ordered = series_order(books)
    index = 0
    while index < len(ordered):
        book = ordered[index]
        series = book.get('series')
        if not series or sizes.get(series['id'], 0) < 2:
            parts.append(card(book, sizes))
            index += 1
            continue
        members = [item for item in ordered[index:] if (item.get('series') or {}).get('id') == series['id']]
        parts.append(f'<section class="series-row" data-series="{text(series["id"])}" '
                     f'aria-label="{text(series["title"])}"><div class="series-grid">'
                     + ''.join(card(item, sizes) for item in members) + '</div></section>')
        index += len(members)
    return ''.join(parts)


def series_sizes_of(books: list[dict[str, Any]]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for book in books:
        if book.get('series'):
            sizes[book['series']['id']] = sizes.get(book['series']['id'], 0) + 1
    return sizes


def series_line(book: dict[str, Any], sizes: dict[str, int] | None) -> str:
    series = book.get('series')
    if not series:
        return ''
    total = (sizes or {}).get(series['id'])
    place = f"Book {series['position']} of {total}" if total and total >= series['position'] else f"Book {series['position']}"
    return (f'<p class="series" data-series="{text(series["id"])}">'
            f'<span class="series-title">{text(series["title"])}</span><span>{text(place)}</span></p>')


def card(book: dict[str, Any], series_sizes: dict[str, int] | None = None) -> str:
    from .portal import FORMATS, _repository_url, authors_text
    release = book['latest_release']
    repository = _repository_url(release['url'])
    authors = list(book.get('authors', []))
    byline = text(authors_text(authors)) if authors else ''
    values = {name: text(book[name]) for name in ('title', 'summary', 'reading_url')}
    values.update(version=text(release['version']), date=text(release['published_at']),
                  category=text(book['categories'][0]), category_keys=' '.join(book['categories']),
                  authors_attr=text(' | '.join(authors)),
                  cover_author=f'<span class="cover-author">{byline}</span>' if byline else '',
                  authors_line=f'<span class="authors">By {byline}</span>' if byline else '',
                  archived=resource('archived.html') if book['status']=='archived' else '',
                  series_line=series_line(book, series_sizes),
                  release_url=text(release['url']), manifest_url=text(release['manifest_url']),
                  checksums_url=text(release['checksums_url']))
    owner_name = stars.github_repository(repository)
    if repository and owner_name:
        values['source'] = stars.source_link(repository, owner_name, stars.star_count(owner_name))
    else:
        values['source'] = link(repository, 'Source and issues') if repository else ''
    # The GitHub edition: the book as Markdown, one file per chapter, on its repository's `read` branch.
    github = book.get('github_edition')
    values['github'] = (link(github, 'Read on GitHub', css='github-edition',
                             accessible=f'Read {book["title"]} on GitHub') if github else '')
    # Companion case sites from the library's book registry (HF-DEC-007).
    sites = book.get('companions') or []
    values['cases'] = ''.join(
        link(site['site'], 'Worked cases' if len(sites) == 1 else site['title'], css='worked-cases',
             accessible=f'{site["title"]}: worked cases for {book["title"]}')
        for site in sites)
    assets = release.get('assets', {})
    editions = ' '.join(link(assets[role], label, css='fmt', accessible=f'Download {book["title"]} as {label}')
                       for role, label in FORMATS.items() if role in assets)
    extras = release.get('extras')
    if extras:
        editions += link(extras['archive'], 'Extras', css='fmt',
                         accessible=f'Download {book["title"]} extras')
        values['extras_checksums'] = link(extras['checksums_url'], 'Extras checksums')
    else:
        values['extras_checksums'] = ''
    values['formats'] = template('formats.html',editions=editions) if editions else ''
    return template('card.html', **values)


TOOLS_MIN_BOOKS = 6


def library_page(books: list[dict[str, Any]]) -> str:
    from .portal import CATEGORIES
    categories = sorted({category for book in books for category in book['categories']})
    sizes = series_sizes_of(books)
    if books:
        controls = ''.join(template('category.html', category=text(category), label=text(category.title())) for category in categories)
        author_names = sorted({name for book in books for name in book.get('authors', [])},
                              key=lambda value: (value.casefold(), value))
        author_options = ''.join(template('author.html', author=text(name), label=text(name))
                                 for name in author_names)
        # Author, search and sort help from TOOLS_MIN_BOOKS books on; with fewer they are noise and
        # the topic buttons stay alone (change 0136).
        tools = (template('tools.html', authors=author_options)
                 if len(books) >= TOOLS_MIN_BOOKS else '')
        content = '```{=html}\n' + template('library.html', categories=controls, tools=tools,
                       count=str(len(books)), noun='handbook' if len(books)==1 else 'handbooks',
                       cards=library_cards(books, sizes)) + '\n```'
    else:
        content = resource('empty.qmd')
    planned = sorted(CATEGORIES-set(categories))
    note = '**Planned topics (not listed books):** ' + ', '.join(category.title() for category in planned) if planned else ''
    if note:
        note = '::: {.planned}\n\n' + note + '\n\n:::'
    return (resource('index.qmd').replace('{{facts}}', hero_facts(books)).replace('{{shelf}}', shelf(books))
            .replace('{{library}}', content).replace('{{planned}}', note))


def hero_facts(books: list[dict[str, Any]]) -> str:
    """Three facts under the home hero, all read from the catalog and the toolkit (change 0136)."""
    from .portal import FORMATS
    facts = [(str(len(books)), 'handbook' if len(books) == 1 else 'handbooks'),
             (str(len(FORMATS)), 'formats per edition'), ('SHA-256', 'for every file')]
    return ''.join(f'<div><dt>{text(label)}</dt><dd>{text(value)}</dd></div>' for value, label in facts)


def shelf(books: list[dict[str, Any]]) -> str:
    """Up to three catalog covers fanned beside the home hero; decorative, so hidden from AT."""
    from .portal import authors_text
    covers = []
    for index, book in enumerate(books[:3]):
        authors = list(book.get('authors', []))
        byline = f'<span class="cover-author">{text(authors_text(authors))}</span>' if authors else ''
        covers.append(
            f'<div class="shelf-book shelf-{index}"><div class="cover" data-tone="{text(book["categories"][0])}">'
            f'<span class="cover-kicker">{text(book["categories"][0])}</span>'
            f'<span class="cover-title">{text(book["title"])}</span>{byline}'
            f'<span class="cover-foot">Handbook Hub · v{text(book["latest_release"]["version"])}</span></div></div>')
    return ''.join(covers)
