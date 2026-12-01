"""AZW3 and MOBI books (core/kindle.py, D-061). IDs: KIN-xx in desktop/docs/test-cases.md.

tests/data/ holds small books made by Calibre from made-up text (tests/make_kindle_fixtures.py). The MOBI6 cases that
Calibre doesn't make start from a folder like the one the unpacker writes."""
import hashlib
import shutil
import struct
import tempfile
import zipfile
from pathlib import Path

import pytest
from ebooklib import epub
from mobi import kindleunpack

from desktop.core import kindle
from desktop.core.kindle import as_epub, mobi6_to_epub, section_flags
from desktop.core.normalize import normalize
from desktop.core.parse import BLOCK_TAGS, load_book, parse_html
from desktop.tts.build import make_book_id
from tests.epub_factory import FILLER, JPG_BYTES
from tests.helpers import V1, upload_draft, wait_draft

DATA = Path(__file__).parent / "data"
FILES = ["kf8.azw3", "old.mobi", "both.mobi"]
PARA = f"<p>{FILLER * 4}</p>"
BREAK = "<mbp:pagebreak/>"


@pytest.fixture
def temp_root(tmp_path, monkeypatch):
    """Where temp folders are made, to see what is left of them."""
    root = tmp_path / "temp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


def a(n: int) -> str:
    """An anchor as the unpacker writes it."""
    return f'<a id="filepos{n}" />'


def mobi6(folder: Path, body: str, toc=(), guide=(), codec: str | None = "utf-8", title: str = "The Quiet Mill") -> Path:
    """An unpacked MOBI6 book. toc: (title, position, children); guide: (type, position)."""
    (folder / "Images").mkdir(parents=True)
    (folder / "Images" / "cover1.jpg").write_bytes(JPG_BYTES)
    html = f"<html><head><guide></guide></head><body>{body}</body></html>".encode(codec or "utf-8")
    if codec:  # where the unpacker puts it
        meta = f'<meta http-equiv="content-type" content="text/html; charset={codec}" />'.encode()
        html = html[:12] + meta + html[12:]
    (folder / "book.html").write_bytes(html)

    def points(entries) -> str:
        return "".join(f'<navPoint><navLabel><text>{t}</text></navLabel><content src="book.html#filepos{n}"/>'
                       f"{points(kids)}</navPoint>" for t, n, kids in entries)

    if toc:
        (folder / "toc.ncx").write_text('<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap>'
                                        f"{points(toc)}</navMap></ncx>", encoding="utf-8")
    refs = "".join(f'<reference type="{t}" href="book.html#filepos{n}" />' for t, n in guide)
    (folder / "content.opf").write_text(
        '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title><dc:creator>Ada Fictional</dc:creator><dc:language>en</dc:language>"
        '<meta name="cover" content="cover_img" /></metadata><manifest>'
        '<item id="cover_img" media-type="image/jpeg" href="Images/cover1.jpg" /></manifest>'
        f"<guide>{refs}</guide></package>", encoding="utf-8")
    return folder


def build(tmp_path: Path, body: str, **kw) -> Path:
    return mobi6_to_epub(mobi6(tmp_path / "mobi7", body, **kw), tmp_path / "book.epub")


def read(path: Path):
    """(the EPUB, {document: its lines of text}, {document: its HTML})."""
    eb = epub.read_epub(str(path), options={"ignore_ncx": False})
    texts, htmls = {}, {}
    for idref, _ in eb.spine:
        item = eb.get_item_with_id(idref)
        body = parse_html(item.get_content()).body
        leaf = [b for b in body.find_all(BLOCK_TAGS) if not b.find(BLOCK_TAGS)]
        texts[item.get_name()] = [t for b in leaf if (t := b.get_text(" ", strip=True))]
        htmls[item.get_name()] = str(body)
    return eb, texts, htmls


def set_drm(data: bytes) -> bytes:
    """Mark every MOBI header in the file as encrypted."""
    out = bytearray(data)
    count, = struct.unpack_from(">H", data, 76)
    for i in range(count):
        start, = struct.unpack_from(">L", data, 78 + 8 * i)
        if data[start + 16:start + 20] == b"MOBI":
            struct.pack_into(">H", out, start + 0xC, 2)
    return bytes(out)


# ---------------------------------------------------------------- real files (made by Calibre)

@pytest.mark.parametrize("name", FILES)
def test_kin01_cleaned_like_an_epub(name, tmp_path):
    out, report = normalize(DATA / name, tmp_path / "out.std.epub")
    book = load_book(out)
    assert [c.title for c in book.chapters] == ["1 The River", "2 The Mill", "3 The Storm"]
    assert (book.title, book.author, book.language) == ("The Quiet Mill", "Ada Fictional", "en")
    assert book.cover and book.normalized
    text = "\n".join(c.text for c in book.chapters)
    assert "The river remembered everything that had ever fallen into it." in text  # the note mark is gone
    assert "The café by the mill was “closed” for the winter." in text
    for gone in ("A note about rivers", "All rights reserved", "Nowhere Press", "Table of Contents"):
        assert gone not in text
    assert report.method.startswith(f"unpacked from {Path(name).suffix} · ")
    assert report.source == str(DATA / name)


def test_kin02_kf8_is_used_when_the_file_has_both(monkeypatch):
    def refuse(*_):
        raise AssertionError("MOBI6 was used")
    monkeypatch.setattr(kindle, "mobi6_to_epub", refuse)
    for name in ("kf8.azw3", "both.mobi"):
        with as_epub(DATA / name) as path:
            assert path.parent.name == "mobi8"
    with pytest.raises(ValueError), as_epub(DATA / "old.mobi"):
        pass


@pytest.mark.parametrize("name", FILES)
def test_kin03_id_comes_from_the_original_file(name, tmp_path):
    source = tmp_path / name.upper()  # the extension's case doesn't matter
    shutil.copyfile(DATA / name, source)
    sha1 = hashlib.sha1(source.read_bytes()).hexdigest()
    ids = set()
    for _ in range(2):
        out, _ = normalize(source)
        assert out == tmp_path / f"{source.stem}.std.epub"
        book = load_book(out)
        assert book.source_hash == sha1
        ids.add(make_book_id(book, out))
    ids.add(make_book_id(load_book(source), source))
    assert len(ids) == 1 and ids.pop().endswith(sha1[:8])


def test_kin04_untitled_book_takes_the_file_name(tmp_path, monkeypatch):
    def unpack(_source, out, epubver):
        mobi6(Path(out) / "mobi7", PARA, title="")
    monkeypatch.setattr(kindleunpack, "unpackBook", unpack)
    source = tmp_path / "My Own Book.mobi"
    source.write_bytes(b"x")
    assert load_book(source).title == "My Own Book"
    out, _ = normalize(source)
    assert load_book(out).title == "My Own Book"


# ---------------------------------------------------------------- refusals and temp folders

@pytest.mark.parametrize("name", FILES)
def test_kin05_drm_is_refused(name, tmp_path, temp_root):
    book = tmp_path / name
    book.write_bytes(set_drm((DATA / name).read_bytes()))
    for read_it in (load_book, normalize):
        with pytest.raises(ValueError, match="protected by DRM"):
            read_it(book)
    assert list(temp_root.iterdir()) == []


def test_kin06_unreadable_files_are_refused(tmp_path, temp_root):
    whole = (DATA / "kf8.azw3").read_bytes()
    for data in (b"", b"not a book at all" * 50, whole[:60], whole[:3000]):
        book = tmp_path / "bad.azw3"
        book.write_bytes(data)
        with pytest.raises(ValueError, match="Could not read this AZW3/MOBI file"):
            load_book(book)
    assert list(temp_root.iterdir()) == []


def test_kin07_print_replica_is_refused(tmp_path, monkeypatch):
    def unpack(_source, out, epubver):
        (Path(out) / "mobi7").mkdir(parents=True)
        (Path(out) / "book.001.pdf").write_bytes(b"%PDF")
    monkeypatch.setattr(kindleunpack, "unpackBook", unpack)
    book = tmp_path / "replica.azw3"
    book.write_bytes(b"x")
    with pytest.raises(ValueError, match="Print Replica"):
        load_book(book)


def test_kin08_temp_folder_goes_and_other_errors_stay(temp_root):
    with as_epub(DATA / "old.mobi") as path:
        assert path.exists() and temp_root in path.parents
    assert list(temp_root.iterdir()) == []
    with pytest.raises(RuntimeError, match="mine"), as_epub(DATA / "kf8.azw3"):
        raise RuntimeError("mine")  # an error in the caller's code is not a Kindle error
    assert list(temp_root.iterdir()) == []


def test_kin23_temp_folder_goes_when_the_unpacked_epub_is_damaged(temp_root, monkeypatch):
    """EbookLib leaves its file open when it fails. Windows can't delete an open file, so a copy of the book stayed."""
    real = kindle.mobi6_to_epub

    def damaged(folder, out):
        whole = real(folder, out.with_name("whole.epub"))
        with zipfile.ZipFile(whole) as src, zipfile.ZipFile(out, "w") as dst:
            for name in src.namelist():
                if "part0002" not in name:
                    dst.writestr(name, src.read(name))
        return out
    monkeypatch.setattr(kindle, "mobi6_to_epub", damaged)
    opened = []
    real_zip = zipfile.ZipFile

    class Recorded(real_zip):
        def __init__(self, file, mode="r", *args, **kw):
            super().__init__(file, mode, *args, **kw)
            if mode == "r":
                opened.append(self.fp)
    monkeypatch.setattr(zipfile, "ZipFile", Recorded)
    for read_it in (load_book, normalize):
        with pytest.raises(KeyError) as error:  # `error` keeps the frames alive, as the server's handler does
            read_it(DATA / "old.mobi")
        assert error.value and opened and all(f.closed for f in opened)  # also fails where open files can be deleted
        assert list(temp_root.iterdir()) == []


# ---------------------------------------------------------------- MOBI6 -> EPUB

def test_kin09_documents_links_and_nested_toc(tmp_path):
    body = (f'<p>Part One</p><p><a href="#filepos30">see</a></p>{a(10)}{BREAK}<h1>One</h1>{PARA}{a(20)}<h2>Inner</h2>'
            f'{PARA}{BREAK}{a(30)}<h1>Two</h1>{PARA}{BREAK}  ')
    out = build(tmp_path, body, toc=[("One", 10, [("Inner", 20, [])]), ("Two", 30, [])])
    eb, texts, htmls = read(out)
    assert [t[0] for t in texts.values()] == ["Part One", "One", "Two"]
    assert 'href="part0002.xhtml"' in htmls["part0000.xhtml"]  # the anchor opens its document: no fragment
    assert 'id="filepos10"' in htmls["part0001.xhtml"]  # before the break: it marks what comes after
    (section, kids), two = eb.toc
    assert (section.title, section.href) == ("One", "part0001.xhtml")
    assert [(k.title, k.href) for k in kids] == [("Inner", "part0001.xhtml#filepos20")]
    assert (two.title, two.href) == ("Two", "part0002.xhtml")
    assert 'id="filepos20"' in htmls["part0001.xhtml"]


def test_kin10_contents_page_without_an_ncx(tmp_path):
    names = ["The River", "The Mill", "The Storm", "The Thaw", "The Sea"]
    contents = "".join(f'<p><a href="#filepos{i}00">{t}</a></p>' for i, t in enumerate(names, 1))
    chapters = "".join(f"{BREAK}{a(i * 100)}<p><b>{t}</b></p>{PARA}" for i, t in enumerate(names, 1))
    out = build(tmp_path, f"<p>Contents</p>{contents}{chapters}")
    cleaned, report = normalize(out, tmp_path / "out.std.epub")
    assert [t for t, _ in report.chapters] == names
    assert any(reason == "contents page" for reason, _ in report.removed)


def test_kin11_no_text_is_lost(tmp_path):
    """Text beside block elements, and page breaks inside blocks, inline tags and paragraphs."""
    body = (f"Loose start<p>Alpha</p>loose <i>middle</i> words<div>Outer<p>Beta</p>tail</div>"
            f"<h1>{BREAK}Heading</h1><p>Gamma</p><p>before{BREAK}after</p><font size=\"4\">Big<p>Delta</p>end</font>"
            f"<b>bold{BREAK}bolder</b><blockquote>Quote<br/>line</blockquote>last")
    _, texts, _ = read(build(tmp_path, body))
    words = " ".join(" ".join(t) for t in texts.values()).split()
    assert words == ("Loose start Alpha loose middle words Outer Beta tail Heading Gamma before after Big Delta end "
                     "bold bolder Quote line last").split()


def test_kin12_one_document_keeps_its_anchors(tmp_path):
    """No page breaks: no TOC entry or guide reference may stand for the whole book."""
    body = "".join(f"{a(n * 10)}<h2>Chapter {w}</h2>{PARA}" for n, w in enumerate(("One", "Two", "Three"), 1))
    toc = [(f"Chapter {w}", n * 10, []) for n, w in enumerate(("One", "Two", "Three"), 1)]
    out = build(tmp_path, body, toc=toc, guide=[("cover", 10)])
    eb, texts, _ = read(out)
    assert len(texts) == 1
    assert [e.href for e in eb.toc] == [f"part0000.xhtml#filepos{n}" for n in (10, 20, 30)]
    assert [g["href"] for g in eb.guide] == ["part0000.xhtml#filepos10"]
    assert len(load_book(out).chapters) == 1
    _, report = normalize(out, tmp_path / "out.std.epub")
    assert [t for t, _ in report.chapters] == ["Chapter One", "Chapter Two", "Chapter Three"]


def test_kin13_guide_skips_front_matter_but_never_a_chapter(tmp_path):
    body = (f"{a(10)}<p>All rights reserved by the imaginary publisher of this small book.</p>"
            f"{BREAK}{a(20)}<p>Cover words</p>{a(30)}<h1>One</h1>{PARA}")
    out = build(tmp_path, body, toc=[("One", 30, [])], guide=[("copyright-page", 10), ("cover", 20), ("toc", 999)])
    eb, _, _ = read(out)
    assert [g["href"] for g in eb.guide] == ["part0000.xhtml", "part0001.xhtml#filepos20"]  # 999 doesn't exist
    chapters = load_book(out).chapters
    assert len(chapters) == 1 and "imaginary publisher" not in chapters[0].text


def test_kin14_position_without_an_anchor(tmp_path):
    """The unpacker can't mark position 0 or one past the end: the title is then searched for from the start."""
    body = f"<h1>One</h1>{PARA}{BREAK}{a(20)}<h1>Two</h1>{PARA}"
    out = build(tmp_path, body, toc=[("One", 0, []), ("Two", 20, [])])
    eb, _, _ = read(out)
    assert [e.href for e in eb.toc] == ["part0000.xhtml#filepos0", "part0001.xhtml"]
    _, report = normalize(out, tmp_path / "out.std.epub")
    assert [t for t, _ in report.chapters] == ["One", "Two"]


@pytest.mark.parametrize("codec, words", [("windows-1252", "The café was “closed” – again"),
                                          ("utf-8", "河水静静地流过老磨坊。"), (None, "Über die Mühle")])
def test_kin15_encodings(codec, words, tmp_path):
    _, texts, htmls = read(build(tmp_path, f"<p>{words}</p>\x00<p>End &amp; done</p>", codec=codec))
    assert list(texts.values()) == [[words, "End & done"]]
    assert "charset" not in htmls["part0000.xhtml"]


def test_kin16_inserted_meta_tag_restores_the_text(tmp_path):
    """The unpacker puts its <meta> at byte 12, which can be inside a tag."""
    folder = mobi6(tmp_path / "mobi7", "", codec=None)
    html = f"<HTML>\n<BODY><p>Words</p>{PARA}</BODY></HTML>".encode()
    meta = b'<meta http-equiv="content-type" content="text/html; charset=utf-8" />'
    (folder / "book.html").write_bytes(html[:12] + meta + html[12:])
    _, texts, _ = read(mobi6_to_epub(folder, tmp_path / "book.epub"))
    assert next(iter(texts.values()))[0] == "Words"


def test_kin17_damaged_titles_and_no_text(tmp_path):
    out = build(tmp_path, f"{a(10)}<h1>Salt & Sand</h1>{PARA}", toc=[("Salt & Sand", 10, [])], title="Mills & Rivers")
    assert "Mills" in load_book(out).title  # the unpacker's unescaped '&' doesn't stop the book
    with pytest.raises(ValueError):
        build(tmp_path / "empty", "<p> </p>")


# ---------------------------------------------------------------- MOBI6: sections in a flattened TOC

def test_kin18_sections_stay_in_their_chapter(tmp_path):
    """Calibre's MOBI6 loses the TOC's nesting and the heading tags."""
    body, toc = "", []
    for c in (1, 2, 3):
        body += f"{BREAK}{a(c * 100)}<p><b>{c} Chapter Title</b></p>"
        toc.append((f"{c} Chapter Title", c * 100, []))
        for s, name in enumerate(("Dawn", "Noon", "Dusk"), 1):  # the first one right after the chapter's short title
            body += f"{a(c * 100 + s)}<p><b>{name} {c}</b></p>{PARA}"
            toc.append((f"{name} {c}", c * 100 + s, []))
    out = build(tmp_path, body, toc=toc)
    _, report = normalize(out, tmp_path / "out.std.epub")
    assert [t for t, _ in report.chapters] == ["1 Chapter Title", "2 Chapter Title", "3 Chapter Title"]
    text = "\n".join(c.text for c in load_book(tmp_path / "out.std.epub").chapters)
    assert all(f"{name} {c}" in text for name in ("Dawn", "Noon", "Dusk") for c in (1, 2, 3))


def test_kin19_section_flags():
    sizes = {"a": 1000, "b": 1000, "c": 1000}
    openers = [("上篇", "a", 0), ("第二章 水", "b", 0), ("第三章 火", "c", 3)]
    # The part's page also holds 第一章, labelled like the chapters that open documents; a 节 after a short title isn't
    entries = [openers[0], ("第一章 土", "a", 30), ("第一节 沙", "a", 50), openers[1], ("第一节 河", "b", 5), openers[2]]
    assert section_flags(entries, sizes) == [False, False, True, False, True, False]
    numbered = [("Preface", "a", 0), ("1 River", "a", 400), ("1.1 Bank", "a", 600), ("2 Mill", "b", 0), ("Box", "c", 0)]
    assert section_flags(numbered, sizes) == [False, False, True, False, False]
    # Page breaks don't show the chapters: too few opened documents, or too little of the text in them
    assert not any(section_flags([("One", "a", 0), ("Two", "a", 500), ("Three", "b", 0)], sizes))
    assert not any(section_flags(entries, {**sizes, "d": 9000}))
    assert not any(section_flags([(t, d, n + 100) for t, d, n in entries], sizes))
    assert section_flags([], {}) == []


def test_kin20_nested_toc_is_left_alone(tmp_path, monkeypatch):
    def refuse(*_):
        raise AssertionError("a nested TOC already tells sections from chapters")
    monkeypatch.setattr(kindle, "section_flags", refuse)
    build(tmp_path, f"{a(10)}<h1>One</h1>{PARA}{a(20)}<h2>In</h2>{PARA}", toc=[("One", 10, [("In", 20, [])])])


# ---------------------------------------------------------------- server

def test_kin21_server_cleans_kindle_books(api):
    for name in FILES:
        d = wait_draft(api, upload_draft(api, name, (DATA / name).read_bytes()), "review", "error")
        assert d["status"] == "review", d["error"]
        assert [t for t, _ in d["report"]["chapters"]] == ["1 The River", "2 The Mill", "3 The Storm"]
    d = wait_draft(api, upload_draft(api, "drm.azw3", set_drm((DATA / "kf8.azw3").read_bytes())), "review", "error")
    assert d["status"] == "error" and "DRM" in d["error"]


def test_kin22_server_refusals(api):
    r = api.post(f"{V1}/drafts", files={"file": ("book.azw", b"x")})
    assert r.status_code == 400 and ".azw3, .mobi" in r.json()["detail"]
    for name in FILES:
        r = api.post(f"{V1}/drafts/cleaned", files={"file": (name, (DATA / name).read_bytes())})
        assert r.status_code == 400 and r.json()["code"] == "not_cleaned"
    assert api.get(f"{V1}/drafts").json() == []
