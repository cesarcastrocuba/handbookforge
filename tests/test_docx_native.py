"""Native fields and structural gates, with positive and negative OOXML fixtures."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from handbookforge.artifacts import inspect_payload
from handbookforge.docx_post import prepare_docx, _format_table_headers, _style_table_cells, _center_captions
from handbookforge.docx_fields import add_indexes, bookmark_name, cached_field, Entry, set_cached_pages
from handbookforge.docx_post import font_table
from handbookforge.docx_xml import W, fields, field_run, instruction_run, text_of


def paragraph(parent: ET.Element, text: str, style: str = 'Normal') -> ET.Element:
    node = ET.SubElement(parent, W + 'p')
    ET.SubElement(ET.SubElement(node, W + 'pPr'), W + 'pStyle', {W + 'val': style})
    ET.SubElement(ET.SubElement(node, W + 'r'), W + 't').text = text
    return node


def fixture() -> tuple[ET.Element, ET.Element]:
    root = ET.Element(W + 'document')
    body = ET.SubElement(root, W + 'body')
    ET.SubElement(body, W + 'bookmarkStart', {W + 'id': '1', W + 'name': 'Target'})
    paragraph(body, 'Fixture', 'Normal')
    ET.SubElement(body, W + 'bookmarkEnd', {W + 'id': '1'})
    styles = ET.Element(W + 'styles')
    for name, kind in [('Normal', 'paragraph'), ('TOC1', 'paragraph'), ('TOC2', 'paragraph'),
                       ('TOC3', 'paragraph'), ('Hyperlink', 'character'), ('TOCHeading', 'paragraph'),
                       ('Heading1', 'paragraph'), ('Heading2', 'paragraph'), ('Heading3', 'paragraph'),
                       ('Caption', 'paragraph'), ('ImageCaption', 'paragraph'), ('TableCaption', 'paragraph'),
                       ('ListingCaption', 'paragraph'), ('Table', 'table')]:
        node = ET.SubElement(styles, W + 'style', {W + 'styleId': name, W + 'type': kind})
        ET.SubElement(node, W + 'name', {W + 'val': name})
    return root, styles


class TableHeaderTests(unittest.TestCase):
    def test_caption_properties_stay_first_when_point_bookmark_precedes_canonical_properties(self):
        root = ET.Element(W + 'document')
        p = paragraph(root, 'Caption', 'ImageCaption')
        p.insert(0, ET.Element(W + 'pPr'))
        p.insert(1, ET.Element(W + 'bookmarkStart', {W + 'id': '1', W + 'name': 'Caption'}))
        _center_captions(root, W)
        self.assertEqual(p[0].tag, W + 'pPr')
        self.assertEqual(len(p.findall(W + 'pPr')), 1)
        self.assertEqual(p[0].find(W + 'pStyle').get(W + 'val'), 'ImageCaption')

    def test_figure_wrapper_is_not_a_header_but_data_header_is(self):
        root=ET.Element(W+'document')
        for header in (False,True):
            table=ET.SubElement(root,W+'tbl')
            properties=ET.SubElement(table,W+'tblPr')
            ET.SubElement(properties,W+'tblLook',{W+'firstRow':'1' if header else '0'})
            row=ET.SubElement(table,W+'tr')
            cell=ET.SubElement(row,W+'tc')
            p=paragraph(cell,'Data header' if header else 'Figure caption','Normal' if header else 'ImageCaption')
            if not header:
                ET.SubElement(ET.SubElement(p,W+'r'),W+'drawing')
        _format_table_headers(root,W)
        figure,data=root.findall(W+'tbl')
        self.assertFalse(figure.findall('.//'+W+'tblHeader'))
        self.assertFalse(figure.findall('.//'+W+'shd'))
        self.assertFalse(figure.findall('.//'+W+'b'))
        self.assertTrue(data.findall('.//'+W+'tblHeader'))
        self.assertTrue(data.findall('.//'+W+'shd'))
        self.assertTrue(data.findall('.//'+W+'b'))

    def test_surface_and_bottom_rules_cover_data_and_callout_tables(self):
        from handbookforge import design
        root = ET.Element(W + 'document')
        for style in ('Table', 'TablePlain'):
            table = ET.SubElement(root, W + 'tbl')
            props = ET.SubElement(table, W + 'tblPr')
            ET.SubElement(props, W + 'tblStyle', {W + 'val': style})
            ET.SubElement(props, W + 'tblLook', {W + 'firstRow': '1'})
            for i in range(4):
                row = ET.SubElement(table, W + 'tr')
                for j in range(2):
                    paragraph(ET.SubElement(row, W + 'tc'), f'{i}/{j}')
        _format_table_headers(root, W)
        _style_table_cells(root)
        values = design.docx_values()
        # A second pass must not duplicate the shading or border properties.
        _style_table_cells(root)
        for table in root.findall(W + 'tbl'):
            for index, row in enumerate(table.findall(W + 'tr')):
                role = 'accent_solid' if index == 0 else 'surface'
                for cell in row.findall(W + 'tc'):
                    shades = cell.findall(W + 'tcPr/' + W + 'shd')
                    self.assertEqual(len(shades), 1)
                    self.assertEqual(shades[0].get(W + 'fill'), values[role].lstrip('#'))
                    if index:
                        rules = cell.findall(W + 'tcPr/' + W + 'tcBorders/' + W + 'bottom')
                        self.assertEqual(len(rules), 1)
                        self.assertEqual(rules[0].get(W + 'color'), values['rule'].lstrip('#'))
                        self.assertEqual(rules[0].get(W + 'sz'), '4')



class DocxValidatorTests(unittest.TestCase):
    def setUp(self):
        self.root, self.styles = fixture()
        self.settings = ET.Element(W + "settings")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def check(self, *, valid: bool, build_invariants: bool = True):
        path = Path(self.temp.name) / 'fixture.docx'
        with ZipFile(path, 'w') as archive:
            archive.writestr('[Content_Types].xml', '<Types/>')
            archive.writestr('_rels/.rels', '<Relationships/>')
            archive.writestr('word/document.xml', ET.tostring(self.root))
            archive.writestr('word/styles.xml', ET.tostring(self.styles))
            archive.writestr('word/settings.xml', ET.tostring(self.settings))
        issues = inspect_payload(path, 'docx', build_invariants=build_invariants)
        self.assertEqual(not issues, valid, [str(issue) for issue in issues])

    def test_dirty_attribute_is_forbidden(self):
        self.check(valid=True)
        self.root.find('.//' + W + 'r').set(W + 'dirty', 'false')
        self.check(valid=False)

    def test_the_published_gate_does_not_apply_build_invariants(self):
        self.root.find('.//' + W + 'r').set(W + 'dirty', 'true')
        self.check(valid=False)
        self.check(valid=True, build_invariants=False)

    def test_settings_must_not_update_fields_on_open(self):
        self.check(valid=True)
        ET.SubElement(self.settings, W + 'updateFields', {W + 'val': 'false'})
        self.check(valid=False)

    def test_tc_has_no_result_separator(self):
        p = self.root.find('.//' + W + 'p')
        p.extend((field_run('begin'), instruction_run('TC "Fixture" \\f T'), field_run('end')))
        self.check(valid=True)
        p.insert(len(p) - 1, field_run('separate'))
        self.check(valid=False)

    def test_field_runs_must_not_be_hidden(self):
        p = self.root.find('.//' + W + 'p')
        p.extend((field_run('begin'), instruction_run('TC "Fixture" \\f T \\l "1"'), field_run('end')))
        self.check(valid=True)
        marker = [run for run in p if run.find(W + 'instrText') is not None][-1]
        ET.SubElement(ET.SubElement(marker, W + 'rPr'), W + 'vanish')
        self.check(valid=False)

    def test_cached_pageref_result_must_be_numeric_or_omitted(self):
        self.root.find(W + 'body').extend(cached_field('TOC \\h \\z \\f T', [Entry('Fixture', 'Target')]))
        self.check(valid=True)  # Honest title-only fallback.
        set_cached_pages(self.root, {'Target': '12'})
        self.check(valid=True)
        field = next(item for item in fields(self.root) if item.instruction.startswith('PAGEREF '))
        for invalid in ('', 'unknown'):
            field.result[0].text = invalid
            self.check(valid=False)

    def test_simple_pageref_in_cache_also_needs_a_number(self):
        self.root.find(W + 'body').extend(cached_field('TOC \\h \\z \\f T', [Entry('Fixture', 'Target')]))
        link = next(self.root.iter(W + 'hyperlink'))
        simple = ET.SubElement(link, W + 'fldSimple', {W + 'instr': 'PAGEREF Target \\h'})
        ET.SubElement(ET.SubElement(simple, W + 'r'), W + 't').text = '3'
        self.check(valid=True)
        simple.find('.//' + W + 't').text = ''
        self.check(valid=False)

    def test_table_cell_must_end_with_paragraph(self):
        cell = ET.SubElement(ET.SubElement(ET.SubElement(self.root.find(W + 'body'), W + 'tbl'), W + 'tr'), W + 'tc')
        paragraph(cell, 'Body')
        ET.SubElement(cell, W + 'bookmarkEnd', {W + 'id': '9'})
        self.check(valid=True)
        ET.SubElement(cell, W + 'tbl')
        self.check(valid=False)

    def test_unique_style_ids(self):
        self.check(valid=True)
        self.styles.append(deepcopy(self.styles[0]))
        self.check(valid=False)

    def test_used_paragraph_style_is_defined(self):
        self.check(valid=True)
        self.root.find('.//' + W + 'pStyle').set(W + 'val', 'Missing')
        self.check(valid=False)

    def test_used_run_style_is_defined_and_has_correct_type(self):
        run = self.root.find('.//' + W + 'r')
        style = ET.Element(W + 'rPr')
        ET.SubElement(style, W + 'rStyle', {W + 'val': 'Hyperlink'})
        run.insert(0, style)
        self.check(valid=True)
        style[0].set(W + 'val', 'Normal')
        self.check(valid=False)

    def test_used_table_style_is_defined(self):
        table = ET.SubElement(self.root.find(W + 'body'), W + 'tbl')
        props = ET.SubElement(table, W + 'tblPr')
        style = ET.SubElement(props, W + 'tblStyle', {W + 'val': 'Table'})
        self.check(valid=True)
        style.set(W + 'val', 'Missing')
        self.check(valid=False)

    def test_row_properties_reject_shading(self):
        props = ET.SubElement(self.root.find('.//' + W + 'p'), W + 'trPr')
        ET.SubElement(props, W + 'cantSplit')
        self.check(valid=True)
        ET.SubElement(props, W + 'shd')
        self.check(valid=False)

    def test_authored_property_containers_reject_unknown_children(self):
        for name in ('pPr', 'rPr', 'tblPr', 'tcPr'):
            with self.subTest(container=name):
                root, self.root = self.root, deepcopy(self.root)
                props = ET.SubElement(self.root, W + name)
                self.check(valid=True)
                ET.SubElement(props, W + 'bogus')
                self.check(valid=False)
                self.root = root

    def test_property_order_and_duplicates(self):
        props = self.root.find('.//' + W + 'pPr')
        ET.SubElement(props, W + 'jc', {W + 'val': 'left'})
        self.check(valid=True)
        ET.SubElement(props, W + 'pStyle', {W + 'val': 'Normal'})
        self.check(valid=False)

    def test_balanced_nested_fields(self):
        body = self.root.find(W + 'body')
        body.extend(cached_field('TOC \\h \\z \\f T', [Entry('Caption', 'Target')]))
        link = body[-2].find(W + 'hyperlink')
        result = ET.Element(W + 'r')
        ET.SubElement(result, W + 't').text = '7'
        link.extend((field_run('begin'), instruction_run('PAGEREF Target \\h'),
                     field_run('separate'), result, field_run('end')))
        self.check(valid=True)
        body[-1].remove(body[-1][-1])
        self.check(valid=False)

    def test_field_separator_without_begin(self):
        self.check(valid=True)
        self.root.find('.//' + W + 'p').append(field_run('separate'))
        self.check(valid=False)

    def test_double_field_separator(self):
        p = self.root.find('.//' + W + 'p')
        p.extend((field_run('begin'), instruction_run('PAGE'), field_run('separate'), field_run('end')))
        self.check(valid=True)
        p.insert(len(p) - 1, field_run('separate'))
        self.check(valid=False)

    def test_field_end_without_begin(self):
        self.check(valid=True)
        self.root.find('.//' + W + 'p').append(field_run('end'))
        self.check(valid=False)

    def test_hyperlink_target(self):
        p = self.root.find('.//' + W + 'p')
        link = ET.SubElement(p, W + 'hyperlink', {W + 'anchor': 'Target'})
        self.check(valid=True)
        link.set(W + 'anchor', 'Absent')
        self.check(valid=False)

    def test_complex_reference_targets(self):
        for command in ('PAGEREF', 'REF'):
            with self.subTest(command=command):
                root, self.root = self.root, deepcopy(self.root)
                p = self.root.find('.//' + W + 'p')
                instruction = instruction_run(command + ' Target \\h')
                p.extend((field_run('begin'), instruction, field_run('separate'), field_run('end')))
                self.check(valid=True)
                instruction[0].text = command + ' Absent \\h'
                self.check(valid=False)
                self.root = root

    def test_simple_reference_target(self):
        node = ET.SubElement(self.root.find('.//' + W + 'p'), W + 'fldSimple',
                             {W + 'instr': 'REF Target \\h'})
        self.check(valid=True)
        node.set(W + 'instr', 'REF Missing')
        self.check(valid=False)

    def test_bookmark_names_unique(self):
        self.check(valid=True)
        ET.SubElement(self.root.find(W + 'body'), W + 'bookmarkStart',
                      {W + 'id': '2', W + 'name': 'Target'})
        self.check(valid=False)

    def test_bookmark_names_are_valid_word_identifiers(self):
        mark = self.root.find('.//' + W + 'bookmarkStart')
        self.check(valid=True)
        for value in ('', '1Name', '_Name', 'with-hyphen', 'A' * 41, 'Édition'):
            with self.subTest(name=value):
                mark.set(W + 'name', value)
                self.check(valid=False)


class NativeFieldTests(unittest.TestCase):
    def test_caption_label_is_independent_of_list_title(self):
        root, _styles = fixture()
        body = root.find(W + 'body')
        paragraph(body, 'Table 1: Routes', 'Caption')
        with patch('handbookforge.docx_fields.LISTS', (('tbl', 'Table', 'Indexes', 'T'),)):
            add_indexes(root)
        self.assertTrue(any(text_of(node) == 'Indexes' for node in body))
        self.assertEqual([text_of(link) for link in root.iter(W + 'hyperlink')], ['Table 1: Routes'])
        self.assertIn('TOC \\h \\z \\f T', [item.instruction for item in fields(root)])

    def test_unknown_page_cache_is_linked_title_without_tab_or_pageref(self):
        root = ET.Element(W + 'document')
        entries = [Entry('Introduction', 'Intro'), Entry('Table 1: Routes', 'Routes')]
        root.extend(cached_field('TOC \\h \\z \\f T', entries))
        links = list(root.iter(W + 'hyperlink'))
        self.assertEqual([text_of(link) for link in links], [entry.text for entry in entries])
        self.assertEqual([link.get(W + 'anchor') for link in links], ['Intro', 'Routes'])
        self.assertEqual(list(root.iter(W + 'tab')), [])
        self.assertFalse(any(item.instruction.startswith('PAGEREF') for item in fields(root)))

    def test_caption_registry_and_contents_cache(self):
        root, styles = fixture()
        body = root.find(W + 'body')
        sdt = ET.SubElement(body, W + 'sdt')
        content = ET.SubElement(sdt, W + 'sdtContent')
        content.extend(cached_field('TOC \\o "1-3" \\h \\z \\u', []))
        paragraph(body, 'Chapter one', 'Heading1')
        paragraph(body, 'Nested section', 'Heading2')
        for label, style in [('Table 1: Routes', 'TableCaption'),
                             ('Figure 1: Original image', 'ImageCaption'),
                             ('Listing 1: Code "quoted" \\ path', 'ListingCaption')]:
            paragraph(body, label, style)
        add_indexes(root)
        instructions = [item.instruction for item in fields(root)]
        for letter in ('T', 'F', 'L'):
            self.assertIn('TOC \\h \\z \\f ' + letter, instructions)
        self.assertIn('TOC \\o "1-3" \\h \\z \\u', instructions)
        self.assertTrue(any('Code \\"quoted\\" \\\\ path' in value for value in instructions))
        markers = [p for p in body if any((node.text or '').strip().startswith('TC ') for node in p.iter(W + 'instrText'))]
        self.assertEqual(len(markers), 3)
        for caption in markers:
            first = [child for child in caption if child.tag != W + 'pPr'][:3]
            self.assertEqual([run.find(W + 'fldChar') is not None for run in first], [True, False, True])
            self.assertTrue(first[1].find(W + 'instrText').text.strip().endswith('\\l "1"'))
            self.assertEqual(list(caption.iter(W + 'vanish')), [])
        for link in root.iter(W + 'hyperlink'):
            self.assertTrue(link.get(W + 'anchor'))
        self.assertFalse(any(value.startswith('PAGEREF') for value in instructions))
        self.assertEqual(list(root.iter(W + 'tab')), [])
        self.assertIn('Chapter one', text_of(content))
        self.assertIn('Nested section', text_of(content))
        self.assertEqual(len([p for p in body if text_of(p) == 'List of Figures']), 1)

    def test_contents_cache_respects_pandocs_selected_heading_depth(self):
        root, _styles = fixture()
        body = root.find(W + 'body')
        content = ET.SubElement(ET.SubElement(body, W + 'sdt'), W + 'sdtContent')
        content.extend(cached_field('TOC \\o "1-1" \\h \\z \\u', []))
        paragraph(body, 'Chapter one', 'Heading1')
        paragraph(body, 'Nested section', 'Heading2')
        add_indexes(root)
        self.assertIn('Chapter one', text_of(content))
        self.assertNotIn('Nested section', text_of(content))

    def test_empty_caption_lists_are_not_emitted(self):
        root, _styles = fixture()
        content = ET.SubElement(ET.SubElement(root.find(W + 'body'), W + 'sdt'), W + 'sdtContent')
        content.extend(cached_field('TOC \\o "1-3" \\h \\z \\u', []))
        add_indexes(root)
        self.assertFalse(any(text_of(node).startswith('List of ') for node in root.iter(W + 'p')))

    def test_caption_lists_work_when_contents_is_disabled(self):
        root, _styles = fixture()
        paragraph(root.find(W + 'body'), 'Unnumbered original image', 'ImageCaption')
        add_indexes(root)
        codes = [item.instruction for item in fields(root)]
        self.assertIn('TOC \\h \\z \\f F', codes)
        self.assertFalse(any('\\o ' in code for code in codes))

    def test_bookmark_mapping_is_deterministic_and_collision_resistant(self):
        for value in ('tbl-test', 'fig-a' * 20, 'éclair', '1test', '_GoBack'):
            result = bookmark_name(value)
            self.assertEqual(result, bookmark_name(value))
            self.assertEqual(result, bookmark_name(result))
            self.assertLessEqual(len(result), 40)
        self.assertNotEqual(bookmark_name('tbl-test'), bookmark_name('tbl_test'))

    def test_identical_inputs_produce_identical_docx_bytes(self):
        root, styles = fixture()
        body = root.find(W + 'body')
        content = ET.SubElement(ET.SubElement(body, W + 'sdt'), W + 'sdtContent')
        content.extend(cached_field('TOC \\o "1-3" \\h \\z \\u', []))
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / name for name in ('one.docx', 'two.docx')]
            for path in paths:
                with ZipFile(path, 'w') as archive:
                    archive.writestr('word/document.xml', ET.tostring(root))
                    archive.writestr('word/styles.xml', ET.tostring(styles))
                prepare_docx(path)
            self.assertEqual(paths[0].read_bytes(), paths[1].read_bytes())

    def test_font_fallbacks_are_declared_as_single_name_aliases(self):
        fonts = ET.fromstring(font_table())
        mapping = {font.get(W + 'name'): font.find(W + 'altName').get(W + 'val')
                   for font in fonts if font.find(W + 'altName') is not None}
        self.assertEqual(mapping['Inter'], 'Segoe UI')
        self.assertEqual(mapping['Segoe UI'], 'Calibri')
        self.assertEqual(mapping['Calibri'], 'Arial')
        self.assertEqual(mapping['JetBrains Mono'], 'Consolas')


class InlineDistanceTest(unittest.TestCase):
    def test_inline_pictures_get_zero_text_distances(self) -> None:
        from handbookforge.docx_post import _zero_inline_distances

        wp = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
        root = ET.fromstring(f'<r xmlns:wp="{wp}"><wp:inline/><wp:inline distL="9"/></r>')
        _zero_inline_distances(root)
        first, second = root.iter(f"{{{wp}}}inline")
        self.assertEqual({k: first.get(k) for k in ("distT", "distB", "distL", "distR")},
                         dict.fromkeys(("distT", "distB", "distL", "distR"), "0"))
        self.assertEqual(second.get("distL"), "9")
