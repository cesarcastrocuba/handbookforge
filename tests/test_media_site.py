"""Watch and Listen buttons from MediaForge's media.lock.json (HF-DEC-021)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from handbookforge import media_site

REL = "https://github.com/o/b/releases/download/v1.0.0/"


def entry(folder: str, kind: str, source: str = "", **extra) -> dict:
    subject = {"kind": kind}
    if source:
        subject["source"] = source
    files = {"mp4": REL + folder + ".mp4", "poster": REL + folder + ".jpg",
             "vtt": REL + folder + ".vtt", "mp3": REL + folder + ".mp3"}
    item = {"id": f"en/{folder}", "subject": subject, "language": "en", "title": f"Title {folder}",
            "seconds": 84.2, "files": files, "sha256": {k: "0" * 64 for k in files}, "script_commit": "a" * 40}
    item.update(extra)
    return item


CHAPTER = ('<html><head></head><body><main><div class="handbook-chapter-intro"><h1>One</h1>'
           '<p class="handbook-chapter-meta"><span>45 min read</span></p></div>'
           '<div class="handbook-chapter-card"></div></main></body></html>')
HOME = ('<html><head></head><body><section class="site-hero site-hero-home"><div class="site-hero-in">'
        '<h1 class="title">Book</h1><p class="site-actions"><a class="site-btn" href="a.html">Start reading</a></p>'
        '</div></section><div id="quarto-content"></div></body></html>')


class MediaSiteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.out = root / "repo", root / "out"
        (self.out / "manuscript" / "chapters").mkdir(parents=True)
        (self.repo / "video" / "ch01-one").mkdir(parents=True)
        (self.repo / "video" / "ch01-one" / "captions.vtt").write_text("WEBVTT\n", encoding="utf-8")
        for name in ("ch01-one", "ch02-two"):
            (self.out / "manuscript" / "chapters" / f"{name}.html").write_text(CHAPTER, encoding="utf-8")
        (self.out / "index.html").write_text(HOME, encoding="utf-8")
        self.groups = {"chapters": ["manuscript/chapters/ch01-one.qmd", "manuscript/chapters/ch02-two.qmd"]}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def lock(self, videos: list[dict], **extra) -> None:
        data = {"schema": media_site.SCHEMA, "videos": videos, **extra}
        (self.repo / "media.lock.json").write_text(json.dumps(data), encoding="utf-8")

    def page(self, name: str) -> str:
        return (self.out / "manuscript" / "chapters" / f"{name}.html").read_text(encoding="utf-8")

    def test_without_index_nothing_changes(self) -> None:
        self.assertEqual(media_site.apply_media(self.repo, self.out, self.groups, "en"), 0)
        self.assertEqual(self.page("ch01-one"), CHAPTER)
        self.assertFalse((self.out / "media").exists())

    def test_chapter_gets_buttons_panel_and_audio_bar(self) -> None:
        self.lock([entry("ch01-one", "chapter", "manuscript/chapters/ch01-one.qmd",
                         youtube="https://www.youtube.com/watch?v=x")])
        self.assertEqual(media_site.apply_media(self.repo, self.out, self.groups, "en"), 1)
        html = self.page("ch01-one")
        meta_end = html.index("</p>", html.index("handbook-chapter-meta"))
        self.assertGreater(html.index('<div class="handbook-media">'), meta_end)
        self.assertIn('Watch<span class="hbm-time">1:24</span>', html)
        self.assertIn('Listen<span class="hbm-time">1:24</span>', html)
        self.assertIn(f'<source src="{REL}ch01-one.mp4" type="video/mp4">', html)
        self.assertIn(f'poster="{REL}ch01-one.jpg"', html)
        # Captions come from the site itself: a track from the release would need CORS.
        self.assertIn('<track kind="captions" src="../../media/ch01-one.vtt" srclang="en"', html)
        self.assertTrue((self.out / "media" / "ch01-one.vtt").is_file())
        self.assertIn(f'<audio controls preload="none" src="{REL}ch01-one.mp3">', html)
        self.assertIn("This chapter in 84 seconds", html)
        self.assertNotIn("https://www.youtube.com/watch?v=x", html)  # private until the playlist is listed
        self.assertIn("AI-generated voice", html)
        self.assertNotIn("<iframe", html)
        self.assertEqual(html.count('id="handbook-media-css"'), 1)
        self.assertEqual(self.page("ch02-two"), CHAPTER)  # no entry, no button

    def test_youtube_link_once_the_playlist_is_listed(self) -> None:
        self.lock([entry("ch01-one", "chapter", "manuscript/chapters/ch01-one.qmd",
                         youtube="https://www.youtube.com/watch?v=x")],
                  links={"youtube": "https://www.youtube.com/playlist?list=P"})
        media_site.apply_media(self.repo, self.out, self.groups, "en")
        self.assertIn("https://www.youtube.com/watch?v=x", self.page("ch01-one"))

    def test_once_only(self) -> None:
        self.lock([entry("ch01-one", "chapter", "manuscript/chapters/ch01-one.qmd")])
        media_site.apply_media(self.repo, self.out, self.groups, "en")
        first = self.page("ch01-one")
        self.assertEqual(media_site.apply_media(self.repo, self.out, self.groups, "en"), 0)
        self.assertEqual(self.page("ch01-one"), first)

    def test_overview_goes_into_the_home_hero_with_podcast_links(self) -> None:
        self.lock([entry("overview", "overview")],
                  links={"feed": "https://o.github.io/b/podcast/en.xml", "spotify": "https://open.spotify.com/show/x",
                         "apple": "javascript:alert(1)"})
        media_site.apply_media(self.repo, self.out, self.groups, "en")
        html = (self.out / "index.html").read_text(encoding="utf-8")
        hero = html[html.index("<section"):html.index("</section>")]
        self.assertIn('class="site-hero-in handbook-media-hero"', hero)
        self.assertLess(hero.index("Start reading"), hero.index("handbook-media-listen"))
        self.assertLess(hero.index("handbook-media-hero-text"), hero.index("handbook-media-hero-video"))
        self.assertIn(f'<source src="{REL}overview.mp4"', hero)
        self.assertIn(">RSS</a>", hero)
        self.assertIn(">Spotify</a>", hero)
        self.assertNotIn("javascript:", html)  # only HTTPS links are shown
        self.assertNotIn("Apple Podcasts", hero)

    def test_other_languages_and_broken_entries_are_skipped(self) -> None:
        spanish = entry("ch01-one", "chapter", "manuscript/chapters/ch01-one.qmd", language="es")
        broken = entry("ch02-two", "chapter", "manuscript/chapters/ch02-two.qmd")
        broken["files"] = {"mp4": "http://insecure.example/v.mp4"}
        self.lock([spanish, broken])
        self.assertEqual(media_site.apply_media(self.repo, self.out, self.groups, "en"), 0)

    def test_foreign_schema_is_ignored(self) -> None:
        (self.repo / "media.lock.json").write_text('{"schema": "other/1", "videos": []}', encoding="utf-8")
        self.assertEqual(media_site.read_lock(self.repo, "en"), {"videos": [], "links": {}})
        (self.repo / "media.lock.json").write_text("not json", encoding="utf-8")
        self.assertEqual(media_site.read_lock(self.repo, "en"), {"videos": [], "links": {}})

    def test_spanish_labels_and_text_is_escaped(self) -> None:
        item = entry("ch01-one", "chapter", "manuscript/chapters/ch01-one.qmd", language="es", title="<b>x</b>")
        self.lock([item])
        media_site.apply_media(self.repo, self.out, self.groups, "es")
        html = self.page("ch01-one")
        self.assertIn("Ver<span", html)
        self.assertIn("Escuchar<span", html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)
        self.assertNotIn("<b>x</b>", html)

    def test_clock(self) -> None:
        self.assertEqual(media_site.clock(84.2), "1:24")
        self.assertEqual(media_site.clock(125), "2:05")


if __name__ == "__main__":
    unittest.main()
