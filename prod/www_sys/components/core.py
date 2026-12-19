"""OIX component: core. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


import hashlib


import html


import json


import os


import re


import sqlite3


import subprocess


import sys


import threading


import time


import shutil


import urllib.error


import urllib.request


from datetime import datetime


from contextlib import contextmanager


from contextvars import ContextVar


from dataclasses import dataclass


from http.cookies import SimpleCookie


from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


from pathlib import Path


from urllib.parse import parse_qs, parse_qsl, quote, unquote, urlencode, urlparse


SYS = Path(__file__).resolve().parent


ROOT = SYS.parents[1]  # pocket root (!OIX_DEVOPS / pocket-go)


# Shared tools (Deck Host, ROM launcher, Glass Compost bench) live in one shared tools folder.
# A forest clone is not under that folder, so parents[1] is wrong there — prefer env, then
# the usual shared-tools folder when the-deck-host is present, else legacy two-up walk.
_alice_legacy = ROOT.parents[1]


_alice_env = Path(os.environ["ALICE_BOX"]) if os.environ.get("ALICE_BOX") else None


_alice_box = Path.home() / "ALICE_BOX"


if _alice_env and (_alice_env / "the-deck-host").is_dir():
    ALICE = _alice_env
elif (_alice_box / "the-deck-host").is_dir():
    ALICE = _alice_box
elif (_alice_legacy / "the-deck-host").is_dir():
    ALICE = _alice_legacy
else:
    ALICE = _alice_env or _alice_box


# Glass Compost mountain (crate tags). Cut-room overlay is bench.db.
COMPOST_YARD_DEFAULT = ROOT / "store" / "yard.db"


COMPOST_BENCH_DEFAULT = (
    ALICE / "le-awn-industries" / "glass-compost" / "prod" / "bench_sys" / "store" / "bench.db"
)


ROM_LAUNCHES = (
    ALICE / "the-deck-host" / "rom-launcher" / "prod" / "launch_sys" / "data" / "launches.json"
)


MATS = ROOT / "mats"


def _mypi_styles() -> Path:
    """Styles live in the shared .mypi pool; www_sys/mypi.yaml says where (root: <folder>)."""
    try:
        here = Path(__file__).resolve().parent
        cfg = next((d / "mypi.yaml" for d in (here, here.parent) if (d / "mypi.yaml").is_file()), here / "mypi.yaml")
        for line in cfg.read_text(encoding="utf-8").splitlines():
            if line.startswith("root:"):
                root = Path(line.split(":", 1)[1].strip().strip("'\""))
                if not root.is_absolute():  # standalone: relative to the mypi.yaml folder
                    root = (cfg.parent / root).resolve()
                return root / "styles"
    except OSError:
        pass
    return MATS / "styles"


STYLES = _mypi_styles()


MATS_IMGS = MATS / "imgs"


BEEN_FILE = ROOT / "prod" / "been.json"


BEEN_LOCK = threading.Lock()


JUMPS_FILE = ROOT / "prod" / "jumps.json"


JUMPS_LOCK = threading.Lock()


JUMPS_MAX = 80


LAST_FILE = ROOT / "prod" / "last.json"


LAST_LOCK = threading.Lock()


_LAST_RESTORED = False


LIBRARIAN = ROOT / "~librarian"


DETECTIVE_ROOT = ROOT / "~detective"


AGENT_ROOT = DETECTIVE_ROOT  # alias: old ~agent name




HELP_ROOT = ROOT / "~help"


CHARLIE_ROOT = ROOT / "~charlie"


TPS_ROOT = ROOT / "~tps"


DEVELOPER_ROOT = ROOT / "~developer"


LBR_LOCK = threading.RLock()  # reentrant: catalog field add/update -> ensure_code_chain, templates_apply -> ensure_crate re-take it (lilith-hang 20260926-212601)


SHELF_KIND = {
    "librarian": {
        "root": LIBRARIAN,
        "house": "LIBRARIAN",
        "prefix": "LBR",
        "scope": "page",
    },
    "detective": {
        "root": DETECTIVE_ROOT,
        "house": "DETECTIVE",
        "prefix": "DET",
        "scope": "page",
    },
    "charlie": {
        "root": CHARLIE_ROOT,
        "house": "CHARLIE",
        "prefix": "TAG",
        "scope": "page",
    },
    "tps": {
        "root": TPS_ROOT,
        "house": "TPS",
        "prefix": "TPS",
        "scope": "page",
    },
    "developer": {
        "root": DEVELOPER_ROOT,
        "house": "DEVELOPER",
        "prefix": "DEV",
        "scope": "page",
    },
}


# OIX terminals (stage 1): visible names only. Keys, folders, routes, house: data stay old.
TERMINAL_LABEL = {
    "librarian": "IO",
    "detective": "AB",
    "agent": "AB",
    "charlie": "CU",
    "developer": "DX",
    "tps": "TPS",
}


HOST = os.environ.get("GO_HOST", "0.0.0.0").strip() or "0.0.0.0"


PORT = int(os.environ.get("GO_PORT", os.environ.get("LIBRARY_PORT", "43230")))


SKU = "CO.MYPT-004-GO"


SKIP = {".obsidian", ".agents", ".claude", ".opencode", ".git", "~reader"}


# Ledger yaml next to notes — not doors. _shell.md is RESERVED_NOTES.
MACHINE_FILES = frozenset({"_hosts.yaml", "_marks.yaml", "_serial.yaml", "_banks.yaml"})


START_NAME = "start.md"


RECENT_NAME = "recent.md"


ROAM_NAME = "roam.md"


RESERVED_HOST_SLUGS = frozenset({"www", "start", "recent", "go", "oix", "roam"})


LOBBY_HOST_SLUGS = frozenset({"start", "recent", "go", "oix", "roam"})


CODES_HOST_SLUGS = frozenset({"codes", "code.glass", "codes.glass", "lookup.codebay"})


# go.code.glass is THE codes bank; codes / codes.glass are legacy names that alias to it (citations-repair 20260926-215618).
CODES_HOST_CANON = "lookup.codebay"  # CODEBAY 20261011: was code.glass


CODES_HOST_ORDER = ("lookup.codebay", "code.glass", "codes.glass", "codes")


CODES_LEGACY_SLUGS = frozenset({"codes", "codes.glass", "code.glass"})  # CODEBAY: all alias to lookup.codebay


RECENT_COUNT = 25


RECENT_CAP = 100


ENV_NAME = re.compile(r"^[A-Za-z0-9_-]+$")


CHIP_UID_RE = re.compile(r"^(leaf|card)\[(\d+)\]$", re.I)


CHIP_STEM_RE = re.compile(r"^(leaf|card)\[\d+\]", re.I)


FIELD_TOKEN = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_-]*)\}\}")


TOOL_SLOT_RE = re.compile(
    r"\{\{tool:([A-Za-z][A-Za-z0-9_-]*(?::[A-Za-z0-9._-]*)*)\}\}",
    re.I,
)


SLOT_NAMES = {
    "files",
    "spines",
    "doors",
    "worlds",
    "dir",
    "list",
    "paper",
    "insertdata",
    "subshell",
    "images",
    "slides",
    "thumbs",
    "faces",
    "cards",
    "shelf",
    "cover",
    "jacket",
    "crumb",
    "bread",
    "shellcrumb",
    "crumbback",
    "home",
    "roam",
    "root",
    "uses",
    "bags",
    "meta",
    "chips",
    "edges",
    "headers",
    "injector",
    "tagsearch",
    "taglook",
    "metasearch",
    "metalook",
    "cratesearch",
    "cratelook",
    "codelook",
    "codesearch",
    "huntsearch",
    "biblenav",
    "huntlook",
    "blotsearch",
    "blotlook",
    "erasearch",
    "eralook",
    "eventsearch",
    "eventlook",
    "peoplesearch",
    "peoplelook",
    "kvensearch",
    "kvenlook",
    "loresearch",
    "lorelook",
    "cardsearch",
    "cardlook",
    "compost",
    "codebanks",
    "codebank",
    "recent",
    "tree",
    "trayfaces",
}


WIKI_RE = re.compile(r"\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]")


TAG_RE = re.compile(r"(?<![&/\w])#([A-Za-z0-9][\w/-]*)")


HEADING_RE = re.compile(r"^\s{0,3}(#{1,5})\s+(.*)$")


DRESS_LEAD = re.compile(
    r"^(?:\{\{\.([A-Za-z][\w.-]*?)(?:#([A-Za-z][\w-]*))?\}\}|\{\{#([A-Za-z][\w-]*)\}\})\s*"
)


SPAN_RE = re.compile(
    r"\{\{span(?::(\.[A-Za-z][\w.-]*(?:#[A-Za-z][\w-]*)?|#[A-Za-z][\w-]*|[A-Za-z][\w.-]*))?\}\}(.*?)\{\{/span\}\}"
)


SPAN_LINE = re.compile(
    r"^\{\{span(?::(\.[A-Za-z][\w.-]*(?:#[A-Za-z][\w-]*)?|#[A-Za-z][\w-]*|[A-Za-z][\w.-]*))?\}\}(.*)$"
)


SPAN_CLOSE = re.compile(r"^\{\{/span\}\}\s*$")


SPAN_CLOSE_INLINE = re.compile(r"\{\{/span\}\}")


DIV_OPEN = re.compile(
    r"^\{\{(?:div|block):(\.[A-Za-z][\w.-]*(?:#[A-Za-z][\w-]*)?|#[A-Za-z][\w-]*|[A-Za-z][\w.-]*)\}\}(.*)$"
)


DIV_CLOSE = re.compile(r"^\{\{/(?:div|block)\}\}\s*$")


DIV_CLOSE_INLINE = re.compile(r"\{\{/(?:div|block)\}\}")


DIV_INLINE_RE = re.compile(
    r"\{\{(?:div|block):(\.[A-Za-z][\w.-]*(?:#[A-Za-z][\w-]*)?|#[A-Za-z][\w-]*|[A-Za-z][\w.-]*)\}\}(.*?)\{\{/(?:div|block)\}\}"
)


IMG_EMBED_RE = re.compile(r"!\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]")


IMG_TOKEN_RE = re.compile(r"\{\{img:([^}|]+)(?:\|([^}]*))?\}\}")


OUTLINK_RE = re.compile(r"\{\{(?:outlink|out):([^}|]+)(?:\|([^}]*))?\}\}", re.I)


# DICTIONARY: {{def:word}} or {{def:word|shown text}} -> word page on DICT_HOST_SLUG.
DEF_TOKEN_RE = re.compile(r"\{\{def:([^}|]+)(?:\|([^}]*))?\}\}", re.I)


# DICTIONARY: $word shorthand. $ at word start (start/space/punctuation before it, not
# a letter, digit, $, /, \\, ., :, -, = or &), then a letter. $25, $$, $x$ math-ish
# pairs, paths and query strings stay plain. Code spans/fences never reach it.
DICT_SIGIL_RE = re.compile(
    r"(?<![A-Za-z0-9_$/\\.:=&-])\$([A-Za-z](?:[A-Za-z0-9_-]*[A-Za-z0-9])?)(?![A-Za-z0-9_$-])"
)


ROM_TOKEN_RE = re.compile(
    r"\{\{rom:([A-Za-z0-9][A-Za-z0-9._-]{0,63})(?:\|([^}]*))?\}\}",
    re.I,
)


ROM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


IMG_MD_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)]+)\)")


FACE_CRATE_RE = re.compile(
    r"\{\{(?:face|card):(crate\.[A-Fa-f0-9]{16}|[A-Fa-f0-9]{16})\}\}",
    re.I,
)


LINK_CRATE_RE = re.compile(
    r"\{\{(link|crate):([^}|]+)(?:\|([^}]*))?\}\}",
    re.I,
)  # POCKET_LINK_GO_HOST


CHIP_SPLIT = re.compile(r"\s*[,;]\s*")


META_SLOT_RE = re.compile(
    r"\{\{(?:meta|chips)(?::(all|librarian|lib|agent|detective|det|tps|developer|dev))?\}\}",
    re.I,
)


RECENT_SLOT_RE = re.compile(r"\{\{recent(?::(\d{1,3}))?\}\}", re.I)


TREE_SLOT_RE = re.compile(r"\{\{(?:tree|dirtree:(?:shell|root))\}\}", re.I)


DIRTREE_MODE_RE = re.compile(
    r"\{\{dirtree(?::(all|folders|files|flat))?\}\}", re.I
)


DOORS_SLOT_RE = re.compile(r"\{\{(?:doors|worlds)(?::(cards|chips))?\}\}", re.I)


CABINET_FIELD_RE = re.compile(
    r"\{\{(lib|agt|det|tps|librarian|agent|detective|dev|developer):([A-Za-z][A-Za-z0-9 _.-]*)\}\}",
    re.I,
)


# One labeled chip (label + value), same atom as {{meta}} drops.
CHIP_FIELD_RE = re.compile(
    r"\{\{chip:(lib|agt|det|tps|librarian|agent|detective|dev|developer):([A-Za-z][A-Za-z0-9 _.-]*)\}\}",
    re.I,
)


MOUTH_CANON = {
    "lib": "librarian",
    "librarian": "librarian",
    "library": "librarian",
    "agt": "detective",
    "agent": "detective",
    "det": "detective",
    "detective": "detective",
    "cha": "charlie",
    "charlie": "charlie",
    "tps": "tps",
    "dev": "developer",
    "developer": "developer",
}


IMAGE_EXT = {".gif", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".ico"}


IMAGE_TYPE = {
    ".gif": "image/gif",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".bmp": "image/bmp",
    ".ico": "image/x-icon",
}


# Guest paper: listed and opened as a read-only text sheet (not markdown).
# Not images, not live HTML, not .md / .canvas / .chip.
TEXT_NOTE_EXT = frozenset(
    {
        ".txt",
        ".text",
        ".log",
        ".py",
        ".pyw",
        ".pyi",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".css",
        ".scss",
        ".json",
        ".jsonl",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
        ".conf",
        ".xml",
        ".csv",
        ".tsv",
        ".sql",
        ".sh",
        ".bash",
        ".ps1",
        ".bat",
        ".cmd",
        ".rs",
        ".go",
        ".rb",
        ".php",
        ".lua",
        ".pl",
        ".c",
        ".h",
        ".cc",
        ".cpp",
        ".hpp",
        ".java",
        ".kt",
        ".swift",
        ".cs",
        ".mdx",
        ".rst",
    }
)


TEXT_NOTE_MAX = 200_000


HTML_EXT = {".html", ".htm"}


HTML_ASSET_MAX = 5_000_000


HTML_ASSET_TYPE = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".eot": "application/vnd.ms-fontobject",
}


HTML_ASSET_TYPE.update(IMAGE_TYPE)


HOSTS_ROOT = ROOT / "~hosts"


HOSTS_FILE = HOSTS_ROOT / "_hosts.yaml"


MARKS_FILE = HOSTS_ROOT / "_marks.yaml"


MARK_INK = frozenset({"teal", "rose", "brass", "dim", "ok", "violet"})


MARK_BUILTINS: dict[str, dict[str, str]] = {
    "librarian": {"label": "IO", "ink": "teal"},
    "detective": {"label": "AB", "ink": "rose"},
    "charlie": {"label": "CU", "ink": "brass"},
    "tps": {"label": "TPS", "ink": "dim"},
    "cards": {"label": "CARDS", "ink": "violet"},
}


MARK_ALIASES = {
    "lib": "librarian",
    "library": "librarian",
    "lore": "cards",
    "agent": "detective",
    "hunt": "detective",
    "agt": "detective",
    "det": "detective",
    "cha": "charlie",
}


HOST_SLUG = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?$")


# go.* native vault hosts; roam.* connected libraries. Groups stay (host, rel).
# Dots in the slug are allowed so ~hosts/code.glass is go.code.glass.
# OIX_PREFIX 20261008: OIX SHOWS oix.{host} for native hosts and still READS go.{host}
# (old yaml pocket: go.… lines and old links keep working). roam.* is unchanged.
POCKET_SCHEME = "oix"


POCKET_SCHEMES_NATIVE = ("oix", "go")


GO_PREFIX = re.compile(
    r"^(?:oix|go|roam)\.([A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?)(?:/(.*))?$",
    re.I,
)


NATIVE_PREFIX_RE = re.compile(r"^(?:oix|go)\.", re.I)


# CARDS_PHASE2_PERF: per-GET-request memo (discover_hosts, crate index freshness).
_REQ_MEMO: ContextVar[dict | None] = ContextVar("pocket_go_req_memo", default=None)


_HUNT_Q: ContextVar[str] = ContextVar("pocket_go_hunt_q", default="")


_ERA_Q: ContextVar[str] = ContextVar("pocket_go_era_q", default="")


_PEOPLE_Q: ContextVar[str] = ContextVar("pocket_go_people_q", default="")


# PEOPLE_CITES_DEFER: page GETs on oix.lookup.vens paint the slip first; the
# "cited on" list (a whole-pocket scan) loads after via /api/peoplelook.
_PEOPLE_DEFER: ContextVar[bool] = ContextVar("pocket_go_people_defer", default=False)


_LORE_Q: ContextVar[str] = ContextVar("pocket_go_lore_q", default="")


# One-release alias: old go.inbox/{mouth}/... still finds trays/bay homes.
INBOX_LEGACY_HOME = {
    "librarian": "trays",
    "agent": "trays",
    "detective": "trays",
    "charlie": "trays",
    "tps": "trays",
    "boybots": "bay",
    "gemini": "bay",
}


COLORS = {
    "yellow": "#c9a227",
    "orange": "#c45c26",
    "red": "#a33b3b",
    "green": "#2d6a4f",
    "purple": "#6b3fa0",
    "blue": "#2c5aa0",
    "amber": "#c9892d",
}


ENV_STRIP = {
    "cc": "#e8a317",
    "journal": "#6a4028",
    "canvas": "#2a3f3d",
    "danyi": "#7a4a8a",
    "ports": "#e8b923",
    "bookstore": "#c9892d",
    "writing-club": "#2a4a8a",
    "whitepages": "#1e3a5f",
    "cast": "#6b3a2a",
    "tags": "#2a6a52",
    "pulls": "#8a5a18",
    "oix": "#6b5ea8",
    "business": "#9b1209",
    "yellowpages": "#9b1209",
    "desk": "#2c4a6e",
    "agentk": "#9a1c18",
    "terminal-ab": "#ff2400",
    "terminal-io": "#38b433",
    "poetry-club": "#a84c6c",
    "kmoire": "#c45c48",
    "chester": "#2bff00",
    "terminal-root": "#2bff00",
    "build-desk": "#2c4a6e",
    "mythleak": "#8a000c",
    "skyline": "#1b365d",
    "buddy": "#8a4aaa",
    "trays": "#2d6a4f",
    "developer": "#0000aa",
    "bay": "#c45828",
    "logger": "#3d5c44",
    "logger-strange": "#6b3a42",
    "codes": "#3a5a6e",
    "stacks": "#2a5a48",
    "portico": "#c9a227",
}


HOUSE_STRIP = {
    "detective": "#a33b3b",
    "agent": "#a33b3b",
    "charlie": "#c9892d",
    "librarian": "#2d6a4f",
    "tps": "#c42820",
    "developer": "#0000aa",
}


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{3,8}$")


CSS_IMPORT = re.compile(r"""@import\s+(?:url\()?["']([^"']+)["']""", re.I)


CSS_ROOT = re.compile(r":root\s*\{", re.I)


CSS_DECL = re.compile(r"--([A-Za-z0-9_-]+)\s*:\s*([^;]+);")


CSS_VAR = re.compile(r"""var\(\s*--([A-Za-z0-9_-]+)\s*(?:,[^)]*)?\)""", re.I)


CSS_RGB = re.compile(
    r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)",
    re.I,
)


_ENV_CSS_STRIP: dict[str, str] = {}


STATIC = {
    "/www.css": ("text/css; charset=utf-8", SYS / "www.css"),
    "/oix-www.css": ("text/css; charset=utf-8", SYS / "oix-www.css"),
    "/www.js": ("text/javascript; charset=utf-8", SYS / "www.js"),
    "/dress.css": ("text/css; charset=utf-8", SYS / "dress.css"),
    "/index.css": ("text/css; charset=utf-8", SYS / "index.css"),
    "/librarian.css": ("text/css; charset=utf-8", SYS / "librarian.css"),
    "/term-shared.css": ("text/css; charset=utf-8", SYS / "term-shared.css"),
    "/term-io.css": ("text/css; charset=utf-8", SYS / "term-io.css"),
    "/term-ab.css": ("text/css; charset=utf-8", SYS / "term-ab.css"),
    "/term-cu.css": ("text/css; charset=utf-8", SYS / "term-cu.css"),
    "/term-dx.css": ("text/css; charset=utf-8", SYS / "term-dx.css"),
    "/term-tps.css": ("text/css; charset=utf-8", SYS / "term-tps.css"),
    "/mira.css": ("text/css; charset=utf-8", SYS / "mira.css"),
    "/librarian.js": ("text/javascript; charset=utf-8", SYS / "librarian.js"),
    "/tagbay.css": ("text/css; charset=utf-8", SYS / "tagbay.css"),
    "/canvas.css": ("text/css; charset=utf-8", SYS / "canvas.css"),
    "/canvas.js": ("text/javascript; charset=utf-8", SYS / "canvas.js"),
}


CATALOG_API = {
    "/api/librarian": "librarian",
    "/api/detective": "detective",
    "/api/agent": "detective",
    "/api/developer": "developer",
}


SHELF_API = {
    "/api/charlie": "charlie",
}


TPS_TITLES = ("created", "referenced")


INDEX_NAME = "_shell.md"


INDEX_LEGACY = "_index.md"


PAPER_NAME = "index.md"


_ZONE_LEAF = {
    "_index",
    "_shell",
    "index",
    INDEX_NAME,
    INDEX_LEGACY,
    PAPER_NAME,
}


# Soft room gate: canonical frontmatter key is codeword: (aliases accepted).
CODEWORD_KEYS = ("codeword", "password", "lock", "code")


CW_COOKIE = "pg_cw"


CW_COOKIE_MAX_AGE = 60 * 60 * 12  # half-day soft session


PAPER_HOLE = re.compile(
    r"(?:<p>\s*)?\{\{(?:paper|insertdata)\}\}(?:\s*</p>)?",
    re.I,
)


SUBSHELL_HOLE = re.compile(
    r"(?:<p>\s*)?\{\{subshell\}\}(?:\s*</p>)?",
    re.I,
)


BEEN_MAX = 2000


SIGIL_RE = re.compile(r"(?<![A-Za-z0-9._:/-])([#$^@])([A-Za-z0-9._:/-]+)")


CITE_CRATE_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])\^((?:crate\.)?[A-Fa-f0-9]{16})\b",
    re.I,
)


# Segment: T01/B002/L03, or trunk wild * / T* (uncut — bag+seq only).
_CHIP_SEG = r"(?:\*|[A-Za-z]\*|[A-Za-z]\d{1,8})"


CHIP_CODE_BODY_RE = re.compile(
    rf"^[A-Za-z]{{1,12}}-\d{{1,8}}(?:\.{_CHIP_SEG})*$"
)


CHIP_CODE_RE = re.compile(
    rf"(?<![A-Za-z0-9._:/-])\^([A-Za-z]{{1,12}}-\d{{1,8}}(?:\.{_CHIP_SEG})*)"
)


# EN_CITES 20261011: ^EN-<entity> names an entity (a noun) on the people bank (oix.lookup.vens).
# Letters, digits, _ - . inside; it must end on a letter, digit or _, so a trailing
# comma / period / dash stays prose. Runs before CHIP_CODE_RE so ^EN-12 is never a glass code.
EN_CITE_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])\^[Ee][Nn]-([A-Za-z0-9_](?:[A-Za-z0-9_.-]*[A-Za-z0-9_])?)"
)


# CODEBAY 20261011: every ^BANK-chain cite. Bank = letters before the first dash; after it,
# dots and dashes nest. Ends on a letter, digit, _ or * (glass wild trunk), so trailing
# punctuation stays prose.
CB_CITE_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])\^([A-Za-z]{1,12}-[A-Za-z0-9_*](?:[A-Za-z0-9_.*-]*[A-Za-z0-9_*])?)"
)


LEAF_MAX = 20_000


README_MAX = 200_000


LAST_BLOCK = frozenset(
    {"sidecar", "k", "crate", "c", "t", "m", "f", "bay", "as", "bin", "v", "here", "card"}
)


_LETTER_FONT_SLUGS: set[str] | None = None


_LETTER_FONT_DEFAULT = "bitter"


SHELL_FILE_NAME = "_shell.md"  # ENV-STAMP-FIX 20261009


RESERVED_NOTES = {INDEX_NAME, INDEX_LEGACY, PAPER_NAME, START_NAME, RECENT_NAME, ROAM_NAME, "readme.md"}


WIN_DEVICE = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])$", re.I)


FIELD_TYPES = ("time", "bool", "input", "textbox")


LORE_LINE_MAX = 255


TRAYS_HOST = HOSTS_ROOT / "trays"


DETECTIVE_HOST = HOSTS_ROOT / "detective"


LIBRARIAN_HOST = HOSTS_ROOT / "librarian"


DEVELOPER_HOST = HOSTS_ROOT / "developer"


# POST/PUT/DELETE slip endpoints -> bank
BLOTTER_API = {
    "/api/detective/hunt": "detective",
    "/api/librarian/blot": "librarian",
    "/api/developer/dev": "developer",
}


ERA_SITS_FILE = TPS_ROOT / "_worldline.yaml"


EVENT_HOST_SLUG = "code.event"


EVENT_BANK_PREFIX = "EV"


EVENT_CODE_RE = re.compile(r"^EV-\d{1,8}$")


# VENS_RENAME 20261011: the people bank moved from ~hosts/code.people to ~hosts/lookup.vens.
# ^LLL-DDD cites, the slip mint and /?h=code.people/... all land there now (remap_legacy_inbox).
PEOPLE_HOST_SLUG = "lookup.vens"


PEOPLE_HOST_LEGACY = frozenset({"code.people"})


TAGS_HOST_SLUG = "lookup.tags"


# DICTIONARY 20261008: {{def:word}} / $word open word pages on oix.dictionary.
# DICT_RENAME 20261010: renamed ~hosts/see.dictionary to ~hosts/dictionary (a root shelf
# like references). The old slug still resolves here (remap_legacy_inbox).
DICT_HOST_SLUG = "dictionary"


DICT_HOST_LEGACY = frozenset({"see.dictionary"})


# TAGS_RENAME 20261003: the tag host was go.code.tags. Old h= / p= addresses 302 here
# (tags_legacy_dest). Not a codes host either way: code.glass exclusions are by exact slug.
TAGS_HOST_LEGACY = frozenset({"code.tags", "go.code.tags", "oix.code.tags"})


PEOPLE_CODE_RE = re.compile(r"^[A-Z]{3}-\d{3}$")


PEOPLE_SKIP_GROUPS = frozenset({"OT", "NT", "ONT", "EV"})


BAY_HOST = HOSTS_ROOT / "bay"


INBOX_HOST = HOSTS_ROOT / "inbox"  # thin legacy redirect host


LORE_INBOX = TRAYS_HOST / "librarian"


DETECTIVE_INBOX = TRAYS_HOST / "detective"


AGENT_INBOX = DETECTIVE_INBOX  # alias: old trays/agent name


CHARLIE_INBOX = TRAYS_HOST / "charlie"


TPS_INBOX = TRAYS_HOST / "tps"


DEVELOPER_INBOX = TRAYS_HOST / "developer"


CATALOG = {
    "librarian": {
        "house": "LIBRARIAN",
        "made": "Librarian",
        "inbox": LORE_INBOX,
        "serial": LORE_INBOX / "_serial.yaml",
        "suggest": LIBRARIAN / "_suggest.yaml",
        "tray": "librarian",
    },
    "detective": {
        "house": "DETECTIVE",
        "made": "Detective",
        "inbox": DETECTIVE_INBOX,
        "serial": DETECTIVE_INBOX / "_serial.yaml",
        "suggest": DETECTIVE_ROOT / "_suggest.yaml",
        "tray": "detective",
    },
    "charlie": {
        "house": "CHARLIE",
        "made": "Weaver",
        "inbox": CHARLIE_INBOX,
        "serial": CHARLIE_INBOX / "_serial.yaml",
        "suggest": CHARLIE_ROOT / "_suggest.yaml",
        "tray": "charlie",
        "blot": True,
    },
    "tps": {
        "house": "TPS",
        "made": "TPS event",
        "inbox": TPS_INBOX,
        "serial": TPS_INBOX / "_serial.yaml",
        "suggest": TPS_ROOT / "_suggest-lore.yaml",
        "tray": "tps",
    },
    "developer": {
        "house": "DEVELOPER",
        "made": "Developer",
        "inbox": DEVELOPER_INBOX,
        "serial": DEVELOPER_INBOX / "_serial.yaml",
        "suggest": DEVELOPER_ROOT / "_suggest.yaml",
        "tray": "developer",
    },
}


TPS_GRAINS = ("year", "month", "day", "clock")


TPS_GRAIN_SLICES = {
    "year": ("year",),
    "month": ("year", "month"),
    "day": ("year", "month", "day"),
    "clock": ("year", "month", "day", "hour", "clock"),
}


TPS_PARSE_MONTHS = {
    "january": 1,
    "february": 2,
    "febuary": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


TPS_FILTER_KEYS = ("title", "month", "day", "year", "hour", "clock", "unix")


TPS_SORT_KEYS = ("when", "page", "environment", "path")


COAT_MAX = 400_000


# ENV-STAMP-FIX 20261009: render-time stand-in for the coats cabinet notes used to stamp on disk.
# Used only when no page, room letter, shell or host sets an environment.
KIND_FALLBACK_ENV = {
    "hunt": "hunt",
    "blot": "stacks",
    "dev": "developer",
    "event": "event",
    "kven": "people",
    "tag": "tags",
    "code": "codes",
}


TPS_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)


LORE_N_RE = re.compile(r"-LORE_(\d+)(?:-[0-9a-f]+)?\.md$", re.IGNORECASE)


# CARDS_PHASE2_PERF: (own crate, edge crates) per card file, keyed on mtime+size.
_LORE_EDGE_CACHE: dict[str, tuple[int, int, str, tuple[str, ...]]] = {}


LORE_HOUSES = {
    "librarian": "librarian",
    "detective": "detective",
    "agent": "detective",
    "charlie": "charlie",
    "tps": "tps",
    "developer": "developer",
}


LORE_CARD_LAYOUT = """
{{div:lorecard}}

{{.kicker}}{{class}}

{{.house}}{{maker}}

# {{title}}

{{.line}}{{line}}

{{.id}}{{crate}}

{{/div}}
""".lstrip("\n")


_FACES_FULL_DEPTH: ContextVar[int] = ContextVar("pocket_go_faces_full_depth", default=0)


LORE_LIBRARIAN_AUTHOR = {
    "librarian": "The Librarian",
    "detective": "Detective",
    "charlie": "Gamemaker",
    "developer": "Developer",
}


# CU_SUGGEST 20261010: per-slot vocabulary for the CU thread boxes (from * rel > to).
# Gathered from every ~charlie/**/*.yaml (threads + one-box pins), ranked by use count,
# then most recent `at`. Cached on a (path, mtime, size) signature, so a CU save
# (which rewrites a yaml) shows up on the next fetch without a restart.
_CU_VOCAB_CACHE: dict = {"sig": None, "data": None}


_TAGBAY_CHEST_TITLE = {
    "as from": "threads out",
    "as to": "threads in",
    "as connector": "as rel",
    "as pin": "as pin",
    "as hash": "as hash",
    "as code": "as code",
}


CATALOG_BAY = {
    "librarian": {
        "who": "IO catalog",
        "brick": "oix:io",
        "mark": "oix:io",
        "accent": "#2a3f3d",
        "skin": "is-libbay",
        "cls": "is-lib",
        "empty": "IO has not filed this field yet.",
        "kicker": "as field",
    },
    "detective": {
        "who": "AB index",
        "brick": "oix:ab",
        "mark": "oix:ab",
        "accent": "#c4202a",
        "skin": "is-detectivebay",
        "cls": "is-hunt",
        "empty": "AB has not indexed this field yet.",
        "kicker": "as field",
    },
    "developer": {
        "who": "DX notes",
        "brick": "oix:dx",
        "mark": "oix:dx",
        "accent": "#0000aa",
        "skin": "is-libbay",
        "cls": "is-lib",
        "empty": "Nothing in the DX notes for this field yet.",
        "kicker": "as field",
    },
    "tps": {
        "who": "tps report",
        "brick": "oix:tps",
        "mark": "oix:tps",
        "accent": "#3a3c34",
        "skin": "is-tpsbay",
        "cls": "is-tps",
        "empty": "TPS has not stamped this yet.",
        "kicker": "created",
    },
}


CRATE_BAY = {
    "who": "crate report",
    "brick": "oix:crate",
    "mark": "oix:crate",
    "accent": "#5c3e28",
    "skin": "is-cratebay",
    "cls": "is-crate",
    "empty": "Nothing else has touched this crate yet.",
}


CARD_META_ORDER = (
    "title",
    "class",
    "house",
    "line",
    "from",
    "source_crate",
    "edges",
    "tps",
    "crate",
    "environment",
    "strip",
    "color",
)


_LORE_SHELF_FACE_CACHE: dict[str, tuple[float, str]] = {}


_COAT_DOORS_CACHE: dict[str, tuple[float, bool]] = {}


_COAT_DOOR_RE = re.compile(r"\.worlds?\b|door-")


BULLET_KEYS = {
    "": "task",
    ".": "task",
    "x": "done",
    "X": "done",
    ">": "migrated",
    "<": "scheduled",
    "o": "event",
    "O": "event",
    "-": "note",
    "*": "star",
    "/": "progress",
    "!": "bang",
    "?": "ask",
}


BULLET_TOGGLE = frozenset({"task", "done"})


BULLET_BRACKET_RE = re.compile(r"^([-*])(\s+)\[(.{0,2})\](\s*)(.*)$")


BULLET_BARE_RE = re.compile(r"^([-*])(\s+)([.xX><oO\-*\/!?])(?:\s+|$)(.*)$")


BULLET_LIST_RE = re.compile(r"^[-*]\s+")


_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


# ---------------------------------------------------------------- EN_CITES 20261011
# ^EN-<entity> resolves on the people bank, case-insensitive:
#   1. <entity>.md   2. <slug>.md (spaces/_ -> -, lowercase)
#   3. a slip whose aliases: / matches: / title: / kven: equals the entity (or its slug),
#   4. else contains it as whole words (gideon -> "Gideon Sterling"); first file A-Z wins.
# Nothing found: the link is dotted (is-missing) and its click (&touch=) mints <slug>.md.
_EN_INDEX: dict = {"sig": None, "rows": []}


CODE_PAPER_BLURB = (
    "_group / trunk / branch / leaf. Cites of this node, and anything deeper, look through below._"
)


HASH_ONLY_LINE_RE = re.compile(
    r"^(?:\s*#[A-Za-z0-9][\w/-]*\s*)+$"
)


# ---------------------------------------------------------------- CODEBAY 20261011
# oix.lookup.codebay: one bank of boxes for every ^BANK-chain cite.
# bank = letters before the first dash (upper). After it every dot AND dash nests a level;
# words, numbers and _ allowed; name case kept, matched case-insensitively on disk.
# Glass banks (source: glass in _banks.yaml; default OT NT ONT) keep the T/B/L chip parse.
CB_BANKS_FILE = "_banks.yaml"


CB_GLASS_DEFAULT = frozenset({"OT", "NT", "ONT"})


_CB_REG: dict = {"sig": None, "rows": {}}


_CB_LEVEL_RE = re.compile(r"[A-Za-z0-9_]{1,64}")


_CB_KEPT: set[str] = set()


# CITE_CACHE: shared read-only memory for the whole-pocket cite / crate scans
# (oix.lookup.vens /api/peoplelook, go.code.glass /api/codelook, pocket_cited_codes,
# crate search, crate faces). Same pattern as the GO_SEARCH index:
# - file lists come from the real walkers (walk_host_notes / iter_hash_notes) and
#   are re-listed only when a root's scandir fingerprint (the set of note paths)
#   changes, so order and filtering stay exactly the walker's;
# - per-file facts are keyed on (mtime_ns, size); catalog cites on the yaml
#   stamps; path resolution (shelf_file / pocket_key / door) is memoized per path;
# - the stamp re-check runs at most every _CITE_REFRESH_SEC; any POST/PUT/DELETE
#   and crate mints drop the throttle; pocket_cited_codes (feeds the gc of code
#   papers) always re-checks. Own lock (never LBR_LOCK); readers get a whole index.
_CITE_REFRESH_SEC = 1.5


_CITE_LOCK = threading.Lock()


_CITE_IDX: dict = {"at": 0.0, "ok": False, "gen": 0, "walks": {}, "stamps": {}}


_CITE_FACTS: dict = {}  # normcase path -> (stamp, facts)


_CITE_CAT: dict = {}  # (host, normcase path) -> [dests, gen, cat_stamp, codes]


_CITE_POCKET: dict = {}  # (host, normcase path) -> pocket_key


_CITE_DOOR: dict = {}  # normcase path -> (roots_sig, stamp, door minus path)


_CITE_MOUTHS = ("librarian", "detective", "developer")


_COMPOST_LOCK = threading.Lock()


_COMPOST_CONS: dict[str, sqlite3.Connection] = {}


COMPOST_MSG_CHUNK = re.compile(
    r'<div class="compost-msg">.*?</div>',
    re.I | re.S,
)


CODES_LIB_OWNED = ("title", "messages", "references", "energy")


INJECTOR_RE = re.compile(
    r"(?:<p>\s*)?\{\{injector(?::([^}]*))?\}\}(?:\s*</p>)?"
    r"(.*?)"
    r"(?:<p>\s*)?\{\{/injector\}\}(?:\s*</p>)?",
    re.I | re.S,
)


INJECTOR_FIELD_RE = re.compile(
    r"\{\{(text|textarea):([A-Za-z][A-Za-z0-9_-]*)(?:\|([^}]+))?\}\}",
    re.I,
)


INJECTOR_HIDDEN_RE = re.compile(
    r"\{\{hidden:([A-Za-z][A-Za-z0-9_-]*)\}\}(.*?)\{\{/hidden\}\}",
    re.I | re.S,
)


INJECTOR_TIME_RE = re.compile(r"\{\{\s*time(?::([A-Za-z][A-Za-z0-9_-]*))?\s*\}\}", re.I)


INJECTOR_SLOT_RE = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_-]*)\s*\}\}", re.I)


INSERT_TITLE_KEYS = ("line", "name", "title")


INSERT_BODY_KEYS = (
    "message",
    "what-happened",
    "what_happened",
    "body",
    "entry",
    "log",
    "happened",
)


INSERT_YAML_MOUTHS = {"frontmatter", "fm", "yaml", "headers", "header"}


INSERT_META_SLOT = {
    "librarian": "{{meta:librarian}}",
    "detective": "{{meta:detective}}",
    "tps": "{{meta:tps}}",
    "developer": "{{meta:developer}}",
}


DIRTREE_DEPTH = 3


TREE_DEPTH = 8


# CARDS_PHASE2_PERF: crate -> note index.
# Built from the same file set walk_host_notes yields (SKIP/stash pruned),
# re-validated from directory listings + file mtimes (os.scandir, cheap on
# Windows) once per GET request and whenever a lookup misses after a crate was
# minted. A hit is re-checked with one stat. Ties (same crate in two notes of
# one root) fall back to the original full walk so first-match order holds.
_CRATE_GEN = [0]


_CRATE_IDX_LOCK = threading.Lock()


_CRATE_IDX: dict = {"files": {}, "by_crate": {}, "ok": False}


TRAY_MOUTHS = ("librarian", "detective", "charlie", "tps", "developer")


TRAY_TITLE = "Quest Card Trays"  # CARDS_PHASE2 display name; slug stays trays


TRAY_ACCENT = {
    "librarian": ("#2d6a4f", "#9ad8b0"),
    "detective": ("#a33b3b", "#f0968c"),
    "charlie": ("#c9892d", "#f5c66e"),
    "tps": ("#c42820", "#f39a86"),
    "developer": ("#3a56c8", "#a8b8ff"),
}


SHELL_OWN = {"crate", "shell"}


HELP_MAX = 200_000


TEMPLATES_ROOT = ROOT / "mats" / "templates"


TEMPLATE_IDS = ("blank", "stack", "rail-left", "rail-right")


SIDECAR_HOUSES = {
    "readme": ("BIOS", "#0000aa", "oix:bios"),
    "librarian": ("IO", "#2a3f3d", "oix:io"),
    "charlie": ("CU", "#1a1204", "oix:cu"),
    "detective": ("AB", "#140808", "oix:ab"),
    "tps": ("TPS", "#2a2c28", "oix:tps"),
    "cards": ("CARDS", "#3a3226", "oix:deck"),
    "developer": ("DX", "#0000aa", "oix:dx"),
}


# GO_SEARCH: pocket-wide go bar search (`/?find=` + `/api/search`).
# Read-only: never writes last/been/crates/code chains. Index is keyed on
# (mtime_ns, size) per file, reusing the crate-index scandir walk, and swapped
# whole under a lock (readers never see half an index). Scope: go hosts under
# ~hosts only (no roam sources, no exterior go sources), minus the code.glass
# bank (and codes / codes.glass), show:false hosts, hidden:/show:false notes,
# SKIP + stash (. / ~) folders. Codeword rooms are left out unless the visitor
# holds that room's unlock cookie token.
SEARCH_INCLUDE_UNSHOWN_HOSTS = False


_SEARCH_IDX_LOCK = threading.Lock()


_SEARCH_IDX: dict = {"files": {}, "rows": [], "locks": {}, "at": 0.0, "ok": False}


_SEARCH_REFRESH_SEC = 1.5


_SEARCH_SHELL_NAMES = frozenset({INDEX_NAME.lower(), INDEX_LEGACY.lower()})


_SEARCH_FOLDER_NAMES = frozenset({INDEX_NAME.lower(), INDEX_LEGACY.lower(), PAPER_NAME.lower()})


_SEARCH_TERM_RE = re.compile(r'"([^"]+)"|(\S+)')


_SEARCH_DIRECTIVE_RE = re.compile(r"\{\{.*?\}\}", re.S)


_SEARCH_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


_SEARCH_FENCE_RE = re.compile(r"^```[^\n]*$", re.M)


_SEARCH_WIKI_RE = re.compile(r"!?\[\[([^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")


_SEARCH_MDLINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")


_SEARCH_TAG_RE = re.compile(r"</?[A-Za-z][^>]*>")


_SEARCH_MARK_RE = re.compile(r"^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)", re.M)


_SEARCH_EMPH_RE = re.compile(r"(\*\*|__|\*|`|~~)")


_SEARCH_WS_RE = re.compile(r"\s+")


# GO_LOOKUP: built-in go.lookup.meta / go.lookup.crate pages (they replace the
# popup meta/crate reports). Read-only: gated by the /?find= search index (same
# exclusions: codes/code.glass, show:false hosts, hidden notes, locked codeword
# rooms), no desk memory, no code chain, no crate minting, no file writes.
LOOKUP_META_SLUG = "lookup.meta"


LOOKUP_CRATE_SLUG = "lookup.crate"


LOOKUP_MOUTHS = ("librarian", "detective", "developer")


LOOKUP_ROW_CAP = 600


# GO_LOOKUP doors: request state for {{metalook}} / {{cratelook}} when a real
# ~hosts/lookup.meta or ~hosts/lookup.crate _shell.md wears the page.
_LOOKUP_Q: ContextVar[dict | None] = ContextVar("pocket_go_lookup_q", default=None)


_LOOKUP_STYLE = """<style>
.golook{max-width:60em;padding:12px 18px 24px;line-height:1.45;overflow-wrap:anywhere}
.go-shell .golook p{white-space:normal}
.golook-crumb{margin:0 0 .4em;font-size:.82em;letter-spacing:.06em;text-transform:uppercase;color:var(--mute,#404040)}
.golook-crumb a{color:inherit}
.golook-title{margin:.1em 0 .15em;font-size:1.25em;font-weight:600}
.golook-sub,.golook-n,.golook-empty{color:var(--mute,#404040)}
.golook-sub{font-size:.88em}
.golook-addr{color:#0a6b1f;font-size:.85em}
.golook-form{display:flex;flex-wrap:wrap;gap:.35em;margin:.5em 0 .9em}
.golook-form input{font:inherit;min-width:0;flex:1 1 9em;padding:2px 6px}
.golook-form button{font:inherit;padding:2px 10px}
.golook h2{margin:1.1em 0 .25em;font-size:.8em;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mute,#404040)}
.golook-rows{list-style:none;margin:0;padding:0;border-top:1px solid var(--line,#808080)}
.golook-row{display:grid;grid-template-columns:minmax(7em,15em) 3.2em minmax(0,1fr);gap:.1em .9em;align-items:baseline;padding:3px 2px;border-bottom:1px dotted var(--line,#808080)}
.golook-kv .golook-row{grid-template-columns:minmax(7em,15em) minmax(0,1fr)}
.golook-n{text-align:right;font-size:.88em;font-variant-numeric:tabular-nums}
.golook-pages{font-size:.92em}
.golook-dot{color:var(--mute,#404040)}
.golook-hit{font-weight:700}
.golook-empty{font-style:italic}
@media (max-width:720px){
.golook{max-width:none;padding:10px 12px 20px}
.golook-row,.golook-kv .golook-row{grid-template-columns:minmax(0,1fr) auto}
.golook-row>.golook-wide{grid-column:1/-1;padding-left:1em}
}
</style>"""


# BLOTTER_PEEK 20261009: hover card for {{cratelook}} blotter-note rows.
# Server-side: each row carries a <template> with the note as clean text, so the
# card is instant and works offline. Text is escaped; markdown/slot syntax is
# flattened first and md-active characters are entity-escaped so the page's
# markdown pass (inline {{cratelook}} doors) cannot touch the card.
PEEK_BODY_MAX = 600


PEEK_FIELD_MAX = 90


_PEEK_MD_ESC = str.maketrans({"*": "&#42;", "_": "&#95;", "#": "&#35;", "{": "&#123;", "}": "&#125;", "[": "&#91;", "]": "&#93;", "`": "&#96;", "~": "&#126;", "|": "&#124;", "$": "&#36;"})


BLOTTER_PEEK_JS = (
    "<script>(function(){if(window.oixPeekOn)return;window.oixPeekOn=1;"
    "var card=null,timer=0,cur=null,DELAY=200;"
    "function mk(){if(card)return card;card=document.createElement('div');card.className='peek-card';"
    "card.id='oix-peek-card';card.setAttribute('role','tooltip');card.hidden=true;"
    "card.addEventListener('mouseenter',function(){clearTimeout(timer);});"
    "card.addEventListener('mouseleave',function(){later(hide);});"
    "document.body.appendChild(card);return card;}"
    "function later(fn,a){clearTimeout(timer);timer=setTimeout(function(){fn(a);},fn===hide?120:DELAY);}"
    "function place(a){var c=mk(),r=a.getBoundingClientRect(),vw=document.documentElement.clientWidth,vh=document.documentElement.clientHeight,m=8;"
    "c.style.left='0px';c.style.top='0px';var w=c.offsetWidth,h=c.offsetHeight;"
    "var x=Math.min(Math.max(m,r.left),Math.max(m,vw-w-m));"
    "var y=r.bottom+6;if(y+h+m>vh){y=r.top-h-6;}if(m>y){y=Math.max(m,vh-h-m);}"
    "c.style.left=(x+window.scrollX)+'px';c.style.top=(y+window.scrollY)+'px';}"
    "function show(a){var t=document.getElementById(a.getAttribute('data-peek'));if(!t)return;var c=mk();"
    "var bg='';for(var n=a;n;n=n.parentElement){var b=getComputedStyle(n).backgroundColor;if(b&&b!=='transparent'&&b!=='rgba(0, 0, 0, 0)'){bg=b;break;}}if(bg)c.style.setProperty('--peek-bg-auto',bg);var ps=getComputedStyle(a.parentElement||a);c.style.setProperty('--peek-fg-auto',ps.color);c.style.setProperty('--peek-font-auto',ps.fontFamily);c.style.setProperty('--peek-size-auto',ps.fontSize);c.innerHTML='';c.appendChild(t.content.cloneNode(true));c.hidden=false;cur=a;"
    "a.setAttribute('aria-describedby','oix-peek-card');place(a);}"
    "function hide(){if(card){card.hidden=true;}if(cur){cur.removeAttribute('aria-describedby');cur=null;}}"
    "function pick(e){return e.target&&e.target.closest?e.target.closest('a[data-peek]'):null;}"
    "document.addEventListener('mouseover',function(e){var a=pick(e);if(a){if(a!==cur)later(show,a);else clearTimeout(timer);}});"
    "document.addEventListener('mouseout',function(e){var a=pick(e);if(a&&!(e.relatedTarget&&a.contains(e.relatedTarget)))later(hide);});"
    "document.addEventListener('focusin',function(e){var a=pick(e);if(a)later(show,a);});"
    "document.addEventListener('focusout',function(e){if(pick(e))later(hide);});"
    "document.addEventListener('keydown',function(e){if(e.key==='Escape'&&card&&!card.hidden){clearTimeout(timer);hide();}});"
    "window.addEventListener('scroll',function(){if(cur&&card&&!card.hidden)place(cur);},true);"
    "})();</script>"
)


# CRATE_BINS 20261009: {{cratelook}} pinned threads, binned two ways + the old list.
# Every link keeps the href the flat list used (tag_href of the word).
# Sort: from-words A-Z (case-folded), relations A-Z inside each word; targets keep
# the order they were pinned (first pin first), repeats dropped. Mode lives in
# localStorage "oix.crateBins" (rel | word | list); no JS = "rel".
CRATE_BIN_MODES = (("rel", "by relation"), ("word", "by word"), ("list", "list"))


CRATE_BINS_JS = (
    "<script>(function(){"
    "var K='oix.crateBins',ok={rel:1,word:1,list:1},m='rel';"
    "try{var v=localStorage.getItem(K);if(ok[v])m=v;}catch(e){}"
    "function set(x){var bs=document.querySelectorAll('.crate-bins');"
    "for(var i=0;i<bs.length;i++)bs[i].setAttribute('data-crate-bin-mode',x);"
    "var bt=document.querySelectorAll('.crate-bin-btn');"
    "for(var j=0;j<bt.length;j++)bt[j].setAttribute('aria-pressed',bt[j].getAttribute('data-crate-bin')===x?'true':'false');}"
    "set(m);"
    "document.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.crate-bin-btn');"
    "if(!b)return;var x=b.getAttribute('data-crate-bin');if(!ok[x])return;"
    "try{localStorage.setItem(K,x);}catch(e){}set(x);});"
    "})();</script>"
)


# ================================================================
# CODEBAY_PLAIN 20261011: plain / bureau view of oix.lookup.codebay, the same
# pattern as the tags plain / emporium toggle. ?view=plain|bureau picks and
# remembers (cookie oix_codebay_view + localStorage oix.codebayView). Bureau
# (the codes.css shell) stays the default; its toggle docks in the host page.
# ================================================================
CB_VIEW_COOKIE = "oix_codebay_view"


CB_VIEWS = ("bureau", "plain")


CB_VIEW_JS = (
    "<script>(function(){if(window.oixCbViewOn)return;window.oixCbViewOn=1;"
    "var K='oix.codebayView';"
    "var cur=document.querySelector('.cb-view-toggle [aria-current]');"
    "cur=cur?cur.getAttribute('data-cb-view'):'bureau';"
    "var want=null;try{want=localStorage.getItem(K);}catch(e){}"
    "var u=new URL(location.href);"
    "if((want==='plain'||want==='bureau')&&want!==cur&&!u.searchParams.has('view')&&!u.searchParams.has('touch')){"
    "u.searchParams.set('view',want);location.replace(u.toString());return;}"
    "try{localStorage.setItem(K,cur);}catch(e){}"
    "document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[data-cb-view]');"
    "if(!a)return;try{localStorage.setItem(K,a.getAttribute('data-cb-view'));}catch(e){}});"
    "})();</script>"
)


# OIX_EDITABLE 20261014: one click-to-edit desk for any ~hosts page whose markdown
# carries {{editable}} (and for codebay boxes). The token never renders; a save rewrites
# only the body: front matter, heading and the token line stay exactly where they were.
EDIT_TOKEN = "{{editable}}"


CB_DESK_MAX = 120_000


ED_DESK_MAX = CB_DESK_MAX


ED_DESK_JS = r"""<script>(function(){if(window.oixDeskOn)return;window.oixDeskOn=1;
function q(d,s){return d.querySelector(s);}
document.addEventListener('click',function(ev){var t=ev.target;if(!t.closest)return;var d=t.closest('[data-oix-desk]');if(!d)return;
if(t.closest('[data-cb-edit]')||(t.closest('.cb-desk-view')&&!t.closest('a,button,input,select,textarea,summary,label'))){ev.preventDefault();open(d);}
else if(t.closest('[data-cb-cancel]')){ev.preventDefault();shut(d);}});
function open(d){var f=q(d,'.cb-desk-form');if(!f.hidden)return;f.hidden=false;q(d,'.cb-desk-view').hidden=true;d.classList.add('is-writing');var ta=q(f,'textarea');if(ta.dataset.was==null)ta.dataset.was=ta.value;ta.focus();ta.setSelectionRange(ta.value.length,ta.value.length);}
function shut(d){var f=q(d,'.cb-desk-form');var ta=q(f,'textarea');if(ta.dataset.was!=null)ta.value=ta.dataset.was;f.hidden=true;q(d,'.cb-desk-view').hidden=false;d.classList.remove('is-writing');q(d,'.cb-desk-note').textContent='';}
function keep(d){var f=q(d,'.cb-desk-form');var ta=q(f,'textarea');var note=q(d,'.cb-desk-note');note.textContent='keeping...';
fetch('/api/page/body',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({h:d.getAttribute('data-h'),p:d.getAttribute('data-p'),v:d.getAttribute('data-v'),body:ta.value})})
.then(function(r){return r.json().then(function(j){return [r.ok,j];},function(){return [r.ok,{}];});}).then(function(x){if(!x[0]){note.textContent=(x[1]&&x[1].error)||'not kept';return;}location.reload();})
.catch(function(){note.textContent='not kept (is the server up?)';});}
document.addEventListener('submit',function(ev){var d=ev.target.closest&&ev.target.closest('[data-oix-desk]');if(!d)return;ev.preventDefault();keep(d);});
document.addEventListener('keydown',function(ev){var d=ev.target.closest&&ev.target.closest('[data-oix-desk]');if(!d||ev.target.tagName!=='TEXTAREA')return;
if(ev.key==='Enter'&&(ev.ctrlKey||ev.metaKey)){ev.preventDefault();keep(d);}else if(ev.key==='Escape'){ev.preventDefault();shut(d);}});
})();</script>"""


CB_DESK_JS = ED_DESK_JS



ED_BLOCK_JS = r"""<style>.oix-edblock{position:relative}.oix-edblock-btn{position:absolute;top:2px;right:0;opacity:.3;font-size:11px;padding:1px 7px;z-index:2}
.oix-edblock:hover .oix-edblock-btn,.oix-edblock-btn:focus{opacity:1}.oix-edblock.is-writing .oix-edblock-btn{display:none}
.oix-edblock-form textarea{width:100%;box-sizing:border-box;min-height:7em;font:inherit;font-family:ui-monospace,Consolas,monospace;font-size:.92em}</style>
<script>(function(){if(window.oixEdbOn)return;window.oixEdbOn=1;
function q(d,s){return d.querySelector(s);}
function open(d){var f=q(d,'.oix-edblock-form');if(!f.hidden)return;f.hidden=false;q(d,'.oix-edblock-view').hidden=true;d.classList.add('is-writing');var ta=q(f,'textarea');if(ta.dataset.was==null)ta.dataset.was=ta.value;ta.focus();}
function shut(d){var f=q(d,'.oix-edblock-form');var ta=q(f,'textarea');if(ta.dataset.was!=null)ta.value=ta.dataset.was;f.hidden=true;q(d,'.oix-edblock-view').hidden=false;d.classList.remove('is-writing');q(d,'.cb-desk-note').textContent='';}
function keep(d){var ta=q(d,'textarea');var note=q(d,'.cb-desk-note');note.textContent='keeping...';
fetch('/api/page/block',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({h:d.getAttribute('data-h'),p:d.getAttribute('data-p'),v:d.getAttribute('data-v'),i:+d.getAttribute('data-i'),body:ta.value})})
.then(function(r){return r.json().then(function(j){return [r.ok,j];},function(){return [r.ok,{}];});}).then(function(x){if(!x[0]){note.textContent=(x[1]&&x[1].error)||'not kept';return;}location.reload();})
.catch(function(){note.textContent='not kept (is the server up?)';});}
document.addEventListener('click',function(ev){var t=ev.target;if(!t.closest)return;var d=t.closest('[data-oix-edblock]');if(!d)return;
if(t.closest('[data-edb-edit]')){ev.preventDefault();open(d);}else if(t.closest('[data-edb-cancel]')){ev.preventDefault();shut(d);}});
document.addEventListener('submit',function(ev){var d=ev.target.closest&&ev.target.closest('[data-oix-edblock]');if(!d)return;ev.preventDefault();keep(d);});
document.addEventListener('keydown',function(ev){var d=ev.target.closest&&ev.target.closest('[data-oix-edblock]');if(!d||ev.target.tagName!=='TEXTAREA')return;
if(ev.key==='Enter'&&(ev.ctrlKey||ev.metaKey)){ev.preventDefault();keep(d);}else if(ev.key==='Escape'){ev.preventDefault();shut(d);}});
})();</script>"""


# ================================================================
# TAGS_PLAIN 20261009: quiet "plain" view of oix.lookup.tags pages,
# built from the crate-lookup blocks (golook rows, crate bins, blotter
# peek). The Emporium (shell + coat) is untouched and stays the default.
# ?view=plain|emporium picks and remembers (cookie oix_tags_view, plus
# localStorage oix.tagsView in the toggle script).
# ================================================================
TAGS_VIEW_COOKIE = "oix_tags_view"


TAGS_VIEWS = ("emporium", "plain")


TAGS_VIEW_JS = (
    "<script>(function(){if(window.oixTagsViewOn)return;window.oixTagsViewOn=1;"
    "var K='oix.tagsView';"
    "var cur=document.querySelector('.tags-view-toggle [aria-current]');"
    "cur=cur?cur.getAttribute('data-tags-view'):'emporium';"
    "var want=null;try{want=localStorage.getItem(K);}catch(e){}"
    "var u=new URL(location.href);"
    "if((want==='plain'||want==='emporium')&&want!==cur&&!u.searchParams.has('view')){"
    "u.searchParams.set('view',want);location.replace(u.toString());return;}"
    "try{localStorage.setItem(K,cur);}catch(e){}"
    "document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[data-tags-view]');"
    "if(!a)return;try{localStorage.setItem(K,a.getAttribute('data-tags-view'));}catch(e){}});"
    "})();</script>"
)
