"""Synthetic OCR output and scanned PDFs for the scanned-book tests (D-014: made-up text only).

`line()` builds an ocr.Line the way docTR returns one: words with boxes relative to the book page.
`quiz_book()` is a small quiz book laid out like the real scan that motivated D-021/D-022: a title
page, a contents page, running headers, page numbers, drop caps, a quiz whose numbered items are
separate questions, a multiple-choice quiz, "KEY TO" answer sections and a back cover.
"""
from __future__ import annotations

import numpy as np
import pymupdf

from desktop.ocr.engine import Line, Word

LH = 0.022  # body line height
STEP = 0.026  # line spacing


def line(text: str, y: float, x: float = 0.08, h: float = LH, cap: bool = False) -> Line:
    """One OCR line. cap=True makes the first word a big drop-cap letter, as docTR reads 'T he'."""
    words, cx = [], x
    for i, w in enumerate(text.split(" ")):
        wh = 0.034 if cap and i == 0 else h
        width = 0.012 * len(w)
        words.append(Word(w, (cx, y, cx + width, y + wh), 0.95))
        cx += width + 0.01
    return Line(words)


def body(lines: list[str], y: float = 0.29, x: float = 0.08, indent_first: bool = False) -> list[Line]:
    out = []
    for i, t in enumerate(lines):
        out.append(line(t, y + i * STEP, x + (0.05 if indent_first and i == 0 else 0.0)))
    return out


def header(n: int) -> Line:
    """Running header; OCR sometimes splits it ('W ORD GAME'), which must still count as the same."""
    return line("W ORD GAME" if n == 6 else "WORD GAME", 0.07, 0.12 if n % 2 == 0 else 0.55)


def number(n: int) -> Line:
    return line(str(n), 0.94, 0.88 if n % 2 else 0.03, h=0.013)


def quiz_book() -> list[list[Line]]:
    """Book pages (already split from spreads) in reading order."""
    return [
        # 0 cover / title page: front matter, no page number
        [line("THE WORD GAME", 0.40, 0.2), line("Ada Fictional", 0.50, 0.25)],
        # 1 contents (OCR glued two words of the first title, as it does)
        [line("CONTENTS", 0.16, 0.37), line("A MORNINGWALK", 0.25), line("3", 0.25, 0.40),
         line("THE LOST KEY", 0.28), line("5", 0.28, 0.40), number(1)],
        # 2 quiz with separate questions; big first letter, a hyphenated line break
        [line("A MORNING WALK", 0.16, 0.28),
         line("T he path through the hills is quiet at dawn, and the mo-", 0.29, 0.10, cap=True),
         line("mentary chill makes every step feel new.", 0.29 + STEP, 0.16),
         line("Take a breath and begin the walk.", 0.29 + 2 * STEP),
         line("1. A bird lands on the fence beside you. What colour is the bird?", 0.29 + 4 * STEP),
         line("2. You find a coin on the path. What do you do with it?", 0.29 + 6 * STEP),
         number(3)],
        # 3 the quiz continues on the next page, under a running header
        [header(4), line("3. The walk ends at a river. How deep is the water?", 0.11), number(4)],
        # 4 the key: numbered answers in the same order; a self-confidence line keeps its hyphen
        [header(5), line("KEY TO A MORNING WALK", 0.16, 0.20),
         line("T he walk stands for the way you meet a new day and its", 0.29, 0.10, cap=True),
         line("small surprises, with self-", 0.29 + STEP, 0.16),
         line("confidence or with doubt.", 0.29 + 2 * STEP),
         line("1. The colour of the bird shows the mood you wake up in.", 0.29 + 4 * STEP),
         line("2. What you did with the coin shows how you treat small luck.", 0.29 + 6 * STEP),
         line("3. The depth of the river is how much you worry about SO little.", 0.29 + 8 * STEP),
         number(5)],
        # 5 multiple choice: the numbered items are choices; a quoted question is not a question
        [header(6), line("THE LOST KEY", 0.16, 0.30),
         line("Y ou come home late and the key is gone. Which thought comes", 0.29, 0.10, cap=True),
         line("first to your mind?", 0.29 + STEP, 0.16),
         line('1. "Where did I put it?"', 0.29 + 3 * STEP),
         line('2. "Someone must have taken it."', 0.29 + 4 * STEP),
         line("3. I will sleep on the porch", 0.29 + 5 * STEP),
         line("tonight.", 0.29 + 6 * STEP, 0.11),  # hanging indent of a wrapped choice
         number(6)],
        # 6 its key, with a heading wrapped over two lines
        [header(7), line("KEY TO THE LOST", 0.16, 0.20), line("Key", 0.16 + STEP, 0.36),
         line("Losing a key is losing control for a moment, and your thought", 0.29),
         line("shows how you take it back.", 0.29 + STEP),
         line("1. You blame yourself first and look for the mistake.", 0.29 + 3 * STEP),
         line("2. You look for someone else to blame.", 0.29 + 4 * STEP),
         line("3. You accept what happened and rest.", 0.29 + 5 * STEP),
         number(7)],
        # 7 back cover: no page number
        [line("A GAME FOR EVERY MIND", 0.10, 0.2), line("Price 9.99", 0.93, 0.6)],
    ]


# ---------------------------------------------------------------- Chinese (D-054)

ZH_H, ZH_STEP, ZH_CHAR = 0.015, 0.019, 0.021  # body line height, spacing, character width (of the page width)
ZH_LEFT, ZH_INDENT = 0.10, 0.10 + 2 * ZH_CHAR  # body margin; paragraphs open with a two-character indent


def zh_line(text: str, y: float, x: float = ZH_LEFT, h: float = ZH_H) -> Line:
    """One line as the Chinese engine returns it: the whole line is one word."""
    return Line([Word(text, (x, y, x + ZH_CHAR * len(text.replace(" ", "")), y + h), 0.98)])


def zh_body(paras: list[list[str]], y: float = 0.075, first_indented: bool = True) -> list[Line]:
    """Paragraphs of lines; each paragraph's first line indented (except a first one continuing the last page)."""
    out = []
    for p, lines in enumerate(paras):
        for i, t in enumerate(lines):
            indented = i == 0 and (p > 0 or first_indented)
            out.append(zh_line(t, y, ZH_INDENT if indented else ZH_LEFT))
            y += ZH_STEP
    return out


def zh_header(text: str) -> Line:
    return zh_line(text, 0.043, 0.3, h=0.011)


def zh_footer(n: int, of: int = 7) -> Line:
    return zh_line(f"{n} of {of}", 0.949, 0.46, h=0.012)


ZH_RAIN = ["下雨的早晨，小猫坐在窗前看着院子里的水洼，", "一只蜗牛慢慢爬过石阶，留下一道发亮的痕迹。"]


def zh_book() -> list[list[Line]]:
    """A made-up Chinese book laid out like the scan that motivated D-054: a cover, a foreword whose title sits under
    a running header naming it, a 第一章 opener page (label, title, caption), body pages whose header is the chapter's
    first sentence, a 'Chapter 2' title ending in ！, a 版权页 known only by its header, and a back cover."""
    return [
        # 0 cover: no header, no page number
        [zh_line("小猫的雨天", 0.08, 0.3, h=0.08), zh_line("一本关于等待的小书", 0.25, 0.35)],
        # 1 foreword
        [zh_header("推荐序 写给读者的一封信 王小明"), zh_line("写给读者的一封信", 0.077, 0.10, h=0.021),
         *zh_body([["这本书讲的是一只小猫怎样度过一个漫长的雨天，", "以及它在窗边学会的耐心。"],
                   ["希望你读完以后，也能在下雨的时候安静地坐一会儿。"]], y=0.16),
         zh_footer(2)],
        # 2 第一章 opener
        [zh_header("第一章 雨天"), zh_line("第一章", 0.40, 0.62), zh_line("雨天", 0.43, 0.58, h=0.02),
         zh_line("雨一直下，小猫一直等。", 0.58, 0.16, h=0.009), zh_footer(3)],
        # 3 body: header is the chapter's first sentence; a large-print figure label that is not a heading
        [zh_header("下雨的早晨，小猫坐在窗前看着院子里的水洼，一只蜗牛慢慢爬过石阶…"),
         *zh_body([ZH_RAIN, ["「你要去哪里？」小猫问。", "蜗牛没有回答，只是继续往前爬，"]]),
         zh_line("天气图", 0.30, 0.40, h=0.025),
         *zh_body([["小猫想了很久，决定明天也在这里等它", "出来散步。Child Ego", "State 是一个英文词。"]], y=0.34),
         zh_footer(4)],
        # 4 the paragraph from page 3 goes on (first line not indented); 5 Chapter 2 with a Latin label
        [zh_header("下雨的早晨，小猫坐在窗前看着院子里的水洼，一只蜗牛慢慢爬过石阶…"),
         *zh_body([["回家的路上，它数了三十七个水洼。"]], first_indented=False),
         zh_footer(5)],
        [zh_header("Chapter 2 晴天！"), zh_line("Chapter 2", 0.40, 0.62), zh_line("晴天！", 0.43, 0.58, h=0.02),
         *zh_body([["第二天太阳出来了，院子里的水洼一个一个变小，", "蜗牛也不见了。小猫在台阶上晒太阳，",
                    "想着昨天那只慢慢爬走的蜗牛。"]], y=0.50), zh_footer(6)],
        # 6 版权页: only its header says what it is; it has the last page number
        [zh_header("版权页"), zh_line("出版社 小小书屋", 0.074), zh_line("定价 三十元", 0.093), zh_footer(7)],
        # 7 back cover, after the last numbered page
        [zh_line("小猫的雨天", 0.30, 0.3, h=0.05), zh_line("推荐给每一个喜欢下雨天的人", 0.50, 0.25)],
    ]


def zh_book_plain_openers() -> list[list[Line]]:
    """A made-up book laid out like the scan that refined D-054: chapter openers have no running header, the page
    number is part of the header ('4 小猫的雨天', '第一章 雨天 5'), a 目录 page lists the sections, a 第一节 divides
    a chapter, and a scanner's info page without a number ends the file."""
    def text(y: float = 0.075) -> list[Line]:
        return zh_body([ZH_RAIN, ZH_RAIN], y=y)
    big = 0.022
    return [
        [zh_line("小猫的雨天", 0.40, 0.3, h=0.05), zh_line("著", 0.50, 0.45, h=0.03)],  # 0 title page
        [zh_line("目录", 0.10, 0.45), zh_line("序言 1", 0.20), zh_line("第一章 雨天 3", 0.23),  # 1 contents
         zh_line("第二章 晴天 7", 0.26)],
        [zh_line("序言", 0.15, 0.45, h=big), *text(0.25)],  # 2 an opener with neither header nor label
        [zh_header("2 小猫的雨天"), *text()],
        [zh_line("第一章 雨天", 0.15, 0.40, h=big), *text(0.25)],  # 4 a labelled opener, no header
        [zh_header("4 小猫的雨天"), *text(), zh_line("第一节", 0.25, 0.45, h=big), *text(0.30)],  # 5 a section
        [zh_header("第一章 雨天 5"), *text()],
        [zh_header("6 小猫的雨天"), *text()],
        [zh_line("第二章 晴天", 0.15, 0.40, h=big), *text(0.25)],
        [zh_header("8 小猫的雨天"), *text()],
        [zh_header("第二章 晴天 9"), *text()],
        [zh_line("书名=小猫的雨天", 0.10), zh_line("页数=9", 0.13)],  # 11 the scanner's info page
    ]


def spread_image(width: int = 1200, height: int = 800, gutter: float = 0.44) -> np.ndarray:
    """A white two-page scan with text blocks on both pages and an empty gutter off-centre at `gutter`."""
    img = np.full((height, width, 3), 255, dtype=np.uint8)
    g = int(gutter * width)
    for x0, x1 in ((int(0.05 * width), g - 40), (g + 40, int(0.95 * width))):
        for y in range(100, height - 100, 30):
            img[y:y + 12, x0:x1] = 0
    return img


def scanned_pdf(path, pages=4):
    doc = pymupdf.open()
    img = spread_image()
    pix = pymupdf.Pixmap(pymupdf.csRGB, img.shape[1], img.shape[0], img.tobytes(), False)
    for _ in range(pages):
        page = doc.new_page(width=600, height=400)
        page.insert_image(page.rect, pixmap=pix)
    doc.set_metadata({"title": "The Word Game", "author": "Ada Fictional"})
    doc.save(str(path))
    return path
