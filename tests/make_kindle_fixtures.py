"""Make the small AZW3 and MOBI books in tests/data/ with Calibre (D-061). Run by hand, never by the tests:

    python -m tests.make_kindle_fixtures path/to/Calibre2/ebook-convert.exe

Give Calibre's full path: this project has an `ebook-convert` command of its own (D-053). All text is made up (D-014).
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from tests.epub_factory import Page, Spec, build_epub, para

DATA = Path(__file__).parent / "data"
VARIANTS = {"kf8.azw3": [], "old.mobi": ["--mobi-file-type", "old"], "both.mobi": ["--mobi-file-type", "both"]}


def kindle_spec() -> Spec:
    """Front matter, three chapters (one with a footnote and its mark), and a bibliography. main() replaces the cover
    with a real image, because Calibre reads it."""
    return Spec(
        title="The Quiet Mill",
        author="Ada Fictional",
        cover="named-image",
        pages=[
            Page("copyright.xhtml", "<p>Copyright 2026 Ada Fictional. All rights reserved by nobody at all.</p>",
                 toc_title="Copyright"),
            Page("ch1.xhtml", "<h1>1 The River</h1><p>The river remembered<a href=\"#n1\" id=\"r1\">1</a> everything "
                 "that had ever fallen into it.</p>" + para(3)
                 + '<p id="n1"><a href="#r1">1</a> A note about rivers and the mills built beside them.</p>',
                 toc_title="1 The River"),
            Page("ch2.xhtml", "<h1>2 The Mill</h1><p>The café by the mill was “closed” for the winter.</p>" + para(3),
                 toc_title="2 The Mill"),
            Page("ch3.xhtml", "<h1>3 The Storm</h1><p>Thunder rolled over the hills.</p>" + para(3),
                 toc_title="3 The Storm"),
            Page("biblio.xhtml", "<h1>Bibliography</h1><p>Fictional, Ada. 2026. Rivers. Nowhere Press.</p>",
                 toc_title="Bibliography"),
        ],
    )


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    DATA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = build_epub(Path(tmp) / "mill.epub", kindle_spec())
        cover = Path(tmp) / "cover.jpg"
        import fitz  # PyMuPDF: a small real JPEG

        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 90))
        pix.clear_with(120)
        cover.write_bytes(pix.tobytes("jpeg"))
        for name, options in VARIANTS.items():
            subprocess.run([sys.argv[1], str(src), str(DATA / name), "--cover", str(cover), *options], check=True)


if __name__ == "__main__":
    main()
