r"""Sky: the shared page language (SKYSHARED 20261113). One module for mira.ide, DEVOPS and (later) be.imported.

Lives at <mypi root>\libs\sky\sky.py (mypi.yaml root: says where). Each host imports it and plugs in its
own hooks by subclassing Ctx (or swapping Ctx methods): host_act / host_line for actions only the host can
fill, tag_html / dict_html / crate_cite_html / cb_cite_html for the sigils, sky_pages & co. for <list:>.
The defaults below are mira.ide's preview behaviour: anything host-only is a dashed chip in `unfilled`.
LIVE_LISTS (off here) turns on be.imported's live <list: neighborhoods|residents|templates> markers.
Started as be.imported's app\sky.py of 20261111, which began as mira.ide's preview.py.

mira.ide preview: a page as DEVOPS paints it, from the editor text (unsaved is fine).

Ported from !OIX_DEVOPS www_sys (read only, nothing imported): md_lite + its regexes and
helpers (shells_render.py / core.py / util_io.py / notes_blotter.py / cabinets.fill_fields),
the shell wear (_shell.md with {{paper}}, nested {{subshell}}) and the page() skeleton
(.wwwExplorer_stage > .go-shell > main#browserWindow).
Coat: the page's environment:, else the nearest FOLDER_LETTER (README.md) walking up; a
missing styles/<env>.css is minted (stub + empty :root) when the name is saved on disk.
Coats layer: the wearing shell's environment: sheet loads first, then each subshell's, then the
page's own is added after (duplicates dropped), so a page amends its shell's coat, never replaces it.

The bin root stands in for the vault root. Anything that needs the DEVOPS host (doors,
listings, crumbs, crates, cites, dictionary, lookups, rom launch) is shown as its raw
token in a dashed chip (.mide-pv-slot) and named in `unfilled`.

Sky (.sky pages, mira only): the same md_lite with sky=True. Boxes `<thing>` ... `</>`,
actions `<verb: thing: sub-thing>` with "print text", a backslash before < for a plain <. No {{tokens}},
no [text](url), no [[wiki]]: in Sky those print as typed. .md pages paint exactly as before.
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlparse

# ---------- regexes (verbatim from core.py) ----------
ENV_NAME = re.compile(r"^[A-Za-z0-9_-]+$")

# coat rule (mira, 20261029): the page's own environment:, else the folder letter's,
# walking up to the bin root. The folder letter = "folder common settings for all files".
FOLDER_LETTER = "README.md"  # one name: change here if it becomes COMMON.md
FIELD_TOKEN = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_-]*)\}\}")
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
DEF_TOKEN_RE = re.compile(r"\{\{def:([^}|]+)(?:\|([^}]*))?\}\}", re.I)
DICT_SIGIL_RE = re.compile(
    r"(?<![A-Za-z0-9_$/\\.:=&-])\$([A-Za-z](?:[A-Za-z0-9_-]*[A-Za-z0-9])?)(?![A-Za-z0-9_$-])"
)
ROM_TOKEN_RE = re.compile(r"\{\{rom:([A-Za-z0-9][A-Za-z0-9._-]{0,63})(?:\|([^}]*))?\}\}", re.I)
IMG_MD_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)]+)\)")
FACE_CRATE_RE = re.compile(r"\{\{(?:face|card):(crate\.[A-Fa-f0-9]{16}|[A-Fa-f0-9]{16})\}\}", re.I)
LINK_CRATE_RE = re.compile(r"\{\{(link|crate):([^}|]+)(?:\|([^}]*))?\}\}", re.I)
META_SLOT_RE = re.compile(
    r"\{\{(?:meta|chips)(?::(all|librarian|lib|agent|detective|det|tps|developer|dev))?\}\}", re.I
)
RECENT_SLOT_RE = re.compile(r"\{\{recent(?::(\d{1,3}))?\}\}", re.I)
TREE_SLOT_RE = re.compile(r"\{\{(?:tree|dirtree:(?:shell|root))\}\}", re.I)
DOORS_SLOT_RE = re.compile(r"\{\{(?:doors|worlds)(?::(cards|chips))?\}\}", re.I)
PAPER_HOLE = re.compile(r"(?:<p>\s*)?\{\{(?:paper|insertdata)\}\}(?:\s*</p>)?", re.I)
SUBSHELL_HOLE = re.compile(r"(?:<p>\s*)?\{\{subshell\}\}(?:\s*</p>)?", re.I)
CITE_CRATE_RE = re.compile(r"(?<![A-Za-z0-9._:/-])\^((?:crate\.)?[A-Fa-f0-9]{16})\b", re.I)
CB_CITE_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])\^([A-Za-z]{1,12}-[A-Za-z0-9_*](?:[A-Za-z0-9_.*-]*[A-Za-z0-9_*])?)"
)
BULLET_KEYS = {"": "task", ".": "task", "x": "done", "X": "done", ">": "migrated", "<": "scheduled",
               "o": "event", "O": "event", "-": "note", "*": "star", "/": "progress", "!": "bang", "?": "ask"}
BULLET_TOGGLE = frozenset({"task", "done"})
BULLET_BRACKET_RE = re.compile(r"^([-*])(\s+)\[(.{0,2})\](\s*)(.*)$")
BULLET_BARE_RE = re.compile(r"^([-*])(\s+)([.xX><oO\-*\/!?])(?:\s+|$)(.*)$")
BULLET_LIST_RE = re.compile(r"^[-*]\s+")
COAT_DOOR_RE = re.compile(r"\.worlds?\b|door-")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

INDEX_NAME, INDEX_LEGACY, PAPER_NAME = "_shell.md", "_index.md", "index.md"
SHELL_OWN = {"crate", "shell"}
COLORS = {"yellow": "#c9a227", "orange": "#c45c26", "red": "#a33b3b", "green": "#2d6a4f",
          "purple": "#6b3fa0", "blue": "#2c5aa0", "amber": "#c9892d"}  # core.COLORS (accent_for)
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".avif"}
LINE_SLOTS = ("{{images}}", "{{slides}}", "{{files}}", "{{spines}}", "{{dir}}", "{{list}}", "{{dirtree}}",
              "{{tree}}", "{{faces}}", "{{cards}}", "{{shelf}}", "{{cover}}", "{{jacket}}", "{{edges}}", "{{headers}}")
# Filled by DEVOPS from host data (core.SLOT_NAMES + the fill_slots / place_crumb tokens).
HOST_SLOTS = {
    "files", "spines", "doors", "worlds", "dir", "list", "images", "slides", "thumbs", "faces", "cards",
    "shelf", "cover", "jacket", "crumb", "bread", "shellcrumb", "crumbback", "home", "roam", "root", "uses",
    "bags", "meta", "chips", "edges", "headers", "injector", "tagsearch", "taglook", "metasearch", "metalook",
    "cratesearch", "cratelook", "codelook", "codesearch", "huntsearch", "biblenav", "huntlook", "blotsearch",
    "blotlook", "erasearch", "eralook", "eventsearch", "eventlook", "peoplesearch", "peoplelook", "kvensearch",
    "kvenlook", "loresearch", "lorelook", "cardsearch", "cardlook", "compost", "codebanks", "codebank",
    "recent", "tree", "trayfaces", "devsearch", "devlook", "nav", "navbar", "navfiles", "flip", "prev", "next",
    "dirtree", "tool", "word",
}
HOST_SLOT_RE = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_-]*)(?::[^{}]*)?\}\}")

# ---------- Sky (.sky): mira's own page language (README "Sky (v0)") ----------
SKY_EXT = ".sky"
SKY_SHELL, SKY_PAPER, SKY_LETTER = "_shell.sky", "index.sky", "README.sky"
# a folder's first paper (fills its _shell hole, and is its landing page): first one there wins
FIRST_PAPERS = ("home.sky", "index.sky", "home.md", "index.md")


def first_paper(folder: Path) -> Path | None:
    """The folder's first paper: home.sky, else index.sky, else home.md, else index.md."""
    return next((folder / n for n in FIRST_PAPERS if (folder / n).is_file()), None)


def resolve_wiki(root: Path, from_page: Path | None, target: str) -> Path | None:
    """A <link:> / wiki title -> a page file inside root, or None.

    Next to the current page first, then from the bin root. A leading slash is from
    the root only. A folder name is that folder's first paper. Never outside root,
    never through '..', never a shortcut, never .dxe.
    """
    root = root.resolve()
    raw = (target or "").strip().replace("\\", "/")
    if not raw or "://" in raw or raw.lower().startswith(("javascript:", "data:", "vbscript:")):
        return None
    raw = raw.split("#", 1)[0].split("?", 1)[0].strip()
    if not raw:
        return None
    top = raw.startswith("/")
    parts = [x for x in raw.strip("/").split("/") if x and x != "."]
    if any(x == ".." or x.startswith(".") for x in parts):
        return None
    here = root
    if from_page is not None:
        try:
            here = from_page.resolve()
            if here.is_file() or here.suffix.lower() == ".rosedoc":
                here = here.parent
            if here.suffix.lower() == ".rosedoc":
                here = here.parent
            here.relative_to(root)
        except (OSError, ValueError):
            here = root
    bases = [root] if top or here == root else [here, root]

    def accept(p: Path) -> Path | None:
        try:
            p = p.resolve()
            p.relative_to(root)
        except (OSError, ValueError):
            return None
        if any(c != root and (c.suffix.lower() == ".dxe" or c.name.startswith(".")) for c in [p, *p.parents]):
            return None
        if p.is_symlink():
            return None
        if p.is_dir() and p.suffix.lower() == ".rosedoc" and (p / "file.md").is_file() and not (p / "file.md").is_symlink():
            return p / "file.md"
        if p.is_file() and p.suffix.lower() in (".sky", ".md", ".txt"):
            return p
        return None

    def look(base: Path, bits: list[str]) -> Path | None:
        cand = base.joinpath(*bits) if bits else base
        tried = [cand]
        if cand.suffix.lower() not in (".sky", ".md", ".txt", ".rosedoc"):
            tried += [cand.with_name(cand.name + ".sky"), cand.with_name(cand.name + ".md"),
                      cand.with_name(cand.name + ".rosedoc")]
        for t in tried:
            hit = accept(t)
            if hit is not None:
                return hit
        if cand.is_dir() and not cand.is_symlink():
            paper = first_paper(cand)
            if paper is not None:
                hit = accept(paper)
                if hit is not None:
                    return hit
        return None

    if not parts:
        paper = first_paper(root)
        return accept(paper) if paper is not None else None
    for base in bases:
        hit = look(base, parts)
        if hit is not None:
            return hit
    return None




LIST_KINDS = ("files", "folders", "dir", "roses")  # roses: only the folder's rosedocs
LIVE_KINDS = ("neighborhoods", "residents", "templates")  # host lists: a marker the host fills live (be.imported platform pages)
MISSING_MARKS = False  # QUIRKFIX: mira.ide (preview.py) sets True: a <field:> with no value shows "data missing"; hosts stay silent
LIVE_LISTS = False  # be.imported sets True: LIVE_KINDS become sky-live markers; off = a dashed chip like any host-only list
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


def sky_list_kind(parts: list[str]) -> tuple[str, str] | None:
    """<list: files> / <list: neighborhoods> / <list: residents fanfic-island> -> (kind, arg), else None."""
    words = " ".join(parts).replace(":", " ").split()
    if not words:
        return None
    kind = words[0].lower()
    if len(words) == 1 and (kind in LIST_KINDS or kind in ("neighborhoods", "templates")):
        return kind, ""
    if len(words) == 2 and kind == "residents" and SLUG_RE.fullmatch(words[1].lower()):
        return kind, words[1].lower()
    return None
ASSET_FOLDERS = {"images"}  # QUIRKFIX 20261114: picture folders, never listed by <list: dir|folders> (unless they hold pages)
LANDING_STEMS = {"index", "home"}  # <nav:> skips these; content <list:> skips the folder landing too (nav menus keep it)


def order_key(order, name: str) -> tuple:
    """QUIRKFIX 20261114: the one sort for <list:> rows and <nav: prev|next>. Pages with a numeric order: first,
    by order then file name; pages without one after, by file name (natural)."""
    return (0, order, nat_key(name)) if order is not None else (1, 0, nat_key(name))


def nat_key(name: str) -> list:
    """Natural sort: ch2 before ch10."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name.lower())]


# box names that render as the real element; any other name is a div with that class
SKY_BOXES = frozenset("header main nav section article aside footer figure figcaption details summary "
                      "address span".split())
SKY_NAME = re.compile(r"[A-Za-z][\w-]*")
SKY_VERB = re.compile(r"([A-Za-z][\w-]*):")
SKY_DRESS_LEAD = re.compile(r"^<dress:([^<>\n]*)>\s*", re.I)
SKY_PAPER_RE = re.compile(r"<insert(?::\s*|\s+)paper\s*>", re.I)
SKY_SUBSHELL_RE = re.compile(r"<insert(?::\s*|\s+)subshell\s*>", re.I)
# the colon is optional on the keyword actions: <list files> = <list: files>, <nav prev "Back"> = <nav: prev "Back">
SKY_BARE = re.compile(r'(list|nav|insert)\s+([A-Za-z][\w-]*(?:\s+[a-z0-9][a-z0-9_-]*)?)(\s*"(?:\\.|[^"\\])*")?\s*$', re.I)


def sky_bare(body: str) -> str | None:
    """A keyword written without its colon, normalised to the colon form; None = not a keyword."""
    m = SKY_BARE.fullmatch(body.strip())
    if not m:
        return None
    verb, arg = m[1].lower(), m[2]
    ok = ((verb == "list" and sky_list_kind([arg])) or (verb == "nav" and arg.lower() in ("prev", "next"))
          or (verb == "insert" and " ".join(arg.lower().split()) in ("paper", "subshell", "crumbs", "crumbs back")))
    return f"{verb}: {arg}{m[3] or ''}" if ok else None


def is_sky(p: Path) -> bool:
    return p.suffix.lower() == SKY_EXT


def sky_token(s: str, i: int):
    """At s[i] == "<": ("close", end, "") for </>, ("act" | "box", end, body) for <...>, else None.
    A < only starts syntax before a letter (or as </>); quotes may hold a > and \\" ."""
    if s.startswith("</>", i):
        return ("close", i + 3, "")
    if i + 1 >= len(s) or not ("a" <= s[i + 1].lower() <= "z"):
        return None
    j, q = i + 1, False
    while j < len(s):
        c = s[j]
        if c == "\n":
            return None
        if c == "\\" and q and j + 1 < len(s):
            j += 2
            continue
        if c == '"':
            q = not q
        elif c == ">" and not q:
            body = s[i + 1:j]
            if SKY_VERB.match(body):
                return ("act", j + 1, body)
            bare = sky_bare(body)
            if bare:
                return ("act", j + 1, bare)
            return ("box", j + 1, body) if sky_box(body) else None
        j += 1
    return None


def sky_box(body: str) -> tuple[str, str] | None:
    """<name more classes #id> -> (tag, attrs). None = not a box (prints as typed)."""
    parts = body.split()
    if not parts or not SKY_NAME.fullmatch(parts[0]):
        return None
    name = parts[0]
    tag = name.lower() if name.lower() in SKY_BOXES else "div"
    classes = [] if (tag != "div" or name.lower() == "div") else [name]
    eid = ""
    for p in parts[1:]:
        if p.startswith("#") and ENV_NAME.fullmatch(p[1:]):
            eid = p[1:]
        elif ENV_NAME.fullmatch(p):
            classes.append(p)
        else:
            return None
    return tag, html_attrs(" ".join(classes), eid)


def sky_act(body: str) -> tuple[str, str, list[str], str | None]:
    """<verb: thing: sub "print"> -> (verb, thing-string, [thing, sub], print text or None)."""
    verb, rest = body.split(":", 1)
    say = None
    m = re.search(r'"((?:\\.|[^"\\])*)"\s*$', rest)
    if m:
        say = re.sub(r"\\(.)", r"\1", m.group(1))
        rest = rest[:m.start()]
    target = rest.strip()
    return verb.strip().lower(), target, [p.strip() for p in target.split(":")] if target else [], say


def sky_opts(target: str) -> tuple[str, list[str]]:
    """Split trailing sub-controls: `map.png (zoom)` -> (`map.png`, [`zoom`]); `x (a, b)` -> (`x`, [`a`,`b`]).
    No trailing (...): returns (target, []). Nested/unbalanced parens leave the string alone."""
    s = (target or "").rstrip()
    if not s.endswith(")"):
        return s, []
    depth, i = 0, len(s) - 1
    while i >= 0:
        c = s[i]
        if c == ")":
            depth += 1
        elif c == "(":
            depth -= 1
            if depth == 0:
                head, inner = s[:i].rstrip(), s[i + 1:-1]
                if not head or not re.fullmatch(r"[A-Za-z0-9_,\s-]+", inner or ""):
                    return s, []
                opts = [w.strip().lower() for w in re.split(r"[\s,]+", inner) if w.strip()]
                return head, opts
            if depth < 0:
                return s, []
        i -= 1
    return s, []


def img_name_zoom(ctx, target: str) -> tuple[str, bool]:
    """Filename + zoom for <img:>. Prefer a literal file named with parens (Windows `photo (1).png`);
    else peel trailing `(zoom)` / `(zoom, ...)` as a sub-control."""
    raw = (target or "").strip()
    if not raw:
        return "", False
    if ctx.find_media(raw) is not None:
        return raw, False  # exact upload name wins (incl. `photo (1).png`)
    name, opts = sky_opts(raw)
    if "zoom" in opts and name:
        return name, True
    return raw, False


def sky_match_close(s: str) -> int:
    """Index of the first </> in s that closes something opened before s (depth 0), else -1."""
    depth, i = 0, 0
    while i < len(s):
        if s.startswith("\\<", i):
            i += 2
            continue
        if s[i] == "<":
            t = sky_token(s, i)
            if t:
                if t[0] == "close":
                    if depth == 0:
                        return i
                    depth -= 1
                elif t[0] == "box":
                    depth += 1
                i = t[1]
                continue
        i += 1
    return -1


def sky_take_dress(s: str) -> tuple[str, str, str]:
    """<dress: cls more #id> at the start of a paragraph, heading, bullet or quote line."""
    classes: list[str] = []
    eid = ""
    while True:
        m = SKY_DRESS_LEAD.match(s)
        if not m:
            break
        for p in m.group(1).split():
            if p.startswith("#") and ENV_NAME.fullmatch(p[1:]):
                eid = p[1:]
            elif ENV_NAME.fullmatch(p):
                classes.append(p)
        s = s[m.end():]
    return s, " ".join(classes), eid


def no_braces(s: str) -> str:
    """Sky text never fills {{...}}: a typed brace prints as a brace."""
    return s.replace("{", "&#123;").replace("}", "&#125;")


def env_name(raw) -> str:
    if not raw:
        return ""
    name = str(raw).strip()
    if name.startswith("[[") and name.endswith("]]"):
        name = name[2:-2].strip().split("|", 1)[0].strip()
    if name.lower().endswith(".css"):
        name = name[:-4]
    return name if ENV_NAME.fullmatch(name) else ""


def parse_fm(text: str) -> tuple[dict, str]:
    raw = (text or "").replace("\r\n", "\n").lstrip("\ufeff")
    if not raw.startswith("---\n"):
        return {}, raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return {}, raw
    return parse_meta(raw[4:end]), raw[end + 5:]


def parse_meta(block: str) -> dict:
    meta: dict = {}
    for line in (block or "").replace("\r\n", "\n").split("\n"):
        if ":" not in line or line.startswith(" "):
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


def parse_order(raw) -> int | float | None:
    """Numeric list sort key from `order:` front matter. None if missing or not a number."""
    s = str(raw if raw is not None else "").strip()
    if not s:
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        n = float(s)
    except ValueError:
        return None
    if n != n or n in (float("inf"), float("-inf")):
        return None
    return n


def parse_section(raw) -> str:
    """`section:` front matter, one line. '' when none."""
    return " ".join(str(raw if raw is not None else "").split())


def parse_spec(spec: str) -> tuple[str, str]:
    spec = spec.strip()
    cls, eid = "", ""
    if spec.startswith("#"):
        eid = spec[1:]
    else:
        if spec.startswith("."):
            spec = spec[1:]
        if "#" in spec:
            spec, eid = spec.split("#", 1)
        cls = " ".join(p for p in spec.split(".") if p)
    cls = " ".join(c for c in cls.split() if ENV_NAME.fullmatch(c))
    if eid and not ENV_NAME.fullmatch(eid):
        eid = ""
    return cls, eid


def html_attrs(cls: str, eid: str) -> str:
    bits = []
    if cls:
        bits.append(f'class="{html.escape(cls, True)}"')
    if eid:
        bits.append(f'id="{html.escape(eid, True)}"')
    return (" " + " ".join(bits)) if bits else ""


def take_dress(s: str) -> tuple[str, str, str]:
    classes: list[str] = []
    eid = ""
    while True:
        m = DRESS_LEAD.match(s)
        if not m:
            break
        if m.group(1):
            classes.extend(p for p in m.group(1).split(".") if ENV_NAME.fullmatch(p))
            if m.group(2) and ENV_NAME.fullmatch(m.group(2)):
                eid = m.group(2)
        elif m.group(3) and ENV_NAME.fullmatch(m.group(3)):
            eid = m.group(3)
        s = s[m.end():]
    return s, " ".join(classes), eid


def md_row_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "`":
            j = s.find("`", i + 1)
            if j < 0:
                buf.append(s[i:])
                break
            buf.append(s[i:j + 1])
            i = j + 1
            continue
        if ch == "[" and i + 1 < n and s[i + 1] == "[":
            j = s.find("]]", i + 2)
            if j < 0:
                buf.append(ch)
                i += 1
                continue
            buf.append(s[i:j + 2])
            i = j + 2
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(s[i + 1])
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def md_sep_aligns(cells: list[str]) -> list[str] | None:
    aligns: list[str] = []
    for c in cells:
        bit = re.sub(r"\s+", "", c)
        if not re.fullmatch(r":?-+:?", bit):
            return None
        left, right = bit.startswith(":"), bit.endswith(":")
        aligns.append("center" if left and right else "right" if right else "left" if left else "")
    return aligns or None


def md_table_html(lines: list[str], inline, index: int | None = None, sky: bool = False) -> str:
    rows = [md_row_cells(ln) for ln in lines]
    if not rows:
        return ""
    aligns: list[str] = []
    head: list[str] = rows[0]
    body = rows[1:]
    if body:
        got = md_sep_aligns(body[0])
        if got is not None:
            aligns = got
            body = body[1:]
        else:
            body = rows
            head = []
    width = max((len(r) for r in rows), default=0)
    if aligns:
        width = max(width, len(aligns))

    def pad(row: list[str]) -> list[str]:
        return row + [""] * (width - len(row)) if len(row) < width else row[:width]

    def cells(row: list[str], tag: str) -> str:
        bits = []
        for i, text in enumerate(pad(row)):
            al = aligns[i] if i < len(aligns) else ""
            cls = f' class="is-{al}"' if al else ""
            md = html.escape(text, True)
            bits.append(f'<{tag}{cls} data-md="' + (no_braces(md) if sky else md) + '">' + inline(text) + f"</{tag}>")
        return "".join(bits)

    wrap_attr = f' data-table-i="{index}" data-live="1"' if index is not None else ""
    parts = [f'<div class="md-table-wrap"{wrap_attr}><table class="md-table">']
    if head:
        parts.append("<thead><tr>" + cells(head, "th") + "</tr></thead>")
    if body:
        parts.append("<tbody>")
        for row in body:
            parts.append("<tr>" + cells(row, "td") + "</tr>")
        parts.append("</tbody>")
    parts.append("</table></div>")
    return "".join(parts)


def strip_html_comments(src: str) -> str:
    if not src or "<!--" not in src:
        return src
    parts = re.split(r"(```[\s\S]*?```)", src)
    return "".join(p if i % 2 else _HTML_COMMENT_RE.sub("", p) for i, p in enumerate(parts))


def parse_bullet_line(line: str) -> dict | None:
    m = BULLET_BRACKET_RE.match(line)
    if m:
        key = BULLET_KEYS.get((m.group(3) or "").strip(), "")
        return {"key": key, "rest": m.group(5)} if key else None
    m = BULLET_BARE_RE.match(line)
    if m:
        key = BULLET_KEYS.get((m.group(3) or "").strip(), "")
        return {"key": key, "rest": m.group(4)} if key else None
    return None


def bullet_li_html(text: str, cls: str, eid: str, mark: str, index: int | None, inline) -> str:
    classes = ["bullet", f"is-{mark}"] + ([cls] if cls else [])
    bits = [f'class="{html.escape(" ".join(classes), True)}"']
    if eid:
        bits.append(f'id="{html.escape(eid, True)}"')
    bits.append(f'data-mark="{html.escape(mark, True)}"')
    if index is not None:
        bits += [f'data-i="{index}"', 'role="checkbox"',
                 f'aria-checked="{"true" if mark == "done" else "false"}"', 'tabindex="0"']
    return f"<li {' '.join(bits)}>" + inline(text) + "</li>"


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}$")
MAILTO_QUERY = {"subject", "body"}


def _plain_email(addr: str) -> str:
    """One plain, valid-looking address, or empty."""
    addr = (addr or "").strip()
    return addr if addr and EMAIL_RE.fullmatch(addr) else ""


def outlink_ok(raw: str) -> str:
    """http(s) with a host, mailto: with one address, or a bare email (as mailto:)."""
    s = (raw or "").strip()
    if not s or len(s) > 2000 or any(c in s for c in "\n\r\t "):
        return ""
    try:
        u = urlparse(s)
    except Exception:
        return ""
    if u.scheme in ("http", "https") and u.netloc:
        return s
    if not u.scheme:
        addr = _plain_email(s)
        return f"mailto:{addr}" if addr else ""
    if u.scheme.lower() != "mailto" or u.netloc or u.params or u.fragment:
        return ""
    path = unquote(u.path)
    if any(c in path for c in "\n\r\t\x00,;") or not _plain_email(path):
        return ""
    if not u.query:
        return s
    try:
        pairs = parse_qsl(u.query, keep_blank_values=True)
    except ValueError:
        return ""
    seen: set[str] = set()
    for key, val in pairs:
        k = key.lower()
        if k not in MAILTO_QUERY or k in seen or any(c in val for c in "\n\r\t\x00"):
            return ""
        seen.add(k)
    return s if pairs else ""


def outlink_html(url: str, label: str = "") -> str:
    href = outlink_ok(url)
    if not href:
        return ""
    if href.lower().startswith("mailto:"):
        shown = (label or "").strip() or urlparse(href).path or href
        return (f'<a class="outlink" href="{html.escape(href, True)}" data-outlink="1" '
                f'rel="noopener" title="send an email">{html.escape(shown)}</a>')
    shown = (label or "").strip() or urlparse(href).netloc or href
    return (f'<a class="outlink" href="{html.escape(href, True)}" data-outlink="1" '
            f'rel="noopener noreferrer" target="_blank" title="outside the pocket">{html.escape(shown)}</a>')


class Ctx:
    """One preview: the bin root (vault stand-in) and what we could not fill."""

    def __init__(self, root: Path, bin_index: int):
        self.root = root.resolve()
        self.bin = bin_index
        self.unfilled: list[str] = []
        self.folder = self.root  # the page's folder (Sky <link:> default text)
        self.shell_coats: list[str] = []  # environment: of each shell worn, outer shell first
        self.page: Path | None = None  # the page being painted (<nav: prev|next>)
        self.missing_marks = False  # QUIRKFIX: render() copies MISSING_MARKS here (mira.ide's preview turns it on)
        self.missing: list[str] = []  # <field: x> keys with no value anywhere (preview reports them)

    # ---------- host hooks (SKYSHARED): a host subclass overrides these; defaults = mira preview ----------
    def host_act(self, verb: str, target: str, parts: list[str], say: str | None, raw: str) -> str | None:
        """An action the host paints itself (checked before the built-ins). None = not mine."""
        return None

    def host_line(self, verb: str, target: str, parts: list[str], say: str | None, raw: str) -> str | None:
        """An action alone on its line that the host keeps as a raw block (no <p>). None = not mine."""
        return None

    def tag_html(self, m: re.Match) -> str:
        return tag_chip(m.group(1))

    def dict_html(self, m: re.Match) -> str:
        return self.miss(m.group(0))

    def crate_cite_html(self, m: re.Match) -> str:
        return self.miss(m.group(0))

    def cb_cite_html(self, m: re.Match) -> str:
        return self.miss(m.group(0))

    def miss(self, token: str, why: str = "filled by DEVOPS") -> str:
        if token not in self.unfilled:
            self.unfilled.append(token)
        shown = html.escape(token).replace("{", "&#123;").replace("}", "&#125;")
        return f'<span class="mide-pv-slot" title="{html.escape(why, True)}">{shown}</span>'

    def is_root(self, p: Path) -> bool:
        try:
            return p.resolve() == self.root
        except OSError:
            return False

    def within(self, p: Path) -> bool:
        try:
            p.resolve().relative_to(self.root)
            return True
        except (OSError, ValueError):
            return False

    # images: path from the bin root, else first file of that name in the bin
    def find_media(self, name: str) -> Path | None:
        raw = (name or "").strip().replace("\\", "/").strip("/")
        if not raw or "://" in raw or ".." in raw.split("/"):
            return None
        if "/" in raw:
            p = self.root / raw
            if p.is_file() and p.suffix.lower() in IMAGE_EXT and self.within(p):
                return p
        needle = Path(raw).name.lower()
        hits = []
        for p in self.root.rglob("*"):
            if p.name.lower() != needle or p.suffix.lower() not in IMAGE_EXT or not p.is_file():
                continue
            parts = p.relative_to(self.root).parts
            if any(x.startswith(".") or x.lower().endswith(".dxe") for x in parts):
                continue
            if "/" in raw and not p.relative_to(self.root).as_posix().lower().endswith("/" + raw.lower()):
                continue
            hits.append(p)
        hits.sort(key=lambda x: x.as_posix().lower())
        return hits[0] if hits else None

    def img_tag(self, name: str, alt: str = "", zoom: bool = False) -> str:
        """Plain <img class="pic"> by default. zoom=True wraps in <a class="pic-zoom"> to open the file."""
        p = self.find_media(name)
        if p is None:
            return f'<span class="pic-miss">[no picture: {html.escape(name.strip() or "picture")}]</span>'
        src = f"/api/pv-img?bin={self.bin}&rel=" + quote(p.relative_to(self.root).as_posix())
        label = (alt or "").strip() or p.name
        img = f'<img class="pic" src="{html.escape(src, True)}" alt="{html.escape(label, True)}">'
        if not zoom:
            return img
        return (f'<a class="pic-zoom" href="{html.escape(src, True)}" title="open image" '
                f'target="_blank" rel="noopener">{img}</a>')

    def md_link(self, label: str, dest: str) -> str:
        raw = (dest or "").strip()
        lab = (label or "").strip()
        if not raw:
            return '<span class="pic-miss">[no link]</span>'
        if raw.startswith("#") or raw.lower().startswith(("javascript:", "data:", "vbscript:")):
            return '<span class="pic-miss">[bad link]</span>'
        out = outlink_html(raw, lab)
        if out:
            return out
        return f'<a class="wiki" href="#" title="{html.escape(raw, True)}">{html.escape(lab or raw)}</a>'

    def sky_link_text(self, target: str) -> str:
        """<link: x> with no print text: the page's title, else its name."""
        raw = target.strip().replace("\\", "/")
        if raw and "://" not in raw and ".." not in raw.split("/"):
            base = self.folder / raw
            home = first_paper(base) if base.is_dir() and base.suffix.lower() != ".rosedoc" else None
            for p in (base, base.with_name(base.name + SKY_EXT), base.with_name(base.name + ".md"),
                      base / "file.md", *((home,) if home else ())):
                try:
                    if p.is_file() and self.within(p):
                        got = str(parse_fm(p.read_text(encoding="utf-8", errors="replace"))[0].get("title") or "").strip()
                        if got:
                            return got
                        break
                except OSError:
                    break
        return Path(raw).stem or raw or "link"

    def sky_act_html(self, body: str) -> str:
        """One <verb: ...> action. Fields and holes come back as {{key}} / {{paper}} / {{subshell}}
        for fill() and wear(); a typed brace in Sky is escaped, so only these reach them."""
        verb, target, parts, say = sky_act(body)
        raw = "<" + body + ">"
        first = parts[0].lower() if parts else ""
        mine = self.host_act(verb, target, parts, say, raw)
        if mine is not None:
            return mine
        if verb == "field":
            return "{{" + target + "}}" if FIELD_TOKEN.fullmatch("{{" + target + "}}") else self.miss(raw, "no such field name")
        if verb == "insert" and len(parts) == 1 and first in ("paper", "subshell"):
            return "{{" + first + "}}"
        if verb == "link":
            if not target or target.lower().startswith(("javascript:", "data:", "vbscript:")) or target.startswith("#"):
                return '<span class="pic-miss">[bad link]</span>'
            shown = say if (say or "").strip() else self.sky_link_text(target)
            return f'<a class="wiki" href="#" title="{html.escape(target, True)}">{html.escape(shown)}</a>'
        if verb == "outlink":
            return outlink_html(target, say or "") or '<span class="pic-miss">[bad link]</span>'
        if verb in ("img", "image"):
            name, zoom = img_name_zoom(self, target)
            return self.img_tag(name, say or "", zoom=zoom)
        if verb == "list" and sky_list_kind(parts):
            return self.sky_list_html(*sky_list_kind(parts), block=False)
        if verb == "nav" and len(parts) == 1 and first in ("prev", "next"):
            return self.sky_nav_html(first, say)
        words = " ".join(parts).replace(":", " ").lower().split() if verb == "insert" else []
        if words in (["crumbs"], ["crumbs", "back"]):  # <insert: crumbs: back> = <insert crumbs back>
            return self.sky_crumbs_html(len(words) == 2, say)
        return self.miss(raw, "not filled in mira yet")

    # ---------- be.imported: <list: files|folders|dir> and <nav: prev|next> ----------
    # Items are ordinary <link:> anchors (class "wiki", the target in title) so the host resolves them the
    # same way: preview links in the dashboard, relative page.html links when published. The host may
    # replace sky_pages / sky_folders with its own rules (be.imported's server.py does).
    def sky_pages(self, folder: Path) -> list[Path]:
        """The pages in one folder: .sky / .md, not _shell, not README, not hidden, not a link."""
        try:
            return [p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".sky", ".md")
                    and not p.name.startswith(("_", ".")) and p.stem.upper() != "README"]
        except OSError:
            return []

    def sky_folders(self) -> list[Path]:
        """The maker's project folders (top level only): no hidden, rosedoc, dxe or linked folders."""
        try:
            return [p for p in self.root.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith((".", "_"))
                    and not p.name.lower().endswith((".rosedoc", ".dxe")) and not self.sky_asset_folder(p)]
        except OSError:
            return []

    def sky_asset_folder(self, f: Path) -> bool:
        """QUIRKFIX 20261114: images/ (ASSET_FOLDERS) is a picture drawer, not a project: kept out of <list: dir|folders>.
        A folder of that name that holds pages still lists, so nobody's real project disappears."""
        return f.name.lower() in ASSET_FOLDERS and not self.sky_pages(f)

    def sky_roses(self, folder: Path) -> list[Path]:
        """The rosedocs in one folder (<list: roses>). None here: the host knows what a rosedoc page is."""
        return []

    def sky_title(self, p: Path) -> str:
        try:
            got = str(parse_fm(p.read_text(encoding="utf-8", errors="replace"))[0].get("title") or "").strip()
        except OSError:
            got = ""
        return got or p.stem

    def sky_subtitle(self, p: Path) -> str:
        """A page's optional subtitle: front matter (subtitle: ...), one line. '' when it has none."""
        try:
            got = str(parse_fm(p.read_text(encoding="utf-8", errors="replace"))[0].get("subtitle") or "")
        except OSError:
            got = ""
        return " ".join(got.split())

    def sky_folder_sub(self, f: Path) -> str:
        """A folder's subtitle in <list: folders> / <list: dir>: none here; the host may use its home page's."""
        return ""

    def sky_folder_label(self, f: Path) -> str:
        """What a folder shows as in <list: folders> / <list: dir>: its name here; the host may use its home page's title."""
        return f.name

    def sky_fm(self, p: Path) -> dict:
        try:
            return parse_fm(p.read_text(encoding="utf-8", errors="replace"))[0]
        except OSError:
            return {}

    def sky_order(self, p: Path):
        """Numeric order: front matter (order: ...). None when missing or not a number."""
        return parse_order(self.sky_fm(p).get("order"))

    def sky_section(self, p: Path) -> str:
        """section: front matter, one line. '' when none."""
        return parse_section(self.sky_fm(p).get("section"))

    def sky_folder_order(self, f: Path):
        """A folder's order: its home page's (first_paper here; the host may use folder_page)."""
        p = first_paper(f)
        return self.sky_order(p) if p else None

    def sky_folder_section(self, f: Path) -> str:
        """A folder's section: its home page's."""
        p = first_paper(f)
        return self.sky_section(p) if p else ""

    def sky_is_landing(self, p: Path, folder: Path) -> bool:
        """True when p is this folder's home/index page (regular .sky/.md, not a rosedoc)."""
        try:
            if p.suffix.lower() not in (".sky", ".md"):
                return False
            return p.resolve().parent == folder.resolve() and p.stem.lower() in LANDING_STEMS
        except OSError:
            return False

    def sky_in_nav(self) -> bool:
        return getattr(self, "_nav_depth", 0) > 0

    def sky_target(self, p: Path) -> str:
        """'/about.sky', '/my-fic/ch1.sky', '/my-fic': from the top, so it means one thing from anywhere."""
        return "/" + p.resolve().relative_to(self.root).as_posix()

    def sky_here(self) -> Path:
        """The active content or shell folder (a stray folder reads as the top)."""
        f = self.folder.resolve()
        return f if self.within(f) else self.root

    def sky_list_html(self, what: str, arg: str = "", block: bool = False) -> str:
        if what in LIVE_KINDS and not LIVE_LISTS:  # a host-only list (be.imported platform pages)
            return self.miss(("<list: " + what + " " + arg).strip() + ">", "a live list: only be.imported fills it")
        if what in LIVE_KINDS:  # the host swaps this marker for its live list as the page is served
            tag = "div" if block else "span"
            return f'<{tag} class="sky-live" data-live="{html.escape((what + " " + arg).strip(), True)}"></{tag}>'
        here = self.sky_here()
        keep_landing = self.sky_in_nav()  # nav menus keep home/index so the directory still has a home link
        rows: list[tuple] = []  # (li class, target, text, subtitle, order, section, default)
        if what == "folders" or (what == "dir" and here == self.root):
            for f in self.sky_folders():
                rows.append(("sky-folder", self.sky_target(f), self.sky_folder_label(f), self.sky_folder_sub(f),
                             self.sky_folder_order(f), self.sky_folder_section(f), (0, nat_key(f.name))))
        if what in ("files", "dir"):
            for p in self.sky_pages(here):
                if not keep_landing and self.sky_is_landing(p, here):
                    continue
                rows.append(("sky-rose" if p.suffix.lower() == ".rosedoc" else "sky-file",
                             self.sky_target(p), self.sky_title(p), self.sky_subtitle(p),
                             self.sky_order(p), self.sky_section(p), (1, nat_key(p.name))))
        if what == "roses":
            for p in self.sky_roses(here):
                if not keep_landing and self.sky_is_landing(p, here):
                    continue
                rows.append(("sky-rose", self.sky_target(p), self.sky_title(p), self.sky_subtitle(p),
                             self.sky_order(p), self.sky_section(p), (0, nat_key(p.name))))

        def row_key(row):
            order, default = row[4], row[6]
            return (0, order, default) if order is not None else (1, 0, default)

        rows.sort(key=row_key)
        cls = "sky-list sky-list-" + what

        def link_bits(row):
            c, t, x, s = row[0], row[1], row[2], row[3]
            a = f'<a class="wiki" href="#" title="{html.escape(t, True)}">{html.escape(x)}</a>'
            sub = f'<span class="sky-sub">{html.escape(s)}</span>' if s else ""
            return c, a, sub

        if not block:  # inside a line of text: sort and hide the landing page, but don't emit headings
            links = [link_bits(r) for r in rows]
            return f'<span class="{cls}">' + ", ".join(a + (" " + s if s else "") for _c, a, s in links) + "</span>"

        def ul_of(group):
            links = [link_bits(r) for r in group]
            return f'<ul class="{cls}">' + "".join(f'<li class="{c}">{a}{s}</li>' for c, a, s in links) + "</ul>"

        # page lists group by section:; nav menus stay one flat row so starter nav ul CSS still fits
        if self.sky_in_nav() or not any(r[5] for r in rows):
            return ul_of(rows)
        unsectioned = [r for r in rows if not r[5]]
        named: list[str] = []
        seen: set[str] = set()
        for r in rows:
            if r[5] and r[5] not in seen:
                seen.add(r[5])
                named.append(r[5])
        parts: list[str] = []
        if unsectioned:
            parts.append(ul_of(unsectioned))
        for sec in named:
            parts.append(f'<h2 class="sky-list-heading">{html.escape(sec)}</h2>')
            parts.append(ul_of([r for r in rows if r[5] == sec]))
        return '<div class="sky-list-groups">' + "".join(parts) + "</div>"

    def sky_nav_html(self, way: str, say: str | None) -> str:
        cls = "sky-nav sky-nav-" + way
        # Chapter flipping follows the page, even while a root shell's directory
        # menu is being painted in that shell's own folder context.
        here = self.page.parent.resolve() if self.page and self.within(self.page.parent) else self.sky_here()
        seq = sorted((p for p in self.sky_pages(here) if p.stem.lower() not in LANDING_STEMS),
                     key=lambda x: order_key(self.sky_order(x), x.name))  # QUIRKFIX: the same order as <list: files>
        me = self.page.resolve() if self.page else None
        names = [p.resolve() for p in seq]
        if me in names:
            k = names.index(me) + (1 if way == "next" else -1)
        else:  # a landing page (or the shell): next is the first page, prev is nothing
            k = 0 if way == "next" else -1
        if not seq or k < 0 or k >= len(seq):
            return f'<span class="{cls} sky-nav-end"></span>'
        hit = seq[k]
        shown = say if (say or "").strip() else ("\u2190 " + self.sky_title(hit) if way == "prev" else self.sky_title(hit) + " \u2192")
        return f'<a class="wiki {cls}" href="#" title="{html.escape(self.sky_target(hit), True)}">{html.escape(shown)}</a>'

    # ---------- crumbs (CRUMBS 20261113): <insert: crumbs> and <insert: crumbs: back> ----------
    # Plain <link:> anchors from the page's folder path (same targets as <list:>), so every host resolves them
    # its own way and the published page stays flat HTML: home / folder / this page, or one step up.
    def sky_crumb_trail(self) -> list[tuple[str, str]]:
        """(target, label) from the top down to this page; the last item is the page itself (target "")."""
        page = self.page
        if page is None or not self.within(page.parent):
            return []
        folders: list[Path] = []
        cur = page.parent.resolve()
        while self.within(cur) and cur != self.root:
            if not cur.name.lower().endswith(".rosedoc"):  # a rosedoc is a page, not a step
                folders.append(cur)
            cur = cur.parent
        folders.reverse()
        top = first_paper(self.root)
        landing = page.name.lower() in (INDEX_NAME, INDEX_LEGACY, SKY_SHELL) or self.sky_is_landing(page, page.parent)
        here_title = str(getattr(self, "page_title", "") or "").strip() or self.sky_title(page)
        trail: list[tuple[str, str]] = [(self.sky_target(top) if top is not None else "", "home")]
        for f in folders:
            trail.append((self.sky_target(f), self.sky_folder_label(f)))
        if landing:  # a folder's home page (or its shell): the folder is where you are
            trail[-1] = ("", trail[-1][1] if folders else here_title)
        else:
            trail.append(("", here_title))
        return trail

    def sky_crumbs_html(self, back: bool, say: str | None) -> str:
        trail = self.sky_crumb_trail()

        def a(target: str, label: str, cls: str) -> str:
            return f'<a class="wiki {cls}" href="#" title="{html.escape(target, True)}">{html.escape(label)}</a>'

        if back:
            up = trail[-2] if len(trail) >= 2 else None
            if up is None or not up[0]:
                return '<span class="sky-crumbs-back sky-crumbs-end"></span>'
            shown = say if (say or "").strip() else "\u2190 " + up[1]
            return a(up[0], shown, "sky-crumbs-back")
        bits = []
        for target, label in trail:
            bits.append(a(target, label, "sky-crumb") if target else f'<span class="sky-crumb sky-crumb-here">{html.escape(label)}</span>')
        sep = f'<span class="sky-crumb-sep">{html.escape(say) if (say or "").strip() else " / "}</span>'
        return '<span class="sky-crumbs">' + sep.join(bits) + "</span>"

    def sky_inline(self, s: str, hold) -> str:
        """Boxes and actions inside one line of text. An inline box left open closes at the end."""
        out: list[str] = []
        stack: list[str] = []
        i = 0
        while i < len(s):
            if s.startswith("\\<", i):
                out.append(hold("&lt;"))
                i += 2
                continue
            if s[i] == "<":
                t = sky_token(s, i)
                if t:
                    kind, j, body = t
                    if kind == "close":
                        tag = stack.pop() if stack else ""
                        if tag == "nav":
                            self._nav_depth = max(0, getattr(self, "_nav_depth", 0) - 1)
                        out.append(hold(f"</{tag}>") if tag else "")
                    elif kind == "box":
                        tag, attrs = sky_box(body)
                        if tag == "nav":
                            self._nav_depth = getattr(self, "_nav_depth", 0) + 1
                        out.append(hold(f"<{tag}{attrs}>"))
                        stack.append(tag)
                    else:
                        out.append(hold(self.sky_act_html(body)))
                    i = j
                    continue
            out.append(s[i])
            i += 1
        while stack:
            tag = stack.pop()
            if tag == "nav":
                self._nav_depth = max(0, getattr(self, "_nav_depth", 0) - 1)
            out.append(hold(f"</{tag}>"))
        return "".join(out)

    def fm_inline(self, s: str) -> str:
        held: list[str] = []

        def hold(bit: str) -> str:
            held.append(bit)
            return f"\x00@{len(held) - 1}@\x00"

        s = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
                   lambda m: hold(f'<a class="wiki" href="#" title="{html.escape(m.group(1), True)}">{html.escape(m.group(2) or m.group(1))}</a>'), s)
        s = TAG_RE.sub(lambda m: hold(tag_chip(m.group(1))), s)
        s = html.escape(s)
        return re.sub(r"\x00@(\d+)@\x00", lambda m: held[int(m.group(1))], s)

    # ---------- md_lite (shells_render.py, same order, same blocks) ----------
    def md_lite(self, src: str, sky: bool = False) -> str:
        src = strip_html_comments(src)
        dress = sky_take_dress if sky else take_dress
        prev_nav = getattr(self, "_nav_depth", 0)
        self._nav_depth = 0
        boxes: list[str] = []  # Sky: open block boxes, innermost last
        lines = src.replace("\r\n", "\n").split("\n")
        while lines and not str(lines[-1]).strip():
            lines.pop()
        out: list[str] = []
        buf: list[str] = []
        st = {"divs": 0, "spans": 0, "quote": False, "list": False, "bullet": 0, "table_i": 0}
        fence: list[str] | None = None
        fence_kind = ""
        table: list[str] | None = None
        miss = self.miss

        def end_quote():
            if st["quote"]:
                out.append("</blockquote>")
                st["quote"] = False

        def end_list():
            if st["list"]:
                out.append("</ul>")
                st["list"] = False

        def start_list():
            if not st["list"]:
                out.append('<ul class="bullets">')
                st["list"] = True

        def inline(s: str) -> str:
            held: list[str] = []

            def hold(bit: str) -> str:
                held.append(bit)
                return f"\x00@{len(held) - 1}@\x00"

            code = (lambda c: no_braces(html.escape(c))) if sky else html.escape
            s = re.sub(r"`([^`]+)`", lambda m: hold("<code>" + code(m.group(1)) + "</code>"), s)
            if sky:  # boxes + actions; no {{tokens}}, md links, md images or [[wiki]] in Sky
                s = self.sky_inline(s, hold)
            else:
                s = IMG_EMBED_RE.sub(lambda m: hold(self.img_tag(m.group(1), m.group(2) or "")), s)
                s = IMG_TOKEN_RE.sub(lambda m: hold(self.img_tag(m.group(1), m.group(2) or "")), s)
                s = OUTLINK_RE.sub(lambda m: hold(outlink_html(m.group(1), m.group(2) or "")), s)
                s = DEF_TOKEN_RE.sub(lambda m: hold(miss(m.group(0))), s)
                s = ROM_TOKEN_RE.sub(lambda m: hold(miss(m.group(0))), s)
                s = LINK_CRATE_RE.sub(lambda m: hold(miss(m.group(0))), s)
                s = IMG_MD_RE.sub(lambda m: hold(self.img_tag(m.group(2), m.group(1) or "")), s)
                s = MD_LINK_RE.sub(lambda m: hold(self.md_link(m.group(1), m.group(2))), s)
                s = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
                           lambda m: hold(f'<a class="wiki" href="#" title="{html.escape(m.group(1), True)}">'
                                          f"{html.escape(m.group(2) or m.group(1))}</a>"), s)
            s = TAG_RE.sub(lambda m: hold(self.tag_html(m)), s)
            s = DICT_SIGIL_RE.sub(lambda m: hold(self.dict_html(m)), s)
            s = CITE_CRATE_RE.sub(lambda m: hold(self.crate_cite_html(m)), s)
            s = CB_CITE_RE.sub(lambda m: hold(self.cb_cite_html(m)), s)
            if not sky:
                s = SPAN_RE.sub(lambda m: hold(f"<span{html_attrs(*parse_spec(m.group(1) or ''))}>")
                                + m.group(2) + hold("</span>"), s)
                s = DIV_INLINE_RE.sub(lambda m: hold(f"<div{html_attrs(*parse_spec(m.group(1)))}>")
                                      + m.group(2) + hold("</div>"), s)
            s = html.escape(s)
            if sky:
                s = no_braces(s)
            s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
            s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
            s = re.sub(r"(?<![A-Za-z0-9*_])_([^_\n]+?)_(?![A-Za-z0-9*_])", r"<em>\1</em>", s)
            s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
            return re.sub(r"\x00@(\d+)@\x00", lambda m: held[int(m.group(1))], s)

        def flush():
            if not buf:
                return
            parts = [ln.rstrip() + "\x00BR\x00" if i < len(buf) - 1 and ln.endswith("  ") else ln
                     for i, ln in enumerate(buf)]
            para, cls, eid = dress("\n".join(parts))
            body = inline(para).replace("\x00BR\x00\n", "<br>").replace("\x00BR\x00", "<br>")
            out.append(f"<p{html_attrs(cls, eid)}>" + body + "</p>")
            buf.clear()

        def flush_fence():
            nonlocal fence, fence_kind
            if fence is None:
                return
            body = html.escape("\n".join(fence))
            if sky:
                body = no_braces(body)
            kind = (fence_kind or "code").strip().lower()
            if kind in ("ascii", "art"):
                cls = "ascii"
            elif kind in ("card", "bizcard", "slip"):
                cls = "mono-card"
            else:
                cls = "code"
                if kind and kind not in ("code", "txt", "text", ""):
                    safe = re.sub(r"[^a-z0-9_-]+", "", kind)[:24]
                    if safe and safe != "code":
                        cls = f"code lang-{safe}"
            out.append(f"<pre class='{cls}'><code>{body}</code></pre>")
            fence = None
            fence_kind = ""

        def flush_table():
            nonlocal table
            if table is None:
                return
            out.append(md_table_html(table, inline, st["table_i"], sky))
            st["table_i"] += 1
            table = None

        i = 0
        while i < len(lines):
            line = lines[i]
            i += 1
            if fence is not None:
                if line.strip().startswith("```"):
                    flush_fence()
                else:
                    fence.append(line)
                continue
            if line.strip().startswith("```"):
                end_quote(); end_list(); flush(); flush_table()
                fence = []
                tag = line.strip()[3:].strip()
                fence_kind = tag.split()[0] if tag else ""
                continue
            if line.lstrip().startswith("|"):
                end_quote(); end_list(); flush()
                if table is None:
                    table = []
                table.append(line)
                continue
            flush_table()
            if line.lstrip().startswith(">"):
                end_list(); flush()
                if not st["quote"]:
                    out.append('<blockquote class="window">')
                    st["quote"] = True
                q = re.sub(r"^\s*>\s?", "", line)
                if q.strip():
                    text, cls, eid = dress(q)
                    out.append(f"<p{html_attrs(cls, eid)}>" + inline(text) + "</p>")
                continue
            end_quote()
            raw = line.strip()
            if sky:
                if boxes and raw.endswith("</>") and raw != "</>":
                    k = sky_match_close(line.rstrip())
                    if k >= 0 and not line.rstrip()[k + 3:].strip():  # "text</>": the text, then the close
                        lines.insert(i, "</>")
                        line = line.rstrip()[:k]
                        raw = line.strip()
                if raw == "</>":
                    end_list(); flush()
                    if boxes:
                        tag = boxes.pop()
                        if tag == "nav":
                            self._nav_depth = max(0, getattr(self, "_nav_depth", 0) - 1)
                        out.append(f"</{tag}>")
                    continue
                t0 = sky_token(raw, 0) if raw.startswith("<") else None
                if t0 and t0[0] == "box":
                    end_list(); flush()
                    tag, attrs = sky_box(t0[2])
                    rest = raw[t0[1]:]
                    k = sky_match_close(rest)
                    if k >= 0:  # closed on its own line: one inline box
                        if tag == "nav":
                            self._nav_depth = getattr(self, "_nav_depth", 0) + 1
                        try:
                            out.append(f"<{tag}{attrs}>" + inline(rest[:k]) + f"</{tag}>")
                        finally:
                            if tag == "nav":
                                self._nav_depth = max(0, getattr(self, "_nav_depth", 0) - 1)
                        if rest[k + 3:].strip():
                            buf.append(rest[k + 3:])
                    else:
                        out.append(f"<{tag}{attrs}>")
                        boxes.append(tag)
                        if tag == "nav":
                            self._nav_depth = getattr(self, "_nav_depth", 0) + 1
                        if rest.strip():  # what follows the box reads as its own line (# header, list...)
                            lines.insert(i, rest.lstrip())
                    continue
                if t0 and t0[0] == "act" and t0[1] == len(raw):  # <list: ...> alone on its line: a real <ul>
                    v, _t, ps, _s = sky_act(t0[2])
                    kept = self.host_line(v, _t, ps, _s, raw)
                    if kept is not None:  # the host's own block slot, kept raw like DEVOPS line slots
                        end_list(); flush()
                        while out and "md-gap" in out[-1]:
                            out.pop()
                        out.append(kept)
                        continue
                    if v == "list" and sky_list_kind(ps):
                        end_list(); flush()
                        out.append(self.sky_list_html(*sky_list_kind(ps), block=True))
                        continue
            if not sky and (FACE_CRATE_RE.fullmatch(raw) or LINK_CRATE_RE.fullmatch(raw) or DOORS_SLOT_RE.fullmatch(raw)
                    or META_SLOT_RE.fullmatch(raw) or RECENT_SLOT_RE.fullmatch(raw)
                    or TREE_SLOT_RE.fullmatch(raw) or raw in LINE_SLOTS):
                end_list(); flush()
                while out and "md-gap" in out[-1]:
                    out.pop()
                out.append(raw)
                continue
            span_open = None if sky else SPAN_LINE.match(raw)
            if span_open:
                end_list(); flush()
                attrs = html_attrs(*parse_spec(span_open.group(1) or ""))
                rest = span_open.group(2) or ""
                close_m = SPAN_CLOSE_INLINE.search(rest)
                if close_m:
                    out.append(f"<span{attrs}>" + inline(rest[:close_m.start()]) + "</span>")
                    if rest[close_m.end():].strip():
                        buf.append(rest[close_m.end():])
                elif rest.strip():
                    out.append(f"<span{attrs}>" + inline(rest) + "</span>")
                else:
                    out.append(f"<span{attrs}>")
                    st["spans"] += 1
                continue
            if not sky and SPAN_CLOSE.match(raw):
                end_list(); flush()
                if st["spans"]:
                    out.append("</span>")
                    st["spans"] -= 1
                continue
            opened = None if sky else DIV_OPEN.match(raw)
            if opened:
                end_list(); flush()
                spec, rest = opened.group(1), opened.group(2) or ""
                close_m = DIV_CLOSE_INLINE.search(rest)
                if close_m:
                    out.append(f"<div{html_attrs(*parse_spec(spec))}>" + inline(rest[:close_m.start()]) + "</div>")
                    if rest[close_m.end():].strip():
                        buf.append(rest[close_m.end():])
                else:
                    out.append(f"<div{html_attrs(*parse_spec(spec))}>")
                    st["divs"] += 1
                    if rest.strip():  # split the tag off: what follows it reads as its own line (# header, list...)
                        lines.insert(i, rest.lstrip())
                continue
            if not sky and DIV_CLOSE.match(raw):
                end_list(); flush()
                if st["divs"]:
                    out.append("</div>")
                    st["divs"] -= 1
                continue
            hm = HEADING_RE.match(line)
            if hm:
                end_list(); flush()
                n = min(max(len(hm.group(1)), 1), 6)
                text, cls, eid = dress(hm.group(2).strip())
                out.append(f"<h{n}{html_attrs(cls, eid)}>" + inline(text) + f"</h{n}>")
            elif line.strip() == "---":
                end_list(); flush()
                out.append("<hr>")
            elif BULLET_LIST_RE.match(line):
                flush(); start_list()
                parsed = parse_bullet_line(line)
                if parsed:
                    text, cls, eid = dress(parsed["rest"])
                    mark = parsed["key"]
                    idx = None
                    if mark in BULLET_TOGGLE:
                        idx = st["bullet"]
                        st["bullet"] += 1
                    out.append(bullet_li_html(text, cls, eid, mark, idx, inline))
                else:
                    text, cls, eid = dress(re.sub(r"^[-*]\s+", "", line))
                    out.append(f"<li{html_attrs(cls, eid)}>" + inline(text) + "</li>")
            elif not line.strip():
                end_list(); flush()
                if st["divs"] == 0 and not boxes and out:
                    prev = out[-1]
                    if prev.startswith("<p") and "md-gap" not in prev:
                        out.append('<p class="md-gap" aria-hidden="true"></p>')
            else:
                end_list()
                buf.append(line)
        flush(); flush_fence(); flush_table(); end_quote(); end_list()
        out.extend(["</span>"] * st["spans"])
        out.extend(["</div>"] * st["divs"])
        out.extend(f"</{tag}>" for tag in reversed(boxes))
        gap = '<p class="md-gap" aria-hidden="true"></p>'
        while out and out[-1] == gap:
            out.pop()
        self._nav_depth = prev_nav
        return "\n".join(out)

    # ---------- fill_slots, standalone part ----------
    def fill(self, body: str, meta: dict | None, sky: bool = False) -> str:
        """Sky bodies only hold the {{key}} / {{paper}} / {{subshell}} that sky_act_html made."""
        if not sky:
            body = (body.replace("<p>{{editable}}</p>", "").replace("{{editable}}", "")
                    .replace("<p>{{/editable}}</p>", "").replace("{{/editable}}", ""))

        def host_slot(m: re.Match) -> str:
            name = m.group(1).lower()
            if name in ("paper", "insertdata", "subshell", "span", "div", "block"):
                return m.group(0)
            if name in HOST_SLOTS or m.group(0).lower().startswith(("{{face:", "{{card:", "{{link:", "{{crate:")):
                return self.miss(m.group(0))
            return m.group(0)

        if not sky:
            body = HOST_SLOT_RE.sub(host_slot, body)
        meta = meta or {}
        by_low = {str(k).lower(): v for k, v in meta.items()}

        def field(m: re.Match) -> str:
            key = m.group(1)
            if key.lower() in ("paper", "insertdata", "subshell", "span", "div", "block"):
                return m.group(0)
            if key.lower() in ("mark", "marks"):
                return ""
            raw = meta.get(key, by_low.get(key.lower()))
            if raw is None:
                if sky and key not in self.missing:
                    self.missing.append(key)
                if sky and self.missing_marks:  # preview only: published pages print nothing, as before
                    return (f'<span class="sky-missing" title="{html.escape("<field: " + key + "> has no value here", True)}">'
                            'data missing</span>')
                return ""
            text = str(raw or "").strip()
            painted = self.fm_inline(text) if text else ""
            if painted and str(by_low.get(key.lower() + "_rom") or "").strip():
                return self.miss(("<field: " + key + ">" if sky else "{{" + key + "}}") + " (" + key + "_rom)")
            href = str(by_low.get(key.lower() + "_href") or "").strip()
            if painted and href.startswith("/") and not href.startswith("//"):
                return f'<a class="wiki" href="#" title="{html.escape(href, True)}">{painted}</a>'
            outside = outlink_html(href, text) if painted and href else ""
            return outside or painted

        return FIELD_TOKEN.sub(field, body)

    # ---------- shells (shells_render.find_shell / find_subshells / wear_shell) ----------
    def load_index(self, folder: Path, sky: bool = False) -> tuple[dict, str, bool] | None:
        """The folder's shell: (meta, src, is_sky). A Sky page looks for _shell.sky first, then the .md ones."""
        for name in ((SKY_SHELL, INDEX_NAME, INDEX_LEGACY) if sky else (INDEX_NAME, INDEX_LEGACY)):
            p = folder / name
            if p.is_file():
                meta, src = parse_fm(p.read_text(encoding="utf-8", errors="replace"))
                return meta, src, is_sky(p)
        return None

    def ancestors(self, folder: Path):
        cur = folder.resolve()
        while self.within(cur):
            yield cur
            if self.is_root(cur) or cur.parent == cur:
                return
            cur = cur.parent

    def find_shell(self, folder: Path, sky: bool = False):
        for cur in self.ancestors(folder):
            got = self.load_index(cur, sky)
            if got and not paper_off(got[0]) and has_paper(got[1], got[2]):
                return cur, got[0], got[1], got[2]
        return None

    def find_subshells(self, folder: Path, stop: Path | None, sky: bool = False):
        out = []
        for cur in self.ancestors(folder):
            if stop is not None and cur == stop.resolve():
                break
            got = self.load_index(cur, sky)
            if got and not paper_off(got[0]) and has_subshell(got[1], got[2]) and not has_paper(got[1], got[2]):
                out.append((cur, got[0], got[1], got[2]))
        return out

    def wear(self, shell_src: str, inner: str, shell_meta: dict, page_meta: dict, hole=PAPER_HOLE,
             sky: bool = False, shell_folder: Path | None = None) -> str:
        dress = dict(shell_meta or {})
        for k, v in (page_meta or {}).items():
            if k in SHELL_OWN or v is None or (isinstance(v, str) and not v.strip()):
                continue
            dress[k] = v
        # A shell's lists belong to its own folder, not the page it happens to wear.
        # Keep self.page unchanged: chapter prev/next still refers to the open page.
        previous = self.folder
        try:
            if shell_folder is not None:
                self.folder = shell_folder
            dressed = self.fill(self.md_lite(shell_src, sky), dress, sky)
        finally:
            self.folder = previous
        return hole.sub(lambda _m: inner, dressed, count=1) if hole.search(dressed) else dressed

    def wrap_in_shell(self, folder: Path, inner: str, meta: dict, sky: bool = False) -> tuple[str, dict | None]:
        if meta and paper_off(meta):
            return inner, None
        found = self.find_shell(folder, sky)
        stop = found[0] if found else None
        last = None
        coats = []  # inner subshell first here; flipped below so the outer shell's sheet loads first
        for _f, sub_meta, sub_src, sub_sky in self.find_subshells(folder, stop, sky):
            inner = self.wear(sub_src, inner, sub_meta, meta, SUBSHELL_HOLE, sub_sky, shell_folder=_f)
            last = sub_meta
            coats.append(env_name(sub_meta.get("environment")))
        if found:
            coats.append(env_name(found[1].get("environment")))
        self.shell_coats = [e for e in reversed(coats) if e] + self.shell_coats
        if not found:
            return inner, last
        return self.wear(found[2], inner, found[1], meta, PAPER_HOLE, found[3], shell_folder=found[0]), found[1]

    def environment(self, folder: Path, meta: dict, sky: bool = False) -> tuple[str, Path | None]:
        """Coat rule, two places only: the page's environment:, else the nearest folder letter
        (FOLDER_LETTER README.md or SKY_LETTER README.sky, the page's own kind first) walking up
        to the bin root. Returns (env, letter file or None = page)."""
        e = env_name(meta.get("environment"))
        if e:
            return e, None
        letters = (SKY_LETTER, FOLDER_LETTER) if sky else (FOLDER_LETTER, SKY_LETTER)
        for cur in self.ancestors(folder):
            for name in letters:
                rd = cur / name
                if rd.is_file():
                    e = env_name(parse_fm(rd.read_text(encoding="utf-8", errors="replace"))[0].get("environment"))
                    if e:
                        return e, rd
        return "", None


def coat_stub(env: str) -> str:
    return "/* coat: %s \u2014 minted by mira.ide */\n:root {\n}\n" % env


def mint_sheet(styles: Path, env: str) -> Path | None:
    """Make styles/<env>.css (stub + empty :root). Never overwrites. None = bad name or exists."""
    if not ENV_NAME.fullmatch(env or "") or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", env):
        return None
    path = styles / f"{env}.css"
    try:
        with open(path, "xb") as fh:
            fh.write(coat_stub(env).encode("utf-8"))
    except OSError:
        return None
    return path


def tag_chip(name: str) -> str:
    slug = name.strip().lstrip("#")
    return (f'<a class="tag" href="#" data-tag="{html.escape(slug, True)}" '
            f'title="#{html.escape(slug, True)}">{html.escape(slug)}</a>')


def paper_off(meta: dict) -> bool:
    return str(meta.get("shell", "")).strip().lower() in {"none", "off", "no", "false", "0"}


def has_paper(src: str, sky: bool = False) -> bool:
    if sky:
        return bool(SKY_PAPER_RE.search(src))
    return "{{paper}}" in src or "{{insertdata}}" in src


def has_subshell(src: str, sky: bool = False) -> bool:
    return bool(SKY_SUBSHELL_RE.search(src)) if sky else "{{subshell}}" in src


READ_SHEET = Path(__file__).resolve().parent / "sky-read.css"  # shared reading defaults (CRUMBS 20261113)
SITE_SHEETS = ("style.viz", "style.css")  # be.imported's site sheet (.viz = plain CSS inside), then its old .css name


def site_sheets(root: Path, folder: Path) -> list[Path]:
    """be.imported's sheet rule: the top style.viz loads on every page and a folder's own style.viz loads
    after it. Here every folder from the bin root down to the page's folder may have one, outermost first
    (style.css when there is no style.viz). Read only."""
    ctx = Ctx(root, 0)
    out: list[Path] = []
    for cur in reversed(list(ctx.ancestors(folder))):
        hit = next((cur / n for n in SITE_SHEETS if (cur / n).is_file()), None)
        if hit is not None:
            out.append(hit)
    return out


PV_STYLE = """<style id="mide-pv-style">
.mide-pv-slot { font: 11px "Departure Mono", "IBM Plex Mono", monospace; padding: 0 4px;
  border: 1px dashed currentColor; opacity: .6; white-space: nowrap; }
.sky-missing { font: 10px var(--font-mono, "Departure Mono", "IBM Plex Mono", monospace); padding: 0 4px;
  border: 1px dotted var(--muted, currentColor); border-radius: 3px; color: var(--muted, inherit); opacity: .7;
  white-space: nowrap; cursor: help; vertical-align: .1em; }
</style>"""


def render(root: Path, bin_index: int, page_file: Path, headers: str, markdown: str,
           styles: Path | None, www: Path | None, site_href=None, read_href: str | None = None,
           bare: bool = False) -> dict:
    """Whole preview document for one page, plus what it could not fill.
    site_href (opt-in, mira.ide): a function that turns a site sheet (site_sheets) into the href the host
    serves it at; those links go last, so the site's own style.viz has the final say. None = as before.
    read_href (opt-in): where the host serves READ_SHEET (sky-read.css, the reading defaults be.imported's
    live pages wear too), linked after base.css so coats and site sheets still win. None = not linked.
    bare (opt-in, default off): omit the DEVOPS www sheets (oix-www.css, dress.css, librarian.css,
    index.css) so a site's html / body / :root rules paint the preview document itself. The
    #browserWindow wrapper stays, so a host can still live-swap the page body."""
    ctx = Ctx(root, bin_index)
    ctx.missing_marks = MISSING_MARKS  # QUIRKFIX: on only in mira.ide's editor preview; be.imported / DEVOPS publish print nothing
    meta = parse_meta(headers)
    folder = page_file.parent
    ctx.folder = folder
    ctx.page = page_file
    ctx.page_title = str(meta.get("title") or "").strip()  # <insert: crumbs> names the page by its title
    name = page_file.name.lower()
    sky = is_sky(page_file)
    if name in (INDEX_NAME, INDEX_LEGACY, SKY_SHELL):
        # editing the shell: wear it (as typed) around this folder's first paper (FIRST_PAPERS order)
        inner = ""
        paper = first_paper(folder)
        if paper is not None:
            pm, psrc = parse_fm(paper.read_text(encoding="utf-8", errors="replace"))
            inner = ctx.fill(ctx.md_lite(psrc, is_sky(paper)), pm, is_sky(paper))
        else:
            inner = ctx.miss("<insert: paper>" if sky else "{{paper}}")
        holed = has_paper(markdown, sky)
        body = ctx.wear(markdown, inner, meta, {}, PAPER_HOLE, sky, shell_folder=folder) if holed else ctx.fill(ctx.md_lite(markdown, sky), meta, sky)
        shell_meta = meta
        if folder.parent != folder and not ctx.is_root(folder):
            body, _ = ctx.wrap_in_shell(folder.parent, body, meta, sky) if not holed else (body, None)
    else:
        inner = ctx.fill(ctx.md_lite(markdown, sky), meta, sky)
        body, shell_meta = ctx.wrap_in_shell(folder, inner, meta, sky)
    if sky:  # a hole nothing filled (editing a shell on its own) shows as typed
        body = re.sub(r"\{\{(paper|subshell)\}\}", lambda m: ctx.miss(f"<insert: {m.group(1)}>"), body)
    env, letter = ctx.environment(folder, meta, sky)
    # coat layers (20261030): the shell's environment is the primary sheet, then each
    # subshell's, then the page's own (or its folder letter's) is ADDED after, never in place of it
    order: list[tuple[str, bool]] = [(e, True) for e in ctx.shell_coats]  # (env, saved on disk)
    if env:
        # mint only a saved name (folder letter, or the page as kept on disk), never a half-typed one
        saved = letter is not None
        if not saved and page_file.is_file():
            disk = parse_fm(page_file.read_text(encoding="utf-8", errors="replace"))[0]
            saved = env_name(disk.get("environment")) == env
        order.append((env, saved))
    coats: list[tuple[str, Path]] = []
    minted_names: list[str] = []
    for e, saved in order:
        if any(e == c for c, _ in coats):
            continue  # same sheet twice: keep the first (outermost) one
        sheet = styles / f"{e}.css" if styles is not None else None
        if sheet is not None and not sheet.is_file() and saved and mint_sheet(styles, e) is not None:
            minted_names.append(f"{e}.css")
        if sheet is None or not sheet.is_file():
            ctx.unfilled.append(f"environment: {e} (no {e}.css yet: KEEP the page to make it)")
            continue
        coats.append((e, sheet))
    minted = ", ".join(minted_names)
    links = []
    if www is not None and not bare:
        links += ["/oix-www.css", "/dress.css"]
    links.append("/base.css")  # mira's own page sheet (mira_sys/base.css): the baked HTML wears it too
    if read_href:
        links.append(read_href)  # sky-read.css: the shared reading defaults (be.imported serves the same file)
    if styles is not None:
        links += ["/styles/fonts.css", "/styles/lorecard.css"]
    links += [f"/styles/{e}.css" for e, _ in coats]
    if www is not None and not bare:
        links.append("/librarian.css")
        if shell_meta and (www / "index.css").is_file():
            links.append("/index.css")
    if site_href is not None:
        links += [site_href(p) for p in site_sheets(ctx.root, folder)]
    plain = not any(COAT_DOOR_RE.search(c.read_text(encoding="utf-8", errors="replace")) for _, c in coats)
    rel = page_file.relative_to(ctx.root).as_posix() if ctx.within(page_file) else page_file.name
    blob = (rel + " " + str(meta.get("color", ""))).lower()
    accent = next((v for k, v in COLORS.items() if k in blob), "#6e6254")
    title = str(meta.get("title") or (folder.stem if name == "file.md" else page_file.stem))
    def bust(h: str) -> str:  # drawer sheets get ?v=<mtime> so a kept sheet is fetched fresh
        if styles is None or not h.startswith("/styles/"):
            return h
        try:
            return h + "?v=" + str(int((styles / h[len("/styles/"):]).stat().st_mtime))
        except OSError:
            return h
    head_links = "\n".join(f'<link rel="stylesheet" href="{html.escape(bust(h), True)}">' for h in links)
    doc = f"""<!doctype html>
<html lang="en" data-mide-preview="1"{' data-dress="plain"' if plain else ''}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>preview - {html.escape(title)}</title>
{head_links}
<style>:root {{ --note-accent: {accent}; }}</style>
{PV_STYLE}
</head>
<body>
<div class="wwwExplorer_stage">
<div class="go-shell">
  <main id="browserWindow">
{body}
  </main>
</div>
</div>
</body></html>"""
    return {"ok": True, "html": doc, "env": env, "coats": [e for e, _ in coats], "links": links, "body": body,
            "unfilled": ctx.unfilled, "missing": ctx.missing, "minted": minted}
