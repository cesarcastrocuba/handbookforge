"""The first pages of the PDF edition in the browser (browse/, HF-DEC-010)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.browse import write_browse  # noqa: E402



def _pdf(path: Path, pages: int) -> bool:
    """A small PDF with ``pages`` pages of text, made with qpdf from an empty page, or False."""
    qpdf = shutil.which("qpdf")
    if qpdf is None:
        return False
    one = path.with_name("one.pdf")
    content = b"BT /F1 24 Tf 72 700 Td (Page text) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 432 648] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    one.write_bytes(out)
    subprocess.run([qpdf, "--empty", "--pages", *([str(one)] * pages), "--", str(path)], check=True)
    return True


@unittest.skipIf(shutil.which("pdftoppm") is None or shutil.which("qpdf") is None, "poppler and qpdf draw the pages")
class BrowseTest(unittest.TestCase):
    def test_first_pages_only_with_their_words(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "book.pdf"
            self.assertTrue(_pdf(pdf, 4))
            site = root / "site"
            self.assertEqual(write_browse(site, pdf, title="Sample Handbook", pages=3), 3)
            manifest = json.loads((site / "browse" / "viewer.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["mode"], "pages")
            self.assertEqual(manifest["title"], "Sample Handbook: first pages")
            self.assertEqual([item["image"] for item in manifest["items"]],
                             ["pages/page-01.jpg", "pages/page-02.jpg", "pages/page-03.jpg"])
            first = manifest["items"][0]
            self.assertEqual((first["width"], first["height"]), (900, 1350))
            self.assertEqual(first["title"], "Page 1")
            self.assertIn("Page text", first.get("text", "Page text"))
            self.assertTrue((site / "browse" / "index.html").is_file())

    def test_spanish_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "book.pdf"
            self.assertTrue(_pdf(pdf, 1))
            write_browse(root / "site", pdf, title="Manual", language="es")
            manifest = json.loads((root / "site" / "browse" / "viewer.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["title"], "Manual: primeras páginas")
            self.assertEqual(manifest["items"][0]["title"], "Página 1")


if __name__ == "__main__":
    unittest.main()
