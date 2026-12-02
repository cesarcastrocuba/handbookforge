"""Build the opt-in, offline Quarto portal in an isolated staging directory."""
from __future__ import annotations

from importlib.resources import files
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
from typing import Any
import yaml

from . import design, portal_seo, site_chrome, stars
from .artifacts import omit_sitemap_times
from .portal_catalog import read_catalog
from .portal_design import design_page
from .portal_markup import library_page, resource

from .build_types import QUARTO_VERSION
from .render_resources import RENDER_DIRECTORY
PAGES = ('how-it-works','create','agents','publishing','contribute','stack','faq')
GUIDE_GROUPS = (
    ('Get started', (('how-it-works', 'How the platform works'),
                     ('create', 'Create your handbook'),
                     ('agents', 'Work with AI agents'))),
    ('Publish and contribute', (('publishing', 'Publishing and withdrawal'),
                                ('contribute', 'Contribute to a handbook'))),
    ('Reference', (('stack', 'Under the hood'),
                   ('design', 'Design contract'),
                   ('faq', 'Questions and answers'))),
)
GUIDE_ORDER = tuple(item for _, items in GUIDE_GROUPS for item in items)
SITE_URL = 'https://cesarcastrocuba.github.io/handbooks-hub/'
SITE_DESCRIPTION = 'Independent technical handbooks published as verified releases.'
IMAGE_ALT = ('Handbook Hub: independent technical handbooks published as verified releases, '
             'cesarcastrocuba.github.io/handbooks-hub.')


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
            'include-in-header':[{'text':resource('metadata.html').replace('{{light-canvas}}',design.load_tokens()['color']['canvas']['light']).replace('{{dark-canvas}}',design.load_tokens()['color']['canvas']['dark'])}],
            'include-after-body':[{'text':resource('filter.html').replace('{{script}}',resource('filter.js'))},
                                   {'text':'<script id="handbook-search-palette">'+files('handbook_toolkit').joinpath('render_data/html/search-palette.js').read_text(encoding='utf-8')+'</script>'},
                                   {'text':'<script id="handbook-theme-transition">'+design.theme_transition_js()+'</script>'},
                                   {'text':'<script id="handbook-page-transition">'+design.page_transition_js()+'</script>'},
                                   {'text':'<script id="handbook-reading-nav">'+files('handbook_toolkit').joinpath('render_data/html/reading-nav.js').read_text(encoding='utf-8')+'</script>'}]}


def hub_star_item() -> dict[str, str]:
    """Navbar link to star the hub repository, with the count baked in at build time."""
    from .portal import HUB_URL
    repository = stars.github_repository(HUB_URL)
    count = stars.star_count(repository)
    return {'text': stars.navbar_markup(count), 'href': HUB_URL}


def _prefetch_star_counts(books: list[dict[str, Any]]) -> None:
    """Read each distinct repository once, concurrently, before the cards are rendered."""
    from .portal import HUB_URL, _repository_url
    repositories = [stars.github_repository(_repository_url(book['latest_release']['url']))
                    for book in books]
    repositories.append(stars.github_repository(HUB_URL))
    stars.prefetch_counts(repositories)


def apply_site_chrome(site: Path) -> None:
    """Write the phone bars and the guide rail into the rendered pages (change 0130).

    Guide pages get the rail beside the content; the library home gets the same structure as its
    phone drawer only. The design-only preview is left as Quarto renders it.
    """
    from .portal import HUB_URL
    links = [('Library', 'index.html'), ('Design contract', 'design.html'),
             ('Handbook Hub on GitHub', HUB_URL)]
    guides = {slug for slug, _title in GUIDE_ORDER}
    for path in sorted(site.glob('*.html')):
        name = path.stem
        if name != 'index' and name not in guides:
            continue
        html = path.read_text(encoding='utf-8')
        changed = site_chrome.apply_portal_chrome(
            html, current=None if name == 'index' else name, groups=GUIDE_GROUPS,
            order=GUIDE_ORDER, site=links)
        if changed != html:
            path.write_text(changed, encoding='utf-8')


def stage_site(workspace: Path, books: list[dict[str, Any]], *, design_only: bool=False) -> None:
    from .portal import HUB_URL, llms_text
    if not design_only:
        _prefetch_star_counts(books)
    workspace.mkdir(parents=True,exist_ok=True)
    html=stage_theme(workspace)
    if design_only:
        html.pop('include-after-body')
        (workspace/'index.qmd').write_text(design_page(),encoding='utf-8')
        navigation=[{'text':'Design','href':'index.qmd'}]
    else:
        (workspace/'index.qmd').write_text(library_page(books),encoding='utf-8')
        for name in PAGES:
            (workspace/(name+'.qmd')).write_text(resource(name+'.qmd'),encoding='utf-8')
        (workspace/'design.qmd').write_text(design_page(),encoding='utf-8')
        navigation=[{'text':'Library','href':'index.qmd'},
                    {'text':'Guides','menu':[{'href':name+'.qmd'} for name in PAGES]},
                    {'text':'Design','href':'design.qmd'}, hub_star_item()]
    (workspace/'llms.txt').write_text(llms_text(books),encoding='utf-8')
    (workspace/'og-image.png').write_bytes(
        files('handbook_toolkit').joinpath('render_data/portal/og-image.png').read_bytes())
    website={'title':'Handbook Hub','description':SITE_DESCRIPTION,
             'site-url':SITE_URL,'favicon':f'{RENDER_DIRECTORY}/html/favicon.svg','open-graph':True,
             'image':'og-image.png','image-alt':IMAGE_ALT,
             'twitter-card':{'card-style':'summary_large_image'},'navbar':{'right':navigation,'tools':[{'icon':'github','text':'Handbook Hub on GitHub','href':HUB_URL,'aria-label':'Handbook Hub source code on GitHub'}]},
             'search':{'type':'overlay','limit':50,'collapse-after':0,'show-item-context':'parent','keyboard-shortcut':[]},
             'page-footer':{'center':resource('footer.html')}}
    config={'project':{'type':'website','output-dir':'_site','resources':['llms.txt','fonts/**',f'{RENDER_DIRECTORY}/fonts/**']},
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


def build_quarto_portal(catalog: Path | None, output: Path, *, design_only: bool=False) -> Path:
    books=[] if catalog is None else read_catalog(catalog)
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
        stage_site(staging,books,design_only=design_only)
        _run(['quarto','render','.','--to','html','--no-execute'],staging,environment)
        site=staging/'_site'
        if not (site/'index.html').is_file():
            raise ValueError('Quarto did not produce the portal index')
        omit_sitemap_times(site)
        if not design_only:
            apply_site_chrome(site)
            portal_seo.apply_page_metadata(
                site, books=books, site_url=SITE_URL, site_description=SITE_DESCRIPTION)
            portal_seo.write_robots(site, site_url=SITE_URL)
            portal_seo.add_sitemap_lastmod(
                site, site_url=SITE_URL, repo=portal_seo.repository_root(catalog))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        site.rename(output)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return output/'index.html'
