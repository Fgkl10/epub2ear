"""Package layering (D-033): core <- ocr, tts <- server; nothing imports server. IDs: LAY-xx in desktop/docs/test-cases.md.

Imports are read from the source (ast), so a rule holds even for code paths the other tests never run.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

from desktop import PROJECT

DESKTOP = PROJECT / "desktop"
PACKAGES = ("core", "ocr", "tts", "server")
# What each package may import from the others (besides itself and the `desktop` root: __init__.py and paths.py, which
# only say where things are and import no package, see LAY-02).
ALLOWED = {"core": set(), "ocr": {"core"}, "tts": {"core"}, "server": {"core", "ocr", "tts"}}
# The one deliberate exception: normalize() imports OCR inside the function, only for a PDF.
LAZY_ALLOWED = {("core/normalize.py", "ocr")}
NO_WEB = ("fastapi", "starlette", "uvicorn", "pydantic", "zeroconf", "qrcode")
NO_GPU_TOP_LEVEL = ("torch", "kokoro", "doctr", "misaki")


def _imports(path: Path):
    """(absolute module, at module level?) for every import in a file under desktop/."""
    pkg = path.relative_to(PROJECT).with_suffix("").parts[:-1]  # e.g. ('desktop', 'core')
    tree = ast.parse(path.read_text(encoding="utf-8"))
    top = {id(n) for n in tree.body}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, id(node) in top
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = ".".join(pkg[:len(pkg) - node.level + 1])
                mod = f"{base}.{node.module}" if node.module else base
                if not node.module:  # "from . import service" names modules
                    for alias in node.names:
                        yield f"{mod}.{alias.name}", id(node) in top
                    continue
            else:
                mod = node.module
            yield mod, id(node) in top


def _package_of(module: str):
    m = re.match(r"desktop\.(\w+)", module)
    return m.group(1) if m and m.group(1) in PACKAGES + ("web",) else None


def _files(package):
    return sorted((DESKTOP / package).rglob("*.py"))


def test_lay01_dependencies_go_one_way():
    problems = []
    for package in PACKAGES:
        for f in _files(package):
            rel = f.relative_to(DESKTOP).as_posix()
            for module, at_top in _imports(f):
                target = _package_of(module)
                if target is None or target == package:
                    continue
                if target in ALLOWED[package]:
                    continue
                if not at_top and (rel, target) in LAZY_ALLOWED:
                    continue
                problems.append(f"{rel} imports {module}")
    assert problems == []


def test_lay02_nothing_imports_server_or_web():
    for package in ("core", "ocr", "tts"):
        for f in _files(package):
            for module, _ in _imports(f):
                assert _package_of(module) not in ("server", "web"), f"{f.name} imports {module}"
    for f in DESKTOP.glob("*.py"):  # every package may import these, so they import none
        for module, _ in _imports(f):
            assert _package_of(module) is None, f"{f.name} imports {module}"
    assert not list((DESKTOP / "web").rglob("*.py"))  # the frontend is static files only


def test_lay03_no_web_code_outside_server_and_no_gpu_imports_at_load():
    for package in ("core", "ocr", "tts"):
        for f in _files(package):
            for module, at_top in _imports(f):
                root = module.split(".")[0]
                assert root not in NO_WEB, f"{f.relative_to(DESKTOP)} imports {module}"
                if package == "core":
                    assert root not in NO_GPU_TOP_LEVEL, f"core imports {module}"
                elif at_top:  # ocr/tts load torch, Kokoro and docTR only when they run
                    assert root not in NO_GPU_TOP_LEVEL, f"{f.relative_to(DESKTOP)} imports {module} at load"


def test_lay04_cleaning_without_ocr_never_loads_it():
    """Optional OCR: importing core and cleaning a TXT loads neither desktop.ocr nor the web stack."""
    code = ("import sys, tempfile, pathlib; from desktop.core.normalize import normalize; "
            "d = pathlib.Path(tempfile.mkdtemp()); p = d / 'a.txt'; "
            "p.write_text('Chapter 1\\n\\n' + 'The cat sat on the mat and it was happy. ' * 40); "
            "normalize(p, ignore_language=True); "
            "print(sorted(m for m in sys.modules if m.startswith(('desktop.ocr', 'desktop.server', 'desktop.tts', "
            "'desktop.core.kindle', 'mobi', 'fastapi', 'torch', 'doctr'))))")
    out = subprocess.run([sys.executable, "-c", code], cwd=PROJECT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]", out.stdout + out.stderr


def _private(name: str) -> bool:
    return name.startswith("_") and not name.endswith("__")


def _private_uses(tree: ast.AST):
    """(line, name) for every private name taken from somewhere else: an import, an attribute of anything but
    self/cls/super(), or a name given to monkeypatch.setattr(), getattr() and the like."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            yield from ((node.lineno, a.name) for a in node.names if _private(a.name))
        elif isinstance(node, ast.Import):
            yield from ((node.lineno, a.name) for a in node.names if any(map(_private, a.name.split("."))))
        elif isinstance(node, ast.Attribute) and _private(node.attr):
            if ast.unparse(node.value) not in ("self", "cls", "super()"):
                yield node.lineno, ast.unparse(node)
        elif isinstance(node, ast.Call):
            called = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if called in ("setattr", "getattr", "hasattr", "delattr") and ast.unparse(node.args[0]) != "self":
                for arg in node.args[:2]:  # (object, "name") or monkeypatch's "module.name"
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
                            and _private(arg.value.rsplit(".", 1)[-1]):
                        yield node.lineno, arg.value


def test_lay06_no_private_names_from_other_modules():
    """In the code and in the tests (D-060). A name that others need is public."""
    files = [*DESKTOP.rglob("*.py"), *(PROJECT / "tests").rglob("*.py")]
    assert len(files) > 40
    problems = [f"{f.relative_to(PROJECT).as_posix()}:{line} {name}" for f in files
                for line, name in _private_uses(ast.parse(f.read_text(encoding="utf-8")))]
    assert problems == []


def test_lay06_finds_every_kind_of_use():
    code = ("from a import _b\nimport a._c\na._d()\nself.x._e = 1\nmonkeypatch.setattr(a, '_f', 1)\n"
            "monkeypatch.setattr('a._g', 1)\ngetattr(a, '_h')\n"
            "from __future__ import annotations\nself._ok\ncls._ok\nsuper()._ok()\na.__name__\n_ok()\n"
            "getattr(self, '_ok')\nsetattr(a, 'b', '_ok')\n")
    found = list(_private_uses(ast.parse(code)))
    assert sorted(line for line, _ in found) == [1, 2, 3, 4, 5, 6, 7]


def test_lay05_installed_commands_point_at_mains():
    text = (PROJECT / "pyproject.toml").read_text(encoding="utf-8")
    scripts = dict(re.findall(r'^((?:epub2ear|ebook)-[\w-]+)\s*=\s*"([\w.:]+)"', text, re.M))
    assert set(scripts) == {"epub2ear-server", "epub2ear-normalize", "epub2ear-convert",
                            "ebook-server", "ebook-normalize", "ebook-convert"}
    for old in ("server", "normalize", "convert"):  # the old names are aliases of the new ones (D-053)
        assert scripts["ebook-" + old] == scripts["epub2ear-" + old]
    for target in scripts.values():
        module, func = target.split(":")
        out = subprocess.run([sys.executable, "-c", f"import {module} as m; assert callable(m.{func})"],
                             cwd=PROJECT, capture_output=True, text=True)
        assert out.returncode == 0, target + out.stderr
