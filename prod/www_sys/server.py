#!/usr/bin/env python3
"""My Pocket Go â€” early internet in WWW chrome. Edit in Obsidian, refresh here."""

from __future__ import annotations

# OIX_SPLIT 20261015: pure move. The code lives in components/*.py and runs in THIS module's
# namespace, in this order, exactly as the old single file did. server.py stays the entry point.
from pathlib import Path as _SplitPath

_SPLIT_PARTS = ('core', 'rosedoc_wire', 'sky_wire', 'util_io', 'shells_render', 'cabinets', 'cu', 'notes_blotter', 'lookups', 'dictionary', 'readme_mira', 'routes_http', 'boot')
for _split_part in _SPLIT_PARTS:
    _split_file = _SplitPath(__file__).resolve().parent / "components" / (_split_part + ".py")
    exec(compile(_split_file.read_text(encoding="utf-8"), str(_split_file), "exec", dont_inherit=True), globals())
del _split_part, _split_file
