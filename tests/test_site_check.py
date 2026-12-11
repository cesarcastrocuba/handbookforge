"""``handbookforge.site_check`` forwards to ``coreforge site-check`` (CF-DEC-005).

The check itself is tested in CoreForge; these tests keep the old entry point honest for the
pinned book and hub workflows that still call it."""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401

from handbookforge.site_check import main  # noqa: E402

PAGE = """<!doctype html><html><head>
<link rel="stylesheet" href="assets/site.css">
<link rel="stylesheet" href="./assets/site.css#top">
<link rel="stylesheet" href="https://other.example/remote.css">
<script src="assets/site.js"></script>
</head><body>
<img src="data:image/png;base64,AAAA" alt="">
<img src="assets/logo.svg" alt="">
<a href="missing-page.html">A link is not an asset</a>
</body></html>
"""


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


class DeployedSiteCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name)
        (self.site / "assets").mkdir()
        (self.site / "index.html").write_text(PAGE, encoding="utf-8")
        for name in ("site.css", "site.js", "logo.svg"):
            (self.site / "assets" / name).write_text("x", encoding="utf-8")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(self.site)))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_address[1]}/"

    def test_a_complete_site_passes(self) -> None:
        self.assertEqual(main([self.url, "--attempts", "1"]), 0)

    def test_an_asset_that_is_not_served_fails(self) -> None:
        (self.site / "assets" / "site.css").unlink()
        self.assertEqual(main([self.url, "--attempts", "1"]), 1)

    def test_a_missing_page_fails(self) -> None:
        self.assertEqual(main([self.url, "--page", "design.html", "--attempts", "1"]), 1)

    def test_plain_http_is_refused_except_on_loopback(self) -> None:
        self.assertEqual(main(["http://example.org/", "--attempts", "1"]), 2)

if __name__ == "__main__":
    unittest.main()
