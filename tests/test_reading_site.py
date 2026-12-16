"""Native reading-site configuration, metadata and accessible CSS behavior."""
import base64
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zlib

import tinycss2
import yaml
import support
from designforge import sitechrome as site_chrome
from handbookforge import design
from handbookforge.artifact_optimize import png_pixels
from handbookforge.build import BuildError
from handbookforge.reading_site import (
    _add_star_link, chapter_header_html, cover_status, first_reading_page, mark_table_scrollers_html,
    prepare_reading_site, release_links, site_url,
)


def motion_violations(css):
    violations = []
    def walk(rules, allowed=False):
        for rule in rules:
            if rule.type == 'at-rule':
                condition = tinycss2.serialize(rule.prelude).strip()
                nested = allowed or (rule.at_keyword == 'media' and condition == '(prefers-reduced-motion: no-preference)')
                if rule.at_keyword == 'view-transition' and not allowed:
                    navigation = next(
                        (tinycss2.serialize(declaration.value).strip()
                         for declaration in tinycss2.parse_declaration_list(rule.content or '')
                         if declaration.type == 'declaration' and declaration.name == 'navigation'),
                        '')
                    if navigation != 'none':
                        violations.append(rule.at_keyword)
                elif rule.at_keyword == 'keyframes' and not allowed:
                    violations.append(rule.at_keyword)
                if rule.content and rule.at_keyword in {'media', 'supports', 'keyframes', 'starting-style'}:
                    walk(tinycss2.parse_rule_list(rule.content), nested)
            elif rule.type == 'qualified-rule':
                for declaration in tinycss2.parse_declaration_list(rule.content):
                    if declaration.type == 'declaration' and declaration.name.startswith(('animation', 'transition', 'timeline-trigger', 'view-transition')) and not allowed:
                        violations.append(declaration.name)
    walk(tinycss2.parse_stylesheet(css))
    return violations


def rule_declarations(css, selector):
    """Declarations of the first rule with this selector, at any nesting depth."""
    def walk(rules):
        for rule in rules:
            if rule.type == 'qualified-rule' and tinycss2.serialize(rule.prelude).strip() == selector:
                return {declaration.name: tinycss2.serialize(declaration.value).strip()
                        for declaration in tinycss2.parse_declaration_list(rule.content)
                        if declaration.type == 'declaration'}
            if rule.type == 'at-rule' and rule.content:
                found = walk(tinycss2.parse_rule_list(rule.content))
                if found is not None:
                    return found
        return None
    found = walk(tinycss2.parse_stylesheet(css))
    if found is None:
        raise AssertionError(f'no rule for {selector}')
    return found


class ReadingSiteTests(unittest.TestCase):
    def test_cover_parts_footer_and_native_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'handbook-render/html').mkdir(parents=True)
            (root / 'chapter.qmd').write_text('# Example\n')
            book = {'title': 'Handbook \\T', 'status':'draft', 'catalog':{'summary':'A <script> is text.'},
                    'license':{'content':'CC-BY-SA-4.0'},
                    'repository':{'url':'https://github.com/example/handbook'}}
            groups = {'front':[], 'chapters':['chapter.qmd'], 'back':[], 'appendices':[], 'references':[]}
            config = {'book':{}, 'format':{'html':{'include-in-header':'authored.html'}}}
            result = prepare_reading_site(root, config, book, {'subtitle':'An edition'}, groups,
                        ['figures.qmd'], [('Version','1.0.0')], 'An Author',
                        '1.0.0', 'November 2026', False)
            chapters = result['book']['chapters']
            self.assertEqual(chapters, ['index.qmd', {'part':'Front matter','chapters':['document-control.qmd','figures.qmd']},
                                      'chapter.qmd'])
            front = yaml.safe_load((root/'index.qmd').read_text().split('---',2)[1])
            self.assertEqual(front['title'], '# Handbook \\T {.unnumbered}')
            self.assertFalse(front['numbered'])
            self.assertIn('&lt;script&gt;', (root/'index.qmd').read_text())
            self.assertNotIn('edition_urls', (root/'index.qmd').read_text())
            self.assertIn('chapter.html', (root/'index.qmd').read_text())
            self.assertEqual(result['book']['site-url'], 'https://example.github.io/handbook/')
            self.assertTrue(result['format']['html']['canonical-url'])
            self.assertNotIn('blocking', str(result['format']['html']))
            self.assertEqual(result['format']['html']['include-in-header'], 'authored.html')
            self.assertEqual(result['book']['description'], book['catalog']['summary'])
            self.assertTrue(result['book']['open-graph'])
            self.assertEqual(result['book']['twitter-card']['card-style'], 'summary')
            self.assertIn('1.0.0', result['book']['page-footer']['center'])
            self.assertTrue((root / result['book']['favicon']).is_file())

    def _prepare(self, root, summary, subtitle, groups):
        (root / 'handbook-render/html').mkdir(parents=True)
        for files in groups.values():
            for name in files:
                (root / name).write_text('# ' + name + '\n')
        book = {'title': 'Handbook', 'status': 'draft', 'catalog': {'summary': summary},
                'license': {'content': 'CC-BY-SA-4.0'}, 'repository': {'url': None}}
        config = {'book': {}, 'format': {'html': {'include-in-header': None}}}
        return prepare_reading_site(root, config, book, {'subtitle': subtitle}, groups, [],
                                    [('Version', '1.0.0')], 'An Author', '1.0.0', 'November 2026', False)

    def test_a_group_is_a_part_only_when_it_has_several_pages(self):
        groups = {'front': ['intro.qmd'], 'chapters': ['one.qmd', 'two.qmd'], 'back': ['notices.qmd'],
                  'appendices': ['a.qmd', 'b.qmd'], 'references': ['references.qmd']}
        with tempfile.TemporaryDirectory() as folder:
            result = self._prepare(Path(folder), 'A summary.', 'A subtitle', groups)
        self.assertEqual(result['book']['chapters'], [
            'index.qmd',
            {'part': 'Front matter', 'chapters': ['document-control.qmd', 'intro.qmd']},
            {'part': 'Chapters', 'chapters': ['one.qmd', 'two.qmd']},
            'notices.qmd',
            {'part': 'Appendices', 'chapters': ['a.qmd', 'b.qmd']},
            'references.qmd',
        ])
        self.assertNotIn('appendices', result['book'])

    def test_the_cover_states_the_build_not_the_metadata_status(self):
        groups = {'front': [], 'chapters': ['one.qmd'], 'back': [], 'appendices': [], 'references': []}
        book = {'title': 'Handbook', 'status': 'active', 'catalog': {'summary': 'A summary.'},
                'license': {'content': 'CC-BY-SA-4.0'}, 'repository': {'url': None}}
        metadata = {'subtitle': 'A subtitle', 'status': 'Prepared — not released'}
        covers = {}
        for version, preview in (('6.0.3', False), ('6.1.0-rc.1', False),
                                 ('0.1.0-preview', False), ('6.1.0-preview', True)):
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'handbook-render/html').mkdir(parents=True)
                (root / 'one.qmd').write_text('# One\n')
                prepare_reading_site(root, {'book': {}, 'format': {'html': {}}}, book, metadata, groups, [],
                                     [('Version', version)], 'An Author', version, 'December 2026', preview)
                covers[(version, preview)] = (root / 'index.qmd').read_text()
        expected = {('6.0.3', False): 'Released edition', ('6.1.0-rc.1', False): 'Pre-release edition',
                    ('0.1.0-preview', False): 'Pre-release edition',
                    ('6.1.0-preview', True): 'Preview — not a released edition'}
        for key, status in expected.items():
            with self.subTest(version=key[0], preview=key[1]):
                self.assertIn(f'**Edition {key[0]}** · December 2026 · {status}', covers[key])
                self.assertNotIn('Prepared', covers[key])
                self.assertEqual(cover_status(*key), status)
        self.assertEqual(cover_status('6.1.0', True), 'Preview — not a released edition')

    def test_the_cover_states_the_summary_once(self):
        groups = {'front': [], 'chapters': ['one.qmd'], 'back': [], 'appendices': [], 'references': []}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self._prepare(root, 'A practical guide.', 'a practical guide', groups)
            repeated = (root / 'index.qmd').read_text().split('---', 2)[2]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self._prepare(root, 'What the book promises.', 'A practical guide', groups)
            distinct = (root / 'index.qmd').read_text().split('---', 2)[2]
        self.assertNotIn('practical guide', repeated.casefold())
        self.assertIn('What the book promises.', distinct)

    def test_the_cover_keeps_the_page_grid_of_the_other_pages(self):
        groups = {'front': [], 'chapters': ['one.qmd'], 'back': [], 'appendices': [], 'references': []}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self._prepare(root, 'A summary.', 'A subtitle', groups)
            front = yaml.safe_load((root / 'index.qmd').read_text().split('---', 2)[1])
        self.assertNotIn('toc', front)

    def test_the_progress_bar_is_hidden_until_the_scroll_timeline_drives_it(self):
        from designforge import design
        # The bar lives in DesignForge's shared motion.css (DF-DEC-006), included in reading.css.
        declarations = rule_declarations(design.reading_css(), 'body::before')
        self.assertEqual(declarations['transform'], 'scaleX(0)')
        self.assertEqual(declarations['animation-timeline'], 'scroll(root block)')

    def test_release_urls_are_explicit_and_omitted_in_preview(self):
        metadata={'release_url':'https://example.org/releases/v1', 'edition_urls':{'pdf':'https://example.org/book.pdf'}}
        self.assertEqual(release_links({}, False), (None, {}))
        self.assertEqual(release_links(metadata, True), (None, {}))
        self.assertEqual(release_links(metadata, False), (metadata['release_url'], metadata['edition_urls']))
        for value in ['javascript:alert(1)', 'https://user:secret@example.org/book', 'https://example.org/a b']:
            with self.subTest(url=value), self.assertRaises(BuildError):
                release_links({'release_url':value}, False)
        with self.assertRaises(BuildError):
            release_links({'edition_urls':{'unknown':'https://example.org/book'}},False)

    def test_unknown_repository_has_no_guessed_canonical(self):
        for repo in [None, 'https://github.com/OWNER/REPOSITORY', 'https://example.org/repo']:
            self.assertIsNone(site_url({'repository':{'url':repo}}, {}, {}))
        self.assertEqual(site_url({}, {'site_url':'https://books.example.org/'}, {}),'https://books.example.org/')

    def test_motion_is_guarded_by_reduced_motion_query(self):
        self.assertEqual(motion_violations(design.reading_css()), [])
        self.assertEqual(motion_violations(design.book_layout_css()), [])
        self.assertEqual(motion_violations(design.book_theme_css()), [])
        self.assertEqual(motion_violations(design.portal_layout_css()), [])
        for path in [*(support.SRC / 'handbookforge/render_data').rglob('*.css'), *(support.ASSETS / 'html').rglob('*.css'), *(support.ASSETS / 'portal').rglob('*.css')]:
            with self.subTest(stylesheet=path.name):
                self.assertEqual(motion_violations(path.read_text()), [])
        self.assertEqual(motion_violations('a {transition: color 1s}'), ['transition'])
        self.assertEqual(motion_violations('@view-transition {navigation:auto}'), ['view-transition'])
        self.assertEqual(motion_violations('@view-transition {navigation:none}'), [])

    def test_motion_contract_is_complete_bounded_and_drives_shared_rules(self):
        import copy
        tokens = design.load_tokens()
        css = design.reading_css()
        self.assertNotIn('{{', css)
        self.assertEqual(motion_violations(css), [])
        self.assertIn('@view-transition { navigation: auto; }', css)
        self.assertIn('view-transition-name: handbook-content', css)
        self.assertIn('handbook-page-out', css)
        self.assertIn('handbook-page-in', css)
        self.assertIn('220ms', css)
        self.assertIn('@view-transition { navigation: none; }', css)
        self.assertIn('::view-transition-new(root)', css)
        self.assertIn('mix-blend-mode: normal', css)
        self.assertIn('play-once', css)
        self.assertIn('trigger-scope', css)
        self.assertIn('var(--accent-solid), var(--accent)', css)
        broken = copy.deepcopy(tokens)
        broken['motion']['stagger_ms'] = 100
        self.assertTrue(any('300 ms' in issue.message for issue in design.validate_tokens(broken)))
        broken = copy.deepcopy(tokens)
        broken['motion']['highlight_percent'] = 14
        self.assertTrue(any('dark cover highlight' in issue.message for issue in design.validate_tokens(broken)))
        broken = copy.deepcopy(tokens)
        del broken['motion']['lift_px']
        self.assertTrue(design.validate_tokens(broken))

    def test_generated_svg_sources_are_deterministic_and_token_derived(self):
        root=ET.fromstring(design.favicon_svg())
        colors=design.load_tokens()['color']
        self.assertEqual(root.get('viewBox'), design.READING_METRICS['favicon-viewbox'])
        fills={node.get('fill') for node in root if node.get('fill')}
        self.assertEqual(fills,{colors['accent_solid']['light'],colors['on_solid']['light']})
        illustration=support.REPO_ROOT/'template/book/manuscript/images/section-structure.svg'
        self.assertEqual(illustration.read_text(),design.example_figure_svg())
        ET.fromstring(illustration.read_text())

    def test_real_component_contrast_in_each_scheme(self):
        tokens=design.load_tokens()
        for scheme in ('light','dark'):
            colors=tokens['color']
            for name,role in tokens['callout'].items():
                with self.subTest(scheme=scheme,callout=name):
                    self.assertGreaterEqual(design.contrast_ratio(role['accent'][scheme],role['tint'][scheme]),4.5)
            for foreground,background in [('accent','canvas'),('accent','surface'),('on_solid','accent_solid'),('muted','canvas')]:
                with self.subTest(scheme=scheme,foreground=foreground,background=background):
                    self.assertGreaterEqual(design.contrast_ratio(colors[foreground][scheme],colors[background][scheme]),4.5)


    def test_every_table_wrapper_becomes_a_named_keyboard_region(self):
        markup = (
            '<figure class="quarto-float quarto-float-tbl figure">'
            '<div aria-describedby="cap-1"><table class="table"><tr><td>x</td></tr></table></div>'
            '<figcaption id="cap-1">Table 1: <em>Owner &amp; scope</em></figcaption></figure>'
            '<div class="callout"><div class="callout-body">'
            '<table class="table"><thead><tr><th>Callout role</th></tr></thead>'
            '<tbody><tr><td>x</td></tr></tbody></table></div></div>'
            '<table class="table"><caption>Bare table caption</caption>'
            '<thead><tr><th>Bare role</th></tr></thead>'
            '<tbody><tr><td>x</td></tr></tbody></table>'
            '<table class="table"><thead><tr><th>Outer</th></tr></thead><tbody><tr><td>'
            '<table class="table"><thead><tr><th>Nested</th></tr></thead></table>'
            '</td></tr></tbody></table>'
            '<figure class="quarto-float quarto-float-fig figure">'
            '<div aria-describedby="cap-2"><img src="x.png"></div>'
            '<figcaption id="cap-2">Figure 1</figcaption></figure>'
        )
        marked, count = mark_table_scrollers_html(markup)
        self.assertEqual(count, 4)
        self.assertIn(
            'aria-describedby="cap-1" class="handbook-table-scroller" tabindex="0" '
            'role="region" aria-label="Table 1: Owner &amp; scope"', marked)
        self.assertIn(
            'class="handbook-table-scroller handbook-table-scroller--bare" '
            'aria-label="Callout role"', marked)
        self.assertIn('aria-label="Bare table caption"', marked)
        self.assertIn('aria-label="Outer"', marked)
        self.assertNotIn('aria-label="Nested"', marked)
        self.assertNotIn('aria-label="Figure 1"', marked)
        self.assertEqual(marked.count('handbook-table-scroller--bare'), 3)
        again, count = mark_table_scrollers_html(marked)
        self.assertEqual(count, 0)
        self.assertEqual(again, marked)

    def test_start_reading_opens_the_first_front_page_after_document_control(self):
        # Change 0142: the cover's Start reading skips the administrative Document Control page.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'title.qmd').write_text('# Document Control {.unnumbered}\n\n| Field | Value |\n', encoding='utf-8')
            (root / 'intro.qmd').write_text('# Introduction\n\nText.\n', encoding='utf-8')
            (root / 'one.qmd').write_text('# One\n', encoding='utf-8')
            groups = {'front': ['title.qmd', 'intro.qmd'], 'chapters': ['one.qmd']}
            self.assertEqual(first_reading_page(root, groups), 'intro.qmd')
            self.assertEqual(first_reading_page(root, {'front': ['title.qmd'], 'chapters': ['one.qmd']}), 'one.qmd')
            self.assertEqual(first_reading_page(root, {'front': [], 'chapters': ['one.qmd']}), 'one.qmd')


@unittest.skipUnless(shutil.which('quarto'), 'Quarto renders the reading-site navbar')
class NavbarStarBrowserTests(unittest.TestCase):
    """The reading-site navbar star is a 44 px touch target at every width (issue 148)."""

    def test_navbar_star_is_a_44_pixel_target_without_overflow(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = {'repo-url': 'https://github.com/owner/book', 'navbar': {}}
            with patch.dict(os.environ, {'HANDBOOK_STAR_COUNTS': '{"owner/book": 1234}'}, clear=True):
                _add_star_link(config)
            style = (design.book_theme_css() + design.book_layout_css() + design.reading_css())
            site = {
                'project': {'type': 'website', 'output-dir': '_site'},
                'website': {'title': 'Reading site', 'navbar': {
                    'right': config['navbar']['right'] + [{'text': 'Source', 'href': 'index.qmd'}]}},
                'format': {'html': {'theme': ['cosmo'],
                                    'include-in-header': [{'text': '<style>' + style + '</style>'}]}},
            }
            (root / '_quarto.yml').write_text(yaml.safe_dump(site, sort_keys=True), encoding='utf-8')
            (root / 'index.qmd').write_text('# Home\n', encoding='utf-8')
            subprocess.run(['quarto', 'render', '.', '--to', 'html', '--no-execute'],
                           cwd=root, check=True, capture_output=True)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 390, 992, 1000, 1280):
                        context = browser.new_context(viewport={'width': width, 'height': 900},
                                                      reduced_motion='reduce')
                        try:
                            page = context.new_page()
                            page.goto((root / '_site/index.html').as_uri())
                            page.evaluate('document.fonts.ready')
                            if width < 992:
                                page.locator('.navbar-toggler').click()
                            star = page.locator('#quarto-header .navbar a.nav-link:has(.source-link)')
                            self.assertEqual(star.count(), 1)
                            box = star.bounding_box()
                            navbar = page.locator('#quarto-header .navbar').bounding_box()['height']
                            with self.subTest(width=width):
                                self.assertGreaterEqual(box['width'], 44)
                                self.assertGreaterEqual(box['height'], 44)
                                # The base 65d9921 reading-site navbar is 58.125 px; the star
                                # must not move it.
                                if width >= 992:
                                    self.assertAlmostEqual(navbar, 58.12, delta=0.5)
                                self.assertLessEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                        finally:
                            context.close()
                finally:
                    browser.close()


class NativeMotionBrowserTests(unittest.TestCase):
    def test_motion_finishes_once_reduced_motion_is_static_and_progress_reaches_end(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        tokens=design.load_tokens();motion=tokens['motion']
        css=(':root{'+design.css_variables('light')+'}body.quarto-dark{'+design.css_variables('dark')+'}'
             +design.reading_css())
        markup='''<style>body{color:var(--text);background:var(--canvas)}
          .btn{display:inline-block;padding:6px 12px;background:var(--accent-solid);color:var(--on-solid)}
          .space{height:1200px}section,.callout{height:200px}.cover{height:70px}.book{padding:20px;background:var(--surface)}
          </style><header id="quarto-header"><nav class="navbar" style="height:20px;background:var(--canvas)"><button class="quarto-color-scheme-toggle" type="button">Theme</button></nav></header><main id="quarto-document-content"><h1 style="color:var(--text)">Theme heading</h1>
          <div class="callout" id="initial" style="height:20px;background:var(--accent-solid)"></div>
          <div class="cover-actions"><a id="start" class="btn btn-primary" href="#target">Start reading</a></div>
          <details><summary>Details</summary><p>Expanded content</p></details>
          <div class="space"></div><div class="callout" id="target">Reading callout</div>
          <div id="book-grid"><article class="book"><div class="cover">Book cover</div><a href="#start">Read</a></article></div>
          <div class="space"></div></main><footer class="footer"><div class="nav-footer" style="height:20px;background:var(--canvas)"></div></footer>'''
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for preference in ('no-preference','reduce'):
                context=browser.new_context(viewport={'width':800,'height':600},reduced_motion=preference)
                page=context.new_page();page.set_content('<style>'+css+'</style>'+markup)
                page.wait_for_timeout(350)
                # Check actual painted pixels: a paused entry trigger once left visible-on-load
                # content absent from a compositor snapshot despite computed opacity being one.
                png=base64.b64encode(page.screenshot()).decode()
                rect=page.locator('#initial').bounding_box()
                painted=page.evaluate('''async ([png,x,y])=>{
                  const bitmap=await createImageBitmap(await(await fetch('data:image/png;base64,'+png)).blob());
                  const canvas=document.createElement('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
                  const context=canvas.getContext('2d');context.drawImage(bitmap,0,0);
                  return [...context.getImageData(x,y,1,1).data].slice(0,3);
                }''',[png,round(rect['x']+10),round(rect['y']+10)])
                accent=tokens['color']['accent_solid']['light']
                self.assertEqual(painted,[int(accent[i:i+2],16)for i in (1,3,5)])
                button_top=page.locator('#start').bounding_box()['y']
                page.locator('#start').hover();page.wait_for_timeout(motion['fast_ms']+50)
                lift=button_top-page.locator('#start').bounding_box()['y']
                self.assertAlmostEqual(lift,0 if preference=='reduce' else motion['lift_px'],delta=.5)
                translate=page.locator('#start').evaluate('e=>getComputedStyle(e).translate')
                if preference=='reduce':self.assertEqual(translate,'none')
                else:
                    self.assertIn('-'+str(motion['lift_px'])+'px',translate)
                self.assertIn(page.locator('#start').evaluate('e=>getComputedStyle(e,"::after").content'),
                              ('none', 'normal', '\"\"'))
                page.mouse.move(0,0);page.wait_for_timeout(motion['fast_ms']+50)
                self.assertEqual(page.locator('#start').evaluate('e=>getComputedStyle(e).position'),'static')
                closed=page.locator('details').bounding_box()['height']
                page.locator('summary').click();page.wait_for_timeout(motion['normal_ms']//3)
                opening=page.locator('details').bounding_box()['height']
                page.wait_for_timeout(motion['normal_ms'])
                opened=page.locator('details').bounding_box()['height']
                self.assertGreater(opened,closed)
                page.locator('summary').click();page.wait_for_timeout(motion['normal_ms']//3)
                closing=page.locator('details').bounding_box()['height']
                page.wait_for_timeout(motion['normal_ms'])
                self.assertAlmostEqual(page.locator('details').bounding_box()['height'],closed,delta=1)
                if preference=='no-preference':
                    self.assertTrue(closed<opening<opened)
                    self.assertTrue(closed<closing<opened)
                else:
                    self.assertAlmostEqual(opening,opened,delta=1)
                    self.assertAlmostEqual(closing,closed,delta=1)
                top=page.locator('#target').evaluate('e=>e.getBoundingClientRect().top+scrollY')
                page.evaluate('top=>scrollTo(0,top-innerHeight+8)',top);page.wait_for_timeout(30)
                if preference=='no-preference':
                    page.wait_for_function('''() => {
                      const target = document.querySelector('#target');
                      return getComputedStyle(target).position === 'relative'
                        && target.getAnimations().some(animation => animation.playState === 'running');
                    }''', timeout=2000)
                    self.assertTrue(page.locator('#target').evaluate('e=>e.getAnimations().some(a=>a.playState==="running")'))
                    self.assertEqual(page.locator('#target').evaluate('e=>getComputedStyle(e).position'),'relative')
                page.wait_for_timeout(motion['reveal_ms']+50)
                self.assertEqual(page.locator('#target').evaluate('e=>getComputedStyle(e).position'),'static')
                self.assertEqual(page.locator('#target').evaluate('e=>getComputedStyle(e).opacity'),'1')
                page.evaluate('top=>scrollTo(0,top+300)',top);page.wait_for_timeout(30)
                page.evaluate('top=>scrollTo(0,top-innerHeight+8)',top);page.wait_for_timeout(30)
                self.assertFalse(page.locator('#target').evaluate('e=>e.getAnimations().some(a=>a.playState==="running")'))
                self.assertEqual(page.locator('#target').evaluate('e=>getComputedStyle(e).opacity'),'1')
                page.locator('#book-grid').evaluate('e=>{for(let i=0;i<2;i++)e.append(e.firstElementChild.cloneNode(true))}')
                delays=page.locator('#book-grid>.book').evaluate_all('nodes=>nodes.map(e=>Math.round(parseFloat(getComputedStyle(e).animationDelay)*1000))')
                expected=[min(i,motion['stagger_limit'])*motion['stagger_ms'] for i in range(3)]
                self.assertEqual(delays,expected if preference=='no-preference' else [0,0,0])
                page.locator('.book').first.hover();page.wait_for_timeout(motion['fast_ms']+50)
                shadow=page.locator('.book').first.evaluate('e=>getComputedStyle(e).boxShadow')
                self.assertEqual(shadow=='none',preference=='reduce')
                page.mouse.move(0,0);page.evaluate('scrollTo(0,document.documentElement.scrollHeight)');page.wait_for_timeout(80)
                progress=page.evaluate('getComputedStyle(document.body,"::before").transform')
                if preference=='reduce':self.assertEqual(progress,'none')
                else:self.assertAlmostEqual(float(progress.split('(')[1].split(',')[0]),1,places=5)
                page.locator('.quarto-color-scheme-toggle').focus()
                initial=page.evaluate('[document.body,document.querySelector(".book"),document.querySelector(".navbar"),document.querySelector(".nav-footer")].map(e=>getComputedStyle(e).backgroundColor).concat(getComputedStyle(document.querySelector("h1")).color)')
                page.evaluate('document.body.classList.add("quarto-dark")')
                page.wait_for_timeout(motion['fast_ms']//2)
                during=page.evaluate('[document.body,document.querySelector(".book"),document.querySelector(".navbar"),document.querySelector(".nav-footer")].map(e=>getComputedStyle(e).backgroundColor).concat(getComputedStyle(document.querySelector("h1")).color)')
                page.wait_for_timeout(motion['fast_ms'])
                final=page.evaluate('[document.body,document.querySelector(".book"),document.querySelector(".navbar"),document.querySelector(".nav-footer")].map(e=>getComputedStyle(e).backgroundColor).concat(getComputedStyle(document.querySelector("h1")).color)')
                for first,middle,last in zip(initial,during,final):
                    self.assertNotEqual(first,last)
                    if preference=='reduce':self.assertEqual(middle,last)
                    else:self.assertNotIn(middle,(first,last))
                context.close()
            browser.close()

    def test_settled_callout_keeps_the_static_pixels_including_outside_list_markers(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        font=base64.b64encode(design.font_assets()['inter/Inter-Regular.woff2']).decode()
        layout='''html,body{max-width:100%;overflow-x:hidden}
          @font-face{font-family:Fixture;src:url(data:font/woff2;base64,FONT)}
          body{font:15px/1.55 Fixture;background:var(--canvas);color:var(--text)}
          .callout{margin:16px;padding:12px;border:1px solid var(--border);border-left:4px solid var(--accent);
          border-radius:4px;background:var(--surface)}'''.replace('FONT',font)
        markup='''<main id="quarto-document-content"><div class="callout"><p>When to use this chapter</p>
          <ul><li>You are starting a new handbook from this template.</li>
          <li>You need a minimal chapter that passes the profile and build checks.</li></ul></div></main>'''
        with sync_playwright() as p:
            browser=p.chromium.launch();compositor=browser.new_page()
            for width in (1440,390):
                for scheme in ('light','dark'):
                    images=[]
                    # The baseline is the same reading layer with the callout's animation switched
                    # off: the content group's view-transition name isolates its painting, which can
                    # move antialiased corner pixels by one step on some machines, and that is not
                    # what this test is about. Any residue of the entry (position, offset, opacity,
                    # lost outside markers) still differs from it.
                    still=design.reading_css()+'main .callout{animation:none!important}'
                    for motion in (still,design.reading_css()):
                        page=browser.new_page(viewport={'width':width,'height':600})
                        page.set_content('<style>:root{'+design.css_variables(scheme)+'}'+layout+motion+'</style>'+markup)
                        page.evaluate('document.fonts.ready')
                        # Settled means every animation finished, however long the machine takes.
                        page.evaluate('Promise.race([Promise.all(document.getAnimations().map(a=>a.finished)),new Promise(r=>setTimeout(r,3000))])')
                        images.append(base64.b64encode(page.screenshot()).decode());page.close()
                    changed=compositor.evaluate('''async ss=>{
                      const images=await Promise.all(ss.map(async s=>createImageBitmap(await(await fetch('data:image/png;base64,'+s)).blob())));
                      const canvas=document.createElement('canvas');canvas.width=images[0].width;canvas.height=images[0].height;
                      const context=canvas.getContext('2d');context.drawImage(images[0],0,0);
                      const a=context.getImageData(0,0,canvas.width,canvas.height).data;
                      context.clearRect(0,0,canvas.width,canvas.height);context.drawImage(images[1],0,0);
                      const b=context.getImageData(0,0,canvas.width,canvas.height).data;
                      let count=0;for(let i=0;i<a.length;i++)if(a[i]!==b[i])count++;return count;
                    }''',images)
                    with self.subTest(width=width,scheme=scheme):self.assertEqual(changed,0)
            browser.close()

    def test_raster_figure_blends_with_the_canvas_in_both_themes(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        tokens = design.load_tokens()
        motion = tokens['motion']

        def colour(value):
            return [int(value[index:index + 2], 16) for index in (1, 3, 5)]

        def nav_padding(scheme):
            match = re.search(r'^\$navbar-padding-y:\s*([^;]+);', design.book_scss(scheme), re.MULTILINE)
            return match[1].strip()

        def chunk(kind, data):
            return (struct.pack('>I', len(data)) + kind + data
                    + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF))

        size = 8
        rows = b''.join(b'\x00' + b'\xff\xff\xff' * size for _ in range(size))
        image = base64.b64encode(
            b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 9))
            + chunk(b'IEND', b'')
        ).decode()
        layout = (
            'body{margin:0;background:var(--canvas);color:var(--text)}'
            '#quarto-header .navbar{padding-top:' + nav_padding('light')
            + ';padding-bottom:' + nav_padding('light') + ';background:var(--canvas)}'
            'body.quarto-dark #quarto-header .navbar{padding-top:' + nav_padding('dark')
            + ';padding-bottom:' + nav_padding('dark') + '}'
            '#quarto-content{margin:0}section.level2{margin:0;padding:0}figure{margin:0}'
            'img.handbook-raster{display:block;width:80px;height:80px}'
        )
        markup = (
            '<header id="quarto-header"><nav class="navbar" style="height:20px">Theme</nav></header>'
            '<main id="quarto-content"><section class="level2"><h2>Heading</h2>'
            '<figure class="quarto-figure handbook-raster">'
            '<img class="handbook-raster" alt="fixture" src="data:image/png;base64,' + image + '">'
            '</figure>'
            '<div class="callout callout-warning">'
            '<figure class="quarto-figure handbook-raster">'
            '<img class="handbook-raster" alt="callout fixture" src="data:image/png;base64,' + image + '">'
            '</figure></div></section></main>'
        )
        stylesheet = (
            '<style>:root{' + design.css_variables('light') + '}body.quarto-dark{'
            + design.css_variables('dark') + '}' + design.book_layout_css() + design.reading_css()
            + layout + '</style>'
        )

        def pixel(page, x, y):
            png = base64.b64encode(page.screenshot()).decode()
            script = """async ([png,x,y])=>{
              const bitmap=await createImageBitmap(await(await fetch('data:image/png;base64,'+png)).blob());
              const canvas=document.createElement('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
              const context=canvas.getContext('2d');context.drawImage(bitmap,0,0);
              return [...context.getImageData(x,y,1,1).data].slice(0,3);
            }"""
            return page.evaluate(script, [png, round(x), round(y)])

        def chrome(page):
            return (page.locator('#quarto-header').bounding_box()['height'],
                    page.locator('#quarto-content').bounding_box()['y'])

        def show(page, scheme):
            page.locator('body').evaluate('(e,scheme)=>e.classList.add("quarto-"+scheme)', scheme)
            page.wait_for_timeout(motion['reveal_ms'] + 400)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            loaded = {}
            for scheme in ('light', 'dark'):
                page = browser.new_page(viewport={'width': 800, 'height': 600})
                page.set_content(stylesheet + markup)
                show(page, scheme)
                self.assertEqual(
                    page.locator('section.level2').evaluate('e=>getComputedStyle(e).transform'), 'none'
                )
                box = page.locator('img.handbook-raster').first.bounding_box()
                got = pixel(page, box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
                expected = colour(tokens['color']['canvas'][scheme])
                tolerance = 2 if scheme == 'dark' else 0
                self.assertLessEqual(
                    max(abs(a - b) for a, b in zip(got, expected)), tolerance,
                    (scheme, got, expected),
                )
                if scheme == 'light':
                    # The canvas rule excludes a figure inside a callout: the
                    # callout tint must show through, not the page canvas.
                    box = page.locator('.callout img.handbook-raster').bounding_box()
                    got = pixel(page, box['x'] + box['width'] / 2,
                                box['y'] + box['height'] / 2)
                    expected = colour(tokens['callout']['warning']['tint']['light'])
                    self.assertLessEqual(
                        max(abs(a - b) for a, b in zip(got, expected)), 1,
                        (scheme, 'callout', got, expected),
                    )
                loaded[scheme] = chrome(page)
                page.close()
            # Mid-reveal the figure is translucent and isolates its raster: the white
            # backing must still blend with the canvas, not flash white first.
            page = browser.new_page(viewport={'width': 800, 'height': 600})
            page.set_content(stylesheet + markup)
            # Frozen from the start, so a loaded machine cannot finish the reveal first.
            page.add_style_tag(content='main figure{animation-play-state:paused!important}')
            page.locator('body').evaluate('e=>e.classList.add("quarto-light")')
            page.wait_for_function(
                "document.getAnimations().some(a=>a.effect&&a.effect.target&&a.effect.target.tagName==='FIGURE')"
            )
            paused = page.evaluate(
                """(ms)=>{const running=document.getAnimations().filter(a=>a.effect&&a.effect.target
                  &&a.effect.target.tagName==='FIGURE');
                  running.forEach(a=>{a.pause();a.currentTime=ms/2});return running.length}""",
                motion['reveal_ms'],
            )
            self.assertGreater(paused, 0)
            self.assertLess(float(page.locator('figure').first.evaluate('e=>getComputedStyle(e).opacity')), 1)
            box = page.locator('img.handbook-raster').first.bounding_box()
            got = pixel(page, box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
            expected = colour(tokens['color']['canvas']['light'])
            self.assertLessEqual(max(abs(a - b) for a, b in zip(got, expected)), 1, (got, expected))
            page.close()
            self.assertAlmostEqual(loaded['light'][0], loaded['dark'][0], delta=0.5)
            self.assertAlmostEqual(loaded['light'][1], loaded['dark'][1], delta=0.5)

            page = browser.new_page(viewport={'width': 800, 'height': 600})
            page.set_content(stylesheet + markup)
            show(page, 'light')
            before = chrome(page)
            page.locator('body').evaluate(
                'e=>{e.classList.remove("quarto-light");e.classList.add("quarto-dark")}'
            )
            page.wait_for_timeout(100)
            after = chrome(page)
            self.assertAlmostEqual(before[0], after[0], delta=0.5)
            self.assertAlmostEqual(before[1], after[1], delta=0.5)
            browser.close()


@unittest.skipUnless(shutil.which('quarto'), 'Quarto renders the theme fixture')
class ThemeTransitionBrowserTests(unittest.TestCase):
    """The theme toggle reveals the new scheme from the button, or switches instantly."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        style = design.book_theme_css() + design.book_layout_css() + design.reading_css()
        config = {
            'project': {'type': 'website', 'output-dir': '_site'},
            'website': {'title': 'Theme fixture',
                        'navbar': {'title': 'Theme fixture'}},
            'format': {'html': {
                'theme': {'light': ['cosmo'], 'dark': ['darkly']},
                'include-in-header': [{'text': '<style>' + style + '</style>'}],
                'include-after-body': [{
                    'text': '<script id="handbook-theme-transition">'
                            + design.theme_transition_js() + '</script>'},
                    {'text': '<script id="handbook-page-transition">'
                             + design.page_transition_js() + '</script>'}],
            }},
        }
        (root / '_quarto.yml').write_text(
            yaml.safe_dump(config, sort_keys=True), encoding='utf-8')
        (root / 'figure.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="150" '
            'viewBox="0 0 300 150"><rect width="300" height="150" fill="#ffffff"/>'
            '<rect x="40" y="30" width="220" height="90" fill="#f4f1ea" '
            'stroke="#00665f" stroke-width="4"/></svg>', encoding='utf-8')
        (root / 'index.qmd').write_text(
            '# Theme fixture\n\nA cream reading page with a figure.\n\n'
            '<a id="next-page" href="next.html">Next page</a> '
            '<a id="hash-anchor" href="#figure">Figure</a>\n\n'
            '<figure id="figure" class="quarto-figure handbook-raster">'
            '<img src="figure.svg" class="handbook-raster" alt="A figure">'
            '<figcaption>Figure 1. A cream figure.</figcaption></figure>\n',
            encoding='utf-8')
        (root / 'next.qmd').write_text(
            '# Next page\n\n[Moved content](index.html).\n', encoding='utf-8')
        subprocess.run(['quarto', 'render', '.', '--to', 'html', '--no-execute'],
                       cwd=root, check=True, capture_output=True)
        cls.site = root / '_site'

    @staticmethod
    def instrument(page):
        page.add_init_script("""window.__themeTransitionCalls = 0;
          const original = Document.prototype.startViewTransition;
          if (original) {
            Document.prototype.startViewTransition = function (...args) {
              window.__themeTransitionCalls += 1;
              return original.apply(this, args);
            };
          }""")

    @staticmethod
    def page_transition_instrument(page):
        page.add_init_script("""window.__pageReveal = null;
          window.__pageAnims = [];
          window.__themeTransitionCalls = 0;
          const original = Document.prototype.startViewTransition;
          if (original) {
            Document.prototype.startViewTransition = function (...args) {
              window.__themeTransitionCalls += 1;
              return original.apply(this, args);
            };
          }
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
          });""")

    @staticmethod
    def light(page):
        page.evaluate("localStorage.setItem('quarto-color-scheme','default')")
        page.reload()
        page.evaluate('document.fonts.ready')

    def test_theme_reveal_persists_and_keyboard_activates(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        self.assertIn('id="handbook-theme-transition"',
                      (self.site / 'index.html').read_text())
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                                              color_scheme='light')
                page = context.new_page()
                self.instrument(page)
                page.goto(f'{base}/index.html')
                self.light(page)
                self.assertFalse(page.evaluate('document.body.classList.contains("quarto-dark")'))
                toggle = page.locator('.quarto-color-scheme-toggle').first
                toggle.click()
                page.wait_for_function('window.__themeTransitionCalls === 1')
                self.assertTrue(page.evaluate(
                    'document.documentElement.classList.contains("handbook-theme-transition")'))
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector("#quarto-document-content"))'
                    '.viewTransitionName'), 'none')
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                self.assertTrue(page.evaluate('document.body.classList.contains("quarto-dark")'))
                self.assertEqual(toggle.get_attribute('aria-checked'), 'true')
                page.wait_for_timeout(600)
                page.wait_for_function(
                    '!document.documentElement.classList.contains("handbook-theme-transition")')
                page.reload()
                page.evaluate('document.fonts.ready')
                self.assertTrue(page.evaluate('document.body.classList.contains("quarto-dark")'))
                toggle = page.locator('.quarto-color-scheme-toggle').first
                self.assertEqual(toggle.get_attribute('aria-checked'), 'true')
                toggle.focus()
                page.keyboard.press('Enter')
                page.wait_for_function('window.__themeTransitionCalls === 1')
                page.wait_for_function('!document.body.classList.contains("quarto-dark")')
                self.assertFalse(page.evaluate('document.body.classList.contains("quarto-dark")'))
                page.wait_for_function(
                    '!document.documentElement.classList.contains("handbook-theme-transition")')
                page.keyboard.press('Space')
                page.wait_for_function('window.__themeTransitionCalls === 2')
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                self.assertTrue(page.evaluate('document.body.classList.contains("quarto-dark")'))
                context.close()

                reduced = browser.new_context(viewport={'width': 390, 'height': 844},
                                               color_scheme='light', reduced_motion='reduce')
                page = reduced.new_page()
                self.instrument(page)
                page.goto(f'{base}/index.html')
                self.light(page)
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                self.assertEqual(page.evaluate('window.__themeTransitionCalls'), 0)
                reduced.close()
            finally:
                browser.close()

    def test_content_only_page_transition_and_theme_after_navigation(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 1280, 'height': 900},
                                              color_scheme='light')
                page = context.new_page()
                self.page_transition_instrument(page)
                page.goto(f'{base}/index.html')
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector("#quarto-document-content"))'
                    '.viewTransitionName'), 'handbook-content')
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector(".navbar"))'
                    '.viewTransitionName'), 'none')
                page.locator('#next-page').click()
                page.wait_for_url('**/next.html')
                page.wait_for_function('window.__pageReveal === "vt"')
                page.wait_for_function('window.__pageAnims.length > 0')
                animations = page.evaluate('window.__pageAnims')
                by_pseudo = {item['pseudo']: item for item in animations}
                self.assertEqual(by_pseudo['::view-transition-old(handbook-content)']['name'],
                                 'handbook-page-out')
                self.assertEqual(by_pseudo['::view-transition-old(handbook-content)']['duration'],
                                 150)
                self.assertNotIn('::view-transition-old(root)', by_pseudo)
                self.assertNotIn('::view-transition-new(root)', by_pseudo)
                before = page.evaluate('document.body.classList.contains("quarto-dark")')
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_function('window.__themeTransitionCalls === 1')
                page.wait_for_function(
                    f'document.body.classList.contains("quarto-dark") === {str(not before).lower()}')
                context.close()

                reduced = browser.new_context(viewport={'width': 390, 'height': 844},
                                               color_scheme='light', reduced_motion='reduce')
                page = reduced.new_page()
                self.page_transition_instrument(page)
                page.goto(f'{base}/index.html')
                page.locator('#next-page').click()
                page.wait_for_url('**/next.html')
                page.wait_for_function('window.__pageReveal === "none"')
                page.wait_for_timeout(100)
                self.assertEqual(page.evaluate('window.__pageAnims'), [])
                self.assertEqual(page.evaluate(
                    'getComputedStyle(document.querySelector("#quarto-document-content"))'
                    '.viewTransitionName'), 'none')
                reduced.close()

                firefox = playwright.firefox.launch()
                try:
                    context = firefox.new_context(viewport={'width': 390, 'height': 844})
                    page = context.new_page()
                    self.page_transition_instrument(page)
                    page.goto(f'{base}/index.html')
                    page.locator('#next-page').click()
                    page.wait_for_url('**/next.html')
                    self.assertEqual(page.locator('h1').inner_text(), 'Next page')
                    self.assertIsNone(page.evaluate('window.__pageReveal'))
                    context.close()
                finally:
                    firefox.close()
            finally:
                browser.close()

    def test_hash_link_does_not_start_a_page_transition(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 390, 'height': 844})
                page = context.new_page()
                self.page_transition_instrument(page)
                page.goto(f'{base}/index.html')
                page.locator('#hash-anchor').click()
                page.wait_for_url('**/#figure')
                page.wait_for_load_state('load')
                self.assertIn(page.evaluate('window.__pageReveal'), (None, 'none'))
                self.assertEqual(page.evaluate('window.__pageAnims'), [])
                context.close()
            finally:
                browser.close()

    def test_throwing_view_transition_resets_the_guard(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                                              color_scheme='light')
                page = context.new_page()
                page.add_init_script("""window.__throwOnce = true;
                  const original = Document.prototype.startViewTransition;
                  Document.prototype.startViewTransition = function (...args) {
                    if (window.__throwOnce) {
                      window.__throwOnce = false;
                      throw new Error('no transition');
                    }
                    return original.apply(this, args);
                  };""")
                page.goto(f'{base}/index.html')
                self.light(page)
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                self.assertFalse(page.evaluate(
                    'document.documentElement.classList.contains("handbook-theme-transition")'))
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_function('!document.body.classList.contains("quarto-dark")')
                context.close()
            finally:
                browser.close()

    def test_figure_keeps_its_canvas_during_the_reveal(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        tokens = design.load_tokens()['color']['canvas']
        canvas = [tuple(int(tokens[scheme][index:index + 2], 16) for index in (1, 3, 5))
                  for scheme in ('light', 'dark')]
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                                              color_scheme='light')
                page = context.new_page()
                page.goto(f'{base}/index.html')
                self.light(page)
                figure = page.locator('figure').first
                box = figure.bounding_box()
                page.locator('.quarto-color-scheme-toggle').first.click()
                page.wait_for_timeout(120)
                shot = page.screenshot(clip={'x': box['x'] + 12, 'y': box['y'] + 12,
                                             'width': 1, 'height': 1})
                pixel = tuple(png_pixels(shot)[:3])
                self.assertTrue(
                    any(all(abs(a - b) <= 8 for a, b in zip(pixel, expected))
                        for expected in canvas),
                    f'{pixel} is not the cream or dark canvas {canvas}')
                context.close()
            finally:
                browser.close()


class PhoneTableBrowserTests(unittest.TestCase):
    """The reading-site table policy on phones in Chromium, Firefox and WebKit."""

    ENGINES = ('chromium', 'firefox', 'webkit')

    SHORT = (
        '<table class="table"><thead><tr><th>Role</th><th>Owner</th><th>Status</th>'
        '<th>Due</th><th>Notes</th></tr></thead><tbody><tr><td>Product</td><td>Platform</td>'
        '<td>Planned</td><td>Dec</td><td>Reviewed</td></tr></tbody></table>'
    )
    PROSE = (
        '<table class="table"><colgroup><col style="width: 20%"><col style="width: 20%">'
        '<col style="width: 20%"><col style="width: 20%"><col style="width: 20%"></colgroup>'
        '<thead><tr><th>Technique</th><th>What it examines</th><th>Finds well</th>'
        '<th>Limits</th><th>When</th></tr></thead><tbody><tr>'
        '<td>SAST</td><td>Source code or bytecode without running it</td>'
        '<td>Injection patterns, unsafe APIs, hard-coded secrets</td>'
        '<td>False positives; no runtime or configuration context</td>'
        '<td>On every change in CI</td></tr></tbody></table>'
    )
    WIDE = (
        '<table class="table"><thead><tr><th>Activity</th>'
        + ''.join(f'<th>Role {index}</th>' for index in range(8))
        + '</tr></thead><tbody><tr><td>Business outcomes and priorities</td>'
        + ''.join('<td>C</td>' for _ in range(8))
        + '</tr></tbody></table>'
    )
    BARE = (
        '<table class="table"><thead><tr><th>Bare role</th>'
        + ''.join(f'<th>Bare {index}</th>' for index in range(5))
        + '</tr></thead><tbody><tr><td>Bare content</td>'
        + ''.join('<td>C</td>' for _ in range(5))
        + '</tr></tbody></table>'
    )
    CALLOUT = '<div class="callout callout-note"><div class="callout-body">' + BARE + '</div></div>'

    @classmethod
    def float_table(cls, markup, name):
        """The float wrapper the reading site emits around a captioned table."""
        return (
            f'<figure class="quarto-float quarto-float-tbl figure">'
            f'<div aria-describedby="cap-{name}">{markup}</div>'
            f'<figcaption id="cap-{name}">Table {name}</figcaption></figure>'
        )

    @classmethod
    def page_markup(cls, *tables, scheme='light'):
        layout = (
            'html{box-sizing:border-box}*,*::before,*::after{box-sizing:inherit}'
            'body{margin:0;background:var(--canvas);color:var(--text);font-family:var(--font-sans)}'
            '#quarto-document-content{max-width:1300px;margin:0 auto;padding-inline:22.5px}'
            'figure{margin:0}'
        )
        stylesheet = (
            '<style>:root{' + design.css_variables('light') + '}'
            + 'body.quarto-dark{' + design.css_variables('dark') + '}'
            + design.book_layout_css() + design.reading_css() + layout + '</style>'
        )
        body = (
            f'<body class="quarto-{scheme}">'
            + '<main id="quarto-document-content">' + ''.join(tables) + '</main></body>'
        )
        marked, _ = mark_table_scrollers_html(body)
        script = f'<script>{design.table_scrollers_js()}</script>'
        return stylesheet + marked.replace('</body>', script + '</body>', 1)

    @staticmethod
    def table_states(page):
        return page.evaluate(
            '''() => [...document.querySelectorAll('.handbook-table-scroller')].map(wrapper => ({
              overflow: wrapper.scrollWidth - wrapper.clientWidth,
              tabindex: wrapper.getAttribute('tabindex'),
              role: wrapper.getAttribute('role'),
              label: wrapper.getAttribute('aria-label'),
            }))''')

    @staticmethod
    def wait_for_table_marks(page, timeout=10000):
        """Wait until table-scrollers.js has marked every wrapper for the current layout."""
        page.wait_for_function(
            '''() => {
              const wrappers = [...document.querySelectorAll('.handbook-table-scroller')];
              if (!wrappers.length) return false;
              return wrappers.every((wrapper) => {
                const overflowing = wrapper.scrollWidth - wrapper.clientWidth > 1;
                const tabindex = wrapper.getAttribute('tabindex');
                const role = wrapper.getAttribute('role');
                return overflowing
                  ? tabindex === '0' && role === 'region'
                  : tabindex === null && role === null;
              });
            }''',
            timeout=timeout)

    @staticmethod
    def short_word_breaks(page, index):
        """Words of up to 12 letters whose range paints on more than one line box."""
        return page.evaluate(
            """index => {
              const breaker = /[A-Za-z]+/g;
              const split = (root) => {
                const found = [];
                const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
                let node;
                while ((node = walker.nextNode())) {
                  let match;
                  while ((match = breaker.exec(node.nodeValue))) {
                    if (match[0].length > 12) continue;
                    const range = document.createRange();
                    range.setStart(node, match.index);
                    range.setEnd(node, match.index + match[0].length);
                    const tops = new Set([...range.getClientRects()]
                      .filter(r => r.width > 0 && r.height > 0).map(r => Math.round(r.top)));
                    if (tops.size > 1) found.push(match[0]);
                  }
                  breaker.lastIndex = 0;
                }
                return found;
              };
              const table = document.querySelectorAll('table')[index];
              return {
                cells: [...table.querySelectorAll('td')].flatMap(split),
                headers: [...table.querySelectorAll('th')].flatMap(split),
              };
            }""",
            index,
        )

    @staticmethod
    def pixel(page, point):
        """The RGB of one rendered pixel; headless screenshots still paint the backgrounds."""
        data = page.screenshot(clip={'x': point[0], 'y': point[1], 'width': 1, 'height': 1})
        return tuple(png_pixels(data)[:3])

    def assert_surface(self, pixel, surface, message=''):
        self.assertTrue(
            all(abs(actual - expected) <= 4 for actual, expected in zip(pixel, surface)),
            f'{message}: {pixel} is not the surface {surface}')

    def assert_shadow(self, pixel, surface, message=''):
        self.assertGreater(
            max(abs(actual - expected) for actual, expected in zip(pixel, surface)), 8,
            f'{message}: {pixel} carries no shadow over the surface {surface}')

    def test_only_overflowing_table_wrappers_are_tab_stops(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        markup = self.page_markup(
            self.float_table(self.SHORT, '1'),
            self.float_table(self.PROSE, '2'),
            self.float_table(self.WIDE, '3'),
            self.BARE,
            self.CALLOUT,
        )
        with sync_playwright() as playwright:
            for engine in self.ENGINES:
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        page = browser.new_page(viewport={'width': 1280, 'height': 1200},
                                                reduced_motion='reduce')
                        page.set_content(markup)
                        self.wait_for_table_marks(page)
                        states = self.table_states(page)
                        self.assertEqual(len(states), 5)
                        for state in states:
                            with self.subTest(engine=engine, width=1280,
                                              label=state['label']):
                                self.assertIsNone(state['tabindex'])
                                self.assertIsNone(state['role'])
                        page.set_viewport_size({'width': 390, 'height': 1200})
                        self.wait_for_table_marks(page)
                        states = self.table_states(page)
                        self.assertEqual(
                            sum(1 for state in states if state['overflow'] > 1), 4)
                        for state in states:
                            with self.subTest(engine=engine, width=390,
                                              label=state['label']):
                                if state['overflow'] > 1:
                                    self.assertEqual(state['tabindex'], '0')
                                    self.assertEqual(state['role'], 'region')
                                else:
                                    self.assertIsNone(state['tabindex'])
                                    self.assertIsNone(state['role'])
                        labels = {state['label'] for state in states}
                        self.assertIn('Table 3', labels)
                        self.assertIn('Bare role', labels)
                        self.assertEqual(
                            sum(1 for state in states if state['label'] == 'Bare role'), 2)
                        # The bare table's wrapper is a stop, scrolls with ArrowRight and
                        # reaches its last header independently of the text policy.
                        wrappers = page.locator('.handbook-table-scroller')
                        bare = wrappers.nth(3)
                        self.assertEqual(bare.get_attribute('aria-label'), 'Bare role')
                        bare.focus()
                        page.wait_for_timeout(150)
                        self.assertTrue(bare.evaluate('e=>document.activeElement === e'))
                        bare.evaluate('e=>e.scrollLeft = 0')
                        for _ in range(5):
                            bare.press('ArrowRight')
                            page.wait_for_timeout(100)
                            if bare.evaluate('e=>e.scrollLeft') > 0:
                                break
                        self.assertGreater(bare.evaluate('e=>e.scrollLeft'), 0)
                        bare.evaluate('e=>e.scrollLeft = e.scrollWidth')
                        last = page.locator('table').nth(3).locator('th').last
                        wrapper_box, last_box = bare.bounding_box(), last.bounding_box()
                        self.assertLessEqual(
                            last_box['x'] + last_box['width'],
                            wrapper_box['x'] + wrapper_box['width'] + 1)
                        self.assertGreaterEqual(last_box['x'], wrapper_box['x'] - 1)
                        # A table resize re-marks its wrapper, never the table itself.
                        short = page.locator('.handbook-table-scroller').first
                        short.evaluate(
                            "e => { e.querySelector('td').style.minWidth = '600px'; }")
                        self.wait_for_table_marks(page)
                        state = short.evaluate(
                            '''e => ({overflow: e.scrollWidth - e.clientWidth,
                                      tabindex: e.getAttribute('tabindex'),
                                      role: e.getAttribute('role')})''')
                        self.assertGreater(state['overflow'], 1)
                        self.assertEqual(state['tabindex'], '0')
                        self.assertEqual(state['role'], 'region')
                        self.assertIsNone(
                            short.locator('table').get_attribute('tabindex'))
                        self.assertIsNone(short.locator('table').get_attribute('role'))
                        # Back to desktop: the stops are removed again.
                        page.set_viewport_size({'width': 1280, 'height': 1200})
                        self.wait_for_table_marks(page)
                        states = self.table_states(page)
                        for state in states:
                            with self.subTest(engine=engine, width=1280,
                                              label=state['label']):
                                self.assertIsNone(state['tabindex'])
                                self.assertIsNone(state['role'])
                        page.close()
                    finally:
                        browser.close()

    def test_phone_tables_keep_surface_rows_whole_words_and_the_scroll_shadow(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright is installed by the edition-preview job')
        tokens = design.load_tokens()
        self.assertGreaterEqual(tokens['web']['table_phone_px'], 12.5)
        surface = {
            scheme: tuple(int(tokens['color']['surface'][scheme].lstrip('#')[index:index + 2], 16)
                          for index in (0, 2, 4))
            for scheme in ('light', 'dark')
        }
        markup = self.page_markup(
            self.float_table(self.SHORT, '1'),
            self.float_table(self.PROSE, '2'),
            self.float_table(self.WIDE, '3'),
        )
        with sync_playwright() as playwright:
            for engine in self.ENGINES:
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        # Text, words, transparent rows and the surface pixel.
                        for scheme in ('light', 'dark'):
                            for width in (390, 360):
                                page = browser.new_page(viewport={'width': width, 'height': 1200},
                                                  reduced_motion='reduce')
                                page.set_content(
                                    self.page_markup(
                                        self.float_table(self.SHORT, '1'),
                                        self.float_table(self.PROSE, '2'),
                                        self.float_table(self.WIDE, '3'),
                                        scheme=scheme))
                                tables = page.locator('table')
                                self.assertEqual(
                                    page.evaluate('document.documentElement.scrollWidth'), width)
                                for index in range(tables.count()):
                                    table = tables.nth(index)
                                    self.assertEqual(
                                        table.evaluate('e=>getComputedStyle(e).fontSize'), '13px')
                                    self.assertEqual(
                                        table.evaluate('e=>getComputedStyle(e).display'), 'table')
                                    # The scroller hugs its table and scrolls only sideways, so no
                                    # band or scrollbar can hide the last row (change 0139).
                                    hug = table.evaluate(
                                        "e=>{const s=e.closest('.handbook-table-scroller');if(!s)return null;"
                                        "return [Math.round(s.getBoundingClientRect().bottom-e.getBoundingClientRect().bottom),"
                                        "getComputedStyle(s).overflowY]}")
                                    if hug is not None:
                                        self.assertEqual(hug, [0, 'hidden'])
                                    cell = table.locator('td').first
                                    self.assertEqual(
                                        cell.evaluate('e=>getComputedStyle(e).overflowWrap'),
                                        'break-word')
                                    self.assertEqual(
                                        cell.evaluate('e=>getComputedStyle(e).hyphens'), 'manual')
                                    header = table.locator('th').first
                                    self.assertEqual(
                                        header.evaluate('e=>getComputedStyle(e).overflowWrap'),
                                        'normal')
                                    self.assertEqual(
                                        header.evaluate('e=>getComputedStyle(e).hyphens'), 'manual')
                                    # HUB-DEC-042 reads through the transparent phone cells: the
                                    # wrapper's surface shows in the body row.
                                    self.assertEqual(
                                        cell.evaluate('e=>getComputedStyle(e).backgroundColor'),
                                        'rgba(0, 0, 0, 0)')
                                    breaks = self.short_word_breaks(page, index)
                                    self.assertEqual(breaks['cells'], [])
                                    self.assertEqual(breaks['headers'], [])
                                # Pixel sample: a body cell in the middle of the fitting table.
                                box = tables.first.locator('td').nth(1).bounding_box()
                                point = (round(box['x'] + box['width'] / 2),
                                         round(box['y'] + box['height'] - 3))
                                self.assert_surface(self.pixel(page, point), surface[scheme],
                                                    f'{engine} {scheme} {width}')
                                page.close()

                        # Scroll reach, fit, focus and ArrowRight in this engine.
                        page = browser.new_page(viewport={'width': 390, 'height': 1200},
                                                reduced_motion='reduce')
                        page.set_content(markup)
                        wrappers = page.locator('div[aria-describedby]')
                        self.assertEqual(wrappers.count(), 3)
                        self.assertEqual(wrappers.nth(2).get_attribute('tabindex'), '0')
                        self.assertEqual(wrappers.nth(2).get_attribute('role'), 'region')
                        self.assertEqual(wrappers.nth(2).get_attribute('aria-label'), 'Table 3')
                        short, wide = wrappers.nth(0), wrappers.nth(2)
                        self.assertLessEqual(
                            short.evaluate('e=>e.scrollWidth - e.clientWidth'), 0)
                        self.assertGreater(
                            wide.evaluate('e=>e.scrollWidth - e.clientWidth'), 0)
                        wide.evaluate('e=>e.scrollLeft = e.scrollWidth')
                        last = page.locator('table').nth(2).locator('th').last
                        wrapper_box, last_box = wide.bounding_box(), last.bounding_box()
                        self.assertLessEqual(
                            last_box['x'] + last_box['width'],
                            wrapper_box['x'] + wrapper_box['width'] + 1)
                        self.assertGreaterEqual(last_box['x'], wrapper_box['x'] - 1)
                        wide.evaluate('e=>e.scrollLeft = 0')
                        wide.focus()
                        page.wait_for_timeout(200)
                        self.assertTrue(wide.evaluate('e=>document.activeElement === e'))
                        for _ in range(5):
                            wide.press('ArrowRight')
                            page.wait_for_timeout(100)
                            if wide.evaluate('e=>e.scrollLeft') > 0:
                                break
                        self.assertGreater(wide.evaluate('e=>e.scrollLeft'), 0)
                        self.assertEqual(
                            wide.evaluate('e=>getComputedStyle(e).outlineStyle'), 'solid')
                        page.close()

                        # Shadows: a fitting table shows none; a wide table shades only the
                        # side with hidden content. The table is hidden so only the wrapper
                        # background is sampled.
                        for scheme in ('light', 'dark'):
                            for width, fitting, edges in ((390, True, None),
                                                          (390, False, ('start', 'mid', 'end'))):
                                page = browser.new_page(viewport={'width': width,
                                                                  'height': 1200},
                                                         reduced_motion='reduce')
                                page.set_content(
                                    self.page_markup(
                                        self.float_table(self.SHORT, '1'),
                                        self.float_table(self.PROSE, '2'),
                                        self.float_table(self.WIDE, '3'),
                                        scheme=scheme))
                                page.add_style_tag(content='table{visibility:hidden}')
                                if fitting:
                                    wrapper = page.locator('div[aria-describedby]').first
                                    states = ('start',)
                                else:
                                    wrapper = page.locator('div[aria-describedby]').nth(2)
                                    states = edges
                                box = wrapper.bounding_box()
                                points = {
                                    'left': (round(box['x'] + 3), round(box['y'] + 30)),
                                    'right': (round(box['x'] + box['width'] - 4),
                                              round(box['y'] + 30)),
                                }
                                for state in states:
                                    if state == 'start':
                                        wrapper.evaluate('e=>e.scrollLeft = 0')
                                    elif state == 'mid':
                                        wrapper.evaluate(
                                            'e=>e.scrollLeft = (e.scrollWidth - e.clientWidth) / 2')
                                    else:
                                        wrapper.evaluate('e=>e.scrollLeft = e.scrollWidth')
                                    page.wait_for_timeout(50)
                                    left = self.pixel(page, points['left'])
                                    right = self.pixel(page, points['right'])
                                    label = f'{engine} {scheme} {width} {state}'
                                    if fitting:
                                        self.assert_surface(left, surface[scheme], label + ' left')
                                        self.assert_surface(right, surface[scheme], label + ' right')
                                    elif state == 'start':
                                        self.assert_surface(left, surface[scheme], label + ' left')
                                        self.assert_shadow(right, surface[scheme], label + ' right')
                                    elif state == 'mid':
                                        self.assert_shadow(left, surface[scheme], label + ' left')
                                        self.assert_shadow(right, surface[scheme], label + ' right')
                                    else:
                                        self.assert_shadow(left, surface[scheme], label + ' left')
                                        self.assert_surface(right, surface[scheme], label + ' right')
                                page.close()

                        # At tablet and desktop widths the phone policy is off: the released
                        # values, and the wrapper is not a shadow surface.
                        for width in (768, 1280):
                            page = browser.new_page(viewport={'width': width, 'height': 900},
                                                  reduced_motion='reduce')
                            page.set_content(markup)
                            table = page.locator('table').first
                            self.assertEqual(
                                table.evaluate('e=>getComputedStyle(e).fontSize'), '14px')
                            self.assertEqual(
                                table.evaluate('e=>getComputedStyle(e).display'), 'table')
                            self.assertEqual(
                                table.evaluate('e=>getComputedStyle(e).overflowX'), 'hidden')
                            self.assertEqual(
                                table.evaluate('e=>getComputedStyle(e).backgroundImage'), 'none')
                            self.assertEqual(
                                page.locator('thead th').first.evaluate(
                                    'e=>getComputedStyle(e).padding'), '8.8px 12px')
                            self.assertEqual(
                                page.locator('tbody td').first.evaluate(
                                    'e=>getComputedStyle(e).backgroundColor'),
                                'rgb(255, 253, 248)')
                            wrapper = page.locator('div[aria-describedby]').first
                            self.assertEqual(
                                wrapper.evaluate('e=>getComputedStyle(e).display'), 'block')
                            self.assertEqual(
                                wrapper.evaluate('e=>getComputedStyle(e).backgroundImage'), 'none')
                            self.assertIsNone(wrapper.get_attribute('tabindex'))
                            self.assertIsNone(wrapper.get_attribute('role'))
                            page.close()
                    finally:
                        browser.close()



@unittest.skipUnless(shutil.which('quarto'), 'Quarto renders the book fixture')
class SidebarAndPhoneBrowserTests(unittest.TestCase):
    """Book sidebar option A and the phone reading bars (change 0121)."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('Playwright is installed by the edition-preview job')
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name) / 'book'
        root.mkdir()
        config = {
            'project': {'type': 'book', 'output-dir': '_site'},
            'book': {
                'title': 'Probe Book',
                'chapters': [
                    'index.qmd',
                    {'part': 'Start here', 'chapters': ['front.qmd', 'intro.qmd']},
                    {'part': 'Chapters', 'chapters': ['one.qmd', 'two.qmd', 'three.qmd']},
                    'references.qmd',
                ],
                # Appendix c lives in a subfolder: read marks are per site, not per folder (0150).
                'appendices': ['a.qmd', 'b.qmd', 'more/c.qmd'],
            },
            'format': {'html': {
                'theme': {'light': ['cosmo'], 'dark': ['darkly']},
                'respect-user-color-scheme': True}},
        }
        body = 'Long paragraph. ' * 120
        (root / 'more').mkdir()
        (root / 'figure.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="150" '
            'viewBox="0 0 300 150"><rect width="300" height="150" fill="#ffffff"/>'
            '<rect x="40" y="30" width="220" height="90" fill="#f4f1ea" '
            'stroke="#00665f" stroke-width="4"/></svg>', encoding='utf-8')
        figure = ('<figure id="cream-figure" class="quarto-figure handbook-raster">'
                  '<img src="figure.svg" class="handbook-raster" alt="A cream figure">'
                  '<figcaption>Figure 1. A cream figure.</figcaption></figure>\n\n')
        for name in ('index', 'front', 'intro', 'one', 'two', 'three', 'a', 'b', 'more/c'):
            start = f'# {name}\n\n' + (figure if name == 'three' else '')
            (root / f'{name}.qmd').write_text(f'{start}{body}\n\n## Section\n\n{body}\n',
                                              encoding='utf-8')
        # Page two is a chapter with five sections, each with a callout (change 0142).
        callout = '::: {.callout-note}\n## Note\n\nA callout that the scroll reveal animates.\n:::\n\n'
        (root / 'two.qmd').write_text('# two\n\n' + ''.join(
            f'## Part {n}\n\n{body}\n\n{callout}{body}\n\n' for n in range(1, 6)), encoding='utf-8')
        (root / 'references.qmd').write_text(
            '# references\n\nShort page.\n\n## Section\n\nShort section.\n', encoding='utf-8')
        style = design.book_theme_css() + design.book_layout_css() + design.reading_css()
        nav = (support.ASSETS / 'html/reading-nav.js').read_text()
        palette = (support.ASSETS / 'html/search-palette.js').read_text()
        # Files, not inline text: Quarto passes inline includes to Pandoc as one argument, and the
        # whole chrome passes the operating system's per-argument limit.
        (root / 'chrome-head.html').write_text('<style>' + style + '</style>', encoding='utf-8')
        (root / 'chrome-body.html').write_text(
            '<script id="handbook-reading-nav">' + nav + '</script>'
            + '<script id="handbook-search-palette">' + palette + '</script>'
            + '<script id="handbook-theme-transition">' + design.theme_transition_js() + '</script>'
            + '<script id="handbook-page-transition">' + design.page_transition_js() + '</script>',
            encoding='utf-8')
        config['format']['html']['include-in-header'] = [{'file': 'chrome-head.html'}]
        config['format']['html']['include-after-body'] = [{'file': 'chrome-body.html'}]
        (root / '_quarto.yml').write_text(yaml.safe_dump(config, sort_keys=True), encoding='utf-8')
        subprocess.run(['quarto', 'render', '.', '--to', 'html', '--no-execute'],
                       cwd=root, check=True, capture_output=True)
        cls.site = root / '_site'
        site_chrome.apply_book_site(cls.site)
        two = cls.site / 'two.html'
        track = (support.ASSETS / 'html/chapter-header.js').read_text()
        two.write_text(chapter_header_html(two.read_text(encoding='utf-8'), kind='chapter', number=2, total=3)
                       .replace('</body>', f'<script id="handbook-chapter-track">{track}</script></body>'),
                       encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def _page(self, browser, base, name='three.html', width=1280, height=844,
              reduced='reduce'):
        context = browser.new_context(viewport={'width': width, 'height': height},
                                      reduced_motion=reduced, color_scheme='light')
        page = context.new_page()
        page.goto(f'{base}/{name}')
        page.evaluate('document.fonts.ready')
        return context, page

    def test_phone_section_dots_follow_the_reader_and_a_jump_never_hides_text(self):
        # Change 0142: the dots appear under the phone bar once the chapter card has scrolled
        # away, follow the current section, and a jump after a resize leaves nothing invisible.
        # The experimental flag turns on the view-trigger reveal that Chrome and Edge ship.
        from playwright.sync_api import sync_playwright
        hidden = """() => [...document.querySelectorAll('main section, main .callout, main p')]
            .filter((element) => { const box = element.getBoundingClientRect();
              if (box.bottom <= 0 || box.top >= innerHeight || !box.width) return false;
              let alpha = 1; for (let node = element; node; node = node.parentElement)
                alpha *= +getComputedStyle(node).opacity;
              return alpha < 0.99; }).length"""
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=['--enable-experimental-web-platform-features'])
            try:
                context, page = self._page(browser, base, name='two.html', width=1280,
                                           reduced='no-preference')
                try:
                    dots = page.locator('.handbook-section-dots')
                    self.assertEqual(dots.locator('a').count(), 5)
                    self.assertFalse(dots.is_visible())
                    page.set_viewport_size({'width': 390, 'height': 844})
                    page.wait_for_timeout(300)
                    self.assertEqual(dots.evaluate('e => getComputedStyle(e).visibility'), 'hidden')
                    for index in range(5):
                        page.evaluate('window.scrollTo(0, 0)')
                        page.wait_for_timeout(200)
                        page.locator('.handbook-track-item a').nth(index).click()
                        page.wait_for_timeout(700)
                        self.assertEqual(page.evaluate(hidden), 0, f'track link {index}')
                    page.wait_for_timeout(300)
                    self.assertEqual(dots.evaluate('e => getComputedStyle(e).visibility'), 'visible')
                    for index in (1, 3):
                        dots.locator('a').nth(index).click()
                        page.wait_for_timeout(700)
                        self.assertEqual(page.evaluate(hidden), 0, f'dot {index}')
                        self.assertEqual(dots.locator('a[aria-current]').inner_text(), dots.locator('a').nth(index).inner_text())
                        heading = page.evaluate(
                            '(i) => { const link = document.querySelectorAll(".handbook-section-dots a")[i];'
                            ' const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));'
                            ' return (target.querySelector("h2") || target).getBoundingClientRect().top; }', index)
                        self.assertGreaterEqual(heading, dots.bounding_box()['y'] + dots.bounding_box()['height'])
                    current = dots.locator('a[aria-current]')
                    self.assertNotEqual(current.evaluate('e => getComputedStyle(e).color'),
                                        current.evaluate('e => getComputedStyle(e).backgroundColor'))
                    box = dots.locator('a').first.bounding_box()
                    self.assertGreaterEqual(min(box['width'], box['height']), 24)
                    page.evaluate('window.scrollTo(0, 0)')
                    page.wait_for_timeout(400)
                    self.assertEqual(dots.evaluate('e => getComputedStyle(e).visibility'), 'hidden')
                finally:
                    context.close()
            finally:
                browser.close()

    def test_sidebar_marks_counts_current_and_progress(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base)
                try:
                    self.assertEqual(page.locator('.handbook-nav-mark').count(), 3)
                    self.assertEqual(page.locator('.handbook-nav-count').all_text_contents(),
                                     ['2', '0/3', 'A–C'])
                    self.assertEqual(page.locator('.handbook-nav-progress-count').inner_text(),
                                     '0 / 9')
                    sections = page.locator(
                        '#quarto-sidebar .sidebar-menu-container > ul > li.sidebar-item-section')
                    self.assertEqual(
                        sections.nth(1).locator('.chapter-number').all_text_contents(),
                        ['04', '05', '06'])
                    self.assertEqual(
                        sections.nth(2).locator('.chapter-number').all_text_contents(),
                        ['A', 'B', 'C'])
                    current = page.locator('.sidebar-link.active')
                    self.assertEqual(current.count(), 1)
                    self.assertEqual(current.get_attribute('aria-current'), 'page')
                    shadow = current.evaluate('e => getComputedStyle(e).boxShadow')
                    self.assertIn('inset', shadow)
                    self.assertIn('3px', shadow)
                    # The bars are built into every page; CSS hides them on a desktop width.
                    self.assertEqual(page.locator('#handbook-phone-bar').count(), 1)
                    self.assertFalse(page.locator('#handbook-phone-bar').is_visible())
                    # The cover entry repeats the book title and is dropped (finding E2).
                    self.assertEqual(page.locator(
                        '#quarto-sidebar a.sidebar-link[href$="index.html"]').count(), 0)
                finally:
                    context.close()
            finally:
                browser.close()

    def test_read_mark_after_the_end_persists_across_reload(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base)
                try:
                    page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                    page.wait_for_function(
                        "document.querySelectorAll('.handbook-nav-read').length === 1")
                    self.assertEqual(page.locator('.handbook-nav-count').all_text_contents(),
                                     ['2', '1/3', 'A–C'])
                    self.assertEqual(page.locator('.handbook-nav-progress-count').inner_text(),
                                     '1 / 9')
                    page.reload()
                    page.wait_for_function(
                        "document.querySelectorAll('.handbook-nav-read').length === 1")
                    self.assertEqual(page.locator('.handbook-nav-count').all_text_contents(),
                                     ['2', '1/3', 'A–C'])
                finally:
                    context.close()
            finally:
                browser.close()

    def test_a_short_page_is_marked_read_on_load(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base, name='references.html', height=2000)
                try:
                    page.wait_for_function(
                        "document.querySelectorAll('.handbook-nav-read').length === 1")
                    self.assertEqual(page.locator('.handbook-nav-progress-count').inner_text(),
                                     '1 / 9')
                finally:
                    context.close()
            finally:
                browser.close()

    def test_root_url_marks_the_index_link(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base, name='')
                try:
                    # The cover has no sidebar entry (finding E2), but reading it is still stored.
                    page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                    key = ("'handbook-read:' + location.pathname"
                           ".slice(0, location.pathname.lastIndexOf('/') + 1)")
                    page.wait_for_function(f'localStorage.getItem({key}) !== null')
                    stored = page.evaluate(f'JSON.parse(localStorage.getItem({key}))')
                    self.assertTrue(any(path.endswith('/index.html') for path in stored), stored)
                    self.assertEqual(page.locator('.handbook-nav-read').count(), 0)
                finally:
                    context.close()
            finally:
                browser.close()

    def test_a_page_in_a_subfolder_shows_the_marks_of_the_whole_site(self):
        # Change 0150: the marks were stored per folder, so a page read at the root showed as
        # unread from a page in a subfolder, and its mark seemed to vanish.
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base)
                try:
                    page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                    page.wait_for_function("document.querySelectorAll('.handbook-nav-read').length === 1")
                    page.goto(f'{base}/more/c.html')
                    page.wait_for_function("document.querySelectorAll('.handbook-nav-read').length >= 1")
                    read = page.locator('.handbook-nav-read a.sidebar-link').first.get_attribute('href')
                    self.assertTrue(read.endswith('three.html'), read)
                    keys = page.evaluate("Object.keys(localStorage).filter((k) => k.startsWith('handbook-read:'))")
                    self.assertEqual(len(keys), 1, keys)
                finally:
                    context.close()
            finally:
                browser.close()

    def test_marks_saved_under_a_folder_key_move_to_the_site_key(self):
        # Change 0150 review: a reader's marks from before the change are kept and moved.
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base, name='more/c.html')
                try:
                    page.evaluate("localStorage.clear(); localStorage.setItem("
                                  "'handbook-read:/more/', JSON.stringify(['/three.html']))")
                    page.reload()
                    page.wait_for_function("localStorage.getItem('handbook-read:/') !== null")
                    self.assertIn('/three.html', page.evaluate(
                        "JSON.parse(localStorage.getItem('handbook-read:/'))"))
                    page.goto(f'{base}/one.html')
                    page.wait_for_function("document.querySelectorAll('.handbook-nav-read').length >= 1")
                    read = page.locator('.handbook-nav-read a.sidebar-link').first.get_attribute('href')
                    self.assertTrue(read.endswith('three.html'), read)
                finally:
                    context.close()
            finally:
                browser.close()

    def test_blocked_storage_renders_without_marks_or_errors(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 1280, 'height': 844},
                                              reduced_motion='reduce')
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.add_init_script('''
                    const real = window.localStorage;
                    Object.defineProperty(window, 'localStorage', { value: {
                        getItem(key) { if (String(key).startsWith('handbook-read:')) throw new Error('blocked'); return real.getItem(key); },
                        setItem(key, value) { if (String(key).startsWith('handbook-read:')) throw new Error('blocked'); return real.setItem(key, value); },
                        removeItem(key) { return real.removeItem(key); },
                        clear() { return real.clear(); },
                        key(index) { return real.key(index); },
                        get length() { return real.length; },
                    }});
                ''')
                try:
                    page.goto(f'{base}/three.html')
                    self.assertEqual(page.locator('.handbook-nav').count(), 1)
                    self.assertEqual(page.locator('.handbook-nav-read').count(), 0)
                    self.assertEqual(page.locator('.handbook-nav-progress-count').inner_text(),
                                     '0 / 9')
                    self.assertEqual(errors, [])
                finally:
                    context.close()
            finally:
                browser.close()

    def test_phone_bars_are_fixed_reachable_and_do_not_overflow(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 390, 768):
                    context, page = self._page(browser, base, width=width)
                    try:
                        with self.subTest(width=width):
                            self.assertEqual(page.locator('#handbook-phone-bar').count(), 1)
                            self.assertEqual(page.locator('#handbook-phone-nav').count(), 1)
                            self.assertTrue(page.locator('.handbook-phone-title').inner_text())
                            self.assertEqual(page.locator('.handbook-phone-next').inner_text(),
                                             'Next: references')
                            self.assertEqual(page.evaluate(
                                "getComputedStyle(document.querySelector('#quarto-header')).display"),
                                'none')
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),
                                                 width)
                            self.assertEqual(page.evaluate(
                                "getComputedStyle(document.querySelector('#handbook-phone-progress')).height"),
                                '2px')
                            bar = page.locator('#handbook-phone-bar').bounding_box()
                            self.assertEqual(bar['y'], 0)
                            self.assertGreaterEqual(bar['height'], 44)
                            nav = page.locator('#handbook-phone-nav')
                            self.assertGreaterEqual(nav.bounding_box()['height'], 44)
                    finally:
                        context.close()
                context, page = self._page(browser, base, width=390, reduced='no-preference')
                try:
                    nav = page.locator('#handbook-phone-nav')
                    page.evaluate('window.scrollTo(0, 300)')
                    page.wait_for_timeout(200)
                    self.assertIn('handbook-phone-nav-hidden', nav.get_attribute('class'))
                    self.assertEqual(nav.get_attribute('inert'), '')
                    self.assertEqual(nav.get_attribute('aria-hidden'), 'true')
                    self.assertNotEqual(
                        nav.evaluate('e => getComputedStyle(e).transitionDuration'), '0s')
                    page.evaluate('window.scrollTo(0, 0)')
                    page.wait_for_timeout(200)
                    self.assertNotIn('handbook-phone-nav-hidden', nav.get_attribute('class'))
                    self.assertIsNone(nav.get_attribute('inert'))
                    self.assertIsNone(nav.get_attribute('aria-hidden'))
                    page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                    page.wait_for_timeout(200)
                    nav_top = nav.bounding_box()['y']
                    content_bottom = page.evaluate(
                        "document.querySelector('#quarto-document-content').getBoundingClientRect().bottom")
                    self.assertLessEqual(content_bottom, nav_top + 1)
                    page.locator('#handbook-phone-bar .quarto-btn-toggle').click()
                    page.wait_for_timeout(400)
                    sidebar = page.locator('#quarto-sidebar').bounding_box()
                    self.assertGreaterEqual(sidebar['y'], 44)
                    self.assertLessEqual(sidebar['height'], 844 - sidebar['y'] + 1)
                finally:
                    context.close()
            finally:
                browser.close()

    def test_moved_theme_toggle_reveals_dark_scheme(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                                              color_scheme='light')
                page = context.new_page()
                page.add_init_script("""window.__themeTransitionCalls = 0;
                  const original = Document.prototype.startViewTransition;
                  if (original) {
                    Document.prototype.startViewTransition = function (...args) {
                      window.__themeTransitionCalls += 1;
                      return original.apply(this, args);
                    };
                  }""")
                page.goto(f'{base}/three.html')
                page.evaluate("localStorage.setItem('quarto-color-scheme','default')")
                page.reload()
                page.evaluate('document.fonts.ready')
                self.assertFalse(page.evaluate(
                    'document.body.classList.contains("quarto-dark")'))
                toggle = page.locator('#handbook-phone-bar .quarto-color-scheme-toggle')
                self.assertEqual(toggle.count(), 1)
                toggle.click()
                page.wait_for_function('document.body.classList.contains("quarto-dark")')
                page.wait_for_function('window.__themeTransitionCalls >= 1')
                self.assertEqual(toggle.get_attribute('aria-checked'), 'true')
                self.assertEqual(
                    page.evaluate("localStorage.getItem('quarto-color-scheme')"), 'alternate')
                context.close()
            finally:
                browser.close()

    def test_page_transition_keeps_sidebar_and_phone_bars_still(self):
        from playwright.sync_api import sync_playwright
        tokens = design.load_tokens()['color']['canvas']
        canvas = [tuple(int(tokens[scheme][index:index + 2], 16) for index in (1, 3, 5))
                  for scheme in ('light', 'dark')]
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
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (1280, 390):
                    context = browser.new_context(viewport={'width': width, 'height': 844},
                                                  reduced_motion='no-preference')
                    context.add_init_script(
                        "try{localStorage.setItem('quarto-color-scheme','default')}catch(e){}")
                    page = context.new_page()
                    page.add_init_script(instrument)
                    page.goto(f'{base}/three.html')
                    page.evaluate('document.fonts.ready')
                    selectors = ['#quarto-header']
                    if width == 390:
                        self.assertEqual(page.locator('#handbook-phone-bar').count(), 1)
                        self.assertEqual(page.locator('#handbook-phone-nav').count(), 1)
                        selectors += ['#handbook-phone-bar', '#handbook-phone-nav']
                        next_link = page.locator('.handbook-phone-next')
                    else:
                        selectors += ['#quarto-sidebar', '#quarto-margin-sidebar']
                        next_link = page.locator('.nav-page-next a')
                    # The phone bars are groups of their own that do not animate (change 0130),
                    # and the first render waits for the bottom bar so it is in the snapshot.
                    named = {'#handbook-phone-bar': 'handbook-topbar',
                             '#handbook-phone-nav': 'handbook-bottombar'}
                    for selector in selectors:
                        self.assertEqual(page.evaluate(
                            f'getComputedStyle(document.querySelector("{selector}"))'
                            '.viewTransitionName'), named.get(selector, 'none'))
                    if width == 390:
                        self.assertEqual(page.locator(
                            'head link[rel="expect"][blocking="render"][href="#handbook-phone-nav"]').count(), 1)
                    self.assertEqual(page.evaluate(
                        "getComputedStyle(document.querySelector('#quarto-document-content'))"
                        ".viewTransitionName"), 'handbook-content')
                    before = {selector: page.locator(selector).bounding_box()
                              for selector in selectors}
                    figure = None
                    if width == 390:
                        figure = page.locator('#cream-figure').bounding_box()
                        client = context.new_cdp_session(page)
                        client.send('Animation.enable')
                        client.send('Animation.setPlaybackRate', {'playbackRate': 0.1})
                    next_link.click()
                    if width == 390:
                        page.wait_for_timeout(300)
                        shot = page.screenshot(clip={'x': figure['x'] + 12, 'y': figure['y'] + 12,
                                                     'width': 1, 'height': 1})
                        pixel = tuple(png_pixels(shot)[:3])
                        self.assertTrue(
                            any(all(abs(a - b) <= 8 for a, b in zip(pixel, expected))
                                for expected in canvas),
                            f'{pixel} is not the cream or dark canvas {canvas}')
                    page.wait_for_url('**/references.html')
                    page.wait_for_function('window.__pageReveal === "vt"')
                    page.wait_for_function('window.__pageAnims.length > 0')
                    animations = page.evaluate('window.__pageAnims')
                    by_pseudo = {item['pseudo']: item for item in animations}
                    self.assertEqual(
                        by_pseudo['::view-transition-old(handbook-content)']['name'],
                        'handbook-page-out')
                    self.assertEqual(
                        by_pseudo['::view-transition-old(handbook-content)']['duration'], 150)
                    self.assertNotIn('::view-transition-old(root)', by_pseudo)
                    self.assertNotIn('::view-transition-new(root)', by_pseudo)
                    self.assertNotIn('::view-transition-group(root)', by_pseudo)
                    for name in ('handbook-topbar', 'handbook-topline', 'handbook-bottombar'):
                        self.assertNotIn(f'::view-transition-group({name})', by_pseudo)
                        self.assertNotIn(f'::view-transition-new({name})', by_pseudo)
                    for selector in selectors:
                        after = page.locator(selector).bounding_box()
                        if before[selector] is None:
                            self.assertIsNone(after, selector)
                            continue
                        for key in ('x', 'y', 'width', 'height'):
                            self.assertAlmostEqual(after[key], before[selector][key], delta=1,
                                                   msg=f'{selector} {key}')
                    if width == 390:
                        self.assertEqual(page.locator('#handbook-phone-bar').count(), 1)
                        self.assertEqual(page.locator('#handbook-phone-nav').count(), 1)
                    else:
                        self.assertEqual(page.locator('#quarto-sidebar').count(), 1)
                        self.assertEqual(page.locator('#quarto-margin-sidebar').count(), 1)
                    context.close()
            finally:
                browser.close()

    def test_phone_search_button_opens_the_palette(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base, width=390)
                try:
                    page.locator('#handbook-phone-bar .quarto-search-button').click()
                    page.wait_for_selector('.search-palette:not([hidden])')
                    self.assertTrue(page.evaluate(
                        "document.activeElement === document.querySelector('.search-palette-input')"))
                    page.keyboard.press('Escape')
                    page.wait_for_function(
                        "document.querySelector('.search-palette').hidden")
                finally:
                    context.close()
            finally:
                browser.close()

    def test_desktop_keeps_the_quarto_header(self):
        from playwright.sync_api import sync_playwright
        with support.serve_directory(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context, page = self._page(browser, base)
                try:
                    self.assertFalse(page.locator('#handbook-phone-bar').is_visible())
                    self.assertFalse(page.locator('#handbook-phone-nav').is_visible())
                    self.assertNotEqual(page.evaluate(
                        "getComputedStyle(document.querySelector('#quarto-header')).display"), 'none')
                finally:
                    context.close()
            finally:
                browser.close()
