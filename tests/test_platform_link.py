"""The Forge Platform link in every site's header (PLAT-DEC-006)."""
from __future__ import annotations

import unittest

import support  # noqa: F401  (puts the toolkit on the path)
from designforge.sitechrome import PLATFORM_LINK
from handbookforge.portal_quarto import platform_item
from handbookforge.reading_site import _add_platform_link

TITLE, URL = PLATFORM_LINK
HUB = {'text': 'Handbook Hub', 'href': 'https://cesarcastrocuba.github.io/handbooks-hub/'}
SOURCE = {'text': 'Source', 'href': 'https://github.com/owner/book'}


class PlatformLinkTests(unittest.TestCase):
    def test_the_portal_item_uses_the_shared_link(self):
        self.assertEqual(platform_item(), {'text': TITLE, 'href': URL})

    def test_a_book_gets_the_link_after_the_hub_item(self):
        config = {'navbar': {'right': [dict(HUB), dict(SOURCE)]}}
        _add_platform_link(config)
        self.assertEqual(config['navbar']['right'],
                         [HUB, {'text': TITLE, 'href': URL}, SOURCE])

    def test_a_book_without_a_hub_item_gets_it_first(self):
        config = {'navbar': {'right': [dict(SOURCE)]}}
        _add_platform_link(config)
        self.assertEqual(config['navbar']['right'][0], {'text': TITLE, 'href': URL})
        bare: dict = {}
        _add_platform_link(bare)
        self.assertEqual(bare['navbar']['right'], [{'text': TITLE, 'href': URL}])

    def test_a_book_that_lists_the_platform_keeps_its_own_item(self):
        own = {'text': 'Platform', 'href': URL.rstrip('/')}
        config = {'navbar': {'right': [dict(HUB), own]}}
        _add_platform_link(config)
        self.assertEqual(config['navbar']['right'], [HUB, own])


if __name__ == '__main__':
    unittest.main()
