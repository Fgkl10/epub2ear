"""Rebuild a scanned Chinese book from OCR lines (decision D-054).

Pure functions over `ocr.Line`s, so they are tested without an OCR engine. The English rebuild (scanned.py) leans on
capitals, hyphens and an English word list; none of that exists in Chinese, so these rules are their own:
  1. margins: a running header or footer is the line at the same height on most pages, set apart from the body;
     page numbers ('12', '12 of 102', '第 12 页', '- 12 -') in a margin go too, and so does every page after the last
     numbered one (back cover)
  2. chapters: a heading candidate is a short line in a larger font that doesn't end a sentence, or a chapter label
     (第一章, Chapter 1) with the title after it. Like the contents page of D-020, the book itself confirms it: the
     candidate must appear in the running header of its page (Chinese books print the section title there). A page
     whose header is a front or back matter title (版权页, 目录) starts that section, which normalize then removes.
     Without running headers only chapter labels cut; without those either, the text stays one chapter.
  3. paragraphs: a line indented by about a character or more, or after a wide vertical gap, starts a paragraph; the
     first line of a page continues the last paragraph unless indented. Lines join with no space between Chinese
     characters (parse.unwrap). Text on a heading's page that the chapter repeats later (a pull quote on a chapter
     opener) is removed and reported, so it is read once.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from ..core.normalize import BACK_MATTER_TITLES
from ..core.parse import CJK, Chapter, is_front_matter_title, unwrap
from .engine import Line, Page, Word
from .scanned import ScanResult, short

BAND = 0.012  # running headers / footers of a book sit within this of one height on every page
MIN_BAND_PAGES = 0.5  # ... on at least this share of the pages with text
APART = 1.4  # ... and this many line spacings away from the body
MARGIN = 0.10  # page numbers live in the top or bottom tenth of the page
BIG = 1.25  # a heading is set at least this much taller than the body text
MAX_TITLE = 25  # characters, spaces ignored
INDENT = 0.8  # a paragraph's first line starts at least this many character widths right of the margin
GAP = 1.7  # a vertical gap this many times the line spacing starts a new paragraph
MATCH = 0.8  # fuzzy ratio between a heading and the text of a running header (OCR noise)
# A pull quote: at least half of its 4-character pieces recur in the chapter's text, and it has at least 4 pieces (a
# byline such as 諮商心理師陳志恆 is short, and the author's bio repeats it). Measured on 蛤蟆先生: pull quotes 0.57-1.0,
# a chapter's real first paragraph at most 0.17.
PIECE, REPEATED, MIN_PIECES = 4, 0.5, 4
ROW_GAP = 4  # boxes on one row closer than this many line heights are one line
RESIZED = 1.4  # a line this much taller or shorter than the one before is in another print size: a new paragraph
FULL_TEXT = "全文"

_PAGE_NUMBER = re.compile(r"\W*(?:第\s*)?\d{1,4}\s*[页頁]?(?:\s*(?:of|/|／)\s*\d{1,4})?\s*[页頁]?\W*", re.IGNORECASE)
_HEADER_NUMBER = re.compile(r"^\s*\d{1,4}\s*[^\d\s]|[^\d\s]\s*\d{1,4}\s*$")  # a page number at a header's end
_CONTENTS = {"目录", "目錄", "contents"}
_NOTES = {"注释", "注釋", "注解", "註解", "注", "註"}  # the heading of a notes block, alone on its line
# A note's first line: '[12] …'; OCR may lose the brackets ('9法国谚语'), so a bare number counts too.
_NOTE_START = re.compile(r"\s*[\[［〔]?\s*\d{1,3}(?![\d年月日.．:：])")
_NOTE_MARK = re.compile(r"\s?[\[［〔]\s*\d{1,3}\s*[\]］〕]")  # '尚福尔[1]': a note mark (D-026 strips them in EPUB)
_NUM = r"[0-9〇零一二三四五六七八九十百千两兩]"
_LABEL = re.compile(rf"(?:chapter|part)\s*[0-9ivxl]+|第\s*(?:{_NUM}\s*)+(?:部分|[章节節回卷部篇])", re.IGNORECASE)
# A title may end with ！ or ？ (你這個麻煩的傢伙！) but not like running text ('錢。」' in a tall OCR box).
_CHAPTER = re.compile(rf"第\s*(?:{_NUM}\s*)+章|chapter\s*[0-9ivxl]+", re.IGNORECASE)  # the chapter level
_SENTENCE_END = tuple("。；，、：:,.;…」』”）)")


def _key(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.casefold())


def _chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _height(ln: Line) -> float:
    return ln.box[3] - ln.box[1]


def _spacing(pages: list[Page]) -> float:
    gaps = [b.box[1] - a.box[1] for page in pages for a, b in zip(page, page[1:], strict=False)
            if 0 < b.box[1] - a.box[1] < 0.1]
    return statistics.median(gaps) if gaps else 0.025


def _contains(hay: str, needle: str) -> bool:
    """Does the running header hold this heading? Allowing OCR noise in either."""
    hay, needle = _key(hay), _key(needle)
    if not needle or not hay:
        return False
    if needle in hay:
        return True
    n = len(needle)
    return any(SequenceMatcher(None, hay[i:i + n], needle).ratio() >= MATCH for i in range(max(1, len(hay) - n + 1)))


# ---------------------------------------------------------------- 0. rows

def merge_rows(page: Page) -> Page:
    """Boxes on one row with a small gap are one line ('第一章' + '基本的划分': OCR splits letter-spaced headings),
    put left to right. Columns far apart stay separate lines."""
    rows: list[list[Line]] = []
    for ln in sorted(page, key=lambda ln: ln.box[1]):
        mid, h = (ln.box[1] + ln.box[3]) / 2, _height(ln)
        row = rows[-1] if rows else None
        if row and abs(mid - (row[0].box[1] + row[0].box[3]) / 2) < 0.5 * max(h, _height(row[0])):
            row.append(ln)
        else:
            rows.append([ln])
    out: Page = []
    for row in rows:
        row.sort(key=lambda ln: ln.box[0])
        line = row[0]
        for ln in row[1:]:
            h = max(_height(ln), _height(line))
            gap = ln.box[0] - line.box[2]
            if gap < ROW_GAP * h:
                a, b = line.text, ln.text
                cjk = re.match(rf"[{CJK}，。、；：！？）」』”]", a[-1:]) and re.match(rf"[{CJK}（「『“]", b[:1])
                text = a + ("" if cjk and gap < h else " ") + b  # a visible gap reads as a space ('第一章 基本的划分')
                box = (line.box[0], min(line.box[1], ln.box[1]), ln.box[2], max(line.box[3], ln.box[3]))
                line = Line([Word(text, box, min(w.conf for w in line.words + ln.words))])
            else:
                out.append(line)
                line = ln
        out.append(line)
    return sorted(out, key=lambda ln: (ln.box[1], ln.box[0]))


# ---------------------------------------------------------------- 1. margins

def _band(pages: list[Page], top: bool) -> tuple[float, float] | None:
    """The height range of a running header (top) or footer: the edge line of most pages sits there, set apart from
    the body by more than the page's own line spacing (measured on the next two lines of the same page)."""
    edges = []
    for page in pages:
        if len(page) >= 3:
            a, b, c = (page[0], page[1], page[2]) if top else (page[-1], page[-2], page[-3])
            edges.append((a.box[1], abs(b.box[1] - a.box[1]) / max(abs(c.box[1] - b.box[1]), 1e-6)))
    if not edges:
        return None
    mid = statistics.median(y for y, _ in edges)
    near = [(y, ratio) for y, ratio in edges if abs(y - mid) <= BAND]
    if len(near) < max(3, MIN_BAND_PAGES * len(edges)) or statistics.median(r for _, r in near) < APART:
        return None
    return min(y for y, _ in near) - 0.004, max(y for y, _ in near) + 0.004


def strip_margins(pages: list[Page], result: ScanResult) -> tuple[list[Page], list[str]]:
    """Remove running headers, footers and page numbers, and the pages after the last page number.
    Returns the pages and each page's running header text ('' when it has none)."""
    head, foot = _band(pages, True), _band(pages, False)
    out, headers, numbered = [], [], []
    for page in pages:
        header, has_number, kept = "", False, []
        for i, ln in enumerate(page):
            y = ln.box[1]
            if _PAGE_NUMBER.fullmatch(ln.text) and (y < MARGIN or y > 1 - MARGIN):
                has_number = True
            elif head and i == 0 and head[0] <= y <= head[1]:
                header = ln.text
                has_number = has_number or _HEADER_NUMBER.search(header) is not None  # '2 人生的智慧', '译者序 3'
            elif foot and i == len(page) - 1 and foot[0] <= y <= foot[1]:
                pass
            else:
                kept.append(ln)
        out.append(kept)
        headers.append(header)
        numbered.append(has_number)
    if head:
        result.notes.append(f"running headers removed: {sum(bool(h) for h in headers)} pages")
    if any(numbered):
        last = max(i for i, n in enumerate(numbered) if n)
        back = " ".join(ln.text for page in out[last + 1:] for ln in page)
        if back.strip():
            result.removed.append(("back cover (after the last numbered page)", short(back)))
        out, headers = out[:last + 1], headers[:last + 1]
    return out, headers


def drop_notes(pages: list[Page], result: ScanResult) -> list[Page]:
    """Footnotes are not read (as D-027 does for EPUB). A notes block runs to the end of its page and starts at
    - a 注释 line, or
    - a line that starts with a note number ('[11] 卢奇安…') and sits left of the body margin (notes hang out);
    it goes on over the next pages while they start with a note number, up to a line in larger print (a heading)."""
    out, in_notes = [], False
    for page in pages:
        start = next((i for i, ln in enumerate(page) if _key(ln.text) in _NOTES), None)
        end = len(page)
        lefts = [ln.box[0] for ln in page if _chars(ln.text) >= 10 and not _NOTE_START.match(ln.text)]
        margin = statistics.median(lefts) if lefts else None

        # a note number left of the body text ('18世纪末…' at the margin is text)
        def hangs(ln: Line, page: Page = page, margin: float | None = margin) -> bool:
            return (_NOTE_START.match(ln.text) is not None and _chars(ln.text) >= 4
                    and (margin is None or ln.box[0] < margin - 1.5 * _char_width(page)))
        if start is None and in_notes and page and hangs(page[0]):
            h = statistics.median(_height(ln) for ln in page)
            start = 0
            end = next((i for i, ln in enumerate(page) if _is_candidate(ln, h) and not _NOTE_START.match(ln.text)),
                       len(page))
        if start is None and margin is not None:
            start = next((i for i, ln in enumerate(page) if i > 0 and hangs(ln)), None)
        in_notes = start is not None and end == len(page)
        if start is None:
            out.append(page)
            continue
        result.removed.append(("notes (注释)", short(" ".join(ln.text for ln in page[start:end]))))
        out.append(page[:start] + page[end:])
    return out


# ---------------------------------------------------------------- 2. headings

def _is_candidate(ln: Line, body_height: float) -> bool:
    text = ln.text.strip()
    return (_height(ln) >= BIG * body_height and 0 < _chars(text) <= MAX_TITLE and not text.endswith(_SENTENCE_END)
            and not _PAGE_NUMBER.fullmatch(text))


def _is_label(text: str) -> bool:
    return _LABEL.fullmatch(text.strip()) is not None


def _is_labelled_title(text: str) -> bool:
    """'第一章 雨天' on one line: a label, then a short title."""
    text = text.strip()
    return _LABEL.match(text) is not None and _chars(text) <= MAX_TITLE and not text.endswith(_SENTENCE_END)


def _is_matter_title(text: str) -> bool:
    key = re.sub(r"\s+", " ", text.strip().lower())
    return is_front_matter_title(text) or key in BACK_MATTER_TITLES


def contents_text(pages: list[Page]) -> str:
    """The book's contents pages: a page that starts with 目录 / 目錄 / contents, and the pages right after it whose
    lines mostly end in a page number."""
    text, inside = [], False
    for page in pages:
        if page and _key(page[0].text) in _CONTENTS:
            inside = True
        elif not inside or sum(bool(re.search(r"\d\s*$", ln.text)) for ln in page) < 0.5 * max(1, len(page)):
            inside = False
        if inside:
            text += [ln.text for ln in page]
    return " ".join(text)


def find_headings(pages: list[Page], headers: list[str], result: ScanResult) -> dict[tuple[int, int], str]:
    """{(page, line): chapter title}. A label line ('Chapter 1') with the title right below it counts as the title's
    line; the label line itself is dropped (its page and line map to "")."""
    body_height = statistics.median([_height(ln) for page in pages for ln in page if _chars(ln.text) >= 8]
                                    or [0.015])
    spacing = _spacing(pages)
    contents = contents_text(pages)
    found: dict[tuple[int, int], str] = {}
    chapter_label: dict[tuple[int, int], bool] = {}  # labelled headings: 第…章 / Chapter (True) or another kind
    unconfirmed = []

    def labelled(keys: list[tuple[int, int]], label: str) -> None:
        chapter_label.update({k: _CHAPTER.match(label) is not None for k in keys})
    for n, page in enumerate(pages):
        # A chapter opener often has no header of its own, and the next (even) page may show the book's title: the
        # section's name is then on the page after.
        nearby = " ".join(headers[n:n + 3])
        if _is_matter_title(headers[n]) and (n == 0 or headers[n - 1] != headers[n]):
            found[(n, -1)] = headers[n].strip()  # a page known only by its header (版权页): before its first line
            continue
        for i, ln in enumerate(page):
            text = ln.text.strip()
            nxt = page[i + 1] if i + 1 < len(page) else None
            big = _is_candidate(ln, body_height)
            if _is_label(text):
                titled = nxt is not None and nxt.box[1] - ln.box[1] < 3 * spacing and _is_candidate(nxt, body_height)
                title = nxt.text.strip() if titled else text
                # A label in large print is a heading by itself; a small one ('Chapter1' above the title) needs the
                # running header too.
                if big or titled or _contains(nearby, title) or _contains(nearby, text):
                    if titled:
                        found[(n, i)] = ""
                        found[(n, i + 1)] = title
                        labelled([(n, i), (n, i + 1)], text)
                    else:
                        found[(n, i)] = title
                        labelled([(n, i)], text)
                continue
            if (n, i) in found:
                continue
            if _is_labelled_title(text) and (big or _contains(nearby, text)):
                found[(n, i)] = text  # '第一章 基本的划分'
                labelled([(n, i)], text)
            elif not big:
                continue
            elif _contains(nearby, text) or (_chars(text) >= 2 and _contains(contents, text)):
                found[(n, i)] = text
            else:
                unconfirmed.append(text)
    if unconfirmed:
        shown = ", ".join(unconfirmed[:8]) + (" …" if len(unconfirmed) > 8 else "")
        result.notes.append(f"large-print lines kept as text, not in a running header ({len(unconfirmed)}): {shown}")
    # Fewer cuts (D-025): when the book has 第…章 chapters, other labels (第…节, 第…部分, 卷, 篇) divide them or group
    # them; they stay in the text as lines and don't cut.
    others = [k for k, is_chapter in chapter_label.items() if not is_chapter]
    if others and any(chapter_label.values()):
        kept = [spaced_title(found[k]) for k in others if found[k]]
        result.notes.append(f"labelled headings kept inside the chapters ({len(kept)}): " + ", ".join(kept[:8])
                            + (" …" if len(kept) > 8 else ""))
        for k in others:
            del found[k]
    return {k: spaced_title(t) for k, t in found.items()}


def spaced_title(text: str) -> str:
    """'第一部分泛 论' -> '第一部分泛论', '第一章  基本的划分' -> '第一章 基本的划分': no letter-spacing, one space after a label."""
    text = re.sub(rf"(?<=[{CJK}])\s+(?=[{CJK}])", "", text.strip())
    m = _LABEL.match(text)
    return f"{m.group(0)} {text[m.end():].strip()}".strip() if m and m.end() < len(text) else text


# ---------------------------------------------------------------- 3. paragraphs

def _char_width(page: Page) -> float:
    widths = [(ln.box[2] - ln.box[0]) / _chars(ln.text) for ln in page if _chars(ln.text) >= 10]
    return statistics.median(widths) if widths else 0.02


def _repeated(para: str, rest: list[str]) -> bool:
    """A pull quote: half of its 4-character pieces or more appear word for word in the chapter's later text (OCR
    reads the small print worse, so not all of them)."""
    key, hay = _key(para), _key("".join(rest))
    pieces = [key[i:i + PIECE] for i in range(0, len(key) - PIECE + 1, PIECE)]
    return len(pieces) >= MIN_PIECES and sum(p in hay for p in pieces) >= REPEATED * len(pieces)


@dataclass
class _Section:
    title: str
    page: int  # the heading's page
    paras: list[str] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)  # the page each paragraph starts on

    def drop_pull_quotes(self, result: ScanResult) -> None:
        """Text on the heading's page that the chapter repeats later is a pull quote (a chapter opener's caption):
        read once, in the text."""
        keep = []
        for i, (para, page) in enumerate(zip(self.paras, self.pages, strict=False)):
            if page == self.page and _repeated(para, self.paras[i + 1:]):
                result.removed.append((f"pull quote, repeated in the text: {self.title}", short(para)))
            else:
                keep.append(para)
        self.paras = keep


def rebuild_zh(pages: list[Page]) -> ScanResult:
    """OCR pages of a Chinese book -> chapters, with everything removed or decided recorded for the report."""
    result = ScanResult([])
    pages, headers = strip_margins([merge_rows(page) for page in pages], result)
    pages = drop_notes(pages, result)
    headings = find_headings(pages, headers, result)
    spacing = _spacing(pages)
    sections: list[_Section] = []
    front = _Section("", -1)
    last = None  # the last line read, across pages
    for n, page in enumerate(pages):
        if (n, -1) in headings:
            sections.append(_Section(headings[(n, -1)], n))
        if not page:
            continue
        lefts = [ln.box[0] for i, ln in enumerate(page) if (n, i) not in headings]
        margin = statistics.median(lefts) if len(lefts) >= 3 else min(lefts or [0.0])
        margin = min([margin] + [x for x in lefts if abs(x - margin) < 0.5 * _char_width(page)])
        indent = INDENT * _char_width(page)
        prev = None
        for i, ln in enumerate(page):
            if (n, i) in headings:
                if headings[(n, i)]:
                    sections.append(_Section(headings[(n, i)], n))
                prev = last = None
                continue
            text = ln.text.strip()
            if not text:
                continue
            sec = sections[-1] if sections else front
            indented = ln.box[0] >= margin + indent
            gap = prev is not None and ln.box[1] - prev.box[1] > GAP * spacing
            # Small print next to body print (a caption, a pull quote) is a block of its own, even across a page.
            resized = (last is not None and _chars(text) >= 4 and _chars(last.text) >= 4
                       and max(_height(ln), _height(last)) > RESIZED * min(_height(ln), _height(last)))
            # Right after a heading paras is empty; an unindented first line of a page continues the paragraph.
            if not sec.paras or indented or gap or resized:
                sec.paras.append(text)
                sec.pages.append(n)
            else:
                sec.paras[-1] = unwrap(sec.paras[-1] + "\n" + text)
            prev = last = ln
    if not sections:
        result.checks.append("no chapter headings found: the whole text is one chapter")
        if front.paras:
            result.chapters.append(Chapter(FULL_TEXT, "\n".join([FULL_TEXT] + front.paras)))
        return result
    if front.paras:
        result.removed.append(("before the first chapter (cover, front matter)", short(" ".join(front.paras))))
    marks = 0
    for sec in sections:
        sec.drop_pull_quotes(result)
        text, n = _NOTE_MARK.subn("", "\n".join([sec.title] + sec.paras))
        marks += n
        result.chapters.append(Chapter(sec.title, text))
    if marks:
        result.notes.append(f"note marks removed ('[1]'): {marks}")
    return result
