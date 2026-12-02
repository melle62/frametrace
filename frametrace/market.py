"""The Market: official extensions to install from the window, and custom ones from GitHub.

The official list is `index.json` in melle62/frametrace-market. Each entry names an
extension's repo, the commit to install (`ref`), its version and its content hash
(extension.content_hash, `python -m frametrace ext hash FOLDER`). Installing downloads that
commit from GitHub as a zip, checks the hash and the manifest's id against the entry, and
installs it as `ext install` does. A custom extension is any GitHub repo: the window shows what
its manifest says it touches and that nobody reviewed it, and installs it only when the user says
so. Nothing here runs an extension's code: installing only copies files.

    {"version": 1, "extensions": [{"id": "cs2-auto", "name": "Auto CS2 Benchmark",
      "repo": "melle62/frametrace-cs2-auto", "ref": "<commit>", "version": "0.3.2",
      "sha256": "<content hash>", "games": ["cs2.exe"], "purpose": "...", "access": "..."}]}
"""

from __future__ import annotations

import io
import json
import re
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from frametrace import download, extension

INDEX_URL = "https://raw.githubusercontent.com/melle62/frametrace-market/main/index.json"
INDEX_VERSION = 1
MAX_ZIP = 20 * 1024 * 1024  # an extension is a few Python files: refuse anything near this
MAX_FILES = 500
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_REF = re.compile(r"^[A-Za-z0-9_./-]{1,100}$")

Fetch = Callable[[str], bytes]  # url -> body; None means download from GitHub


class MarketError(RuntimeError):
    pass


def _fetch(url: str) -> bytes:
    try:
        return download.download(url, say=lambda _t: None)
    except download.DownloadError as e:
        raise MarketError(f"Couldn't download {url}: {e}") from None


@dataclass
class Listing:
    """One official extension in the index."""

    id: str
    name: str
    repo: str
    ref: str
    version: str
    sha256: str
    purpose: str
    access: str
    games: list[str] = field(default_factory=list)
    author: str = ""


def parse_index(data: bytes) -> list[Listing]:
    try:
        raw = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise MarketError(f"The Market's index isn't readable: {e}") from None
    if not isinstance(raw, dict) or not isinstance(raw.get("extensions"), list):
        raise MarketError("The Market's index has no list of extensions.")
    if int(raw.get("version") or 0) > INDEX_VERSION:
        raise MarketError("The Market's index is newer than this Frametrace: update Frametrace.")
    out = []
    for e in raw["extensions"]:
        if not isinstance(e, dict):
            continue
        known = {k: e[k] for k in Listing.__dataclass_fields__ if k in e}
        try:
            item = Listing(**known)
        except TypeError:
            continue  # an entry missing a field is left out
        if (
            _REPO.match(item.repo)
            and _REF.match(item.ref)
            and re.fullmatch(r"[0-9a-f]{64}", item.sha256)
            and isinstance(item.games, list)
        ):
            out.append(item)
    return out


def fetch_index(fetch: Fetch | None = None, url: str = INDEX_URL) -> list[Listing]:
    return parse_index((fetch or _fetch)(url))


def parse_repo_url(text: str) -> tuple[str, str]:
    """owner/repo and the ref from what a user pastes: "https://github.com/o/r",
    ".../tree/<branch>", "github.com/o/r.git" or "o/r". No ref: the default branch (HEAD)."""
    t = text.strip().removesuffix("/")
    m = re.match(
        r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?"
        r"(?:/tree/([A-Za-z0-9_./-]+))?$",
        t,
    ) or re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$", t)
    if not m:
        raise MarketError("Paste a GitHub address, like https://github.com/owner/repo.")
    ref = (m.group(3) if m.re.groups >= 3 else None) or "HEAD"
    return f"{m.group(1)}/{m.group(2)}", ref


def archive_url(repo: str, ref: str) -> str:
    return f"https://github.com/{repo}/archive/{ref}.zip"


def download_folder(repo: str, ref: str, dest: Path, fetch: Fetch | None = None) -> Path:
    """Download repo at ref as a zip and unpack it into dest. Returns the folder with the
    manifest. Refuses a zip that's too big, has too many files or a path that leaves dest."""
    if not _REPO.match(repo) or not _REF.match(ref):
        raise MarketError(f"Not a GitHub repo and ref: {repo} {ref}")
    try:
        data = (fetch or _fetch)(archive_url(repo, ref))
    except MarketError as e:
        if "404" not in str(e):
            raise
        raise MarketError(
            f"GitHub has no public repo {repo} at {ref}. Check the address: a private repo "
            "can't be installed."
        ) from None
    if len(data) > MAX_ZIP:
        raise MarketError(f"{repo} is {len(data) // 1024 // 1024} MB: too big for an extension.")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise MarketError(f"GitHub didn't send a zip for {repo} {ref}.") from None
    members = zf.infolist()
    if len(members) > MAX_FILES or sum(m.file_size for m in members) > MAX_ZIP:
        raise MarketError(f"{repo} has too many or too large files for an extension.")
    root = dest.resolve()
    for m in members:
        target = (root / m.filename).resolve()
        if not target.is_relative_to(root):
            raise MarketError(f"{repo}'s zip has a path outside its folder: {m.filename}")
    zf.extractall(root)
    found = [p.parent for p in root.rglob(extension.MANIFEST) if p.parent.parent == root]
    if len(found) != 1:
        raise MarketError(f"{repo} has no {extension.MANIFEST} at its top: not an extension.")
    return found[0]


def install_listing(
    item: Listing, fetch: Fetch | None = None, root: Path | None = None
) -> extension.Manifest:
    """Download an official extension at its listed commit, check it is what the index says,
    and install it (replacing an older version; its data stays)."""
    with tempfile.TemporaryDirectory(prefix="frametrace-market-") as tmp:
        folder = download_folder(item.repo, item.ref, Path(tmp), fetch)
        got = extension.content_hash(folder)
        if got != item.sha256:
            raise MarketError(
                f"{item.name} from GitHub isn't what the Market lists (hash {got[:12]}…, "
                f"listed {item.sha256[:12]}…). Not installed."
            )
        m = extension.Manifest.read(folder)
        if m.id != item.id:
            raise MarketError(f"{item.repo} is {m.id!r}, not {item.id!r}. Not installed.")
        return extension.install(folder, root)


@dataclass
class Custom:
    """A custom extension downloaded for a look before it's installed."""

    repo: str
    ref: str
    manifest: extension.Manifest
    folder: Path
    tmp: tempfile.TemporaryDirectory

    def install(self, root: Path | None = None) -> extension.Manifest:
        try:
            return extension.install(self.folder, root)
        finally:
            self.discard()

    def discard(self) -> None:
        self.tmp.cleanup()


def fetch_custom(text: str, fetch: Fetch | None = None) -> Custom:
    """Download a custom extension from a GitHub address and read its manifest, without
    installing it: the window shows what it says it touches first."""
    repo, ref = parse_repo_url(text)
    tmp = tempfile.TemporaryDirectory(prefix="frametrace-market-")
    try:
        folder = download_folder(repo, ref, Path(tmp.name), fetch)
        m = extension.Manifest.read(folder)
        if not (folder / "__init__.py").is_file():
            raise MarketError(f"{repo} has no __init__.py with run(host, argv).")
    except (MarketError, extension.ExtensionError):
        tmp.cleanup()
        raise
    return Custom(repo, ref, m, folder, tmp)


def state(item: Listing, installed: dict[str, extension.Installed]) -> str:
    """install, update, installed (the reviewed copy) or changed (the same id, but not the
    files the Market lists: installed from elsewhere or edited since)."""
    inst = installed.get(item.id)
    if inst is None:
        return "install"
    if extension._version(item.version) > extension._version(inst.manifest.version):
        return "update"
    try:
        same = extension.content_hash(inst.folder) == item.sha256
    except OSError:
        same = False
    return "installed" if same else "changed"


def installed_by_id(root: Path | None = None) -> dict[str, extension.Installed]:
    return {i.manifest.id: i for i in extension.discover(root)}
