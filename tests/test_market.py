"""The Market: the index, downloads checked against it, custom extensions."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from test_extension import MANIFEST, write_ext

from frametrace import extension, market

CODE = "def run(host, argv):\n    return 0\n"


def zipped(folder: Path, top: str, extra: dict[str, bytes] | None = None) -> bytes:
    """A folder zipped as GitHub's archive does: everything under one top folder."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zf.write(path, f"{top}/{path.relative_to(folder).as_posix()}")
        for name, data in (extra or {}).items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.fixture
def ext_src(tmp_path):
    return write_ext(tmp_path / "src", CODE, id="demo-ext", version="0.2.0")


def listing(src: Path, **kw) -> market.Listing:
    fields = {
        "id": "demo-ext", "name": "Demo", "repo": "melle62/demo", "ref": "abc123",
        "version": "0.2.0", "sha256": extension.content_hash(src), "purpose": "Tests.",
        "access": "nothing", "games": ["game.exe"],
    }  # fmt: skip
    return market.Listing(**{**fields, **kw})


def test_content_hash_is_what_install_copies(tmp_path, ext_src):
    h = extension.content_hash(ext_src)
    (ext_src / "__pycache__").mkdir()
    (ext_src / "__pycache__" / "x.pyc").write_bytes(b"compiled")
    (ext_src / ".git").mkdir()
    (ext_src / ".git" / "HEAD").write_text("ref")
    assert extension.content_hash(ext_src) == h  # left out, as install leaves them out
    init = ext_src / "__init__.py"
    init.write_bytes(init.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert extension.content_hash(ext_src) == h  # a Windows clone's CRLF hashes as LF
    (ext_src / "extra.py").write_text("x = 1\n")
    assert extension.content_hash(ext_src) != h
    assert extension.cli(["hash", str(ext_src)]) == 0


def test_the_index_keeps_only_complete_entries(ext_src):
    good = listing(ext_src).__dict__
    data = json.dumps({"version": 1, "extensions": [
        good, {**good, "id": "no-hash", "sha256": "x"}, {"id": "half"}, "junk",
        {**good, "id": "bad-repo", "repo": "not a repo"},
    ]}).encode()  # fmt: skip
    assert [i.id for i in market.parse_index(data)] == ["demo-ext"]
    with pytest.raises(market.MarketError, match="newer than this Frametrace"):
        market.parse_index(json.dumps({"version": 9, "extensions": []}).encode())
    with pytest.raises(market.MarketError):
        market.parse_index(b"<html>")
    urls = []
    got = market.fetch_index(lambda u: urls.append(u) or data)
    assert urls == [market.INDEX_URL] and got[0].ref == "abc123"


def test_an_official_extension_installs_only_when_it_matches(tmp_path, ext_src):
    root = tmp_path / "extensions"
    archive = zipped(ext_src, "demo-abc123")
    fetched = []

    def fetch(url):
        fetched.append(url)
        return archive

    m = market.install_listing(listing(ext_src), fetch, root)
    assert m.id == "demo-ext" and (root / "demo-ext" / "__init__.py").is_file()
    assert fetched == ["https://github.com/melle62/demo/archive/abc123.zip"]
    with pytest.raises(market.MarketError, match="isn't what the Market lists"):
        market.install_listing(listing(ext_src, sha256="0" * 64), fetch, tmp_path / "other")
    assert not (tmp_path / "other").exists()
    with pytest.raises(market.MarketError, match="not 'other-id'"):
        market.install_listing(listing(ext_src, id="other-id"), fetch, tmp_path / "other")


def test_a_zip_that_leaves_its_folder_or_isnt_an_extension_is_refused(tmp_path, ext_src):
    evil = zipped(ext_src, "demo-abc", {"../evil.py": b"x"})
    with pytest.raises(market.MarketError, match="outside its folder"):
        market.download_folder("o/r", "abc", tmp_path / "a", lambda u: evil)
    assert not (tmp_path / "evil.py").exists()
    (tmp_path / "none").mkdir()
    (tmp_path / "none" / "README.md").write_text("just a repo")
    empty = zipped(tmp_path / "none", "repo-abc")
    with pytest.raises(market.MarketError, match="not an extension"):
        market.download_folder("o/r", "abc", tmp_path / "b", lambda u: empty)
    with pytest.raises(market.MarketError, match="didn't send a zip"):
        market.download_folder("o/r", "abc", tmp_path / "c", lambda u: b"Not Found")
    big = b"x" * (market.MAX_ZIP + 1)
    with pytest.raises(market.MarketError, match="too big"):
        market.download_folder("o/r", "abc", tmp_path / "d", lambda u: big)


def test_a_custom_extension_is_read_before_it_installs(tmp_path, ext_src):
    archive = zipped(ext_src, "demo-main")
    urls = []
    custom = market.fetch_custom(
        "https://github.com/someone/demo/tree/main", lambda u: urls.append(u) or archive
    )
    assert urls == ["https://github.com/someone/demo/archive/main.zip"]
    assert custom.manifest.access == MANIFEST["access"] and custom.folder.is_dir()
    m = custom.install(tmp_path / "extensions")
    assert m.id == "demo-ext" and not custom.folder.exists()  # the download is cleaned up
    again = market.fetch_custom("someone/demo", lambda u: archive)
    again.discard()
    assert not again.folder.exists()
    with pytest.raises(market.MarketError, match="Paste a GitHub address"):
        market.fetch_custom("https://example.com/x", lambda u: archive)


def test_state_against_what_is_installed(tmp_path, ext_src):
    root = tmp_path / "extensions"
    item = listing(ext_src)
    assert market.state(item, {}) == "install"
    extension.install(ext_src, root)
    installed = market.installed_by_id(root)
    assert market.state(item, installed) == "installed"
    assert market.state(listing(ext_src, version="0.10.0"), installed) == "update"
    (root / "demo-ext" / "__init__.py").write_text(CODE + "# edited\n")
    assert market.state(item, installed) == "changed"  # same id and version, other files
