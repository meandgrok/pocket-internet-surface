r"""OIX component: sky_wire. Executed into server.py's namespace (see server.py); not imported on its own.

SKYSHARED 20261113: Sky (.sky) is DEVOPS's primary page language; {{tokens}} in .md stay as back support.
The Sky parser is the shared module <mypi root>\libs\sky\sky.py (mypi.yaml root: says where), the same one
mira.ide paints with. DEVOPS plugs in here: every Sky action that DEVOPS fills becomes the {{token}} its own
md_lite / fill_slots already know (shared libs\sky\sky_legacy.py holds the map), so a .sky page wears every DEVOPS
feature (doors, crumbs, lookups, crates, cites, lib: fields) with no second implementation.

Lookup order for one page name x (20261113): x.sky, then x.rosedoc (its file.sky, else file.md), then
x.md, then x.chip. Shells: _shell.sky, _shell.md, _index.md. Landing paper: index.sky, index.md. Folder letter:
README.sky, README.md. Pages that only have .md / rosedoc file.md render exactly as before (byte for byte).

A .sky source travels through the old pipeline with SKY_MARK in front of its body; md_lite, has_paper_slot,
has_subshell_slot and the editable helpers see the mark and switch to Sky. .md sources never carry it.

mypi.yaml `new_pages: sky` (default) makes the BIOS mint .sky pages, shells and letters; `new_pages: md` mints .md.
"""
from __future__ import annotations


SKY_EXT = ".sky"
SKY_SHELL = "_shell.sky"
SKY_PAPER = "index.sky"
SKY_LETTER = "README.sky"
ROSE_SKY = "file.sky"
SKY_MARK = "\x00SKY\x00\n"
PAGE_EXTS = (SKY_EXT, ".md")  # a page file, Sky first
SHELL_NAMES = (SKY_SHELL, INDEX_NAME, INDEX_LEGACY)  # nearest folder shell, in lookup order
PAPER_NAMES = (SKY_PAPER, PAPER_NAME)  # a folder's landing paper, in lookup order
LETTER_NAMES = (SKY_LETTER, "README.md")


# SKYSHARED: the Sky names are reserved / zone leaves exactly like their .md twins (lists, crumbs, BIOS names)
RESERVED_NOTES = set(RESERVED_NOTES) | {SKY_SHELL, SKY_PAPER, SKY_LETTER.lower()}
_ZONE_LEAF = set(_ZONE_LEAF) | {SKY_SHELL, SKY_PAPER}


def _mypi_cfg() -> dict:
    """www_sys/mypi.yaml as flat key: value lines (root:, new_pages:)."""
    here = Path(__file__).resolve().parent
    cfg = next((d / "mypi.yaml" for d in (here, here.parent) if (d / "mypi.yaml").is_file()), None)
    out: dict = {}
    if cfg is None:
        return out
    try:
        for line in cfg.read_text(encoding="utf-8").splitlines():
            if ":" in line and not line.lstrip().startswith("#"):
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip().strip("'\"")
    except OSError:
        pass
    return out


def new_pages_kind() -> str:
    """'sky' (default) or 'md': what the BIOS mints. Read fresh so a mypi.yaml edit needs no restart."""
    return "md" if str(_mypi_cfg().get("new_pages") or "sky").strip().lower() in ("md", "markdown") else "sky"


def _load_sky_lib():
    root = _mypi_cfg().get("root") or ""
    lib = Path(root) / "libs" / "sky" if root else None
    if lib is not None and not lib.is_absolute():  # standalone: relative to www_sys
        lib = (SYS / lib).resolve()  # SYS is www_sys (components run inside server.py)
    if lib is None or not (lib / "sky.py").is_file():
        return None, None
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    try:
        import sky as _m
        import sky_legacy as _l
    except Exception:
        return None, None
    return _m, _l


_skylang, _skylegacy = _load_sky_lib()


def is_sky_path(p) -> bool:
    try:
        return Path(p).suffix.lower() == SKY_EXT
    except TypeError:
        return False


def is_sky_src(src) -> bool:
    return isinstance(src, str) and src.startswith(SKY_MARK)


def sky_unmark(src: str) -> str:
    return src[len(SKY_MARK):] if is_sky_src(src) else src


def read_page_fm(p: Path) -> tuple[dict, str]:
    """parse_fm of a page file; a .sky body comes back marked so the old pipeline knows it is Sky."""
    meta, body = parse_fm(p.read_text(encoding="utf-8", errors="replace"))
    return (meta, SKY_MARK + body) if is_sky_path(p) else (meta, body)


def first_file(folder: Path, names) -> Path | None:
    for n in names:
        p = folder / n
        if p.is_file():
            return p
    return None


def rosedoc_paper(folder: Path) -> Path:
    """A rosedoc package's page: file.sky when it has one, else file.md (the old name, also the one to mint)."""
    sky_p = folder / ROSE_SKY
    return sky_p if sky_p.is_file() else folder / _rd.PAGE


def page_twin(target):
    """x.md asked for and x.sky beside it: the .sky wins (its new primary). Else target unchanged."""
    if target is None:
        return None
    try:
        if target.suffix.lower() == ".md" and target.is_file():
            twin = target.with_suffix(SKY_EXT)
            if twin.is_file():
                return twin
    except OSError:
        pass
    return target


def is_sky_twin(p: Path, here: Path) -> bool:
    """True when p is the .md that the .sky page `here` stands in for (x.md beside x.sky, file.md beside file.sky)."""
    try:
        if p.suffix.lower() != ".md" or here.suffix.lower() != SKY_EXT:
            return False
        tw = p.parent / ROSE_SKY if p.name.lower() == _rd.PAGE else p.with_suffix(SKY_EXT)
        return tw.resolve() == here.resolve()
    except OSError:
        return False


def lookup_rel(rel: str):
    """(path, rel) for a page name without its extension: x.sky, x.rosedoc, x.md, x.chip. None if none."""
    for ext in (SKY_EXT, _rd.SUFFIX, ".md", ".chip"):
        alt = safe_rel(rel + ext)
        if alt is None or not alt.exists():
            continue
        if ext == _rd.SUFFIX and not _rd.is_rosedoc(alt):
            continue
        return alt, rel + ext
    return None


def sky_ed_pre(src: str) -> str:
    """Sky's <editable> ... </> (own lines) -> the {{editable}} / {{/editable}} markers the desk code reads.
    A <editable> with no close keeps the old whole-paper desk ({{editable}} alone)."""
    if not is_sky_src(src) or "<editable" not in src:
        return src
    lines = src.split("\n")
    for i, ln in enumerate(lines):
        if ln.strip() != "<editable>":
            continue
        depth = 0
        for j in range(i + 1, len(lines)):
            s = lines[j].strip()
            if s == "</>":
                if depth == 0:
                    lines[j] = lines[j].replace("</>", ED_CLOSE)
                    break
                depth -= 1
            elif _skylang is not None and s.startswith("<"):
                t = _skylang.sky_token(s, 0)
                if t and t[0] == "box" and _skylang.sky_match_close(s[t[1]:]) < 0:
                    depth += 1
        lines[i] = lines[i].replace("<editable>", EDIT_TOKEN)
    return "\n".join(lines)


def _line_slot(tok: str) -> bool:
    """The same own-line test DEVOPS's md_lite uses: these stay raw (no <p>) for fill_slots."""
    return bool(
        FACE_CRATE_RE.fullmatch(tok) or LINK_CRATE_RE.fullmatch(tok) or DOORS_SLOT_RE.fullmatch(tok)
        or META_SLOT_RE.fullmatch(tok) or RECENT_SLOT_RE.fullmatch(tok) or TREE_SLOT_RE.fullmatch(tok)
        or tok in ("{{images}}", "{{slides}}", "{{files}}", "{{spines}}", "{{dir}}", "{{list}}", "{{dirtree}}",
                   "{{tree}}", "{{faces}}", "{{cards}}", "{{shelf}}", "{{cover}}", "{{jacket}}", "{{edges}}",
                   "{{headers}}")
    )


if _skylang is not None:

    class DevopsSky(_skylang.Ctx):
        """The shared Sky painter, filled by DEVOPS: actions -> DEVOPS tokens / DEVOPS html."""

        def miss(self, token: str, why: str = "not a DEVOPS token yet") -> str:
            return super().miss(token, why)

        def host_act(self, verb, target, parts, say, raw):
            if verb == "insert" and len(parts) == 1 and parts[0].lower() in ("paper", "subshell"):
                return None  # the shared painter's own holes ({{paper}} / {{subshell}})
            lab = say or ""
            if verb in ("img", "image"):
                name, _opts = _skylang.sky_opts(target)
                return img_tag(name, lab)
            if verb == "outlink":
                return outlink_html(target, lab) or '<span class="pic-miss">[bad link]</span>'
            if verb == "def" and target:
                return def_link_html(target, lab)
            if verb == "rom" and target:
                return rom_launch_html(target, lab)
            if verb in ("link", "crate") and not (verb == "crate" and len(parts) == 2):
                t = (target or "").strip()
                if not t or t.lower().startswith(("javascript:", "data:", "vbscript:")):
                    return '<span class="pic-miss">[bad link]</span>'
                if verb == "crate" or re.fullmatch(r"(?:crate\.)?[A-Fa-f0-9]{16}", t) or GO_PREFIX.match(t) or t.startswith("/"):
                    return print_link_token(verb, t, lab)  # {{link:}} / {{crate:}}
                if "/" in t or "." in t.rsplit("/", 1)[-1] or "://" in t or t.lower().startswith("mailto:"):
                    return print_md_link(lab, t, self.folder)  # [t](dest)
                return (f'<a class="wiki" href="{html.escape(wiki_href(t), True)}">'  # [[name|t]]
                        f"{html.escape(lab or t)}</a>")
            tok = _skylegacy.legacy_token(verb, target, parts, say)
            return tok  # {{field}} / {{slot}} / {{lib:x}} for fill_slots; None -> a dashed chip

        def host_line(self, verb, target, parts, say, raw):
            if verb == "insert" and len(parts) == 1 and parts[0].lower() in ("paper", "subshell"):
                return None
            tok = _skylegacy.legacy_token(verb, target, parts, say)
            return tok if tok and _line_slot(tok) else None

        def tag_html(self, m):
            return tag_chip(m.group(1))

        def dict_html(self, m):
            return def_link_html(m.group(1), m.group(1), "$")

        def crate_cite_html(self, m):
            return crate_cite_chip(m.group(1))

        def cb_cite_html(self, m):
            return cb_cite_chip(m.group(1))


def sky_md_lite(src: str, base: Path | None = None) -> str:
    """md_lite for a Sky body (mark already removed): shared painter + DEVOPS hooks. Fields and slots come
    back as {{tokens}} for fill_slots, exactly like an .md body's."""
    if _skylang is None:
        return ('<p class="pic-miss">[Sky page: the shared Sky module was not found at '
                + html.escape(str(Path(_mypi_cfg().get("root") or "?") / "libs" / "sky")) + "]</p>")
    try:
        root = active_vault()
    except Exception:
        root = base or Path(".")
    ctx = DevopsSky(root, 0)
    if base is not None:
        ctx.folder = base
    return ctx.md_lite(src, sky=True)
