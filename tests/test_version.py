"""The app's version (desktop/version.py, D-063). IDs: VER-xx in desktop/docs/test-cases.md."""
import re
import shutil
import subprocess
import sys
from importlib import metadata

import pytest

from desktop import PROJECT, version
from desktop.paths import DataPaths
from desktop.server.context import AppContext
from desktop.version import app_version
from tests.helpers import V1

needs_git = pytest.mark.skipif(not shutil.which("git"), reason="git isn't installed")


@pytest.fixture
def package(monkeypatch):
    """Sets the installed package's version; None: not installed."""
    def set_to(value):
        def fake(name):
            assert name == "epub2ear"
            if value is None:
                raise metadata.PackageNotFoundError(name)
            return value
        monkeypatch.setattr(metadata, "version", fake)
    set_to("0.8.0.post1.dev9+gc1eb469")
    return set_to


def git_says(monkeypatch, stdout="", code=0, error=None):
    calls = []

    def run(cmd, **kw):
        calls.append((list(cmd), kw))
        if error:
            raise error
        return subprocess.CompletedProcess(cmd, code, stdout, "")
    monkeypatch.setattr(version.subprocess, "run", run)
    return calls


def git(folder, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                    "-c", "tag.gpgsign=false", *args], cwd=folder, check=True, capture_output=True)


@pytest.mark.parametrize("said, want", [("v0.8.0\n", "0.8.0"), ("v0.8.0-9-gc1eb469\n", "0.8.0-9-gc1eb469"),
                                        ("c1eb469\n", "c1eb469")])
def test_ver01_from_git_without_the_v(tmp_path, monkeypatch, package, said, want):
    (tmp_path / ".git").mkdir()
    calls = git_says(monkeypatch, said)
    assert app_version(tmp_path) == want
    (cmd, kw), = calls
    assert cmd == ["git", "describe", "--tags", "--match", "v[0-9]*", "--always"]
    assert kw["cwd"] == tmp_path and kw["timeout"] == version.GIT_TIMEOUT_S


def test_ver02_same_command_as_the_android_app():
    gradle = (PROJECT / "android" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    command = re.search(r'commandLine\(("git", "describe".*?)\)', gradle).group(1)
    assert tuple(re.findall(r'"([^"]+)"', command)) == version.DESCRIBE


@pytest.mark.parametrize("kw", [{"code": 128}, {"stdout": "\n"}, {"error": FileNotFoundError("git")},
                                {"error": subprocess.TimeoutExpired("git", 5)}])
def test_ver03_the_package_when_git_fails(tmp_path, monkeypatch, package, kw):
    (tmp_path / ".git").write_text("gitdir: elsewhere")  # a file in a worktree
    assert git_says(monkeypatch, **kw) == []
    assert app_version(tmp_path) == "0.8.0.post1.dev9+gc1eb469"
    package(version.NO_GIT_VERSION)  # a ZIP download: never shown as if it were a release
    assert app_version(tmp_path) == "unknown"
    package(None)
    assert app_version(tmp_path) == "unknown"


def test_ver04_git_is_not_asked_without_a_repository(tmp_path, monkeypatch, package):
    calls = git_says(monkeypatch, "v9.9.9\n")
    assert app_version(tmp_path) == "0.8.0.post1.dev9+gc1eb469" and calls == []


@needs_git
def test_ver05_real_git_and_never_a_parent_folders_repository(tmp_path, package):
    git(tmp_path, "init")
    git(tmp_path, "commit", "--allow-empty", "-m", "one")
    git(tmp_path, "tag", "-a", "v1.2.3", "-m", "release")
    git(tmp_path, "tag", "not-a-version")
    assert app_version(tmp_path) == "1.2.3"
    git(tmp_path, "commit", "--allow-empty", "-m", "two")
    git(tmp_path, "tag", "other-2")  # nearer, but not a release tag
    assert re.fullmatch(r"1\.2\.3-1-g[0-9a-f]{4,}", app_version(tmp_path))

    inner = tmp_path / "epub2ear"
    (inner / ".git").mkdir(parents=True)  # broken: git alone would look further up and find 1.2.3
    out = subprocess.run(version.DESCRIBE, cwd=inner, capture_output=True, text=True)
    assert out.stdout.startswith("v1.2.3")
    assert app_version(inner) == "0.8.0.post1.dev9+gc1eb469"


def test_ver06_info_and_a_new_context(api, tmp_path, monkeypatch):
    calls = git_says(monkeypatch, "v9.9.9\n")
    assert AppContext(DataPaths(tmp_path / "other")).version == "unknown" and calls == []  # making one reads nothing
    monkeypatch.setattr(api.ctx, "version", "1.2.3-4-gabcdef0")
    info = api.get(f"{V1}/info").json()
    assert (info["version"], info["api_version"]) == ("1.2.3-4-gabcdef0", 1)
    assert api.get("/openapi.json").json()["info"]["version"] == "1"  # still the API's version


def test_ver07_the_package_version_comes_from_the_tags():
    if sys.version_info >= (3, 11):
        import tomllib
    else:
        tomllib = pytest.importorskip("tomli")
    config = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in config["project"] and config["project"]["dynamic"] == ["version"]
    scm = config["tool"]["setuptools_scm"]
    assert scm["fallback_version"] == version.NO_GIT_VERSION
    described = scm["scm"]["git"]["describe_command"]
    assert described[described.index("--match") + 1] == version.DESCRIBE[version.DESCRIBE.index("--match") + 1]
