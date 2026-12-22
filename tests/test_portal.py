"""Portal contracts checked through parsed structure and real, deterministic Quarto output."""
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree
from unittest.mock import patch

import support
from html_support import Document
from handbookforge import design
from coreforge.site import hidden_site_paths
from handbookforge.catalog import ASSET_FILES
from handbookforge.portal import CATEGORIES, FORGE_SITE_URL, FORMATS, HUB_URL, build_portal
from handbookforge.portal_catalog import read_catalog
from handbookforge import portal_seo
from handbookforge.portal_quarto import SITE_URL, stage_site
from handbookforge.validation import load_packaged_schema


def document_with_assets():
    document=support.catalog_document()
    document['schema_version']='1.1'
    release=document['books'][0]['latest_release']
    base=release['manifest_url'].rsplit('/',1)[0]+'/'
    release['assets']={role:base+name for role,name in ASSET_FILES.items()}
    return document


def document_with_extras():
    document=document_with_assets()
    release=document['books'][0]['latest_release']
    base=release['manifest_url'].rsplit('/',1)[0]+'/'
    release['extras']={
        'archive':base+'book-extras.zip',
        'checksums_url':base+'EXTRAS-SHA256SUMS.txt',
    }
    return document


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.catalog=self.root/'catalog.json'
        self.output=self.root/'site'

    def build(self,document):
        support.write_json(self.catalog,document)
        return Document(build_portal(self.catalog,self.output).read_text()).root

    def test_quarto_portal_loads_the_shared_guarded_motion_layer(self):
        from test_reading_site import motion_violations
        stage_site(self.root / 'staged', [])
        reading = next((self.root / 'staged').rglob('reading.css')).read_text()
        self.assertEqual(reading, design.reading_css())
        self.assertEqual(motion_violations(reading), [])
        import yaml
        config=yaml.safe_load((self.root / 'staged/_quarto.yml').read_text())
        self.assertNotIn('blocking',str(config['format']['html']))

    def test_empty_catalog_has_no_book_or_release_link(self):
        page=self.build({'schema_version':'1.0','books':[]})
        self.assertIn('The first handbook is being prepared',page.text())
        self.assertIn('Planned topics',page.text())
        self.assertFalse(page.find('article'))
        self.assertFalse(any('/releases/' in (n.attrs.get('href') or '') for n in page.find('a')))

    def test_exact_catalog_links_and_accessible_controls(self):
        document=document_with_assets()
        page=self.build(document)
        book=document['books'][0];release=book['latest_release']
        links={n.attrs.get('href') for n in page.find('a')}
        self.assertEqual(len(page.find('article')),1)
        self.assertTrue({book['reading_url'],release['url'],release['manifest_url'],release['checksums_url'],*release['assets'].values()} <= links)
        self.assertEqual(page.find('p',id='results')[0].attrs['aria-live'],'polite')
        group=page.find('div',role='group')[0]
        self.assertEqual(group.attrs['aria-label'],'Filter by topic')
        self.assertEqual(group.find('button')[0].attrs['aria-pressed'],'true')
        self.assertEqual(page.find('label',**{'for':'search'})[0].find('input')[0].attrs['id'],'search')
        self.assertEqual(page.find('p',id='results')[0].text(),'Showing 1 of 1 handbook')

    def test_untrusted_catalog_prose_is_text(self):
        document=support.catalog_document()
        document['books'][0]['title']='<script>alert("x")</script>'
        document['books'][0]['summary']='<img src=x onerror="bad()">'
        page=self.build(document)
        article=page.find('article')[0]
        self.assertFalse(article.find('script'))
        self.assertFalse(article.find('img'))
        self.assertEqual(article.find('h3')[0].text(),document['books'][0]['title'])

    def test_invalid_catalog_never_creates_output(self):
        for change in ('missing-reading','draft','unknown-category','branch-reading','query-reading'):
            with self.subTest(change=change):
                document=support.catalog_document();book=document['books'][0]
                if change=='missing-reading':del book['reading_url']
                elif change=='draft':book['status']='draft'
                elif change=='branch-reading':book['reading_url']='https://github.com/owner/book/tree/main'
                elif change=='query-reading':book['reading_url']='https://example.github.io/book/?edition=latest'
                else:book['categories']=['uncontrolled-topic']
                support.write_json(self.catalog,document)
                for engine in ('legacy','quarto'):
                    with self.assertRaises(ValueError):build_portal(self.catalog,self.output,engine=engine)
                self.assertFalse(self.output.exists())

    def test_existing_output_is_never_overwritten(self):
        self.build({'schema_version':'1.0','books':[]})
        for engine in ('legacy','quarto'):
            with self.assertRaises(FileExistsError):build_portal(self.catalog,self.output,engine=engine)

    def test_write_failure_cleans_private_staging(self):
        support.write_json(self.catalog,{'schema_version':'1.0','books':[]})
        with patch('handbookforge.portal.Path.write_text',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):build_portal(self.catalog,self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob('.portal-*')))

    def test_optional_extras_link_and_checksums(self):
        document = document_with_extras()
        page = self.build(document)
        extras = document['books'][0]['latest_release']['extras']
        formats = {n.text(): n.attrs.get('href') for n in page.find('a') if n.attrs.get('class') == 'fmt'}
        self.assertEqual(formats['Extras'], extras['archive'])
        assets = {n.text(): n.attrs.get('href') for n in page.find('div', **{'class': 'assets'})[0].find('a')}
        self.assertEqual(assets['Extras checksums'], extras['checksums_url'])

    def test_no_browse_button(self):
        # "Read handbook" opens the book's own web page; no pictures of its PDF (DesignForge DF-DEC-008).
        page = self.build(document_with_assets())
        self.assertFalse([n for n in page.find('a') if 'fmt-browse' in str(n.attrs.get('class'))])

    def test_only_declared_editions_have_buttons(self):
        document=document_with_assets();del document['books'][0]['latest_release']['assets']['markdown']
        page=self.build(document)
        formats=[n for n in page.find('a') if n.attrs.get('class')=='fmt']
        self.assertEqual({n.text() for n in formats},set(FORMATS.values())-{'Markdown'})
        self.assertEqual({n.attrs['href'] for n in formats},set(document['books'][0]['latest_release']['assets'].values()))
        self.assertNotIn('Extras', {n.text() for n in page.find('a')})

    def with_authors(self, authors, second_authors=None):
        document = document_with_assets()
        document['schema_version'] = '1.2'
        document['books'][0]['authors'] = authors
        if second_authors is not None:
            second = support.copy_document(document['books'][0])
            second['id'] = second['slug'] = 'second-book'
            second['title'] = 'Second Book'
            second['reading_url'] = 'https://example.github.io/second-book/'
            second['authors'] = second_authors
            release = second['latest_release']
            for field in ('url', 'manifest_url', 'checksums_url'):
                release[field] = release[field].replace('example/example-book', 'example/second-book')
            release['assets'] = {role: url.replace('example/example-book', 'example/second-book')
                                 for role, url in release['assets'].items()}
            document['books'].append(second)
        return document

    def test_card_and_cover_show_the_authors_and_the_publisher(self):
        page = self.build(self.with_authors(['Franz César Castro Cuba', 'Second <Author>']))
        article = page.find('article')[0]
        self.assertEqual(article.find('p', **{'class': 'authors'})[0].text(),
                         'By Franz César Castro Cuba and Second <Author>')
        cover = article.find('div', **{'class': 'cover'})[0]
        self.assertEqual(cover.find('span', **{'class': 'cover-author'})[0].text(),
                         'Franz César Castro Cuba and Second <Author>')
        self.assertEqual(cover.find('span', **{'class': 'cover-foot'})[0].text(),
                         'Handbook Hub · v1.0.0')
        self.assertEqual(article.attrs['data-authors'], 'Franz César Castro Cuba | Second <Author>')
        self.assertFalse(article.find('script'))
        self.assertIn('Handbook Hub — an independent publisher of open handbooks', page.text())

    def test_library_tools_appear_from_six_books(self):
        """Author, search and sort are noise with a short list; the topic buttons stay (change 0136)."""
        from handbookforge import portal_markup
        books = self.with_authors(['Zoe Author'], ['Álvaro Author'])['books']
        short = portal_markup.library_page(books)
        self.assertNotIn('id="author"', short)
        self.assertNotIn('id="search"', short)
        self.assertIn('data-filter="all"', short)
        long = portal_markup.library_page(books * 3)
        self.assertIn('id="author"', long)
        self.assertIn('id="search"', long)
        self.assertIn('id="sort"', long)

    def test_author_select_lists_each_distinct_author_once(self):
        document = self.with_authors(['Zoe Author', 'Álvaro Author'], ['Zoe Author'])
        page = self.build(document)
        select = page.find('select', id='author')[0]
        options = [option.text() for option in select.find('option')]
        self.assertEqual(options[0], 'All authors')
        self.assertEqual(sorted(options[1:]), sorted(['Zoe Author', 'Álvaro Author']))
        self.assertEqual(len(options), 3)
        self.assertEqual(select.find('option')[0].attrs['value'], 'all')
        label = page.find('label', **{'for': 'author'})[0]
        self.assertEqual(label.text().split()[0], 'Author')

    def test_a_book_with_a_github_edition_links_it_and_one_without_does_not(self):
        """The GitHub edition (Markdown on the read branch) is a link of the card (change 0161)."""
        document = document_with_assets()
        url = 'https://github.com/example/example-book/blob/read/README.md'
        document['books'][0]['github_edition'] = url
        article = self.build(document).find('article')[0]
        links = [node for node in article.find('a') if node.attrs.get('href') == url]
        self.assertEqual([node.text() for node in links], ['Read on GitHub'])
        from handbookforge import portal_markup
        self.assertNotIn('Read on GitHub', portal_markup.card(document_with_assets()['books'][0]))

    def test_a_catalog_without_authors_keeps_the_card_clean(self):
        page = self.build(document_with_assets())
        article = page.find('article')[0]
        self.assertFalse(article.find('p', **{'class': 'authors'}))
        self.assertFalse(article.find('span', **{'class': 'cover-author'}))
        self.assertEqual(article.attrs['data-authors'], '')

    def test_guides_and_contribution_links_exist(self):
        page=self.build(support.catalog_document())
        for anchor in ('library','how-it-works','create','publishing','contribute','faq'):
            self.assertEqual(len(page.find('section',id=anchor)),1)
        links={n.attrs.get('href') for n in page.find('a')}
        self.assertIn('https://github.com/example/example-book',links)
        self.assertTrue(any('request-listing.yml' in (url or '') for url in links))
        self.assertTrue(any('request-withdrawal.yml' in (url or '') for url in links))
        self.assertTrue(all(not n.attrs.get('src') for n in page.find('script')))

    def test_llms_uses_declared_markdown_else_reading_url(self):
        document=document_with_assets();self.build(document)
        book=document['books'][0]
        self.assertIn(f"- [Example Book]({book['latest_release']['assets']['markdown']}):",(self.output/'llms.txt').read_text())
        shutil.rmtree(self.output);self.build(support.catalog_document())
        self.assertIn(f"- [Example Book]({book['reading_url']}):",(self.output/'llms.txt').read_text())

    def test_llms_one_safe_line_and_empty_catalog(self):
        document=support.catalog_document();document['books'][0]['title']='A [bracketed]\ntitle'
        self.build(document)
        self.assertIn('- [A (bracketed) title](',(self.output/'llms.txt').read_text())
        shutil.rmtree(self.output);self.build({'schema_version':'1.0','books':[]})
        self.assertIn('No handbook is listed yet.',(self.output/'llms.txt').read_text())

    def test_fonts_and_notices_are_packaged_and_linked(self):
        page=self.build(support.catalog_document());links={n.attrs.get('href') for n in page.find('a')}
        self.assertEqual(len(list((self.output/'fonts').rglob('*.woff2'))),8)
        for relative,data in design.font_licenses().items():
            self.assertEqual((self.output/'fonts'/relative).read_bytes(),data)
            self.assertIn('fonts/'+relative,links)
        self.assertEqual(set(FORMATS),set(ASSET_FILES))
        schema=load_packaged_schema('catalog.schema.json')
        self.assertEqual(CATEGORIES,set(schema['properties']['books']['items']['properties']['categories']['items']['enum']))

    def test_legacy_engine_does_not_overflow_at_phone_widths(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        self.build(document_with_assets())
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 390, 1280):
                    context = browser.new_context(viewport={'width': width, 'height': 900})
                    try:
                        page = context.new_page()
                        page.goto((self.output / 'index.html').as_uri())
                        with self.subTest(width=width):
                            self.assertLessEqual(
                                page.evaluate('document.documentElement.scrollWidth'), width)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_default_generator_remains_legacy_until_weight_parity(self):
        with patch('handbookforge.portal_quarto.build_quarto_portal',side_effect=AssertionError('candidate deployed')):
            self.assertTrue(self.build(support.catalog_document()).find('article'))

    def test_failed_quarto_render_cleans_staging_without_output(self):
        support.write_json(self.catalog,support.catalog_document())
        with patch('handbookforge.portal_quarto._run',side_effect=['1.11.9',ValueError('renderer failed')]):
            with self.assertRaisesRegex(ValueError,'renderer failed'):
                build_portal(self.catalog,self.output,engine='quarto')
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob('.portal-*')))

    def test_staged_configuration_has_shared_theme_and_native_metadata(self):
        import yaml
        site=self.root/'staging'
        support.write_json(self.catalog,document_with_assets())
        stage_site(site,read_catalog(self.catalog))
        config=yaml.safe_load((site/'_quarto.yml').read_text())
        self.assertEqual(config['project']['type'],'website')
        self.assertEqual(config['format']['html']['theme'],{'light':['cosmo','handbook-light.scss'],'dark':['cosmo','handbook-dark.scss']})
        for scheme in ('light','dark'):
            self.assertEqual((site/f'handbook-{scheme}.scss').read_text(),design.book_scss(scheme))
        self.assertTrue(config['format']['html']['canonical-url'])
        variables=dict(line[1:].rstrip(';').split(': ',1) for line in design.book_scss('light').splitlines() if line.startswith('$'))
        self.assertEqual(variables['web-font-path'],'false')
        self.assertTrue(config['website']['open-graph'])
        self.assertEqual((site/'handbook-render/html/handbook.css').read_text(),design.book_layout_css())
        self.assertFalse(config['execute']['enabled'])


@unittest.skipUnless(shutil.which('quarto'),'Quarto is required for portal rendering')
class QuartoPortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name);cls.catalog=cls.root/'catalog.json'
        cls.document=document_with_extras()
        cls.document['books'][0]['title']='<script>bad()</script> Café\n```\nTitle'
        support.write_json(cls.catalog,cls.document)
        cls.site=build_portal(cls.catalog,cls.root/'site',engine='quarto').parent
        cls.forge=build_portal(cls.catalog,cls.root/'forge',engine='quarto',site='forge').parent

    def test_rendered_catalog_is_text_and_links_are_exact(self):
        page=Document((self.site/'index.html').read_text()).root
        article=page.find('article')[0]
        self.assertEqual(article.find('h2')[0].text(),self.document['books'][0]['title'])
        self.assertFalse(article.find('script'))
        links={node.attrs.get('href') for node in article.find('a')}
        self.assertTrue(set(self.document['books'][0]['latest_release']['assets'].values()) <= links)
        extras=self.document['books'][0]['latest_release']['extras']
        self.assertTrue({extras['archive'], extras['checksums_url']} <= links)
        self.assertIn('Extras', article.text())
        self.assertIn('Extras checksums', article.text())
        # Author, search and sort appear from six books; this catalog lists fewer (change 0136).
        self.assertEqual(len(page.find('input',id='search')),0)
        self.assertTrue(page.find('a',id='quarto-skip-link'))
        self.assertTrue(page.find('link',rel='canonical'))
        self.assertIn('Handbook Hub — an independent publisher of open handbooks',page.text())
        self.assertEqual((self.site/'llms.txt').read_bytes(),self._legacy_llms())

    def test_every_local_asset_of_every_page_is_publishable(self):
        for site in (self.site, self.forge):
            with self.subTest(site=site.name):
                self._assert_local_assets_publishable(site)

    def test_library_keeps_old_guide_urls_as_redirects_to_handbookforge(self):
        for name in ('how-it-works','create','agents','publishing','contribute','stack','faq','design'):
            markup=(self.site/f'{name}.html').read_text()
            target=f'{FORGE_SITE_URL}{name}.html'
            self.assertIn(f'http-equiv="refresh" content="0; url={target}"',markup)
            self.assertIn(f'<link rel="canonical" href="{target}">',markup)
            self.assertIn('noindex',markup)
            self.assertTrue((self.forge/f'{name}.html').is_file())
        self.assertFalse((self.site/'examples.html').exists())
        # HandbookForge has its own llms.txt (its guides), not the library's list of handbooks.
        forge_llms=(self.forge/'llms.txt').read_text(encoding='utf-8')
        self.assertTrue(forge_llms.startswith('# HandbookForge'))
        self.assertIn(f'{FORGE_SITE_URL}create.html', forge_llms)

    def _assert_local_assets_publishable(self, site):
        files={path.relative_to(site).as_posix() for path in site.rglob('*') if path.is_file()}
        self.assertEqual(hidden_site_paths(files),[])
        pages=sorted(name for name in files if name.endswith('.html'))
        self.assertIn('design.html',pages)

        css=next(site.rglob('reading.css')).read_text()
        self.assertEqual(css,design.reading_css())
        self.assertIn("@view-transition", css)
        for name in pages:
            markup=(site/name).read_text()
            if 'http-equiv="refresh"' in markup:
                continue

            page=Document(markup).root
            self.assertEqual(len(page.find('script',id='quarto-html-after-body')),1)
            # Only the render-blocking wait for the built bottom bar (change 0130) remains.
            ready=page.find('link',rel='expect')
            self.assertEqual(len(ready), 1 if 'id="handbook-phone-nav"' in markup else 0, name)
            for node in ready:
                self.assertEqual(node.attrs.get('href'), '#handbook-phone-nav')
                self.assertEqual(node.attrs.get('media'), '(prefers-reduced-motion: no-preference)')
            targets=[node.attrs.get('href') for node in page.find('link')]
            targets+=[node.attrs.get('src') for tag in ('script','img') for node in page.find(tag)]
            if name == '404.html':
                # Quarto writes the not-found page's links from the site root, so they work at any
                # missing address; read them back as files of the site.
                roots=('/handbooks-hub/', '/handbookforge/')
                targets=[next((target[len(root):] for root in roots if target.startswith(root)), target)
                         if target else target for target in targets]
            local=[posixpath.normpath(posixpath.join(posixpath.dirname(name),target.split('#')[0].split('?')[0]))
                   for target in targets
                   if target and '://' not in target and not target.startswith(('data:','#','mailto:'))]
            self.assertTrue(any(target.endswith('portal.css') for target in local),name)
            for target in local:
                with self.subTest(page=name,target=target):
                    self.assertIn(target,files)

    def test_theme_toggle_reveals_a_circle_and_keeps_quarto_state(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        instrument = """window.__themeTransitionCalls = 0;
          const original = Document.prototype.startViewTransition;
          if (original) {
            Document.prototype.startViewTransition = function (...args) {
              window.__themeTransitionCalls += 1;
              return original.apply(this, args);
            };
          }"""
        state = """() => ({
          dark: document.body.classList.contains('quarto-dark'),
          checked: document.querySelector('.quarto-color-scheme-toggle').getAttribute('aria-checked'),
          stored: localStorage.getItem('quarto-color-scheme'),
          calls: window.__themeTransitionCalls,
        })"""
        self.assertIn('id="handbook-theme-transition"',
                      (self.site / 'index.html').read_text())
        self.assertIn('id="handbook-page-transition"',
                      (self.site / 'index.html').read_text())
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 1280, 'height': 900},
                                              color_scheme='light')
                page = context.new_page()
                page.add_init_script(instrument)
                page.goto(f'{base}/index.html')
                page.evaluate('document.fonts.ready')
                self.assertFalse(page.evaluate(state)['dark'])
                toggle = page.locator('.quarto-color-scheme-toggle').first
                toggle.click()
                page.wait_for_function('window.__themeTransitionCalls === 1')
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                switched = page.evaluate(state)
                self.assertTrue(switched['dark'])
                self.assertEqual(switched['checked'], 'true')
                page.wait_for_function(
                    '!document.documentElement.classList.contains("handbook-theme-transition")')
                self.assertEqual(page.evaluate(state)['stored'], 'alternate')
                page.reload()
                page.evaluate('document.fonts.ready')
                reloaded = page.evaluate(state)
                self.assertTrue(reloaded['dark'])
                self.assertEqual(reloaded['checked'], 'true')
                self.assertEqual(reloaded['stored'], 'alternate')
                toggle = page.locator('.quarto-color-scheme-toggle').first
                toggle.focus()
                page.keyboard.press('Enter')
                page.wait_for_function('window.__themeTransitionCalls === 1')
                page.wait_for_function('!document.body.classList.contains("quarto-dark")')
                self.assertFalse(page.evaluate(state)['dark'])
                page.wait_for_function(
                    '!document.documentElement.classList.contains("handbook-theme-transition")')
                page.keyboard.press('Space')
                page.wait_for_function('window.__themeTransitionCalls === 2')
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                self.assertTrue(page.evaluate(state)['dark'])
                context.close()

                reduced = browser.new_context(viewport={'width': 1280, 'height': 900},
                                               color_scheme='light', reduced_motion='reduce')
                page = reduced.new_page()
                page.add_init_script(instrument)
                page.goto(f'{base}/index.html')
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                still = page.evaluate(state)
                self.assertEqual(still['calls'], 0)
                self.assertEqual(still['checked'], 'true')
                reduced.close()

                firefox = playwright.firefox.launch()
                try:
                    context = firefox.new_context(viewport={'width': 1280, 'height': 900},
                                                  color_scheme='light')
                    page = context.new_page()
                    page.add_init_script('Document.prototype.startViewTransition = undefined;')
                    page.goto(f'{base}/index.html')
                    page.locator('.quarto-color-scheme-toggle').first.click()
                    self.assertTrue(page.evaluate(state)['dark'])
                    self.assertEqual(page.evaluate('typeof document.startViewTransition'),
                                     'undefined')
                    context.close()
                finally:
                    firefox.close()
            finally:
                browser.close()

    def test_content_only_page_transition_names_the_content(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        instrument = """window.__pageReveal = null;
          window.__pageAnims = [];
          addEventListener('pagereveal', (event) => {
            window.__pageReveal = event.viewTransition ? 'vt' : 'none';
            const seen = {};
            let attempts = 0;
            const capture = () => {
              for (const animation of document.getAnimations({subtree:true})) {
                const pseudo = animation.effect.pseudoElement;
                if (pseudo && pseudo.startsWith('::view-transition-')) seen[pseudo] = {
                  pseudo: pseudo,
                  name: animation.animationName,
                  duration: animation.effect.getTiming().duration,
                };
              }
              window.__pageAnims = Object.values(seen);
              if (++attempts < 20) setTimeout(capture, 10);
            };
            capture();
          });"""
        with support.serve_directory(self.forge) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 1280, 'height': 900},
                                              color_scheme='light')
                page = context.new_page()
                page.add_init_script(instrument)
                page.goto(f'{base}/index.html')
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector("#quarto-document-content"))'
                    '.viewTransitionName'), 'handbook-content')
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector("#quarto-header"))'
                    '.viewTransitionName'), 'none')
                page.locator('a#how-it-works').click()
                page.wait_for_url('**/how-it-works.html')
                page.wait_for_function('window.__pageReveal === "vt"')
                page.wait_for_function('window.__pageAnims.length > 0')
                animations = page.evaluate('window.__pageAnims')
                by_pseudo = {item['pseudo']: item for item in animations}
                self.assertEqual(by_pseudo['::view-transition-old(handbook-content)']['duration'],
                                 150)
                self.assertNotIn('::view-transition-old(root)', by_pseudo)
                self.assertNotIn('::view-transition-new(root)', by_pseudo)
                sidebar = page.locator('#handbook-guide-sidebar')
                self.assertEqual(
                    sidebar.evaluate('e => getComputedStyle(e).viewTransitionName'), 'none')
                left = sidebar.bounding_box()['x']
                page.locator('.handbook-guide-items a[href$="create.html"]').click()
                page.wait_for_url('**/create.html')
                page.wait_for_function('window.__pageReveal === "vt"')
                sidebar = page.locator('#handbook-guide-sidebar')
                self.assertEqual(sidebar.bounding_box()['x'], left)
                self.assertEqual(
                    sidebar.evaluate('e => getComputedStyle(e).viewTransitionName'), 'none')
                context.close()

                reduced = browser.new_context(viewport={'width': 390, 'height': 844},
                                               color_scheme='light', reduced_motion='reduce')
                page = reduced.new_page()
                page.add_init_script(instrument)
                page.goto(f'{base}/index.html')
                page.locator('a#how-it-works').click()
                page.wait_for_url('**/how-it-works.html')
                page.wait_for_function('window.__pageReveal === "none"')
                page.wait_for_timeout(100)
                self.assertEqual(page.evaluate('window.__pageAnims'), [])
                self.assertEqual(
                    page.locator('#handbook-phone-bar').evaluate(
                        'e => getComputedStyle(e).viewTransitionName'), 'none')
                reduced.close()

                firefox = playwright.firefox.launch()
                try:
                    context = firefox.new_context(viewport={'width': 390, 'height': 844})
                    page = context.new_page()
                    page.add_init_script(instrument)
                    page.goto(f'{base}/index.html')
                    page.locator('a#how-it-works').click()
                    page.wait_for_url('**/how-it-works.html')
                    self.assertIn('How the platform works', page.locator('h1').inner_text())
                    self.assertIsNone(page.evaluate('window.__pageReveal'))
                    context.close()
                finally:
                    firefox.close()
            finally:
                browser.close()

    def test_home_guides_are_whole_card_links(self):
        # The guide cards live on the HandbookForge home; the library home has none (0.26.0).
        library = Document((self.site / 'index.html').read_text()).root
        self.assertEqual(library.find('nav', **{'aria-label': 'Platform guides'}), [])
        page = Document((self.forge / 'index.html').read_text()).root
        guides = page.find('nav', **{'aria-label': 'Platform guides'})[0]
        cards = guides.find('a', **{'class': 'site-card'})
        self.assertEqual(len(cards), 8)
        self.assertEqual({card.attrs['href'] for card in cards},
                         {name + '.html' for name in ('how-it-works', 'create', 'agents', 'publishing', 'contribute', 'stack', 'examples', 'faq')})
        for card in cards:
            self.assertEqual(len(card.find('a')), 1)  # the card itself; no nested links
            # The shared DesignForge link card (DF-DEC-005): title, sentence and a foot.
            self.assertTrue(card.find('h3')[0].text())
            self.assertTrue(card.find('p')[0].text())
            self.assertTrue(card.find('span', **{'class': 'site-card-foot'})[0].text())

    def test_browser_scale_targets_focus_and_uniform_scrollable_tables(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width in (1280, 390):
                for scheme in ('light', 'dark'):
                    context = browser.new_context(viewport={'width': width, 'height': 1000},
                                                  color_scheme=scheme, reduced_motion='reduce')
                    try:
                        page = context.new_page()
                        page.goto((self.site / 'index.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        computed = lambda selector, prop: page.locator(selector).first.evaluate(
                            '(e,p)=>getComputedStyle(e)[p]', prop)
                        accent = design.load_tokens()['color']['accent'][scheme].lstrip('#')
                        expected_accent = 'rgb(' + ', '.join(str(int(accent[i:i+2], 16)) for i in (0, 2, 4)) + ')'
                        self.assertEqual(computed('.links a', 'color'), expected_accent)
                        self.assertEqual(computed('body', 'fontSize'), '15px')
                        self.assertEqual(computed('body', 'lineHeight'), '23.25px')
                        # The home title sits in the shared full-width hero (DF-DEC-005).
                        self.assertEqual(computed('h1', 'fontSize'), '64px' if width == 1280 else '41.6px')
                        self.assertEqual(computed('h1', 'fontWeight'), '700')
                        self.assertEqual(computed('.planned', 'fontSize'), '13px')
                        self.assertEqual(computed('.planned', 'marginTop'), '20px')
                        gap = page.evaluate('document.querySelector(".planned").getBoundingClientRect().top - document.querySelector("#book-grid").getBoundingClientRect().bottom')
                        self.assertGreaterEqual(gap, 20)
                        # The hero's actions are the shared DesignForge buttons (DF-DEC-005).
                        self.assertEqual(computed('.site-btn', 'fontSize'), '15.2px')
                        self.assertEqual(computed('.site-btn', 'borderRadius'), '8px')
                        self.assertEqual(computed('.site-btn', 'padding'), '11.2px 20px')
                        self.assertEqual(computed('.fmt', 'fontSize'), '12px')
                        self.assertEqual(computed('.book', 'borderRadius'), '8px')
                        for selector in ('.site-btn', '.btn', '.fmt', '[data-filter]', '#search', '#sort'):
                            for target in page.locator(selector).all():
                                self.assertGreaterEqual(target.bounding_box()['height'], 24)
                        page.goto((self.forge / 'index.html').as_uri())
                        page.locator('nav a.site-card').first.focus()
                        self.assertEqual(computed('nav a.site-card', 'outlineStyle'), 'solid')
                        self.assertEqual(computed('nav a.site-card', 'outlineWidth'), '3px')
                        self.assertEqual(page.locator('link[rel="expect"]').count(), 0)
                        page.goto((self.forge / 'design.html').as_uri())
                        self.assertEqual(computed('h1', 'fontSize'), '56px' if width == 1280 else '35.2px')
                        cells = page.locator('main table').first.locator('tbody td').all()
                        colors = {cell.evaluate('e=>getComputedStyle(e).backgroundColor') for cell in cells}
                        expected = 'rgb(255, 253, 248)' if scheme == 'light' else 'rgb(28, 37, 38)'
                        self.assertEqual(colors, {expected})
                        # At phone width the table itself remains a scroll container.
                        if width == 390:
                            table = page.locator('main table').first
                            dimensions = table.evaluate('e=>({scroll:e.scrollWidth,client:e.clientWidth})')
                            self.assertGreater(dimensions['scroll'], dimensions['client'])
                            table.evaluate('e=>e.scrollLeft=100')
                            self.assertGreater(table.evaluate('e=>e.scrollLeft'), 0)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    finally:
                        context.close()
            browser.close()

    def test_author_filter_and_search_work_in_the_browser(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        document = support.catalog_document()
        document['schema_version'] = '1.2'
        book = document['books'][0]
        book['authors'] = ['Zoe Author']
        second = support.copy_document(book)
        second['id'] = second['slug'] = 'second-book'
        second['title'] = 'Second Book'
        second['reading_url'] = 'https://example.github.io/second-book/'
        second['authors'] = ['Álvaro <Author>']
        release = second['latest_release']
        for field in ('url', 'manifest_url', 'checksums_url'):
            release[field] = release[field].replace('example/example-book', 'example/second-book')
        document['books'].append(second)
        catalog = self.root / 'authors.json'
        support.write_json(catalog, document)
        from unittest import mock
        from handbookforge import portal_markup
        with mock.patch.object(portal_markup, 'TOOLS_MIN_BOOKS', 1):
            site = build_portal(catalog, self.root / 'authors-site', engine='quarto').parent
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page()
                page.goto((site / 'index.html').as_uri())
                visible = lambda: page.locator('.book:not([hidden])').count()
                self.assertEqual(visible(), 2)
                self.assertEqual(page.locator('#results').inner_text(), 'Showing 2 of 2 handbooks')
                page.select_option('#author', 'Álvaro <Author>')
                self.assertEqual(visible(), 1)
                self.assertEqual(page.locator('#results').inner_text(), 'Showing 1 of 2 handbooks')
                page.select_option('#author', 'all')
                self.assertEqual(visible(), 2)
                page.fill('#search', 'Álvaro')
                self.assertEqual(visible(), 1)
                page.fill('#search', 'zoe')
                self.assertEqual(visible(), 1)
            finally:
                browser.close()

    def _legacy_llms(self):
        return (build_portal(self.catalog,self.root/'legacy').parent/'llms.txt').read_bytes()

    def test_cover_opens_the_reading_site_and_source_links_the_repository(self):
        book=self.document['books'][0]
        page=Document((self.site/'index.html').read_text()).root
        article=page.find('article')[0]
        cover=article.find('a',**{'class':'cover-link'})[0]
        self.assertEqual(cover.attrs['href'],book['reading_url'])
        # A pointer shortcut only: the title link stays the single tab stop to the book.
        self.assertEqual(cover.attrs['tabindex'],'-1')
        self.assertEqual(cover.attrs['aria-hidden'],'true')
        self.assertTrue(cover.find('div',**{'class':'cover'}))
        # One repository link: Source and the star count, never a second link to the same place.
        source=article.find('a',**{'class':'source'})[0]
        repository=book['latest_release']['url'].split('/releases/')[0]
        self.assertEqual(source.attrs['href'],repository)
        self.assertEqual([a for a in article.find('a') if a.attrs.get('href')==repository],[source])
        # Built without HANDBOOK_STARS=fetch: no number, never a failure.
        self.assertEqual(source.attrs['aria-label'],'Source and issues on GitHub')
        self.assertFalse(source.find('span',**{'class':'star-count'}))
        read=[a for a in article.find('a') if 'read' in a.attrs.get('class','').split()]
        self.assertEqual([a.attrs['href'] for a in read],[book['reading_url']])
        # Change 0142: the title is the link to the book, with no separate Read button; the
        # download row starts with an icon, and the repository link sits beside Release details.
        self.assertEqual(article.find('h2')[0].find('a')[0].attrs['href'],book['reading_url'])
        self.assertFalse([a for a in article.find('a') if 'btn' in a.attrs.get('class','').split()])
        label=article.find('span',**{'class':'formats-label'})[0]
        self.assertTrue(label.find('svg'))
        self.assertEqual(label.text().strip(),'')
        self.assertEqual(article.find('div',**{'class':'formats'})[0].attrs['aria-label'],'Download')
        foot=article.find('div',**{'class':'card-foot'})[0]
        self.assertTrue(foot.find('a',**{'class':'source'}))
        self.assertTrue(foot.find('details',**{'class':'release'}))
        # Compact card (change 0139): no topic tags, one byline with the version, the release
        # evidence and the licence note behind one disclosure.
        self.assertFalse(article.find('span',**{'class':'tag'}))
        self.assertIn('v'+book['latest_release']['version'],article.find('p',**{'class':'byline'})[0].text())
        release=article.find('details',**{'class':'release'})[0]
        self.assertEqual(release.find('summary')[0].text().strip(),'Release details')
        self.assertEqual({a.attrs['href'] for a in release.find('a')}>={book['latest_release']['url'],book['latest_release']['manifest_url'],book['latest_release']['checksums_url']},True)
        self.assertIn('Licence declared in the',release.text())
        navbar=[node for node in page.find('a',**{'class':'nav-link'}) if 'Source' in node.text()]
        self.assertEqual([node.attrs['href'] for node in navbar],['https://github.com/cesarcastrocuba/handbooks-hub'])
        for path in self.site.rglob('*.html'):
            self.assertNotIn('api.github.com',path.read_text(),path.name)

    def test_navbar_github_icon_is_visible_on_a_phone_and_matches_the_books(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    for width in (390, 1280):
                        context = browser.new_context(
                            viewport={'width': width, 'height': 900},
                            reduced_motion='reduce', color_scheme=scheme)
                        try:
                            page = context.new_page()
                            page.goto((self.site / 'index.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            # One repository link: the navbar's Source link with the GitHub icon
                            # replaced the separate icon and star links (change 0136).
                            icon = page.locator(
                                f'#quarto-header .navbar-nav a.nav-link[href="{HUB_URL}"]')
                            with self.subTest(scheme=scheme, width=width):
                                self.assertEqual(icon.count(), 1)
                                self.assertEqual(
                                    page.locator(f'#quarto-header a[href="{HUB_URL}"]').count(), 1)
                                if width == 390:
                                    # The phone bar replaces the Quarto header (change 0130); the
                                    # hub link moves to the drawer, as in the books (finding A4).
                                    self.assertFalse(icon.is_visible())
                                    page.locator('.handbook-guide-menu').click()
                                    hub = page.locator(
                                        f'#handbook-guide-sidebar .handbook-site-links a[href="{HUB_URL}"]')
                                    self.assertTrue(hub.is_visible())
                                    self.assertGreaterEqual(hub.bounding_box()['height'], 44)
                                    continue
                                self.assertTrue(icon.is_visible())
                                self.assertEqual(icon.locator('i.bi-github').count(), 1)
                                box = icon.bounding_box()
                                self.assertGreaterEqual(box['width'], 44)
                                self.assertGreaterEqual(box['height'], 44)
                                self.assertIn('on GitHub', icon.inner_text() + icon.text_content())
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_navbar_star_is_a_44_pixel_target_without_overflow_or_shift(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        repository = 'cesarcastrocuba/handbooks-hub'
        with patch.dict('os.environ', {'HANDBOOK_STAR_COUNTS': json.dumps({repository: 1234})}):
            counted = build_portal(self.catalog, self.root / 'counted-site', engine='quarto').parent
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                heights = {}
                for site in (self.site, counted):
                    for width in (320, 390, 992, 1000, 1280):
                        context = browser.new_context(viewport={'width': width, 'height': 1000},
                                                      reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto((site / 'index.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            if width <= 768:
                                # Phones get the built phone bar instead of the Quarto navbar.
                                self.assertFalse(page.locator('#quarto-header').is_visible())
                                self.assertTrue(page.locator('#handbook-phone-bar').is_visible())
                                continue
                            if width < 992:
                                page.locator('.navbar-toggler').click()
                            star = page.locator('#quarto-header .navbar a.nav-link:has(.source-link)')
                            self.assertEqual(star.count(), 1)
                            box = star.bounding_box()
                            navbar = page.locator('#quarto-header .navbar').bounding_box()['height']
                            with self.subTest(site=site.name, width=width):
                                self.assertGreaterEqual(box['width'], 44)
                                self.assertGreaterEqual(box['height'], 44)
                                # The base 65d9921 portal navbar is 56 px on the expanded bar;
                                # a drift here is a layout regression, not a style choice.
                                if width >= 992:
                                    self.assertAlmostEqual(navbar, 56, delta=0.5)
                                self.assertLessEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                            # The count only widens the label: the navbar keeps its height.
                            heights[(site.name, width)] = navbar
                        finally:
                            context.close()
                for width in (992, 1000, 1280):
                    self.assertAlmostEqual(heights[(self.site.name, width)],
                                           heights[('counted-site', width)], delta=0.5)
            finally:
                browser.close()

    def test_guide_pages_show_actions_steps_and_features(self):
        expected={'how-it-works':('edition-fan','automation-split','owner-strip','pipeline','transit'),
                  'create':('pipeline','transit','repo-tree'),
                  'agents':('feature-grid','pipeline','transit','repo-tree','checklist'),
                  'stack':('journey','stack-groups','trust-grid','docs-links'),
                  'publishing':('pipeline','transit'),'contribute':('pipeline','transit')}
        arities={3:'three',4:'four',5:'five',6:'six',7:'seven'}
        for name,classes in expected.items():
            with self.subTest(page=name):
                markup=(self.forge/f'{name}.html').read_text()
                page=Document(markup).root
                actions=page.find('p',**{'class':'actions'})
                self.assertTrue(actions)
                for group in actions:
                    self.assertGreaterEqual(len(group.find('a')),1)
                present={css for node in page.walk()
                         for css in (node.attrs.get('class') or '').split()}
                for css in classes:
                    self.assertIn(css,present)
                for pipeline in (node for node in page.walk()
                                 if node.tag=='ol'
                                 and 'pipeline' in (node.attrs.get('class') or '').split()):
                    steps=sum(1 for child in pipeline.children
                              if getattr(child,'tag',None)=='li')
                    with self.subTest(page=name,steps=steps):
                        self.assertIn(f'pipeline--{arities.get(steps, steps)}',
                                      (pipeline.attrs.get('class') or '').split(),
                                      f'{name}: a {steps}-step pipeline has no matching modifier')
                self.assertNotIn('{{icon:',markup)
        create=(self.forge/'create.html').read_text()
        self.assertIn('https://github.com/cesarcastrocuba/handbooks-template',create)

    def test_agents_page_covers_the_toolbox_record_relay_and_first_prompt(self):
        page=Document((self.forge/'agents.html').read_text()).root
        features=page.find('li',**{'class':'feature'})
        self.assertEqual(len(features),6)
        self.assertEqual([feature.find('span',**{'class':'feature-title'})[0].text()
                          for feature in features],
                         ['Git and GitHub','Any editor','The template','Quarto 1.11.9',
                          'Pinned toolkit 0.43.0','An AI coding agent'])
        tags=[tag.text() for tag in page.find('span',**{'class':'tag'})]
        self.assertEqual(len(tags),6)
        self.assertEqual(tags.count('Optional'),1)
        self.assertEqual(tags.count('Required'),4)
        self.assertIn('Local build',tags)

        tree=page.find('pre',**{'class':'tree-files'})[0].text()
        positions=[tree.index(name) for name in ('proposal.md','spec.md','tasks.md','evidence.md')]
        self.assertEqual(positions,sorted(positions))
        self.assertEqual([note.find('b')[0].text() for note in page.find('ol',**{'class':'tree-notes'})[0].find('li')],
                         ['Proposal','Spec','Tasks','Evidence'])
        self.assertIn('needs no record',page.text())

        pipeline=next(node for node in page.walk() if node.tag=='ol'
                      and 'pipeline' in (node.attrs.get('class') or '').split())
        self.assertEqual([station.find('span',**{'class':'step-title'})[0].text()
                          for station in pipeline.find('li')],
                         ['Implementer','Reviewer','Approve','Merge and release'])
        self.assertIn('Nobody reviews or merges their own work',page.text())
        self.assertIn('AGENTS.md is the single tool-neutral instruction file',page.text())
        links={node.attrs.get('href') for node in page.find('a')}
        self.assertIn('https://github.com/cesarcastrocuba/handbookforge/blob/main/AGENTS.md',links)
        self.assertIn('https://github.com/cesarcastrocuba/handbookforge/blob/main/docs/adapter-contract.md',links)
        self.assertIn('https://github.com/cesarcastrocuba/handbookforge/blob/main/template/book/AGENTS.md',links)
        self.assertIn('for example Claude Code, Codex or OpenCode',page.text())

        prompt_node=page.find('pre',**{'aria-label':'Copyable prompt for a first agent session'})[0]
        self.assertEqual(prompt_node.attrs.get('class'),'prompt-code')
        self.assertEqual(prompt_node.attrs.get('tabindex'),'0')
        self.assertEqual(prompt_node.attrs.get('role'),'region')
        prompt=prompt_node.text()
        self.assertIn('Read AGENTS.md',prompt)
        self.assertIn('one chapter',prompt)
        self.assertIn('make check',prompt)
        self.assertIn('Do not change other chapters',prompt)

        checklist=page.find('ul',**{'class':'checklist'})[0]
        self.assertEqual(len(checklist.find('li')),4)
        for item in checklist.find('li'):
            self.assertEqual(len(item.find('span',**{'class':'check-box'})),1)
            self.assertEqual(len(item.find('span')),2)

        self.assertIn('agents.html',(self.forge/'create.html').read_text())
        home=Document((self.site/'index.html').read_text()).root
        self.assertIn(FORGE_SITE_URL+'agents.html',{node.attrs.get('href') for node in home.find('a')})
        self.assertTrue(any((node.attrs.get('href') or '').endswith('agents.html')
                            for node in page.find('a')))
        self.assertNotIn('{{icon:',(self.forge/'agents.html').read_text())

    def test_agents_prompt_is_a_readable_code_block_and_focusable(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')

        def parse(value):
            body = value[value.index('(') + 1:value.index(')')].replace('/', ' ').replace(',', ' ').split()
            if value.startswith('color('):
                channels = [float(part) * 255 for part in body[1:4]]
            else:
                channels = [float(part) for part in body[:3]]
            alpha = float(body[3]) if len(body) > 3 else 1.0
            return tuple(channels) + (alpha,)

        def composite(foreground, background):
            red, green, blue, alpha = foreground
            br, bg, bb, _ = background
            return (red * alpha + br * (1 - alpha), green * alpha + bg * (1 - alpha),
                    blue * alpha + bb * (1 - alpha), 1.0)

        def luminance(rgba):
            values = [part / 255 for part in rgba[:3]]
            values = [part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4
                      for part in values]
            return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]

        def contrast(first, second):
            high, low = sorted((luminance(parse(first)), luminance(parse(second))), reverse=True)
            return (high + 0.05) / (low + 0.05)

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    for width in (390, 1280):
                        context = browser.new_context(viewport={'width': width, 'height': 900},
                                                      color_scheme=scheme, reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto((self.forge / 'agents.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            prompt = page.locator('pre.prompt-code')
                            with self.subTest(width=width, scheme=scheme):
                                self.assertEqual(prompt.count(), 1)
                                style = prompt.evaluate(
                                    'e=>{const s=getComputedStyle(e);return {color:s.color,'
                                    'background:s.backgroundColor,border:s.borderTopWidth,'
                                    'style:s.borderTopStyle,padding:s.padding,overflow:s.overflowX,'
                                    'tabindex:e.tabIndex}}')
                                self.assertGreaterEqual(contrast(style['color'], style['background']), 4.5)
                                self.assertEqual(style['style'], 'solid')
                                self.assertGreater(float(style['border'].removesuffix('px')), 0)
                                self.assertNotEqual(style['padding'], '0px')
                                self.assertEqual(style['overflow'], 'auto')
                                self.assertEqual(style['tabindex'], 0)
                                prompt.focus()
                                self.assertEqual(
                                    prompt.evaluate('e=>getComputedStyle(e).outlineStyle'), 'solid')
                                self.assertEqual(
                                    prompt.evaluate('e=>getComputedStyle(e).outlineWidth'), '3px')
                                box = prompt.evaluate(
                                    'e=>({scroll:e.scrollWidth, client:e.clientWidth})')
                                if width == 390:
                                    self.assertGreater(box['scroll'], box['client'])
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_guide_visuals_reflow_without_overflow_and_keep_timelines_vertical_on_phones(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        pages = ('index', 'how-it-works', 'create', 'agents', 'publishing', 'contribute', 'stack')
        titles = {
            'how-it-works': [['Write', 'Check', 'Release', 'Review', 'List']],
            'create': [['Use the template', 'Initialize', 'Write', 'Release', 'Request listing']],
            'agents': [['Implementer', 'Reviewer', 'Approve', 'Merge and release']],
            'publishing': [['Release', 'Request', 'Verify', 'Review', 'Merge'],
                           ['Request', 'Remove the entry', 'Move forward', 'Approve']],
            'contribute': [['Find the page', 'Tell or propose', 'Checks and review', 'Next release']],
        }
        tokens = design.load_tokens()

        def rgb(value):
            value = value.lstrip('#')
            return 'rgb(' + ', '.join(str(int(value[index:index + 2], 16)) for index in (0, 2, 4)) + ')'

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    role_colors = {
                        'role-author': rgb(tokens['callout']['note']['accent'][scheme]),
                        'role-automatic': rgb(tokens['callout']['tip']['accent'][scheme]),
                        'role-reviewer': rgb(tokens['callout']['warning']['accent'][scheme]),
                        'role-owner': rgb(tokens['color']['accent'][scheme]),
                        'role-neutral': rgb(tokens['color']['muted'][scheme]),
                    }
                    for width in (360, 390, 768, 1280):
                        context = browser.new_context(viewport={'width': width, 'height': 900},
                                                      color_scheme=scheme, reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            for name in pages:
                                page.goto((self.forge / f'{name}.html').as_uri())
                                page.evaluate('document.fonts.ready')
                                with self.subTest(page=name, width=width, scheme=scheme):
                                    self.assertEqual(
                                        page.evaluate('document.documentElement.scrollWidth'), width)
                                    self.assertEqual(
                                        page.evaluate('getComputedStyle(document.body).backgroundColor'),
                                        rgb(tokens['color']['canvas'][scheme]))
                                    timelines = page.locator('.pipeline').all()
                                    if name in titles:
                                        self.assertEqual(len(timelines), len(titles[name]))
                                    for index, timeline in enumerate(timelines):
                                        stations = timeline.locator(':scope > li').all()
                                        self.assertEqual(
                                            [station.locator('.step-title').inner_text() for station in stations],
                                            titles[name][index])
                                        if width > 600:
                                            continue
                                        columns = timeline.evaluate(
                                            'e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')
                                        self.assertEqual(columns, 1)
                                        boxes = [station.bounding_box() for station in stations]
                                        for current, following in zip(boxes, boxes[1:]):
                                            self.assertLessEqual(current['y'] + current['height'],
                                                                 following['y'] + 1)
                                        for station in stations:
                                            dot = station.locator('.stop-dot').bounding_box()
                                            icon = station.locator('.stop-dot .icon').bounding_box()
                                            self.assertLessEqual(dot['width'], 40)
                                            self.assertLessEqual(dot['height'], 40)
                                            self.assertLessEqual(icon['width'], 18)
                                            self.assertLessEqual(icon['height'], 18)
                                            for css in ('.step-title', '.step-text', '.step-meta'):
                                                text = station.locator(css)
                                                self.assertLessEqual(
                                                    text.evaluate('e=>e.scrollWidth'),
                                                    text.evaluate('e=>e.clientWidth') + 1)
                                        role = station.get_attribute('class')
                                        expected = next(color for name_, color in role_colors.items()
                                                        if name_ in role.split())
                                        self.assertEqual(
                                            station.locator('.step-meta').evaluate(
                                                'e=>getComputedStyle(e).color'), expected)
                                    if name == 'how-it-works':
                                        if width > 600:
                                            self.assertLess(
                                                page.locator('.split-you').bounding_box()['height'],
                                                page.locator('.split-auto').bounding_box()['height'])
                                        else:
                                            for zone in page.locator('.owner-zone').all():
                                                self.assertGreater(
                                                    zone.evaluate(
                                                        'e=>parseFloat(getComputedStyle(e).borderTopWidth)'),
                                                    0)
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_home_paths_lead_to_library_create_and_help(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        tokens = design.load_tokens()

        def rgb(value):
            value = value.lstrip('#')
            return 'rgb(' + ', '.join(str(int(value[index:index + 2], 16)) for index in (0, 2, 4)) + ')'

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    for width in (360, 390, 768, 1280):
                        context = browser.new_context(viewport={'width': width, 'height': 900},
                                                      color_scheme=scheme, reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto((self.site / 'index.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            with self.subTest(width=width, scheme=scheme):
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                                self.assertEqual(
                                    page.evaluate('getComputedStyle(document.body).backgroundColor'),
                                    rgb(tokens['color']['canvas'][scheme]))
                                # The library is only the library (0.26.0): no path doors, platform
                                # features or guide cards; one sentence links HandbookForge.
                                self.assertEqual(page.locator('nav.paths').count(), 0)
                                self.assertEqual(page.locator('.feature-band').count(), 0)
                                self.assertEqual(page.locator('nav.guide-grid').count(), 0)
                                forge = page.locator('.home-forge a')
                                self.assertEqual(forge.get_attribute('href'), FORGE_SITE_URL)
                                shelf = page.locator('.hero-shelf')
                                self.assertEqual(shelf.get_attribute('aria-hidden'), 'true')
                                self.assertEqual(shelf.is_visible(), width > 860)
                                self.assertEqual(page.locator('main h1').count(), 1)
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_portal_version_claims_match_the_template_pin_and_version(self):
        import yaml
        template = support.REPO_ROOT / 'template/book'
        toolkit = yaml.safe_load((template / 'book.yaml').read_text(encoding='utf-8'))['toolkit']
        match = re.search(r'^# Book template (\d+\.\d+\.\d+)$',
                          (template / 'README.md').read_text(encoding='utf-8'), re.MULTILINE)
        self.assertIsNotNone(match)
        template_version = match.group(1)

        agents = Document((self.forge / 'agents.html').read_text()).root
        card = next(feature for feature in agents.find('li', **{'class': 'feature'})
                    if feature.find('span', **{'class': 'feature-title'})[0].text().startswith('Pinned toolkit '))
        self.assertEqual(card.find('span', **{'class': 'feature-title'})[0].text(),
                         f'Pinned toolkit {toolkit}')
        self.assertIn(f'<code>{toolkit}</code>', (self.forge / 'agents.html').read_text())

        stack = Document((self.forge / 'stack.html').read_text()).root
        row = next(item for item in stack.find('li', **{'class': 'stack-tool'})
                   if item.find('b')[0].text() == 'Template')
        self.assertEqual(row.find('span', **{'class': 'stack-version'})[0].text(), template_version)

    def test_search_palette_groups_highlights_and_traps_focus(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')

        def parse(value):
            body = value[value.index('(') + 1:value.index(')')].replace('/', ' ').replace(',', ' ').split()
            if value.startswith('color('):
                channels = [float(part) * 255 for part in body[1:4]]
            else:
                channels = [float(part) for part in body[:3]]
            alpha = float(body[3]) if len(body) > 3 else 1.0
            return tuple(channels) + (alpha,)

        def composite(foreground, background):
            red, green, blue, alpha = foreground
            br, bg, bb, _ = background
            return (red * alpha + br * (1 - alpha), green * alpha + bg * (1 - alpha),
                    blue * alpha + bb * (1 - alpha), 1.0)

        def luminance(rgba):
            values = [part / 255 for part in rgba[:3]]
            values = [part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4
                      for part in values]
            return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]

        def contrast(first, second):
            high, low = sorted((luminance(parse(first)), luminance(parse(second))), reverse=True)
            return (high + 0.05) / (low + 0.05)

        with support.serve(self.forge) as base:
            with sync_playwright() as playwright:
                for engine in ('chromium',):
                    browser = getattr(playwright, engine).launch()
                    try:
                        page = browser.new_page(viewport={'width': 1280, 'height': 900},
                                                color_scheme='light', reduced_motion='reduce')
                        page.goto(base + 'index.html')
                        page.wait_for_timeout(300)
                        page.locator('#quarto-search button').first.focus()
                        page.keyboard.press('Control+k')
                        with self.subTest(engine=engine):
                            self.assertEqual(page.locator('.search-palette:not([hidden])').count(), 1)
                            self.assertEqual(page.evaluate('document.activeElement.className'),
                                             'search-palette-input')
                            page.locator('.search-palette-input').fill('format')
                            page.wait_for_selector('.search-palette-result')
                            groups = page.locator('.search-palette-group').all_inner_texts()
                            self.assertTrue(any('SECTIONS' in group for group in groups), groups)
                            self.assertTrue(any('PAGES' in group for group in groups), groups)
                            results = page.locator('.search-palette-result')
                            self.assertGreaterEqual(results.count(), 2)
                            for index in range(results.count()):
                                result = results.nth(index)
                                self.assertTrue(result.locator('.search-palette-title').inner_text())
                                self.assertTrue(result.locator('.search-palette-where').inner_text())
                                self.assertTrue(result.locator('.search-palette-excerpt').inner_text())
                            self.assertGreater(page.locator('.search-palette-mark').count(), 0)
                            self.assertIn('results', page.locator('.search-palette-total').inner_text())
                            ids = [results.nth(index).get_attribute('id')
                                   for index in range(results.count())]
                            active_for = lambda: page.locator('.search-palette-input').get_attribute('aria-activedescendant')
                            page.keyboard.press('ArrowDown')
                            self.assertEqual(active_for(), ids[1])
                            page.keyboard.press('ArrowUp')
                            self.assertEqual(active_for(), ids[0])
                            page.keyboard.press('Tab')
                            self.assertEqual(page.evaluate('document.activeElement.className'),
                                             'search-palette-close')
                            page.keyboard.press('Shift+Tab')
                            self.assertEqual(page.evaluate('document.activeElement.className'),
                                             'search-palette-input')
                            page.keyboard.press('Home')
                            self.assertEqual(page.evaluate('document.activeElement.selectionStart'), 0)
                            self.assertEqual(active_for(), ids[0])
                            page.keyboard.press('End')
                            self.assertEqual(page.evaluate('document.activeElement.selectionStart'), 6)
                            page.keyboard.press('Escape')
                            self.assertEqual(page.locator('.search-palette[hidden]').count(), 1)
                            self.assertTrue(page.evaluate(
                                "() => document.activeElement.closest('#quarto-search') !== null"))
                            page.keyboard.press('Control+k')
                            page.locator('.search-palette-input').fill('format')
                            page.wait_for_selector('.search-palette-result')
                            page.keyboard.press('Enter')
                            page.wait_for_url(re.compile(r'.*q=format.*'))
                    finally:
                        browser.close()

                for scheme in ('light', 'dark'):
                    browser = playwright.chromium.launch()
                    try:
                        context = browser.new_context(viewport={'width': 390, 'height': 844},
                                                      color_scheme=scheme, reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto(base + 'index.html')
                            page.wait_for_timeout(300)
                            page.keyboard.press('/')
                            dialog = page.locator('.search-palette-dialog').bounding_box()
                            with self.subTest(scheme=scheme):
                                self.assertEqual(page.locator('.search-palette:not([hidden])').count(), 1)
                                self.assertEqual(dialog['x'], 0)
                                self.assertEqual(dialog['width'], 390)
                                self.assertGreaterEqual(dialog['height'], 800)
                                self.assertLess(
                                    page.locator('.search-palette-input').bounding_box()['y'], 100)
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), 390)
                                page.locator('.search-palette-input').fill('verify')
                                page.wait_for_selector('.search-palette-result')
                                self.assertGreater(page.locator('.search-palette-mark').count(), 0)
                                styles = page.locator('.search-palette-result.is-active').evaluate(
                                    'e=>{const s=getComputedStyle(e);const t=getComputedStyle(e.querySelector(".search-palette-title"));'
                                    'const x=getComputedStyle(e.querySelector(".search-palette-excerpt"));'
                                    'return {background:s.backgroundColor,title:t.color,excerpt:x.color}}')
                                self.assertGreaterEqual(contrast(styles['title'], styles['background']), 4.5)
                                self.assertGreaterEqual(contrast(styles['excerpt'], styles['background']), 4.5)
                                mark = page.locator('.search-palette-mark').first.evaluate(
                                    'e=>{const s=getComputedStyle(e);const p=e.closest(".search-palette-result");'
                                    'return {color:s.color,background:s.backgroundColor,parent:getComputedStyle(p).backgroundColor}}')
                                mark_background = composite(parse(mark['background']), parse(mark['parent']))
                                self.assertGreaterEqual(contrast(mark['color'], 'rgb(%.6f, %.6f, %.6f)' % mark_background[:3]), 4.5)
                        finally:
                            context.close()
                    finally:
                        browser.close()

    def test_stack_page_is_mobile_first_and_links_the_docs(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        markup = (self.forge / 'stack.html').read_text()
        page = Document(markup).root
        self.assertIn('Under the hood', markup)
        journey = page.find('ol', **{'class': 'journey'})[0]
        self.assertEqual(len(journey.find('li')), 8)
        groups = page.find('div', **{'class': 'stack-groups'})[0].find('article')
        self.assertEqual(len(groups), 5)
        self.assertEqual(
            [group.find('h3')[0].text() for group in groups],
            ['Writing', 'Building', 'Checking', 'Publishing', 'Design'])
        from handbookforge import __version__ as toolkit_version
        toolkit_rows = [row for group in groups for row in group.find('li')
                        if row.find('b') and row.find('b')[0].text() == 'handbookforge']
        self.assertEqual(len(toolkit_rows), 3)
        for row in toolkit_rows:
            self.assertEqual(
                row.find('span', **{'class': 'stack-version'})[0].text(), toolkit_version)
        writing = [node.text() for node in groups[0].find('b')]
        design = [node.text() for node in groups[4].find('b')]
        self.assertIn('Quarto', writing)
        self.assertIn('Pandoc', writing)
        self.assertNotIn('Inter', writing)
        self.assertNotIn('JetBrains Mono', writing)
        self.assertIn('Inter', design)
        self.assertIn('JetBrains Mono', design)
        self.assertNotIn('opens a catalog pull request', markup)
        self.assertIn('a person opens the pull request', markup)
        self.assertIn('Seven verified files, including the manifest and SHA-256 checksums',
                      markup)
        self.assertIn('validates the descriptor, reading order, labels, cross-references '
                      'and local images', markup)
        links = {node.attrs.get('href') for node in page.find('a')}
        for document in ('architecture.md', 'publication-contract.md',
                         'book-upgrade.md', 'template-distribution.md'):
            with self.subTest(document=document):
                self.assertTrue(any(document in (href or '') for href in links))
        self.assertRegex(markup, r'<meta name="description" content="[^"]{20,160}"')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    for width in (320, 390, 768, 1280):
                        context = browser.new_context(
                            viewport={'width': width, 'height': 1000},
                            color_scheme=scheme, reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto((self.forge / 'stack.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            with self.subTest(scheme=scheme, width=width):
                                self.assertLessEqual(
                                    page.evaluate('document.documentElement.scrollWidth'),
                                    width)
                                journey_columns = page.evaluate(
                                    "() => getComputedStyle(document.querySelector('.journey'))"
                                    ".gridTemplateColumns.split(' ').length")
                                stack_columns = page.evaluate(
                                    "() => getComputedStyle(document.querySelector('.stack-groups'))"
                                    ".gridTemplateColumns.split(' ').length")
                                self.assertEqual(journey_columns, 1 if width < 1100 else 8)
                                self.assertEqual(stack_columns, 1 if width < 880 else 3)
                                self.assertEqual(
                                    page.evaluate(
                                        "() => getComputedStyle(document.querySelector('.journey'),"
                                        " '::before').display"),
                                    'none' if width < 1100 else 'block')
                                clipped = page.evaluate(
                                    "() => [...document.querySelectorAll('.journey .step-text')]"
                                    ".filter(text => text.scrollWidth > text.clientWidth + 1).length")
                                self.assertEqual(clipped, 0)
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_guide_pages_share_the_home_width_without_overflow(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        from handbookforge.portal_quarto import PAGES
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (1280, 390, 320):
                    context = browser.new_context(viewport={'width': width, 'height': 1000},
                                                  reduced_motion='reduce')
                    try:
                        page = context.new_page()
                        page.goto((self.forge / 'index.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        home = page.locator('#quarto-content').bounding_box()['width']
                        for name in PAGES:
                            with self.subTest(width=width, page=name):
                                page.goto((self.forge / f'{name}.html').as_uri())
                                page.evaluate('document.fonts.ready')
                                if width == 1280:
                                    self.assertAlmostEqual(
                                        page.locator('#quarto-content').bounding_box()['width'],
                                        home, delta=1)
                                self.assertLessEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_home_and_every_guide_page_share_the_pinned_library_width(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        # The measured library column before change 0094: 947 px at 992 and 1135 px at both
        # desktop widths. Guide pages reserve a rail (change 0123) and are checked by
        # test_guide_pages_share_the_home_width_without_overflow instead.
        expected = {992: 947, 1280: 1135, 1600: 1135}
        narrow=('index',)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            try:
                for width,columns in expected.items():
                    context=browser.new_context(viewport={'width':width,'height':1000},
                                                reduced_motion='reduce')
                    try:
                        page=context.new_page()
                        for name in narrow:
                            with self.subTest(width=width,page=name):
                                page.goto((self.site/f'{name}.html').as_uri())
                                page.evaluate('document.fonts.ready')
                                self.assertAlmostEqual(
                                    page.locator('main').bounding_box()['width'],columns,delta=1)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_faq_answers_keep_the_body_measure_at_every_width(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        # The body font is a web font with font-display:swap; `document.fonts.ready` can settle
        # before it is even requested, and `ch` then comes from a fallback. Load the body font
        # explicitly and derive 68ch from its own '0' advance instead of a machine's fallback.
        resolve=("async()=>{const p=document.createElement('p');p.style.cssText='position:absolute;"
                 "visibility:hidden;width:var(--measure);margin:0;padding:0;border:0';"
                 "document.querySelector('#quarto-document-content').append(p);"
                 "const cs=getComputedStyle(p),family=cs.fontFamily;"
                 "const font=`${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;"
                 "await document.fonts.load(font,'0');await document.fonts.ready;"
                 "const ctx=document.createElement('canvas').getContext('2d');ctx.font=font;"
                 "const w=p.getBoundingClientRect().width;p.remove();"
                 "return {width:w,zero:ctx.measureText('0').width,family,"
                 "loaded:document.fonts.check(font,'0')}}")
        answers=("()=>{document.querySelectorAll('.faq-item').forEach(d=>d.open=true);"
                 "return [...document.querySelectorAll('.faq-grid .faq-item p')]"
                 ".map(p=>p.getBoundingClientRect().width)}")
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            try:
                for width in (600,768,900,991,1280):
                    context=browser.new_context(viewport={'width':width,'height':1000},
                                                reduced_motion='reduce')
                    try:
                        page=context.new_page()
                        page.goto((self.forge/'faq.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        body=page.evaluate(resolve)
                        measure=body['width']
                        measured=page.evaluate(answers)
                        with self.subTest(width=width):
                            self.assertTrue(measured)
                            # The body measure token is 68ch of the packaged body font.
                            self.assertTrue(body['family'].strip('"\'').startswith('Inter'),body['family'])
                            self.assertTrue(body['loaded'])
                            self.assertAlmostEqual(measure,68*body['zero'],delta=1)
                            self.assertGreater(measure,0)
                            self.assertLessEqual(max(measured),measure+0.5)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_design_guide_nav_links_resolve_and_scroll_into_view(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            try:
                for viewport in (390,1280):
                    context=browser.new_context(viewport={'width':viewport,'height':900},
                                                reduced_motion='reduce')
                    try:
                        page=context.new_page()
                        page.goto((self.forge/'design.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        chips=page.locator('.guide-nav a')
                        self.assertEqual(chips.count(),8)
                        targets=[]
                        for chip in chips.all():
                            href=chip.get_attribute('href')
                            self.assertTrue(href.startswith('#'),href)
                            target=href[1:]
                            with self.subTest(width=viewport,anchor=target):
                                self.assertTrue(
                                    page.evaluate('(id)=>!!document.getElementById(id)',target))
                            targets.append(target)
                        page.locator('.guide-nav a').last.click()
                        page.wait_for_function(
                            '(id)=>{const r=document.getElementById(id).getBoundingClientRect();'
                            'return r.top>=-1&&r.top<innerHeight}',arg=targets[-1])
                        self.assertGreater(page.evaluate('scrollY'),0)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_every_design_guide_nav_chip_is_a_44_pixel_target(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            try:
                for width in (320,390,600,768,900,991,1280,1600):
                    context=browser.new_context(viewport={'width':width,'height':1000},
                                                reduced_motion='reduce')
                    try:
                        page=context.new_page()
                        page.goto((self.forge/'design.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        chips=page.locator('.guide-nav a').all()
                        self.assertTrue(chips)
                        for chip in chips:
                            box=chip.bounding_box()
                            with self.subTest(width=width,label=chip.inner_text()):
                                self.assertGreaterEqual(box['width'],44)
                                self.assertGreaterEqual(box['height'],44)
                        self.assertLessEqual(
                            page.evaluate('document.documentElement.scrollWidth'),width)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_home_feature_band_columns(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        # Four shared site-cards never leave an orphan: 1, 2 or 4 across (DF-DEC-005).
        expected = {599: 1, 600: 2, 768: 2, 991: 2, 1280: 4}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width, columns in expected.items():
                    context = browser.new_context(viewport={'width': width, 'height': 1000},
                                                  reduced_motion='reduce')
                    try:
                        page = context.new_page()
                        page.goto((self.forge / 'index.html').as_uri())
                        page.evaluate('document.fonts.ready')
                        with self.subTest(width=width):
                            first_row = page.evaluate(
                                '() => { const items = [...document.querySelector(".home-features").children]'
                                '.map(e => Math.round(e.getBoundingClientRect().top));'
                                'const top = Math.min(...items);'
                                'return items.filter(t => t === top).length }')
                            self.assertEqual(first_row, columns)
                    finally:
                        context.close()
            finally:
                browser.close()

    def test_home_feature_band_guide_thumbnails_and_faq_groups(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        group_titles = ['Reading', 'Writing', 'Publishing', 'AI and formats', 'Licensing']
        questions = ['which-formats-does-a-handbook-have', 'does-the-hub-host-my-manuscript',
                     'what-does-verified-release-mean', 'who-decides-what-is-listed',
                     'what-does-it-cost', 'can-an-ai-tool-read-a-handbook',
                     'under-which-license-are-books-published']
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for scheme in ('light', 'dark'):
                    for width in (360, 390, 768, 1280):
                        context = browser.new_context(
                            viewport={'width': width, 'height': 1000},
                            reduced_motion='reduce', color_scheme=scheme)
                        try:
                            page = context.new_page()
                            page.goto((self.site / 'index.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            with self.subTest(page='index', width=width, scheme=scheme):
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                                self.assertEqual(page.locator('.feature-band').count(), 0)
                                self.assertEqual(page.locator('nav.guide-grid').count(), 0)
                            page.goto((self.forge / 'faq.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            with self.subTest(page='faq', width=width, scheme=scheme):
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                                topics = page.locator('.faq-topic')
                                self.assertEqual(topics.count(), 5)
                                layout = page.evaluate(
                                    "() => { const g = getComputedStyle(document.querySelector('.faq-grid'));"
                                    " const w = getComputedStyle(document.querySelector('.faq-topic-wide'));"
                                    " return { display: g.display,"
                                    " columns: g.gridTemplateColumns.split(' ').length,"
                                    " rowGap: parseFloat(g.rowGap),"
                                    " columnGap: parseFloat(g.columnGap),"
                                    " wideStart: w.gridColumnStart, wideEnd: w.gridColumnEnd }; }")
                                first = topics.nth(0).bounding_box()
                                second = topics.nth(1).bounding_box()
                                if width == 1280:
                                    self.assertEqual(layout['display'], 'grid')
                                    self.assertEqual(layout['columns'], 2)
                                    self.assertEqual(layout['wideStart'], '1')
                                    self.assertEqual(layout['wideEnd'], '-1')
                                    self.assertAlmostEqual(
                                        second['x'] - (first['x'] + first['width']),
                                        layout['columnGap'], delta=1)
                                    third = topics.nth(2).bounding_box()
                                    self.assertAlmostEqual(
                                        third['y'] - (first['y'] + first['height']),
                                        layout['rowGap'], delta=1)
                                else:
                                    self.assertAlmostEqual(
                                        second['y'] - (first['y'] + first['height']),
                                        layout['rowGap'], delta=1)
                                self.assertEqual(
                                    [topics.nth(i).locator('.faq-topic-title').inner_text().strip()
                                     for i in range(5)], group_titles)
                                for index in range(5):
                                    icon = topics.nth(index).locator('.faq-topic-icon .icon').bounding_box()
                                    self.assertLessEqual(icon['width'], 18)
                                    self.assertLessEqual(icon['height'], 18)
                                items = page.locator('details.faq-item')
                                self.assertEqual(items.count(), 7)
                                for index in range(7):
                                    self.assertFalse(items.nth(index).evaluate('e=>e.open'))
                                    self.assertTrue(items.nth(index).locator('summary').inner_text())
                                    self.assertTrue(items.nth(index).locator('p').text_content())
                                    self.assertEqual(page.locator(f'#{questions[index]}').count(), 1)
                                page.locator('details.faq-item').first.locator('summary').click()
                                self.assertTrue(page.locator('details.faq-item').first.evaluate('e=>e.open'))
                                self.assertTrue(page.locator('details.faq-item').first.locator('p').is_visible())
                        finally:
                            context.close()
            finally:
                browser.close()

    def test_faq_search_index_keeps_one_titled_entry_per_question(self):
        rows = json.loads((self.forge / 'search.json').read_text())
        questions = ['Which formats does a handbook have?', 'Does the hub host my manuscript?',
                     'What does verified release mean?', 'Who decides what is listed?',
                     'What does it cost?', 'Can an AI tool read a handbook?',
                     'Under which license are books published?']
        entries = [row for row in rows if row['href'].startswith('faq.html#')]
        self.assertEqual([row['section'] for row in entries], questions)
        for row, question in zip(entries, questions):
            self.assertTrue(row['text'].startswith(question), row['text'])

    def test_buttons_never_touch_and_the_cover_navigates_in_the_browser(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        gaps_script=("()=>{const r=[];document.querySelectorAll('#quarto-document-content p:has(> .btn), .actions, .site-actions')"
                     ".forEach(g=>{const b=[...g.querySelectorAll(':scope > .btn, :scope > .site-btn')].map(e=>e.getBoundingClientRect());"
                     "for(let i=1;i<b.length;i++){r.push(Math.max(b[i].left-b[i-1].right,b[i].top-b[i-1].bottom))}});return r}")
        reading=self.document['books'][0]['reading_url']
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            try:
                for width in (1280,390,320):
                    context=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
                    page=context.new_page()
                    for name in ('index','how-it-works','create','agents','publishing','contribute'):
                        with self.subTest(width=width,page=name):
                            page.goto((self.forge/f'{name}.html').as_uri())
                            gaps=page.evaluate(gaps_script)
                            self.assertTrue(gaps)
                            self.assertGreaterEqual(min(gaps),8)
                            for button in page.locator('#quarto-document-content .btn, #quarto-document-content .site-btn').all():
                                self.assertGreaterEqual(button.bounding_box()['height'],44)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                    context.close()
                context=browser.new_context(viewport={'width':390,'height':900},reduced_motion='reduce')
                page=context.new_page()
                page.route(reading+'**',lambda route: route.fulfill(body='<title>reading</title>',content_type='text/html'))
                page.goto((self.site/'index.html').as_uri())
                page.locator('.cover-link .cover').first.click()
                page.wait_for_url(reading+'**')
                context.close()
            finally:
                browser.close()

    def test_repeat_render_is_byte_identical(self):
        second=build_portal(self.catalog,self.root/'second',engine='quarto').parent
        first={p.relative_to(self.site):p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        repeated={p.relative_to(second):p.read_bytes() for p in second.rglob('*') if p.is_file()}
        self.assertEqual(first.keys(),repeated.keys())
        self.assertEqual([str(name) for name in first if first[name]!=repeated[name]],[])

    def test_empty_candidate_and_standalone_design_are_honest(self):
        from handbookforge.portal_quarto import build_quarto_portal
        catalog=self.root/'empty.json';support.write_json(catalog,{'schema_version':'1.0','books':[]})
        path=build_portal(catalog,self.root/'empty',engine='quarto')
        tree=Document(path.read_text()).root
        self.assertFalse(tree.find('article'))
        self.assertIn('The first handbook is being prepared',tree.text())
        single=build_quarto_portal(None,self.root/'design-only',design_only=True)
        style=Document(single.read_text()).root
        self.assertTrue(style.find('table'))
        self.assertFalse(style.find('article'))
        self.assertEqual({p.name for p in single.parent.glob('*.html')},{'index.html'})

    def test_design_page_contains_token_rows_and_every_role(self):
        tree=Document((self.forge/'design.html').read_text()).root
        tables=tree.find('table')
        roles={row.find('td')[0].text().strip() for row in tables[0].find('tr') if row.find('td')}
        self.assertEqual(roles,set(design.load_tokens()['color']))
        self.assertEqual(len(tree.find('span',**{'class':'style-swatch'})),len(roles)*3)
        self.assertTrue(any('Note' in node.text() for node in tree.find('div')))
        self.assertFalse(list(self.root.glob('.portal-*')))


    def test_guide_sidebar_has_groups_current_sections_and_no_book_marks(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        expected = {
            'how-it-works': 'How the platform works',
            'create': 'Create your handbook',
            'agents': 'Work with AI agents',
            'publishing': 'Publishing and withdrawal',
            'contribute': 'Contribute to a handbook',
            'stack': 'Under the hood',
            'design': 'Design contract',
            'examples': 'Examples',
            'faq': 'Questions and answers',
        }
        with support.serve_directory(self.forge) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 1280, 'height': 900},
                                              reduced_motion='reduce', color_scheme='light')
                page = context.new_page()
                page.goto(f'{base}/agents.html')
                page.evaluate('document.fonts.ready')
                self.assertEqual(page.locator('#handbook-guide-sidebar').count(), 1)
                self.assertEqual(
                    page.locator('.handbook-guide-title > span:nth-child(2)').all_text_contents(),
                    ['Get started', 'Publish and contribute', 'Reference'])
                self.assertEqual(
                    page.locator('.handbook-guide-title .handbook-nav-count').all_text_contents(),
                    ['3', '2', '4'])
                self.assertEqual(
                    page.locator('.handbook-guide-items > li > a.active').inner_text(),
                    'Work with AI agents')
                self.assertEqual(
                    page.locator('.handbook-guide-items > li > a.active').get_attribute('aria-current'),
                    'page')
                sections = page.locator('.handbook-guide-sections a')
                self.assertEqual(sections.count(), 4)
                self.assertTrue(sections.first.evaluate("e => e.classList.contains('active')"))
                self.assertEqual(page.locator('.handbook-nav-progress').count(), 0)
                self.assertEqual(page.locator('.handbook-nav-dot').count(), 0)
                page.evaluate(
                    "document.querySelectorAll('#quarto-document-content h2')[2].scrollIntoView()")
                page.wait_for_timeout(300)
                self.assertEqual(
                    page.locator('.handbook-guide-sections a.active').inner_text(),
                    'One relay, three checks.')
                for name, title in expected.items():
                    page.goto(f'{base}/{name}.html')
                    page.evaluate('document.fonts.ready')
                    with self.subTest(page=name):
                        self.assertEqual(
                            page.locator('.handbook-guide-items > li > a.active').inner_text(), title)
                        self.assertGreater(
                            page.locator('.handbook-guide-sections a').count(), 0)
                page.goto(f'{base}/faq.html')
                page.evaluate('document.fonts.ready')
                self.assertEqual(
                    page.locator('.handbook-guide-sections a').all_text_contents(),
                    ['Reading', 'Writing', 'Publishing', 'AI and formats', 'Licensing'])
                page.goto(f'{base}/index.html')
                page.evaluate('document.fonts.ready')
                # The home keeps its own layout: its guide list is only the phone drawer.
                self.assertEqual(page.locator('#handbook-guide-sidebar.handbook-guide-drawer-only').count(), 1)
                self.assertFalse(page.locator('#handbook-guide-sidebar').is_visible())
                # Up to 991.98 px a page has the phone bar and a closed drawer; from 992 px the
                # guide column (DesignForge v0.16.1).
                page.set_viewport_size({'width': 800, 'height': 900})
                page.goto(f'{base}/agents.html')
                page.evaluate('document.fonts.ready')
                self.assertFalse(page.locator('#handbook-guide-sidebar').is_visible())
                self.assertTrue(page.locator('#handbook-phone-bar').is_visible())
                page.set_viewport_size({'width': 1000, 'height': 900})
                page.goto(f'{base}/agents.html')
                page.evaluate('document.fonts.ready')
                self.assertTrue(page.locator('#handbook-guide-sidebar').is_visible())
                self.assertFalse(page.locator('#handbook-phone-bar').is_visible())
                context.close()
            finally:
                browser.close()

    def test_phone_drawer_opens_up_to_768_px_and_is_out_of_focus_when_closed(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        inside = "() => Boolean(document.activeElement && document.activeElement.closest('#handbook-guide-sidebar'))"
        with support.serve_directory(self.forge) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for name in ('index', 'agents'):
                    for width in (390, 768):
                        with self.subTest(page=name, width=width):
                            context = browser.new_context(viewport={'width': width, 'height': 844})
                            page = context.new_page()
                            page.goto(f'{base}/{name}.html')
                            page.evaluate('document.fonts.ready')
                            drawer = page.locator('#handbook-guide-sidebar')
                            menu = page.locator('[data-handbook-drawer]')
                            # Closed: no Tab from the theme control reaches the drawer.
                            page.locator('.handbook-phone-theme').first.focus()
                            for _ in range(6):
                                page.keyboard.press('Tab')
                                self.assertFalse(page.evaluate(inside))
                            menu.click()
                            page.wait_for_function(
                                "() => getComputedStyle(document.getElementById('handbook-guide-sidebar')).visibility === 'visible'")
                            page.wait_for_timeout(400)
                            box = drawer.bounding_box()
                            self.assertIsNotNone(box)
                            # The drawer opens on the left, like its button (DesignForge DF-DEC-013).
                            self.assertGreater(box['width'], 0)
                            self.assertAlmostEqual(box['x'], 0, delta=1)
                            drawer.locator('a').first.focus()
                            self.assertTrue(page.evaluate(inside))
                            page.keyboard.press('Escape')
                            self.assertEqual(menu.get_attribute('aria-expanded'), 'false')
                            self.assertTrue(page.evaluate("() => document.activeElement.hasAttribute('data-handbook-drawer')"))
                            page.wait_for_function(
                                "() => getComputedStyle(document.getElementById('handbook-guide-sidebar')).visibility === 'hidden'")
                            context.close()
            finally:
                browser.close()

    def test_guide_phone_bars_follow_the_guide_order(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        steps = (
            ('how-it-works', None, 'Create your handbook'),
            ('create', 'How the platform works', 'Work with AI agents'),
            ('agents', 'Create your handbook', 'Publishing and withdrawal'),
            ('publishing', 'Work with AI agents', 'Contribute to a handbook'),
            ('contribute', 'Publishing and withdrawal', 'Under the hood'),
            ('stack', 'Contribute to a handbook', 'Design contract'),
            ('design', 'Under the hood', 'Examples'),
            ('examples', 'Design contract', 'Questions and answers'),
            ('faq', 'Examples', None),
        )
        with support.serve_directory(self.forge) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 390, 768):
                    context = browser.new_context(viewport={'width': width, 'height': 844},
                                                  reduced_motion='reduce', color_scheme='light')
                    page = context.new_page()
                    for name, previous, following in steps:
                        page.goto(f'{base}/{name}.html')
                        page.evaluate('document.fonts.ready')
                        with self.subTest(width=width, page=name):
                            self.assertEqual(page.locator('#handbook-phone-bar').count(), 1)
                            self.assertLessEqual(
                                page.evaluate('document.documentElement.scrollWidth'), width)
                            back = page.locator('.handbook-phone-back')
                            forward = page.locator('.handbook-phone-next')
                            self.assertEqual(back.count(), 0 if previous is None else 1)
                            if previous:
                                self.assertEqual(back.get_attribute('aria-label'),
                                                 f'Back: {previous}')
                            self.assertEqual(forward.count(), 0 if following is None else 1)
                            if following:
                                self.assertEqual(forward.inner_text(), f'Next: {following}')
                    page.goto(f'{base}/agents.html')
                    page.evaluate('document.fonts.ready')
                    page.locator('.handbook-guide-menu').click()
                    page.wait_for_selector('#handbook-guide-sidebar.handbook-guide-open')
                    page.keyboard.press('Escape')
                    page.wait_for_function(
                        "!document.querySelector('#handbook-guide-sidebar').classList.contains('handbook-guide-open')")
                    if width == 390:
                        page.locator('#handbook-phone-bar .quarto-search-button').click()
                        page.wait_for_selector('.search-palette:not([hidden])')
                        page.keyboard.press('Escape')
                    context.close()
            finally:
                browser.close()


class PortalSearchMetadataUnitTests(unittest.TestCase):
    def test_sitemap_gains_the_last_commit_date_of_each_page(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            source = repo / "src/handbookforge/render_data/portal/page.qmd"
            source.parent.mkdir(parents=True)
            source.write_text("page\n")
            for arguments in (
                ("init", "-q", "-b", "main"),
                ("add", "-A"),
                ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-q", "-m", "page"),
            ):
                subprocess.run(["git", "-C", str(repo), *arguments], check=True,
                               capture_output=True,
                               env={**os.environ,
                                    "GIT_AUTHOR_DATE": "2020-01-02T00:00:00+00:00",
                                    "GIT_COMMITTER_DATE": "2020-01-02T00:00:00+00:00"})
            site = Path(temp) / "site"
            site.mkdir()
            (site / "page.html").write_text("<html></html>")
            (site / "sitemap.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                '<url><loc>https://example.test/page.html</loc></url></urlset>')
            portal_seo.add_sitemap_lastmod(
                site, site_url="https://example.test/", repo=repo)
            lastmod = ElementTree.parse(site / "sitemap.xml").findall(
                ".//{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod")
            self.assertEqual([node.text for node in lastmod], ["2020-01-02"])

    def test_sitemap_lists_every_page_once_with_the_canonical_home(self):
        with tempfile.TemporaryDirectory() as temp:
            site = Path(temp)
            (site / "index.html").write_text("")
            (site / "faq.html").write_text("")
            (site / "sitemap.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                '<url><loc>https://example.test/index.html</loc></url></urlset>')
            portal_seo.add_sitemap_lastmod(site, site_url="https://example.test/", repo=None)
            locs = [node.text for node in ElementTree.parse(site / "sitemap.xml").iter(
                "{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
            self.assertEqual(sorted(locs),
                             ["https://example.test/", "https://example.test/faq.html"])


@unittest.skipUnless(shutil.which('quarto'), 'Quarto is required for portal rendering')
class PortalSearchMetadataTests(unittest.TestCase):
    """The generated portal's descriptions, social cards, JSON-LD, sitemap and robots file."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        cls.document = document_with_extras()
        cls.book = cls.document['books'][0]
        # A git-backed fixture gives every page a known lastmod; without history the sitemap
        # dates would be absent and a vacuous assertion would pass.
        repo = root / 'repo'
        sources = [
            'src/handbookforge/render_data/portal/index.qmd',
            'src/handbookforge/render_data/portal/library.html',
            'src/handbookforge/render_data/portal/design.qmd',
            'src/handbookforge/portal_markup.py',
            'src/handbookforge/portal_design.py',
        ]
        sources += [f'src/handbookforge/render_data/portal/{name}.qmd'
                    for name in ('how-it-works', 'create', 'agents', 'publishing',
                                 'contribute', 'stack', 'faq')]
        for source in sources:
            path = repo / source
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('fixture\n')
        cls.catalog = support.write_json(repo / 'catalog/catalog.json', cls.document)
        for arguments in (
            ('init', '-q', '-b', 'main'),
            ('add', '-A'),
            ('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
             'commit', '-q', '-m', 'fixture'),
        ):
            subprocess.run(['git', '-C', str(repo), *arguments], check=True,
                           capture_output=True,
                           env={**os.environ,
                                'GIT_AUTHOR_DATE': '2020-01-02T00:00:00+00:00',
                                'GIT_COMMITTER_DATE': '2020-01-02T00:00:00+00:00'})
        cls.site = build_portal(cls.catalog, root / 'site', engine='quarto').parent
        cls.forge = build_portal(cls.catalog, root / 'forge', engine='quarto', site='forge').parent

    def metadata(self, page):
        markup = page.read_text(encoding='utf-8')
        def meta(pattern):
            match = re.search(pattern, markup)
            return match.group(1) if match else None
        return {
            'markup': markup,
            'description': meta(r'<meta name="description" content="([^"]*)"'),
            'canonical': meta(r'<link rel="canonical" href="([^"]*)"'),
            'og:title': meta(r'<meta property="og:title" content="([^"]*)"'),
            'og:description': meta(r'<meta property="og:description" content="([^"]*)"'),
            'og:url': meta(r'<meta property="og:url" content="([^"]*)"'),
            'og:type': meta(r'<meta property="og:type" content="([^"]*)"'),
            'og:site_name': meta(r'<meta property="og:site_name" content="([^"]*)"'),
            'og:image': meta(r'<meta property="og:image" content="([^"]*)"'),
            'og:image:alt': meta(r'<meta property="og:image:alt" content="([^"]*)"'),
            'og:image:width': meta(r'<meta property="og:image:width" content="([^"]*)"'),
            'og:image:height': meta(r'<meta property="og:image:height" content="([^"]*)"'),
            'twitter:card': meta(r'<meta name="twitter:card" content="([^"]*)"'),
            'twitter:image': meta(r'<meta name="twitter:image" content="([^"]*)"'),
        }

    def json_ld(self, markup):
        return [json.loads(block) for block in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', markup, re.S)]

    def served(self, site):
        """The pages a site serves; the library's old guide URLs are redirects and 404.html is
        the not-found page, both left out of the index."""
        return sorted(page for page in site.glob('*.html') if page.name != '404.html'
                      and 'http-equiv="refresh"' not in page.read_text(encoding='utf-8'))

    def test_each_site_has_a_not_found_page_outside_the_sitemap(self):
        for site in (self.site, self.forge):
            with self.subTest(site=site.name):
                markup = (site / '404.html').read_text(encoding='utf-8')
                self.assertIn('Page not found', markup)
                self.assertIn('data-handbook-search', markup)
                self.assertNotIn('404.html', (site / 'sitemap.xml').read_text(encoding='utf-8'))

    def test_the_top_bar_has_get_started_project_and_forges(self):
        for site, source in ((self.site, HUB_URL), (self.forge, 'https://github.com/cesarcastrocuba/handbookforge')):
            with self.subTest(site=site.name):
                markup = (site / 'index.html').read_text(encoding='utf-8')
                bar = markup[markup.index('<nav class="navbar'):markup.index('</nav>')]
                for label in ('Get started', 'Project', 'Forges', 'Forge Platform', 'MediaForge', 'Handbook Hub'):
                    self.assertIn(label, bar)
                self.assertIn(f'{source}/blob/main/docs/decisions.md', bar)
                self.assertIn('site-footer-family', markup)

    def test_every_page_has_a_unique_description_and_social_card(self):
        self.assertEqual([page.name for page in self.served(self.site)], ['index.html'])
        self.assertEqual(len(self.served(self.forge)), 10)
        for site, name, url in ((self.site, 'Handbook Hub', SITE_URL),
                                (self.forge, 'HandbookForge', FORGE_SITE_URL)):
            descriptions = set()
            for page in self.served(site):
                with self.subTest(site=name, page=page.name):
                    meta = self.metadata(page)
                    description = meta['description']
                    self.assertTrue(description)
                    self.assertLessEqual(len(description), 160)
                    self.assertNotIn(description, descriptions)
                    descriptions.add(description)
                    self.assertEqual(meta['og:description'], description)
                    self.assertEqual(meta['og:url'], meta['canonical'])
                    self.assertTrue(meta['canonical'].startswith(url))
                    self.assertEqual(meta['og:type'], 'website')
                    self.assertTrue(meta['og:title'])
                    self.assertEqual(meta['og:site_name'], name)
                    self.assertEqual(meta['og:image'], url + 'og-image.png')
                    self.assertEqual(meta['og:image:width'], '1200')
                    self.assertEqual(meta['og:image:height'], '630')
                    self.assertTrue(meta['og:image:alt'])
                    self.assertEqual(meta['twitter:card'], 'summary_large_image')
                    self.assertEqual(meta['twitter:image'], meta['og:image'])

    def test_json_ld_uses_the_catalog_and_the_page_breadcrumb(self):
        home = self.metadata(self.site / 'index.html')
        scripts = self.json_ld(home['markup'])
        self.assertEqual([item['@type'] for item in scripts], ['WebSite', 'ItemList'])
        website, items = scripts
        self.assertEqual(website['@context'], 'https://schema.org')
        self.assertEqual(website['url'], SITE_URL)
        for key in ('datePublished', 'dateModified', 'dateCreated', 'author'):
            self.assertNotIn(key, website)
        self.assertEqual(items['@context'], 'https://schema.org')
        self.assertEqual(items['itemListElement'], [{
            '@type': 'ListItem',
            'position': 1,
            'name': self.book['title'],
            'url': self.book['reading_url'],
            'description': self.book['summary'],
        }])
        forge_home = self.json_ld(self.metadata(self.forge / 'index.html')['markup'])
        self.assertEqual([item['@type'] for item in forge_home], ['WebSite'])
        self.assertEqual(forge_home[0]['name'], 'HandbookForge')
        self.assertEqual(forge_home[0]['url'], FORGE_SITE_URL)
        for page in self.served(self.forge):
            if page.name == 'index.html':
                continue
            with self.subTest(page=page.name):
                meta = self.metadata(page)
                scripts = self.json_ld(meta['markup'])
                self.assertEqual([item['@type'] for item in scripts], ['BreadcrumbList'])
                crumbs = scripts[0]
                self.assertEqual(crumbs['@context'], 'https://schema.org')
                self.assertEqual([item['name'] for item in crumbs['itemListElement']],
                                 ['HandbookForge', meta['og:title'].split(' – HandbookForge')[0]])
                self.assertEqual(crumbs['itemListElement'][0]['item'], FORGE_SITE_URL)
                self.assertEqual(crumbs['itemListElement'][1]['item'], meta['canonical'])
                for key in ('datePublished', 'dateModified', 'dateCreated', 'author'):
                    self.assertNotIn(key, crumbs)
                    for crumb in crumbs['itemListElement']:
                        self.assertNotIn(key, crumb)

    def test_sitemap_covers_the_site_and_the_image_matches_the_card(self):
        sitemap = ElementTree.parse(self.site / 'sitemap.xml')
        locs = [node.text for node in sitemap.iter(
            '{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(locs, [SITE_URL])  # redirects are not listed
        lastmod = [node.text for node in sitemap.iter(
            '{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod')]
        self.assertEqual(lastmod, ['2020-01-02'])
        names = {page.name for page in self.served(self.forge)}
        self.assertEqual(names, {'index.html', 'how-it-works.html', 'create.html',
                                 'agents.html', 'publishing.html', 'contribute.html',
                                 'stack.html', 'faq.html', 'design.html', 'examples.html'})
        forge = ElementTree.parse(self.forge / 'sitemap.xml')
        forge_locs = [node.text for node in forge.iter(
            '{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(len(forge_locs), len(set(forge_locs)))
        self.assertEqual(set(forge_locs), {FORGE_SITE_URL} | {
            FORGE_SITE_URL + name for name in names - {'index.html'}})
        self.assertIn(f'Sitemap: {FORGE_SITE_URL}sitemap.xml',
                      (self.forge / 'robots.txt').read_text(encoding='utf-8'))
        robots = (self.site / 'robots.txt').read_text(encoding='utf-8')
        self.assertIn(f'Sitemap: {SITE_URL}sitemap.xml', robots)
        image = (self.site / 'og-image.png').read_bytes()
        self.assertTrue(image.startswith(b'\x89PNG\r\n\x1a\n'))
        width, height = struct.unpack('>II', image[16:24])
        self.assertEqual((width, height), (1200, 630))
