"""The Markdown docs: diagrams that render (DOC-01), unique test IDs (DOC-02), translations that match (DOC-03) and
links that work (DOC-04)."""
import os
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# not walked: tools, build output and data folders (models/ alone holds thousands of files)
SKIP = {".venv", ".scratch", "node_modules", "build", ".git", ".gradle", "models", "cache", "library", "drafts",
        "samples"}
ENTITY = re.compile(r"&#?\w+;")  # &lt; &amp; &#35; keep their semicolon


def markdown_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        yield from (Path(folder) / f for f in sorted(files) if f.endswith(".md"))


def mermaid_blocks():
    for md in markdown_files():
        lines = md.read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(lines):
            if lines[i].strip().startswith("```mermaid"):
                start = i + 1
                j = start
                while not lines[j].strip().startswith("```"):
                    j += 1
                yield md.relative_to(ROOT), start, lines[start:j]
                i = j
            i += 1


def test_doc01_mermaid_text_has_no_statement_breakers():
    blocks = list(mermaid_blocks())
    assert len(blocks) >= 20  # the docs and the three READMEs
    bad = []
    for md, start, lines in blocks:
        kind = lines[0].strip().split()[0]
        for k, line in enumerate(lines, 1):
            # ';' ends a statement: in a sequence diagram's message it cuts the line and breaks the parse
            if ";" in ENTITY.sub("", line):
                bad.append(f"{md}:{start + k} (diagram line {k}): ';' in diagram text")
            # a state diagram label runs from the first ':'; a second one breaks the parse
            if kind.startswith("stateDiagram") and line.count(":") > 1:
                bad.append(f"{md}:{start + k} (diagram line {k}): second ':' in a state label")
    assert not bad, "\n".join(bad)


# ---------------------------------------------------------------- test IDs

def case_ids(text: str) -> list[str]:
    """The first cell of every table row. Anything but a header or a separator must be a test ID."""
    cells = [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("|")]
    return [c for c in cells if c != "ID" and not re.fullmatch(r":?-+:?", c)]


@pytest.mark.parametrize("component", ["desktop", "android"])
def test_doc02_test_ids_are_unique(component):
    ids = case_ids((ROOT / component / "docs" / "test-cases.md").read_text(encoding="utf-8"))
    assert len(ids) > 100
    assert [i for i in ids if not re.fullmatch(r"[A-Z0-9]+-[A-Z]?\d+[a-z]?", i)] == []  # such as AND-M61, AND-08f
    assert [i for i, n in Counter(ids).items() if n > 1] == []


# ---------------------------------------------------------------- translations (D-041)

TRANSLATED = ["README.md", "docs/guide.md"]
LANGUAGES = ["zh-CN", "zh-TW"]
# Written differently on purpose: what the translation says -> what the English says
LOCAL = {"eastasia": "westeurope",  # the example Azure region
         "50 万": "0.5 million", "50 萬": "0.5 million"}


def sections(text: str) -> list[dict]:
    """One entry per heading (and one before the first), with what a translation must keep. Not the words."""
    out, block = [{"title": "(top)", "level": 0, "code": [], "text": ""}], None
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if block is None:
                block = [line.strip()]
                out[-1]["code"].append(block)
            else:
                block = None
        elif block is not None:
            block.append(line.strip())
        elif m := re.match(r"(#+) (.*)", line):
            out.append({"title": m[2], "level": len(m[1]), "code": [], "text": ""})
        else:
            out[-1]["text"] += line + "\n"
    for s in out:
        prose = s.pop("text")
        s["code"] = [code_lines(b) for b in s["code"]]
        s["inline code"] = sorted({placeholders(c) for c in re.findall(r"`([^`\n]+)`", prose)})
        links = re.findall(r"\]\(([^)\s]+)\)|<(https?://[^>\s]+)>", prose)
        s["links"] = sorted(link_target(a or b) for a, b in links)
        lines = prose.splitlines()
        s["table rows"] = sum(x.strip().startswith("|") for x in lines)
        s["list items"] = sum(bool(re.match(r"\s*(-|\d+\.) ", x)) for x in lines)
        words = re.sub(r"`[^`\n]+`|\]\([^)\s]+\)|<https?://[^>\s]+>|^\s*\d+\. ", " ", prose, flags=re.M)
        s["numbers"] = sorted(set(re.findall(r"(?<![A-Za-z\d.])\d+(?:\.\d+)*", words)))  # not the 2 of epub2ear
    return out


def placeholders(code: str) -> str:
    return re.sub(r"<[^<>]+>", "<>", code)  # <folder> is translated


def code_lines(block: list[str]) -> list[str]:
    """Commands without their comments. A diagram's labels are translated, so only its number of lines counts."""
    if block[0] == "```mermaid":
        return [block[0], str(len(block))]
    return [placeholders(c) for c in (re.sub(r"(^|\s+)#.*", "", line) for line in block) if c]


def link_target(target: str) -> str:
    """Anchors are translated headings. A file that has translations counts as the same file in each language."""
    if "://" in target:
        return target
    path, _, anchor = target.partition("#")
    for lang in LANGUAGES:
        path = path.replace(f".{lang}.md", ".md")
    return path + ("#" if anchor else "")


def differences(english: str, translation: str) -> list[str]:
    for local, en in LOCAL.items():
        translation = translation.replace(local, en)
    a, b = sections(english), sections(translation)
    if [s["level"] for s in a] != [s["level"] for s in b]:
        return [f"headings: {[s['title'] for s in a]} / {[s['title'] for s in b]}"]
    return [f"{x['title']}: {key}: {shown(x[key], y[key])}"
            for x, y in zip(a, b, strict=True) for key in x if key != "title" and x[key] != y[key]]


def shown(en, other) -> str:
    """What only one of them has. Everything, if that's nothing (another order or number of times) or not a list."""
    if isinstance(en, list):
        only_en, only_other = [v for v in en if v not in other], [v for v in other if v not in en]
        if only_en or only_other:
            return f"only English {only_en}, only translation {only_other}"
    return f"English {en}, translation {other}"


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("name", TRANSLATED)
def test_doc03_translations_match_the_english(name, lang):
    english = (ROOT / name).read_text(encoding="utf-8")
    translation = (ROOT / name.replace(".md", f".{lang}.md")).read_text(encoding="utf-8")
    bad = differences(english, translation)
    assert not bad, f"{name} (English / {lang}):\n" + "\n".join(bad)


ENGLISH = """# Title
**English** · [中文](README.zh-CN.md)
## Use
Needs 2.5 GB. epub2ear reads `--port` and `X=<folder>`, see [below](#more) and <https://example.com>.
1. One
2. Two
## More
| a | b |
|---|---|
| c | d |
```powershell
run --now   # a comment
```
"""
CHINESE = """# 标题
[English](README.md) · **中文**
## 用法
需要 2.5 GB。epub2ear 读取 `--port` 和 `X=<文件夹>`，见[下文](#更多)和 <https://example.com>。
1. 一
2. 二
## 更多
| 甲 | 乙 |
|---|---|
| 丙 | 丁 |
```powershell
run --now   # 注释
```
"""


def test_doc03_the_check_ignores_only_what_is_translated():
    assert differences(ENGLISH, CHINESE) == []


@pytest.mark.parametrize("old, new, what", [
    ("## 更多\n", "", "headings"),
    ("## 更多", "### 更多", "headings"),
    ("2.5 GB", "3 GB", "numbers"),
    ("`--port`", "`--host`", "inline code"),
    ("和 `X=<文件夹>`", "", "inline code"),
    ("https://example.com", "https://example.org", "links"),
    ("[下文](#更多)", "下文", "links"),
    ("2. 二\n", "", "list items"),
    ("| 丙 | 丁 |\n", "", "table rows"),
    ("run --now", "run --later", "code"),
    ("```powershell\nrun --now   # 注释\n```\n", "", "code"),
])
def test_doc03_the_check_finds_each_difference(old, new, what):
    assert old in CHINESE
    bad = differences(ENGLISH, CHINESE.replace(old, new))
    assert bad and all(what in line for line in bad), bad


# ---------------------------------------------------------------- links in the user docs

def in_language(name: str, lang: str) -> str:
    return name.replace(".md", f".{lang}.md") if lang else name


USER_DOCS = [in_language(name, lang) for name in TRANSLATED for lang in ["", *LANGUAGES]] + ["docs/development.md"]


def without_code(text: str) -> str:
    return re.sub(r"^\s*```.*?^\s*```", "", text, flags=re.M | re.S)


def anchors(text: str) -> set[str]:
    """GitHub's anchors: lower case, punctuation dropped, spaces as hyphens."""
    heads = re.findall(r"^#+ (.+)$", without_code(text), flags=re.M)
    return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}


def bad_links(root: Path, name: str) -> list[str]:
    page, bad = root / name, []
    text = page.read_text(encoding="utf-8")
    lang = next((x for x in LANGUAGES if name.endswith(f".{x}.md")), "")
    own = {(root / in_language(n, x)).resolve() for n in TRANSLATED for x in ["", *LANGUAGES]
           if name in [in_language(n, y) for y in ["", *LANGUAGES]]}  # the language links at the top
    translated = {(root / in_language(n, x)).resolve(): x for n in TRANSLATED for x in ["", *LANGUAGES]}
    for target in re.findall(r"\]\(([^)\s]+)\)", without_code(text)):
        if "://" in target:
            continue
        path, _, anchor = target.partition("#")
        file = (page.parent / path).resolve() if path else page.resolve()
        if not file.exists():
            bad.append(f"{target}: no such file")
        elif anchor and anchor not in anchors(file.read_text(encoding="utf-8")):
            bad.append(f"{target}: no such heading")
        elif name != "docs/development.md" and file not in own and translated.get(file, lang) != lang:
            bad.append(f"{target}: another language")
    return bad


@pytest.mark.parametrize("name", USER_DOCS)
def test_doc04_links_work_and_stay_in_the_language(name):
    assert bad_links(ROOT, name) == []


def test_doc04_the_check_finds_bad_links(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/guide.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "docs/guide.zh-CN.md").write_text("# 指南（电脑）\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Title\n", encoding="utf-8")
    good = "[English](README.md) [a](#用法) [b](docs/guide.zh-CN.md#指南电脑) [c](https://example.com/x)\n# 用法\n"
    wrong = ["[d](docs/none.md)", "[e](#没有)", "[f](docs/guide.zh-CN.md#没有)", "[g](docs/guide.md)"]
    (tmp_path / "README.zh-CN.md").write_text(good, encoding="utf-8")
    assert bad_links(tmp_path, "README.zh-CN.md") == []
    (tmp_path / "README.zh-CN.md").write_text(good + "\n".join(wrong) + "\n```\n# 没有\n```\n", encoding="utf-8")
    assert [b.split(": ")[1] for b in bad_links(tmp_path, "README.zh-CN.md")] == [
        "no such file", "no such heading", "no such heading", "another language"]
