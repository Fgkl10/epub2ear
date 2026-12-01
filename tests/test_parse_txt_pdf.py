"""TXT and PDF parser tests. The files are made here, so none are in the repository (D-014). IDs refer to
desktop/docs/test-cases.md."""
import pymupdf
import pytest

from desktop.core.parse import load_book


def make_pdf(path, pages, toc=None):
    """A PDF with one text block per entry of each page: a list of lines."""
    doc = pymupdf.open()
    for blocks in pages:
        page = doc.new_page()
        for i, lines in enumerate(blocks):
            page.insert_text((72, 100 + 120 * i), lines)
    if toc:
        doc.set_toc(toc)
    doc.save(str(path))
    doc.close()
    return path


def page_text(n):
    return f"This is the text of page number {n}, and it is long enough."


def test_par02_txt_without_headings_is_cut_into_parts(tmp_path):
    paragraphs = [f"Paragraph {n} " + "goes on and on " * 33 + "to its end." for n in range(100)]
    assert 50_000 <= sum(map(len, paragraphs)) <= 55_000
    path = tmp_path / "long.txt"
    path.write_text("\n\n".join(paragraphs), encoding="utf-8")
    chapters = load_book(path).chapters
    assert [c.title for c in chapters] == ["Part 1", "Part 2", "Part 3"]
    for c in chapters[:-1]:
        assert 20_000 <= len(c.text.replace("\n", "")) < 20_000 + max(map(len, paragraphs))
    assert "\n".join(c.text for c in chapters).split("\n") == paragraphs  # nothing lost, repeated or moved


def test_par03_txt_hard_wraps_are_joined(tmp_path):
    path = tmp_path / "wrapped.txt"
    path.write_bytes(b"The first paragraph is\nwrapped over\r\nthree lines.\n\n"
                     b"The second one\nover two.\n \nA line of spaces also\nends a paragraph.")
    [chapter] = load_book(path).chapters
    assert chapter.text.split("\n") == ["The first paragraph is wrapped over three lines.",
                                        "The second one over two.", "A line of spaces also ends a paragraph."]


@pytest.mark.parametrize("bom, encoding", [
    (b"", "utf-8"), (b"", "utf-8-sig"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"), (b"", "cp1252"),
])
def test_par04_txt_encodings(tmp_path, bom, encoding):
    text = "“It’s a café,” she said — and nobody in the naïve little town disagreed."
    path = tmp_path / "book.txt"
    path.write_bytes(bom + text.encode(encoding))  # utf-8-sig adds its own BOM
    [chapter] = load_book(path).chapters
    assert chapter.text == text  # also: no BOM character


def test_par09_pdf_outline(tmp_path):
    pages = [[[page_text(n)]] for n in range(1, 7)]
    toc = [[1, "One", 2], [2, "A section of one", 3], [1, "Two", 4]]
    book = load_book(make_pdf(tmp_path / "outline.pdf", pages, toc))
    assert [(c.title, c.text.split("\n")) for c in book.chapters] == [
        ("Front matter", [page_text(1)]),
        ("One", [page_text(2), page_text(3)]),  # only level 1 starts a chapter
        ("Two", [page_text(4), page_text(5), page_text(6)]),
    ]
    from_page_1 = load_book(make_pdf(tmp_path / "first.pdf", pages, [[1, "One", 1], [1, "Two", 4]]))
    assert [c.title for c in from_page_1.chapters] == ["One", "Two"]


@pytest.mark.parametrize("toc", [None, [[1, "The whole book", 1]]])  # one entry is not an outline
def test_par10_pdf_without_outline(tmp_path, toc):
    path = make_pdf(tmp_path / "plain.pdf", [[[page_text(n)]] for n in range(1, 41)], toc)
    chapters = load_book(path).chapters
    assert [c.title for c in chapters] == ["Pages 1–15", "Pages 16–30", "Pages 31–40"]
    assert "\n".join(c.text for c in chapters).split("\n") == [page_text(n) for n in range(1, 41)]


def test_par11_pdf_hyphens_and_page_numbers(tmp_path):
    path = make_pdf(tmp_path / "print.pdf", [
        [["The captain was remem-", "bered by all 12 sailors", "of the old ship."], ["12"]],
        [["13"], ["Nobody else came to the harbour that day."]],
    ])
    [chapter] = load_book(path).chapters
    assert chapter.text.split("\n") == ["The captain was remembered by all 12 sailors of the old ship.",
                                        "Nobody else came to the harbour that day."]


def test_par12_unsupported_type(tmp_path):
    path = tmp_path / "x.docx"
    path.write_bytes(b"not a book")
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_book(path)
