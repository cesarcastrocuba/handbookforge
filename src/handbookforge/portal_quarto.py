"""Build the two Quarto sites in an isolated staging directory.

``library`` is the Handbook Hub portal: the catalog's books, deployed by ``handbooks-hub``. Its old
guide URLs redirect to HandbookForge. ``forge`` is the HandbookForge site: its home, the guide
pages, the design contract and the examples (HF-DEC-002).
"""
from __future__ import annotations

from importlib.resources import files
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
from html import escape
from typing import Any
import yaml

from designforge import sitechrome as site_chrome
from designforge.assets import asset_text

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
    folder=workspace/RENDER_DIRECTORY/'html'
    folder.mkdir(parents=True)
    for name,content in [('design-tokens.css',design.book_theme_css()),('handbook.css',design.book_layout_css()),
                         ('reading.css',design.reading_css()),('favicon.svg',design.favicon_svg()),
                         ('portal.css',design.portal_layout_css())]:
        (folder/name).write_text(content,encoding='utf-8')
    for relative,data in {**design.font_assets(),**design.font_licenses()}.items():
        target=workspace/RENDER_DIRECTORY/'fonts'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    # Preserve the old, public OFL notice URLs as well as the shared book font layout.
    for relative,data in design.font_licenses().items():
        target=workspace/'fonts'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    theme={}
    for scheme in ('light','dark'):
        name=f'handbook-{scheme}.scss'
        (workspace/name).write_text(design.book_scss(scheme),encoding='utf-8')
        theme[scheme]=['cosmo',name]
    return {'theme':theme, 'css':[str(path.relative_to(workspace)) for path in sorted(folder.glob('*.css'))],
            'toc':True, 'respect-user-color-scheme':True,'canonical-url':True,
            'include-in-header':[{'text':asset_text('portal/metadata.html').replace('{{light-canvas}}',design.load_tokens()['color']['canvas']['light']).replace('{{dark-canvas}}',design.load_tokens()['color']['canvas']['dark'])}],
            'include-after-body':[{'text':resource('filter.html').replace('{{script}}',resource('filter.js'))},
                                   {'text':'<script id="handbook-search-palette">'+design.asset_text('html/search-palette.js')+'</script>'},
                                   {'text':'<script id="handbook-theme-transition">'+design.theme_transition_js()+'</script>'},
                                   {'text':'<script id="handbook-page-transition">'+design.page_transition_js()+'</script>'},
                                   {'text':'<script id="handbook-reading-nav">'+design.asset_text('html/reading-nav.js')+'</script>'}]}


def hub_source_item(url: str | None = None) -> dict[str, str]:
    """Navbar link to the site's repository, with the star count baked in at build time."""
    from .portal import HUB_URL
    url = url or HUB_URL
    repository = stars.github_repository(url)
    return stars.source_item(url, repository, stars.star_count(repository))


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
    if kind == 'forge':
        links = [('HandbookForge', 'index.html'), ('Library', SITE_URL),
                 ('Design contract', 'design.html'), site_chrome.PLATFORM_LINK,
                 ('HandbookForge on GitHub', FORGE_URL)]
        brand, base = 'HandbookForge', ''
    else:
        links = [('Library', 'index.html'), ('HandbookForge', FORGE_SITE_URL),
                 site_chrome.PLATFORM_LINK, ('Handbook Hub on GitHub', HUB_URL)]
        brand, base = 'Handbook Hub', FORGE_SITE_URL
    guides = {slug for slug, _title in GUIDE_ORDER} if kind == 'forge' else set()
    for path in sorted(site.glob('*.html')):
        name = path.stem
        html = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in html:
            continue
        if name != 'index' and name not in guides:
            changed = site_chrome.navbar_icons(html)
            if changed != html:
                path.write_text(changed, encoding='utf-8')
            continue
        if 'http-equiv="refresh"' in html:
            continue
        changed = site_chrome.apply_portal_chrome(
            html, current=None if name == 'index' else name, groups=GUIDE_GROUPS,
            order=GUIDE_ORDER, site=links, brand=brand, base=base)
        if changed != html:
            path.write_text(changed, encoding='utf-8')


SAMPLE_URL = 'https://cesarcastrocuba.github.io/handbook-sample-01/'


EXAMPLE_BOOKS = 2  # the Examples page shows a few library books; the library lists them all


def _examples_page(books: list[dict[str, Any]]) -> str:
    """The sample handbook plus the newest EXAMPLE_BOOKS library books, and a link to the rest."""
    from .portal import _repository_url
    others = [book for book in books
              if book.get('reading_url', '').rstrip('/') != SAMPLE_URL.rstrip('/')]
    newest = sorted(others, key=lambda book: (book['latest_release'].get('published_at', ''),
                                              book['title']), reverse=True)
    items = []
    for book in newest[:EXAMPLE_BOOKS]:
        repository = _repository_url(book['latest_release']['url']) or ''
        items.append(
            f'<li class="example-book"><a class="example-title" href="{escape(book["reading_url"])}">'
            f'{escape(book["title"])}</a><span class="example-summary">{escape(book["summary"])}</span>'
            + (f'<a class="example-source" href="{escape(repository)}">Source</a>' if repository else '')
            + '</li>')
    listed = ('<ul class="example-books">' + ''.join(items) + '</ul>') if items else (
        '<p>No handbook is listed in the library yet.</p>')
    if others:
        noun = 'handbook' if len(others) == 1 else 'handbooks'
        listed += (f'<p class="actions"><a class="btn btn-outline-primary" href="{escape(SITE_URL)}#library">'
                   f'See all {len(others)} {noun} in the library</a></p>')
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
        navigation=[{'text':'Library','href':'index.qmd'},
                    {'text':'HandbookForge','href':FORGE_SITE_URL}, platform_item(),
                    hub_source_item()]
    else:
        (workspace/'index.qmd').write_text(
            resource('forge-index.qmd').replace('{{library}}', SITE_URL),encoding='utf-8')
        for name in PAGES:
            (workspace/(name+'.qmd')).write_text(
                resource(name+'.qmd').replace('{{library}}', SITE_URL),encoding='utf-8')
        (workspace/'design.qmd').write_text(design_page(),encoding='utf-8')
        (workspace/'examples.qmd').write_text(_examples_page(books),encoding='utf-8')
        navigation=[{'text':'Guides','menu':[{'href':name+'.qmd'} for name in PAGES]},
                    {'text':'Design','href':'design.qmd'},
                    {'text':'Examples','href':'examples.qmd'},
                    {'text':'Library','href':SITE_URL}, platform_item(),
                    hub_source_item(FORGE_URL)]
        footer=(footer.replace('{{source}}', FORGE_URL)
                .replace('{{source-label}}', 'Source and contribution guide')
                .replace('{{lead}}', 'HandbookForge — the open toolkit behind the Handbook Hub library.')
                .replace('{{llms}}', SITE_URL + 'llms.txt'))
    footer=(footer.replace('{{source}}', HUB_URL).replace('{{source-label}}', 'Source and listing requests')
            .replace('{{lead}}', 'Handbooks Hub — an independent publisher of open handbooks.')
            .replace('{{llms}}', 'llms.txt'))
    if site == 'library' or design_only:
        (workspace/'llms.txt').write_text(llms_text(books),encoding='utf-8')
    (workspace/'og-image.png').write_bytes(
        files('handbookforge').joinpath('render_data/portal/og-image.png').read_bytes())
    forge = site == 'forge' and not design_only
    website={'title':'HandbookForge' if forge else 'Handbook Hub',
             'description':FORGE_DESCRIPTION if forge else SITE_DESCRIPTION,
             'site-url':FORGE_SITE_URL if forge else SITE_URL,
             'favicon':f'{RENDER_DIRECTORY}/html/favicon.svg','open-graph':True,
             'image':'og-image.png','image-alt':FORGE_IMAGE_ALT if forge else IMAGE_ALT,
             'twitter-card':{'card-style':'summary_large_image'},'navbar':{'right':navigation},
             'search':{'type':'overlay','limit':50,'collapse-after':0,'show-item-context':'parent','keyboard-shortcut':[]},
             'page-footer':{'center':footer}}
    resources=['fonts/**',f'{RENDER_DIRECTORY}/fonts/**']
    if not forge:
        resources.insert(0,'llms.txt')
    config={'project':{'type':'website','output-dir':'_site','resources':resources},
            'website':website,'format':{'html':html},'execute':{'enabled':False}}
    (workspace/'_quarto.yml').write_text(yaml.safe_dump(config,sort_keys=True,allow_unicode=True),encoding='utf-8')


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
        attach_companions(books, Path(registry))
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
