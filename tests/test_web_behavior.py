"""Runs the web page's behavior tests (tests/web/app.test.cjs) with Node, which needs no npm packages (D-073). IDs
refer to desktop/docs/test-cases.md."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests" / "web" / "app.test.cjs"


def test_ui43_to_ui48_page_behavior():
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):  # skipped there, the page would go untested without anyone noticing
            pytest.fail("Node isn't installed: see the python job in .github/workflows/ci.yml")
        pytest.skip("Node isn't installed")
    # cwd and a relative path, so a folder name with special characters isn't read as a pattern
    r = subprocess.run([node, "--test", "--test-reporter=tap", TESTS.relative_to(ROOT).as_posix()], cwd=ROOT,
                       capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    output = r.stdout + r.stderr
    assert r.returncode == 0, output
    counts = dict(re.findall(r"^# (tests|pass|skipped|todo) (\d+)$", r.stdout, re.M))
    written = len(re.findall(r"^\s*test\(", TESTS.read_text(encoding="utf-8"), re.M))
    assert int(counts["tests"]) >= written > 0, output  # they really ran (one of them runs twice)
    assert counts["pass"] == counts["tests"] and counts["skipped"] == counts["todo"] == "0", output
