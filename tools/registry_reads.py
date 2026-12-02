"""Which Windows files name a registry value: evidence for whether Windows reads it.

    python tools/registry_reads.py          # the retired tweaks' values, plus known-read controls
    python tools/registry_reads.py --all    # also every .dll, .sys and .exe in System32 and drivers

Windows names a registry value in the binary that reads it (UTF-16 or ASCII). A name found in
no system file is not read by Windows: that settles a "folklore" value. A name found is only a
candidate: Process Monitor shows whether and when it is read (docs/project/system-tweaks.md,
"Registry reads"). The kernel reads its Session Manager\\kernel values straight from the hive
at boot, before any driver can log it, so for those this scan is the only evidence.

Controls are values Windows is known to read; if a control isn't found, the scan is wrong.
Read-only, Windows only, stdlib only. Prints a table, and --json FILE saves the hits.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SYSTEM32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"

# value name -> (where Windows would read it, the files that most likely do)
QUESTIONS = {
    "HwFlipQueueLength": (
        r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        ["drivers/dxgkrnl.sys", "drivers/dxgmms2.sys", "dxgi.dll"],
    ),
    "MaxFrameLatency": (
        r"HKLM\SOFTWARE\Microsoft\DXGI",
        ["dxgi.dll", "d3d11.dll", "d3d12.dll", "d3d12core.dll", "d3d9.dll"],
    ),
    "DisableThrottling": (
        r"HKCU\Software\Microsoft\Windows\DWM",
        ["dwm.exe", "udwm.dll", "dwmcore.dll", "dwminit.dll", "dwmapi.dll"],
    ),
    "CoalescingTimerInterval": (
        r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
        ["ntoskrnl.exe"],
    ),
}
CONTROLS = {  # known to be read: the scan must find these
    "HwSchMode": ["drivers/dxgkrnl.sys"],
    "GlobalTimerResolutionRequests": ["ntoskrnl.exe"],
    "OverlayTestMode": ["dwmcore.dll", "udwm.dll", "dwminit.dll"],
}


def needles(name: str) -> list[bytes]:
    return [name.encode("utf-16-le"), name.encode("ascii")]


def hits(path: Path, name: str) -> list[str]:
    """The encodings `name` appears in, in this file ([] when absent or unreadable)."""
    try:
        data = path.read_bytes()
    except OSError:
        return []
    found = []
    for enc, n in zip(("utf-16", "ascii"), needles(name)):
        if n in data:
            found.append(enc)
    return found


def every_binary() -> list[Path]:
    out = []
    for folder in (SYSTEM32, SYSTEM32 / "drivers"):
        for pattern in ("*.dll", "*.sys", "*.exe"):
            out += sorted(folder.glob(pattern))
    return out


def scan(names: dict[str, list[str]], extra: list[Path]) -> dict[str, list[tuple[str, list]]]:
    out: dict[str, list[tuple[str, list]]] = {}
    for name, files in names.items():
        paths = [SYSTEM32 / f for f in files] + extra
        seen = set()
        found = []
        for p in paths:
            key = str(p).casefold()
            if key in seen:
                continue
            seen.add(key)
            enc = hits(p, name)
            if enc:
                found.append(
                    (str(p.relative_to(SYSTEM32)) if p.is_relative_to(SYSTEM32) else str(p), enc)
                )
        out[name] = found
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--all", action="store_true", help="scan every binary in System32 and drivers")
    ap.add_argument("--json", type=Path, help="save the hits here")
    args = ap.parse_args(argv)
    if sys.platform != "win32":
        print("Windows only: it reads the system's own files.", file=sys.stderr)
        return 2
    extra = every_binary() if args.all else []
    if extra:
        print(f"Scanning {len(extra)} files in {SYSTEM32} and its drivers folder...")
    build = sys.getwindowsversion().build
    questions = scan({k: v[1] for k, v in QUESTIONS.items()}, extra)
    controls = scan(CONTROLS, [])
    print(f"Windows build {build}\n")
    print("Value                          Found in")
    for name, found in questions.items():
        where = ", ".join(f"{f} ({'/'.join(e)})" for f, e in found) or "nowhere"
        print(f"{name:<30} {where}")
    print("\nControls (must be found)")
    bad = 0
    for name, found in controls.items():
        where = (
            ", ".join(f"{f} ({'/'.join(e)})" for f, e in found) or "NOT FOUND: the scan is wrong"
        )
        bad += not found
        print(f"{name:<30} {where}")
    if args.json:
        args.json.write_text(
            json.dumps({"build": build, "all": args.all, "questions": questions,
                        "controls": controls}, indent=1),
            encoding="utf-8",
        )  # fmt: skip
        print(f"\nSaved {args.json}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
