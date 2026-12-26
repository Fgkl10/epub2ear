"""The command epub2ear-normalize: clean any supported ebook into a standard EPUB (desktop/core/normalize.py), scanned
PDFs included. That is why it is here and not in core, which doesn't know about OCR (D-079).

Usage:
    epub2ear-normalize path/to/book.epub [--out path/to/book.std.epub] [--ignore-language] [--ocr auto|always|never]

Writes <name>.std.epub plus <name>.std.report.txt next to the source. Open the .std.epub in any
reader to check the chapters, fix it (e.g. in Sigil) if needed, then convert it:
    epub2ear-convert path/to/book.std.epub
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..core.normalize import OCR_LANGS, OCR_MODES, normalize
from .scanned import read_scan


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Clean an ebook into a standard EPUB for review before converting.")
    ap.add_argument("source")
    ap.add_argument("--out", help="output path (default: <name>.std.epub next to the source)")
    ap.add_argument("--ignore-language", action="store_true", help="skip the English check")
    ap.add_argument("--ocr", choices=OCR_MODES, default="auto",
                    help="PDF only: auto = OCR scanned PDFs (default), always = OCR every page, never = text layer only")
    ap.add_argument("--ocr-lang", choices=OCR_LANGS, default="en",
                    help="language of a scanned book: en = English (docTR, default), zh = Chinese")
    args = ap.parse_args(argv)

    def progress(done: int, total: int) -> None:
        sys.stderr.write(f"\rReading scanned pages with OCR: {done}/{total}")
        if done == total:
            sys.stderr.write("\n")

    try:
        out, report = normalize(args.source, args.out, args.ignore_language, progress, args.ocr, args.ocr_lang,
                                read_scan)
    except ValueError as e:
        sys.exit(f"error: {e}")
    print(report.render())
    if out == Path(args.source):
        print(f"{out} is already cleaned; nothing written. Convert it with: epub2ear-convert \"{out}\"")
        return
    print(f"Wrote {out}\nCheck it in an ebook reader, then: epub2ear-convert \"{out}\"")


if __name__ == "__main__":
    main()
