"""Chinese scanned-PDF cleaner (desktop/ocr/scanned_zh.py, the Chinese engine in desktop/ocr/engine.py, D-054).
IDs refer to desktop/docs/test-cases.md. No PaddleOCR here: the OCR output is synthetic (tests/scan_factory.py)."""
import pytest

from desktop.core.normalize import normalize, write_std_epub
from desktop.core.parse import Book, Chapter, load_book, meta_text
from desktop.ocr import engine as ocr
from desktop.ocr.clean import main
from desktop.ocr.scanned import read_scan
from desktop.ocr.scanned_zh import FULL_TEXT, merge_rows, rebuild_zh, spaced_title
from tests.helpers import upload_draft, wait_draft
from tests.scan_factory import ZH_LEFT, ZH_RAIN, scanned_pdf, zh_body, zh_book, zh_book_plain_openers, zh_line


def _text(result, title):
    return next(c for c in result.chapters if c.title == title).text.split("\n")


def test_zhscan01_margins_and_back_cover_removed():
    result = rebuild_zh(zh_book())
    everything = "\n".join(c.text for c in result.chapters)
    assert " of 7" not in everything  # footers ('3 of 7') are page numbers
    assert "王小明" not in everything and "一只蜗牛慢慢爬过石阶…" not in everything  # running headers
    assert ("back cover (after the last numbered page)", "小猫的雨天 推荐给每一个喜欢下雨天的人") in result.removed
    assert "running headers removed: 6 pages" in result.notes


def test_zhscan02_chapters_confirmed_by_running_headers():
    result = rebuild_zh(zh_book())
    # the foreword, a 第一章 opener (label dropped, title kept), a 'Chapter 2' title ending in ！, and a page known
    # only by its header (版权页, which normalize then removes as front matter)
    assert [c.title for c in result.chapters] == ["写给读者的一封信", "雨天", "晴天！", "版权页"]
    front = dict(result.removed)["before the first chapter (cover, front matter)"]
    assert front.startswith("小猫的雨天 一本关于等待的小书")
    # a large-print line that no running header names stays in the text, and the report says so
    assert "天气图" in _text(result, "雨天")
    assert any(n.startswith("large-print lines kept as text") and "天气图" in n for n in result.notes)


def test_zhscan03_paragraphs_join_without_spaces():
    rain = _text(rebuild_zh(zh_book()), "雨天")
    assert rain[0] == "雨天" and rain[1] == "雨一直下，小猫一直等。"  # the opener's caption
    assert rain[2] == "".join(ZH_RAIN)  # two lines, no space between Chinese characters
    assert rain[3] == "「你要去哪里？」小猫问。蜗牛没有回答，只是继续往前爬，"  # indented: a new paragraph
    # Latin words keep their space across a line break; the next page's unindented first line continues
    assert rain[5] == ("小猫想了很久，决定明天也在这里等它出来散步。Child Ego State 是一个英文词。"
                       "回家的路上，它数了三十七个水洼。")


def test_zhscan04_without_running_headers_only_chapter_labels_cut():
    text = zh_body([ZH_RAIN * 3])  # body pages between the chapter openers, as in a real book
    pages = [[zh_line("第一章 雨天", 0.15, 0.4, h=0.02), *zh_body([ZH_RAIN * 3], y=0.2)], text,
             [zh_line("天气图", 0.15, 0.4, h=0.025), *zh_body([ZH_RAIN * 3], y=0.2)], text,
             [zh_line("第二章", 0.15, 0.4), zh_line("晴天", 0.18, 0.4, h=0.02), *zh_body([ZH_RAIN * 3], y=0.2)], text]
    assert [c.title for c in rebuild_zh(pages).chapters] == ["第一章 雨天", "晴天"]
    no_labels = rebuild_zh([[zh_line("天气图", 0.15, 0.4, h=0.025), *zh_body([ZH_RAIN * 3], y=0.2)], text])
    assert [c.title for c in no_labels.chapters] == [FULL_TEXT]
    assert no_labels.checks == ["no chapter headings found: the whole text is one chapter"]
    assert not no_labels.removed  # nothing lost as "before the first chapter"


def test_zhscan03_pull_quote_on_the_opener_read_once():
    pages = zh_book()
    # the opener's small caption repeats a sentence of the chapter (OCR reads the small print worse: · for ，)
    pages[2][3] = zh_line("下雨的早晨·小猫坐在窗前看着院子里的水洼", 0.58, 0.16, h=0.009)
    result = rebuild_zh(pages)
    rain = _text(result, "雨天")
    assert rain[1] == "".join(ZH_RAIN)  # the caption is gone; the sentence is read once, in the text
    assert ("pull quote, repeated in the text: 雨天", "下雨的早晨·小猫坐在窗前看着院子里的水洼") in result.removed
    assert "雨一直下，小猫一直等。" in _text(rebuild_zh(zh_book()), "雨天")  # a caption of its own stays


def test_zhscan02_openers_without_headers_contents_page_and_sections():
    result = rebuild_zh(zh_book_plain_openers())
    # 序言 is confirmed by the 目录 page, the labelled titles by their large print; 第一节 stays inside 第一章
    assert [c.title for c in result.chapters] == ["序言", "第一章 雨天", "第二章 晴天"]
    assert "第一节" in _text(result, "第一章 雨天")
    assert "labelled headings kept inside the chapters (1): 第一节" in result.notes
    # page numbers inside the headers count: the info page after the last one goes as the back cover
    assert ("back cover (after the last numbered page)", "书名=小猫的雨天 页数=9") in result.removed
    front = dict(result.removed)["before the first chapter (cover, front matter)"]
    assert front.startswith("小猫的雨天 著 目录")


def test_zhscan07_boxes_on_one_row_are_one_line():
    # '第一章' ends at 0.413; the title starts two characters further on
    letter_spaced = [zh_line("基本的划分", 0.15, 0.455, h=0.022), zh_line("第一章", 0.1502, 0.35, h=0.022)]
    assert [ln.text for ln in merge_rows(letter_spaced)] == ["第一章 基本的划分"]  # a visible gap: one space
    split = [zh_line("小猫坐在窗前", 0.2, 0.10), zh_line("看着院子", 0.2, 0.10 + 6 * 0.021 + 0.004)]
    assert [ln.text for ln in merge_rows(split)] == ["小猫坐在窗前看着院子"]  # touching: no space in Chinese
    columns = [zh_line("左栏的文字", 0.2, 0.05), zh_line("右栏的文字", 0.2, 0.60)]
    assert [ln.text for ln in merge_rows(columns)] == ["左栏的文字", "右栏的文字"]  # far apart: two lines
    assert spaced_title("第一部分泛 论") == "第一部分 泛论" and spaced_title("第一章  基本的划分") == "第一章 基本的划分"


def test_zhscan08_footnotes_and_note_marks_not_read():
    hang = ZH_LEFT - 3 * 0.021  # note lines hang left of the body margin
    pages = [
        [zh_line("第一章 雨天", 0.10, 0.40, h=0.022),
         *zh_body([["天亮以前，小猫[1]就醒了，它听见屋顶上", "沙沙的声音，知道外面又下起了雨。"]], y=0.2),
         zh_line("[1] 小猫：一只三岁的花猫。——译者", 0.80, hang),  # a footnote at the page's foot
         zh_line("2 蜗牛：一种慢慢爬的小动物，背着", 0.82, hang), zh_line("一个壳。——译者", 0.84)],
        [*zh_body([ZH_RAIN, ZH_RAIN]), zh_line("注释", 0.60), zh_line("1 这一节写于雨季。", 0.63),  # end-notes
         zh_line("2 原文为英文。——译者", 0.66)],
        [zh_line("3 一种旧式的窗。——译者", 0.075, hang), zh_line("[4] 出自一首童谣。", 0.095, hang),  # notes go on
         zh_line("第二章 晴天", 0.20, 0.40, h=0.022), *zh_body([ZH_RAIN], y=0.30)],
    ]
    result = rebuild_zh(pages)
    everything = "\n".join(c.text for c in result.chapters)
    assert "译者" not in everything and "童谣" not in everything and "注释" not in everything
    assert "天亮以前，小猫就醒了" in everything  # the mark [1] is gone, the sentence stays
    assert [c.title for c in result.chapters] == ["第一章 雨天", "第二章 晴天"]
    assert [k for k, _ in result.removed].count("notes (注释)") == 3
    assert "note marks removed ('[1]'): 1" in result.notes


def test_zhscan08_body_page_starting_with_a_number_is_not_a_note():
    hang = ZH_LEFT - 3 * 0.021
    pages = [
        [zh_line("第一章 雨天", 0.10, 0.40, h=0.022), *zh_body([ZH_RAIN], y=0.2),
         zh_line("[1] 小猫：一只三岁的花猫。——译者", 0.86, hang)],  # notes to the end of the page
        # the next page continues the text with a number at the body margin: not a note
        [zh_line("18世纪末，这条街上还没有路灯，晚上很黑，", 0.075),
         *zh_body([["人们提着灯笼走路，", "孩子们跟在大人后面数着星星。"]], y=0.094)],
    ]
    everything = "\n".join(c.text for c in rebuild_zh(pages).chapters)
    assert "18世纪末" in everything and "花猫" not in everything


def test_zhscan05_normalize_chinese_scan(tmp_path, monkeypatch):
    seen = []

    def fake(lang):
        seen.append(lang)
        pages = iter(zh_book())
        return lambda img: next(pages, [])
    monkeypatch.setattr(ocr, "make_engine", fake)
    out, report = normalize(scanned_pdf(tmp_path / "rain.pdf", pages=8), read_scan=read_scan, ocr_lang="zh")
    book = load_book(out)
    assert seen == ["zh"] and report.language == "zh" and book.language == "zh"
    assert [c.title for c in book.chapters] == ["写给读者的一封信", "雨天", "晴天！"]
    assert dict(report.removed)["front matter: 版权页"].startswith("版权页\n出版社 小小书屋")
    assert "Chinese OCR (PaddleOCR PP-OCRv5)" in report.method


def test_zhscan10_the_command_and_the_server_read_chinese_scans(api, tmp_path, monkeypatch):
    seen = []

    def fake(lang):
        seen.append(lang)
        pages = iter(zh_book())
        return lambda img: next(pages, [])
    monkeypatch.setattr(ocr, "make_engine", fake)
    pdf = scanned_pdf(tmp_path / "rain.pdf", pages=8)
    main([str(pdf), "--ocr-lang", "zh"])
    titles = [c.title for c in load_book(tmp_path / "rain.std.epub").chapters]
    assert titles == ["写给读者的一封信", "雨天", "晴天！"]
    d = wait_draft(api, upload_draft(api, "rain.pdf", pdf.read_bytes(), ocr_lang="zh"), "review", "error")
    assert d["status"] == "review" and "Chinese OCR" in d["report"]["method"]
    assert [title for title, _ in d["report"]["chapters"]] == titles and seen == ["zh", "zh"]


def test_zhscan09_nul_in_pdf_metadata_keeps_the_title(tmp_path):
    # FreePic2Pdf ends the title with a NUL ('人生的智慧\x00'); XML can't hold it and the EPUB lost its title and nav
    assert meta_text("人生的智慧\x00") == "人生的智慧" and meta_text(None) == ""
    book = Book(title="小猫的雨天\x00", author="王小明\x00", language="zh",
                chapters=[Chapter("雨天", "雨天\n" + "".join(ZH_RAIN) * 20)])
    write_std_epub(book, tmp_path / "rain.std.epub", "0" * 40)
    back = load_book(tmp_path / "rain.std.epub")
    assert (back.title, back.author, [c.title for c in back.chapters]) == ("小猫的雨天", "王小明", ["雨天"])


def test_zhscan06_missing_ocr_venv_explains_install(tmp_path, monkeypatch):
    monkeypatch.setenv("EPUB2EAR_OCR_ZH_PYTHON", str(tmp_path / "no-such-python.exe"))
    with pytest.raises(ValueError, match="requirements-ocr-zh.txt"):
        normalize(scanned_pdf(tmp_path / "rain.pdf"), read_scan=read_scan, ocr_lang="zh")
