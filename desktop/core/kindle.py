"""Unpack an AZW3 or MOBI book into a temporary EPUB, so the EPUB parser and cleaner can read it (D-061).

KF8 (AZW3, and MOBI files that hold both formats) already contains an EPUB's files. MOBI6 is one HTML file with
links to byte positions: it is rebuilt as an EPUB with one document per page break. Books with DRM are refused.
Imported only for a Kindle file: it needs the `mobi` package (KindleUnpack).
"""
from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import count
from pathlib import Path

from .parse import BLOCK_TAGS, is_front_matter_title, meta_text, parse_html

DRM = "This Kindle book is protected by DRM and can't be read. Use a DRM-free copy."
UNREADABLE = "Could not read this AZW3/MOBI file: it is damaged, or in a Kindle format that isn't supported (such as KFX)."
PRINT_REPLICA = "This Kindle book is a Print Replica (fixed pages), which isn't supported."


@contextmanager
def as_epub(path: str | Path) -> Iterator[Path]:
    """The book as an EPUB file that exists only inside the `with` block. Raises ValueError when it can't be read."""
    with tempfile.TemporaryDirectory(prefix="epub2ear-kindle-", ignore_cleanup_errors=True) as tmp:
        yield _unpack(Path(path), Path(tmp))


def _unpack(path: Path, tmp: Path) -> Path:
    from loguru import logger
    from mobi.kindleunpack import unpackBook

    logger.disable("mobi")  # it logs every record
    # A short name of our own: the unpacker reuses it, and long download names break Windows' 260-character limit.
    source, out = tmp / "book.mobi", tmp / "out"
    shutil.copyfile(path, source)
    try:
        # Not mobi.extract(): it leaves its temp folder behind when it fails.
        unpackBook(str(source), str(out), epubver="A")
        kf8, mobi6 = out / "mobi8" / "book.epub", out / "mobi7"
        if kf8.exists():  # also when the file holds both formats: KF8 has the better structure
            return kf8
        if (mobi6 / "book.html").exists():
            return mobi6_to_epub(mobi6, tmp / "book.epub")
    except Exception as e:  # each mobi module has its own unpackException, and damaged files raise anything
        raise ValueError(DRM if str(e) == "Book is encrypted" else UNREADABLE) from e
    raise ValueError(PRINT_REPLICA if list(out.glob("book.*.pdf")) else UNREADABLE)


# ---------------------------------------------------------------- MOBI6

# The unpacker inserts this tag at a fixed offset, even in the middle of another tag: taking it out restores the text.
_CODEC = re.compile(rb'<meta http-equiv="content-type" content="text/html; charset=([\w-]+)" />')
_NOT_BODY = re.compile(r"<head\b[^>]*>.*?</head>|</?(?:html|body)\b[^>]*>", re.IGNORECASE | re.DOTALL)
_PAGE_BREAK = re.compile(r"</?mbp:pagebreak\b[^>]*>", re.IGNORECASE)
_ANCHOR = re.compile(r'<a id="(filepos\d+)" />')  # as the unpacker writes it
_SPAN = re.compile(r'<span id="(filepos\d+)"></span>')
_LINK = re.compile(r'href="#(filepos\d+)"')
_BEFORE_TEXT = re.compile(r"(?:\s|&nbsp;|&#160;|<[^>]*>)*")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")  # XML can't hold them


def _is_empty(html: str) -> bool:
    """No text and no image."""
    return _BEFORE_TEXT.fullmatch(html) is not None and "<img" not in html.lower()


def _text_size(html: str) -> int:
    """Characters of text, without tags (also one cut off at the end) and spaces."""
    return len(re.sub(r"<[^>]*(?:>|$)|\s|&nbsp;|&#160;", "", html))


def _documents(html: str) -> list[str]:
    """The book's HTML cut at its page breaks. An anchor with nothing after it marks what follows the break, so it
    moves there. Pieces with no text and no image don't become documents."""
    docs: list[str] = []
    carry = ""
    for raw in _PAGE_BREAK.split(html):
        piece, carry = carry + raw, ""
        for m in reversed(list(_SPAN.finditer(piece))):
            if not _is_empty(piece[m.end():]):
                break
            carry = m.group(0) + carry
            piece = piece[:m.start()] + piece[m.end():]
        if not _is_empty(piece):
            docs.append(piece)
    if carry and docs:
        docs[-1] += carry  # anchors after the last text
    return docs


def _wrap_loose_text(soup) -> None:
    """Put text that stands beside block elements into a <p> of its own. MOBI6 books have such text, and a page break
    inside a block leaves more of it, but the parser reads only the innermost blocks (parse.body_blocks)."""
    from bs4 import Tag

    body = soup.body
    if body is None:
        return
    for parent in [body, *body.find_all(True)]:
        children = list(parent.children)
        is_block = [isinstance(c, Tag) and (c.name in BLOCK_TAGS or c.find(BLOCK_TAGS) is not None) for c in children]
        if not any(is_block):
            continue
        run: list = []
        for child, block in [*zip(children, is_block, strict=True), (None, True)]:
            if not block:
                run.append(child)
                continue
            if any((c.get_text() if isinstance(c, Tag) else str(c)).strip() for c in run):
                p = soup.new_tag("p")
                run[0].insert_before(p)
                for c in run:
                    p.append(c.extract())
            run = []


OPENS_WITHIN = 20  # characters: a printed label ('第1章', 'CHAPTER ONE') may stand before a chapter's anchor
MIN_OPENED = 3  # fewer opened documents say nothing about what page breaks mean in this book
MIN_OPENED_SHARE = 0.8  # of the text. Lower: many page breaks aren't where the table of contents says chapters start
_KIND = re.compile(r"(chapter|part|book) [^\W_]+|第\s*[0-9〇零一二三四五六七八九十百千两兩]+\s*([章节節回卷部篇])"
                   r"|(\d+)(?![\d.])", re.IGNORECASE)


def _kind(title: str) -> str:
    """What a title's label calls it: 'chapter', '章', '节', '1' (any bare number), or '' without a label."""
    m = _KIND.match(title)
    if not m:
        return ""
    return "1" if m.group(3) else (m.group(1) or m.group(2)).lower()


def section_flags(entries: list[tuple[str, str, int]], sizes: dict[str, int]) -> list[bool]:
    """For a flat table of contents: which entries are sections of the chapter before them. MOBI6 files can lose the
    nesting and the heading tags that tell sections from chapters, but when a page break starts each chapter, the
    entries further down a document are its sections. They stay chapters when they are labelled like one that opens a
    document (a part's page that also holds '第一章'). All False when page breaks don't show the chapters.
    entries: (title, document, characters of text before it there); sizes: document -> characters of text."""
    # Only a document's first entry can open it: a section may follow a short chapter title within a few characters.
    first: dict[str, int] = {}
    for _, doc, before in entries:
        first[doc] = min(before, first.get(doc, before))
    opens, seen = [], set()
    for _, doc, before in entries:
        opens.append(before == first[doc] and before <= OPENS_WITHIN and doc not in seen)
        if opens[-1]:
            seen.add(doc)
    opened = {doc for (_, doc, _), o in zip(entries, opens, strict=True) if o}
    if len(opened) < MIN_OPENED or sum(sizes[d] for d in opened) < MIN_OPENED_SHARE * sum(sizes.values()):
        return [False] * len(entries)
    kinds = {_kind(title) for (title, _, _), o in zip(entries, opens, strict=True) if o} - {""}
    return [not o and _kind(title) not in kinds for (title, _, _), o in zip(entries, opens, strict=True)]


def mobi6_to_epub(folder: Path, out: Path) -> Path:
    """Build an EPUB from an unpacked MOBI6 book (book.html, content.opf, toc.ncx when it has one, Images/)."""
    from ebooklib import epub
    from lxml import etree

    def xml_root(name: str):
        # recover: the unpacker doesn't always escape titles
        path = folder / name
        return etree.fromstring(path.read_bytes(), etree.XMLParser(recover=True, resolve_entities=False)) \
            if path.exists() else None

    def find(root, tag: str) -> list:
        return [] if root is None else root.findall(f".//{{*}}{tag}")

    raw = (folder / "book.html").read_bytes()
    codec = _CODEC.search(raw)
    encoding = codec.group(1).decode("ascii") if codec else "utf-8"
    text = _CODEC.sub(b"", raw, count=1).decode(encoding, errors="replace")
    text = _ANCHOR.sub(r'<span id="\1"></span>', _NOT_BODY.sub("", _CONTROL.sub("", text)))
    docs = _documents(text)
    if not docs:
        raise ValueError("no text")
    names = [f"part{i:04d}.xhtml" for i in range(len(docs))]

    # Where each anchor is. One that opens its document stands for the whole document (no #fragment), as in an EPUB
    # with a file per chapter. Not in a book with a single document, where that would be the whole book.
    where: dict[str, tuple[str, bool]] = {}
    for name, doc in zip(names, docs, strict=True):
        before = _BEFORE_TEXT.match(doc)
        start = before.end() if before and len(docs) > 1 else 0
        for m in _SPAN.finditer(doc):
            where.setdefault(m.group(1), (name, m.start() < start))

    def href(anchor: str) -> str:
        # A position the unpacker could not mark: the cleaner then looks for the title from the book's start.
        name, opens = where.get(anchor, (names[0], False))
        return name if opens else f"{name}#{anchor}"

    opf = xml_root("content.opf")
    eb = epub.EpubBook()

    def meta(name: str) -> list[str]:
        return [value for el in find(opf, name) if (value := meta_text(el.text))]

    eb.set_identifier("epub2ear-kindle")  # never read: the book's id comes from the original file
    eb.set_title(next(iter(meta("title")), ""))
    eb.set_language(next(iter(meta("language")), ""))
    for author in meta("creator"):
        eb.add_author(author)
    cover_id = next((el.get("content") for el in find(opf, "meta") if el.get("name") == "cover"), None)
    for el in find(opf, "item"):
        image = folder / (el.get("href") or "")
        if cover_id and el.get("id") == cover_id and image.is_file():
            eb.set_cover(f"images/cover{image.suffix.lower()}", image.read_bytes(), create_page=False)
            break

    items = []
    for name, doc in zip(names, docs, strict=True):
        linked = _LINK.sub(lambda m: 'href="' + href(m.group(1)) + '"', doc)
        soup = parse_html(f"<html><body>{linked}</body></html>")
        _wrap_loose_text(soup)
        item = epub.EpubHtml(title="", file_name=name)
        item.content = str(soup)
        eb.add_item(item)
        items.append(item)

    chapter_docs: set[str] = set()
    ids = count()

    def read(parent) -> list[tuple[str, str, list]]:
        """(title, anchor, children) of each entry."""
        points: list[tuple[str, str, list]] = []
        for point in [] if parent is None else parent.findall("{*}navPoint"):
            content = point.find("{*}content")
            src = content.get("src") or "" if content is not None else ""
            points.append((meta_text(point.findtext("{*}navLabel/{*}text")), src.partition("#")[2], read(point)))
        return points

    def toc(points: list[tuple[str, str, list]]) -> list:
        entries: list = []
        for title, anchor, kids in points:
            target = href(anchor)
            if not is_front_matter_title(title):
                chapter_docs.add(target.partition("#")[0])
            entries.append((epub.Section(title, href=target), toc(kids)) if kids
                           else epub.Link(target, title, f"toc{next(ids)}"))
        return entries

    points = read(next(iter(find(xml_root("toc.ncx"), "navMap")), None))
    if not any(kids for _, _, kids in points):
        text_of = dict(zip(names, docs, strict=True))
        placed = []
        for title, anchor, _ in points:
            name, _, frag = href(anchor).partition("#")
            doc = text_of[name]
            # A position that could not be marked counts as a document's end: it never shows where a chapter opens.
            placed.append((title, name, _text_size(doc[:doc.find(f'id="{frag}"')] if frag in where else doc)
                           if frag else 0))
        flags = section_flags(placed, {name: _text_size(doc) for name, doc in text_of.items()})
        nested: list[tuple[str, str, list]] = []
        for point, is_section in zip(points, flags, strict=True):
            if is_section and nested:
                nested[-1][2].append(point)
            else:
                nested.append(point)
        points = nested
    eb.toc = toc(points)

    for ref in find(next(iter(find(opf, "guide")), None), "reference"):
        anchor = (ref.get("href") or "").partition("#")[2]
        if anchor in where:
            target = href(anchor)
            if target in chapter_docs:  # front matter and a chapter in one document: never skip it all
                target = f"{target}#{anchor}"
            eb.guide.append({"type": ref.get("type") or "", "title": ref.get("title") or "", "href": target})

    eb.add_item(epub.EpubNcx())
    eb.add_item(epub.EpubNav())
    eb.spine = items
    epub.write_epub(str(out), eb)
    return out
