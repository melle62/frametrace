"""The Market page in the window: the official list, install and remove, a custom extension."""

from __future__ import annotations

import json

from test_extension import write_ext
from test_extension_window import _pump, _texts, _window
from test_market import CODE, zipped

from frametrace import extension, market


def _github(tmp_path, monkeypatch):
    """A fake GitHub: the Market's index plus two repos, as zips. Returns the urls asked for."""
    official = write_ext(tmp_path / "gh" / "auto", CODE, id="auto-bench", name="Auto bench", version="0.4.0",
                         games=["cs2.exe"], access="cs2's console log")  # fmt: skip
    custom = write_ext(tmp_path / "gh" / "custom", CODE, id="someones-ext", version="1.0.0",
                       access="your Documents folder")  # fmt: skip
    index = {"version": 1, "extensions": [{
        "id": "auto-bench", "name": "Auto bench", "repo": "melle62/auto-bench", "ref": "c0ffee",
        "version": "0.4.0", "sha256": extension.content_hash(official), "games": ["cs2.exe"],
        "purpose": "Runs the benchmark map again and again.", "access": "cs2's console log",
    }]}  # fmt: skip
    bodies = {
        market.INDEX_URL: json.dumps(index).encode(),
        market.archive_url("melle62/auto-bench", "c0ffee"): zipped(official, "auto-bench-c0ffee"),
        market.archive_url("someone/ext", "HEAD"): zipped(custom, "ext-main"),
    }
    asked = []

    def fetch(url):
        asked.append(url)
        if url not in bodies:
            raise market.MarketError(f"Couldn't download {url}: HTTP 404")
        return bodies[url]

    monkeypatch.setattr(market, "_fetch", fetch)
    return asked


def test_the_market_installs_an_official_extension_and_removes_it(tk_root, tmp_path, monkeypatch):
    asked = _github(tmp_path, monkeypatch)
    app, _h = _window(tk_root, tmp_path, monkeypatch)
    app.open_market()
    assert _pump(tk_root, lambda: app.market_items is not None and not app.market_busy)
    assert asked == [market.INDEX_URL]
    texts = _texts(app.page_market)
    assert "auto bench" in texts and "install" in texts and "not installed" in texts
    assert "installed from elsewhere" in texts and "not reviewed" in texts  # the test's own two
    app.market_install(app.market_items[0])
    assert _pump(tk_root, lambda: not app.market_busy)
    assert app.market_error is None
    assert (tmp_path / "extensions" / "auto-bench" / "__init__.py").is_file()
    texts = _texts(app.page_market)
    assert "installed" in texts and "remove" in texts
    inst = market.installed_by_id(tmp_path / "extensions")["auto-bench"]
    app.ask_remove_extension(inst)
    assert app.confirm and app.confirm[0].startswith("Remove Auto bench?")
    app.remove_extension("auto-bench")
    assert not (tmp_path / "extensions" / "auto-bench").exists()
    app.on_close()


def test_a_tampered_download_is_not_installed(tk_root, tmp_path, monkeypatch):
    _github(tmp_path, monkeypatch)
    app, _h = _window(tk_root, tmp_path, monkeypatch)
    app.open_market()
    assert _pump(tk_root, lambda: app.market_items is not None and not app.market_busy)
    item = app.market_items[0]
    item.sha256 = "0" * 64
    app.market_install(item)
    assert _pump(tk_root, lambda: not app.market_busy)
    assert "isn't what the Market lists" in (app.market_error or "")
    assert not (tmp_path / "extensions" / "auto-bench").exists()
    assert "try again" in _texts(app.page_market)
    app.on_close()


def test_a_custom_extension_shows_what_it_touches_before_it_installs(
    tk_root, tmp_path, monkeypatch
):
    _github(tmp_path, monkeypatch)
    app, _h = _window(tk_root, tmp_path, monkeypatch)
    app.open_market()
    assert _pump(tk_root, lambda: not app.market_busy)
    app.market_url_var.set("https://github.com/someone/ext")
    app.market_check_custom()
    assert _pump(tk_root, lambda: not app.market_busy)
    assert app.market_custom is not None and app.market_custom.manifest.id == "someones-ext"
    assert not (tmp_path / "extensions" / "someones-ext").exists()  # nothing installed yet
    texts = _texts(app.page_market)
    assert "install anyway" in texts and "cancel" in texts
    app.market_install_custom()
    assert (tmp_path / "extensions" / "someones-ext" / "__init__.py").is_file()
    assert app.market_custom is None and app.market_url_var.get() == ""
    app.market_url_var.set("https://github.com/nobody/missing")
    app.market_check_custom()
    assert _pump(tk_root, lambda: not app.market_busy)
    assert "no public repo nobody/missing" in (app.market_error or "")
    assert app.market_custom is None
    app.on_close()


def test_leaving_the_market_for_a_capture_and_back(tk_root, tmp_path, monkeypatch):
    _github(tmp_path, monkeypatch)
    app, h = _window(tk_root, tmp_path, monkeypatch)
    app.open_market()
    assert app.view_market and app.on_page
    app.open_profile(h.key)
    assert not app.view_market and not app.page_market.winfo_manager()
    app.open_tweaks()
    assert not app.view_market
    app.open_market()
    assert app.view_market and not app.view_tweaks
    app.on_close()
