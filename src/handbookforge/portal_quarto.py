"""Build the two Quarto sites in an isolated staging directory.

``library`` is the Handbook Hub portal: the catalog's books, deployed by ``handbooks-hub``. Its old
guide URLs redirect to HandbookForge. ``forge`` is the HandbookForge site: its home, the guide
pages, the design contract and the examples (HF-DEC-002).
"""
from __future__ import annotations

from importlib.resources import files
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tempfile
from html import escape
from typing import Any
from urllib.parse import quote
import yaml

from designforge import quarto
from designforge import sitechrome as site_chrome
from coreforge.site import Link, llms_txt


from . import design, portal_seo, stars
from .artifacts import omit_sitemap_times
from .portal_catalog import read_catalog
from .portal_design import design_page
from .portal_markup import library_page, resource

from .build_types import QUARTO_VERSION
from .render_resources import RENDER_DIRECTORY
PAGES = ('how-it-works','create','agents','publishing','contribute','stack','faq')
SITES = ('library', 'forge')
GUIDE_GROUPS = (
    ('Get started', (('how-it-works', 'How the platform works'),
                     ('create', 'Create your handbook'),
                     ('agents', 'Work with AI agents'))),
    ('Publish and contribute', (('publishing', 'Publishing and withdrawal'),
                                ('contribute', 'Contribute to a handbook'))),
    ('Reference', (('stack', 'Under the hood'),
                   ('design', 'Design contract'),
                   ('examples', 'Examples'),
                   ('faq', 'Questions and answers'))),
)
GUIDE_ORDER = tuple(item for _, items in GUIDE_GROUPS for item in items)
SITE_URL = 'https://cesarcastrocuba.github.io/handbooks-hub/'
SITE_DESCRIPTION = 'Independent technical handbooks published as verified releases.'
IMAGE_ALT = ('Handbook Hub: independent technical handbooks published as verified releases, '
             'cesarcastrocuba.github.io/handbooks-hub.')
FORGE_SITE_URL = 'https://cesarcastrocuba.github.io/handbookforge/'
FORGE_DESCRIPTION = ('HandbookForge: the toolkit, profile and template that build verified technical '
                     'handbooks.')
FORGE_IMAGE_ALT = ('HandbookForge: the toolkit, profile and template that build verified technical '
                   'handbooks, cesarcastrocuba.github.io/handbookforge.')
REDIRECTED = PAGES + ('design',)
REDIRECT = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            '<title>Moved to HandbookForge</title>'
            '<meta http-equiv="refresh" content="0; url={url}">'
            '<link rel="canonical" href="{url}"><meta name="robots" content="noindex"></head>'
            '<body><p>This guide moved to <a href="{url}">HandbookForge</a>.</p></body></html>\n')


def stage_theme(workspace: Path) -> dict[str, Any]:
    """Consume WP3/WP4's shared generators verbatim; no private portal theme copy."""
    render = workspace/RENDER_DIRECTORY
    styles = ('design-tokens.css', 'handbook.css', 'portal.css', 'reading.css', 'components.css')
    quarto.write_styles(render/'html', styles)
    (render/'html'/'favicon.svg').write_text(design.favicon_svg(), encoding='utf-8')
    quarto.write_fonts(render/'fonts')
    # Preserve the old, public OFL notice URLs as well as the shared book font layout.
    for relative,data in design.font_licenses().items():
        target=workspace/'fonts'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    quarto.write_scss(workspace)
    return {'theme':quarto.theme(), 'css':[f'{RENDER_DIRECTORY}/html/{name}' for name in styles],
            'toc':True, 'respect-user-color-scheme':True,'canonical-url':True,
            'include-in-header':[{'text':quarto.metadata_header()}],
            'include-after-body':[{'text':resource('filter.html').replace('{{script}}',resource('filter.js'))},
                                   *quarto.script_includes(('handbook-search-palette','handbook-theme-transition',
                                                            'handbook-page-transition','handbook-reading-nav'))]}


def hub_source_item(url: str | None = None) -> dict[str, str]:
    """Navbar link to the site's repository, with the star count baked in at build time."""
    from .portal import HUB_URL
    url = url or HUB_URL
    repository = stars.github_repository(url)
    return stars.source_item(url, repository, stars.star_count(repository))


def project_menu(repository: str) -> dict[str, Any]:
    """The Project menu of the common top bar (DesignForge DF-DEC-009): the repository's
    releases, decisions, status, changelog, contribution guide and security policy."""
    base = repository.rstrip('/')
    blob = base + '/blob/main/'
    return {'text': 'Project', 'icon': 'journal-text',
            'menu': [{'text': 'Releases', 'href': base + '/releases'},
                     {'text': 'Decisions', 'href': blob + 'docs/decisions.md'},
                     {'text': 'Status', 'href': blob + 'STATUS.md'},
                     {'text': 'Changelog', 'href': blob + 'CHANGELOG.md'},
                     {'text': 'Contributing', 'href': blob + 'CONTRIBUTING.md'},
                     {'text': 'Security', 'href': blob + 'SECURITY.md'}]}


GET_STARTED = 'create'
"""The guide the top bar's Get started opens: create your handbook."""


def platform_item() -> dict[str, str]:
    """Navbar link to the Forge Platform home, shared by every site's header (PLAT-DEC-006)."""
    title, url = site_chrome.PLATFORM_LINK
    return {'text': title, 'href': url}


def _prefetch_star_counts(books: list[dict[str, Any]], site: str = 'library') -> None:
    """Read each distinct repository once, concurrently, before the cards are rendered."""
    from .portal import FORGE_URL, HUB_URL, _repository_url
    repositories = [stars.github_repository(_repository_url(book['latest_release']['url']))
                    for book in books] if site == 'library' else []
    repositories.append(stars.github_repository(HUB_URL if site == 'library' else FORGE_URL))
    stars.prefetch_counts(repositories)


def apply_site_chrome(site: Path, kind: str = 'library') -> None:
    """Write the phone bars and the guide rail into the rendered pages (change 0130).

    Guide pages get the rail beside the content; a site home gets the same structure as its
    phone drawer only. On the library the drawer's guide links lead to HandbookForge. The
    design-only preview is left as Quarto renders it.
    """
    from .portal import FORGE_URL, HUB_URL
    # The drawer repeats the desktop bar (HF-DEC-013, DesignForge DF-DEC-010): its own links, then
    # the Forges menu; Project's pages live on GitHub, so the drawer links the releases.
    if kind == 'forge':
        links = [('Get started', GET_STARTED + '.html'), ('Design contract', 'design.html'),
                 ('Examples', 'examples.html'), ('Library', SITE_URL),
                 ('Releases', FORGE_URL.rstrip('/') + '/releases'), ('Source', FORGE_URL)]
        brand, base, family = 'HandbookForge', '', FORGE_SITE_URL
    else:
        links = [('Get started', FORGE_SITE_URL + GET_STARTED + '.html'), ('Library', 'index.html#library'),
                 ('Releases', HUB_URL.rstrip('/') + '/releases'), ('Source', HUB_URL)]
        brand, base, family = 'Handbook Hub', FORGE_SITE_URL, SITE_URL
    guides = {slug for slug, _title in GUIDE_ORDER} if kind == 'forge' else set()
    for path in sorted(site.glob('*.html')):
        name = path.stem
        html = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in html:
            continue
        if name != 'index':
            # Every page but the home opens with the shared hero (DesignForge DF-DEC-005).
            trail = [('Home', 'index.html')] + ([('Guides', None)] if name in guides else [])
            html = site_chrome.quarto_hero(html, crumbs=trail + [(_hero_title(html), None)])
            path.write_text(html, encoding='utf-8')
        if name != 'index' and name not in guides:
            changed = site_chrome.navbar_icons(html)
            if changed != html:
                path.write_text(changed, encoding='utf-8')
            continue
        if 'http-equiv="refresh"' in html:
            continue
        changed = site_chrome.apply_portal_chrome(
            html, current=None if name == 'index' else name, groups=GUIDE_GROUPS,
            order=GUIDE_ORDER, site=links, brand=brand, base=base, family=family)
        if changed != html:
            path.write_text(changed, encoding='utf-8')


def _hero_title(html: str) -> str:
    match = re.search(r'<h1 class="title"[^>]*>(.*?)</h1>', html, re.S)
    return ' '.join(re.sub(r'<[^>]+>', ' ', match.group(1)).split()) if match else ''


SAMPLE_URL = 'https://cesarcastrocuba.github.io/handbook-sample-01/'


def _examples_page(books: list[dict[str, Any]]) -> str:
    """The sample handbook, then one card per catalog series that opens the series in the library.

    A card names its books in series order and links the library filtered to the series' topic
    (``?topic=<category>#library``); books outside any series get one card of their own.
    """
    from collections import Counter
    others = [book for book in books
              if book.get('reading_url', '').rstrip('/') != SAMPLE_URL.rstrip('/')]
    series: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    for book in others:
        info = book.get('series') or {}
        key = str(info.get('id') or '')
        title = str(info.get('title') or 'Other handbooks')
        series.setdefault(key, (title, []))[1].append(book)
    order = sorted(series, key=lambda key: (key == '', series[key][0]))
    items = []
    for key in order:
        title, members = series[key]
        members.sort(key=lambda book: ((book.get('series') or {}).get('position', 99), book['title']))
        topics = Counter(category for book in members for category in book.get('categories', []))
        topic = topics.most_common(1)[0][0] if topics else ''
        href = SITE_URL + (f'?topic={quote(topic)}' if topic else '') + '#library'
        noun = 'handbook' if len(members) == 1 else 'handbooks'
        names = ' · '.join(escape(book['title']) for book in members)
        items.append(
            f'<li class="example-book example-series"><a class="example-title" href="{escape(href)}">'
            f'{escape(title)}</a><span class="example-summary">{len(members)} {noun}: {names}</span>'
            f'<a class="example-source" href="{escape(href)}">In the library</a></li>')
    listed = ('<ul class="example-books">' + ''.join(items) + '</ul>') if items else (
        '<p>No handbook is listed in the library yet.</p>')
    return resource('examples.qmd').replace('{{books}}', listed).replace('{{library}}', SITE_URL)


def write_redirects(site: Path) -> None:
    """Old library guide URLs keep answering: each one points to its HandbookForge page."""
    for name in REDIRECTED:
        url = f'{FORGE_SITE_URL}{name}.html'
        (site / f'{name}.html').write_text(REDIRECT.format(url=url), encoding='utf-8')


def stage_site(workspace: Path, books: list[dict[str, Any]], *, design_only: bool=False,
               site: str='library') -> None:
    from .portal import FORGE_URL, HUB_URL, llms_text
    if site not in SITES:
        raise ValueError(f'unknown site {site!r}; expected one of {", ".join(SITES)}')
    if not design_only:
        _prefetch_star_counts(books, site)
    workspace.mkdir(parents=True,exist_ok=True)
    html=stage_theme(workspace)
    footer=resource('footer.html')
    if design_only:
        html.pop('include-after-body')
        (workspace/'index.qmd').write_text(design_page(),encoding='utf-8')
        navigation=[{'text':'Design','href':'index.qmd'}]
    elif site == 'library':
        (workspace/'index.qmd').write_text(
            library_page(books).replace('{{forge}}', FORGE_SITE_URL),encoding='utf-8')
        # The common top bar (DF-DEC-009): the brand opens the library, the family is in Forges.
        navigation=[{'text':'Get started','icon':'rocket-takeoff',
                     'href':f'{FORGE_SITE_URL}{GET_STARTED}.html'},
                    project_menu(HUB_URL), site_chrome.family_menu(),
                    hub_source_item()]
    else:
        (workspace/'index.qmd').write_text(
            resource('forge-index.qmd').replace('{{library}}', SITE_URL),encoding='utf-8')
        for name in PAGES:
            (workspace/(name+'.qmd')).write_text(
                resource(name+'.qmd').replace('{{library}}', SITE_URL),encoding='utf-8')
        (workspace/'design.qmd').write_text(design_page(),encoding='utf-8')
        (workspace/'examples.qmd').write_text(_examples_page(books),encoding='utf-8')
        navigation=[{'text':'Get started','icon':'rocket-takeoff','href':GET_STARTED+'.qmd'},
                    {'text':'Guides','icon':'book',
                     'menu':[{'href':name+'.qmd'} for name in PAGES if name != GET_STARTED]},
                    {'text':'Design','href':'design.qmd'},
                    {'text':'Examples','href':'examples.qmd'},
                    {'text':'Library','href':SITE_URL}, project_menu(FORGE_URL),
                    site_chrome.family_menu(), hub_source_item(FORGE_URL)]
        footer=(footer.replace('{{source}}', FORGE_URL)
                .replace('{{source-label}}', 'Source and contribution guide')
                .replace('{{lead}}', 'HandbookForge — the open toolkit behind the Handbook Hub library.')
                .replace('{{llms}}', 'llms.txt'))
    footer=(footer.replace('{{source}}', HUB_URL).replace('{{source-label}}', 'Source and listing requests')
            .replace('{{lead}}', 'Handbook Hub — an independent publisher of open handbooks.')
            .replace('{{llms}}', 'llms.txt'))
    forge_site = site == 'forge' and not design_only
    footer = footer.replace('{{family}}', site_chrome.family_footer(FORGE_SITE_URL if forge_site else SITE_URL))
    if not design_only:
        (workspace/'404.qmd').write_text(resource('404.qmd'), encoding='utf-8')
    if site == 'library' or design_only:
        (workspace/'llms.txt').write_text(llms_text(books),encoding='utf-8')
    else:
        (workspace/'llms.txt').write_text(forge_llms_text(),encoding='utf-8')
    (workspace/'og-image.png').write_bytes(
        files('handbookforge').joinpath('render_data/portal/og-image.png').read_bytes())
    forge = site == 'forge' and not design_only
    website={'title':'HandbookForge' if forge else 'Handbook Hub',
             'description':FORGE_DESCRIPTION if forge else SITE_DESCRIPTION,
             'site-url':FORGE_SITE_URL if forge else SITE_URL,
             'favicon':f'{RENDER_DIRECTORY}/html/favicon.svg','open-graph':True,
             'image':'og-image.png','image-alt':FORGE_IMAGE_ALT if forge else IMAGE_ALT,
             'twitter-card':{'card-style':'summary_large_image'},
             'navbar':{'right':navigation,'pinned':True,'toggle-position':'right'},
             'search':{'type':'overlay','limit':50,'collapse-after':0,'show-item-context':'parent','keyboard-shortcut':[]},
             'page-footer':{'center':footer}}
    resources=['llms.txt','fonts/**',f'{RENDER_DIRECTORY}/fonts/**']
    config={'project':{'type':'website','output-dir':'_site','resources':resources},
            'website':website,'format':{'html':html},'execute':{'enabled':False}}
    (workspace/'_quarto.yml').write_text(yaml.safe_dump(config,sort_keys=True,allow_unicode=True),encoding='utf-8')


def forge_llms_text() -> str:
    """HandbookForge's own ``llms.txt``: its guides, then the library and the source."""
    from .portal import FORGE_URL
    titles = dict(GUIDE_ORDER)
    guides = [Link(titles.get(name, name), f'{FORGE_SITE_URL}{name}.html') for name in PAGES]
    guides.append(Link('Design contract', f'{FORGE_SITE_URL}design.html'))
    guides.append(Link('Examples', f'{FORGE_SITE_URL}examples.html'))
    return llms_txt('HandbookForge', FORGE_DESCRIPTION,
                    [('Guides', guides),
                     ('Optional', [Link('Handbook Hub library', SITE_URL), Link('Source', FORGE_URL)])])


def _run(command: list[str], workspace: Path, environment: dict[str,str]) -> str:
    try:
        result=subprocess.run(command,cwd=workspace,env=environment,capture_output=True,text=True,timeout=300)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError(f'cannot run Quarto portal renderer: {exc}') from exc
    if result.returncode:
        raise ValueError('Quarto portal render failed: '+(result.stderr or result.stdout)[-3000:])
    return result.stdout.strip()


def build_quarto_portal(catalog: Path | None, output: Path, *, design_only: bool=False,
                        site: str='library', registry: Path | None=None) -> Path:
    books=[] if catalog is None else read_catalog(catalog)
    if registry is not None:
        from .companions import attach_companions
        document=json.loads(Path(catalog).read_text(encoding='utf-8')) if catalog is not None else None
        attach_companions(books, Path(registry), document)
    output=Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.portal-',dir=output.parent))
    try:
        environment=dict(os.environ,SOURCE_DATE_EPOCH='0',TZ='UTC')
        for name in ('GITHUB_TOKEN','GH_TOKEN'):
            environment.pop(name,None)
        if _run(['quarto','--version'],staging,environment)!=QUARTO_VERSION:
            raise ValueError(f'Quarto {QUARTO_VERSION} is required for the Quarto portal')
        stage_site(staging,books,design_only=design_only,site=site)
        _run(['quarto','render','.','--to','html','--no-execute'],staging,environment)
        built=staging/'_site'
        if not (built/'index.html').is_file():
            raise ValueError('Quarto did not produce the portal index')
        omit_sitemap_times(built)
        if not design_only:
            forge = site == 'forge'
            url = FORGE_SITE_URL if forge else SITE_URL
            if not forge:
                write_redirects(built)
            apply_site_chrome(built, site)
            portal_seo.apply_page_metadata(
                built, books=books, site_url=url,
                site_description=FORGE_DESCRIPTION if forge else SITE_DESCRIPTION,
                name='HandbookForge' if forge else 'Handbook Hub', library=not forge)
            portal_seo.write_robots(built, site_url=url)
            portal_seo.add_sitemap_lastmod(
                built, site_url=url,
                repo=portal_seo.repository_root(Path(__file__) if forge else catalog))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        built.rename(output)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return output/'index.html'
