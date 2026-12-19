#!/usr/bin/env python3
"""Pocket Internet -> Deck Host.

Opens the Pocket Internet server (port 43230 by default) in a Deck Host window.

Finding the Deck Host (first match wins):
  1. the POCKET_INTERNET_DECK_HOST environment variable (full path to deck_host.py)
  2. this ROM dropped into ROM DECK's roms/ folder:  <ROM DECK>/shell/deck_host.py
  3. this ROM cloned next to ROM DECK:  ../rom-deck-surface/shell/deck_host.py
  4. a sibling the-deck-host folder:  ../the-deck-host/shell/deck_host.py

No Deck Host? Run run-go-browser.bat (or python prod/www_sys/server.py) and open
http://127.0.0.1:43230/ in any browser instead.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PROD = Path(__file__).resolve().parent
ROM = PROD.parent
SYS = PROD / "www_sys"
PORT = os.environ.get("GO_PORT", os.environ.get("LIBRARY_PORT", "43230"))
os.environ.setdefault("GO_HOST", "127.0.0.1")
URL = f"http://127.0.0.1:{PORT}/"
HEALTH = f"http://127.0.0.1:{PORT}/api/health"


def _ancestors(path: Path, depth: int = 4) -> list[Path]:
    out = [path]
    for _ in range(depth):
        if out[-1].parent == out[-1]:
            break
        out.append(out[-1].parent)
    return out


def find_deck_host() -> Path | None:
    env = os.environ.get("POCKET_INTERNET_DECK_HOST", "").strip()
    if env:
        p = Path(env).expanduser()
        return p if p.is_file() else None
    candidates: list[Path] = []
    for base in _ancestors(ROM):
        candidates.append(base / "shell" / "deck_host.py")
        for name in ("rom-deck-surface", "ROM_DECK", "the-deck-host"):
            candidates.append(base / name / "shell" / "deck_host.py")
    for c in candidates:
        if c.is_file():
            return c
    return None


def main() -> int:
    if not (SYS / "server.py").is_file():
        print("Pocket Internet: server missing", file=sys.stderr)
        return 1
    deck = find_deck_host()
    if deck is None:
        print(
            "Pocket Internet could not find the Deck Host window runtime (shell/deck_host.py).\n\nPut this folder inside ROM DECK's roms/ folder, clone ROM DECK next to it,\n\nor set POCKET_INTERNET_DECK_HOST to the full path of deck_host.py.\n\nOr run it in a browser: prod/run-go-browser.bat -> http://127.0.0.1:%s/" % PORT,
            file=sys.stderr,
        )
        return 1
    # Microsite first: 800x600, then the expand step goes to 1024x768.
    w = os.environ.get("GO_WIDTH", "800")
    h = os.environ.get("GO_HEIGHT", "600")
    os.environ.setdefault("DECK_HOST_EXPANDED_WIDTH", "1024")
    os.environ.setdefault("DECK_HOST_EXPANDED_HEIGHT", "768")
    cmd = [
        sys.executable,
        str(deck),
        "--title",
        "Pocket Internet",
        "--profile",
        "desk",
        "--width",
        str(w),
        "--height",
        str(h),
        "--url",
        URL,
        "--health",
        HEALTH,
        "--health-timeout",
        "20",
        "--spawn",
        f"{sys.executable} server.py",
        "--spawn-cwd",
        str(SYS),
    ]
    print("Pocket Internet - Deck Host")
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
