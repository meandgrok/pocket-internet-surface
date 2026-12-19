"""OIX component: lookups. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def is_codes_host(host: Host | None = None) -> bool:
    """True for the compost codes bank (go.codes / go.code.glass)."""
    spec = host if host is not None else _CURRENT_HOST.get()
    if spec is None or not spec.name:
        return False
    name = str(spec.name or "").strip().lower()
    if name == EVENT_HOST_SLUG or name == PEOPLE_HOST_SLUG:
        return False
    if name in CODES_HOST_SLUGS:
        return True
    env = str(spec.environment or "").strip().lower()
    if env == "codes":
        return True
    shell = shell_path(spec.root)
    if shell.is_file():
        meta = read_md_meta(shell)
        if str(meta.get("environment") or "").strip().lower() == "codes":
            return True
    return False


def codes_host() -> Host | None:
    found = discover_hosts()
    for slug in CODES_HOST_ORDER:
        host = found.get(slug)
        if host is not None:
            return host
    for host in found.values():
        if (host.kind or "go") == "roam":
            continue
        if is_codes_host(host):
            return host
    return None


def on_codes_host() -> bool:
    return is_codes_host(_CURRENT_HOST.get())


def crate_href(crate: str) -> str:
    c = norm_crate(crate)
    # GO_LOOKUP: crate doors open the built-in go.lookup.crate page
    return lookup_crate_href(c) if c else "/"


def cb_value_code(label: str, value: str) -> str:
    """CABINET_CITES 20261011: a meta value that names a codebay box, else "".

    ^XX-... (or ^XX) always counts. Without a caret, only in a field whose label says
    cite / code / bank / mirror: an UPPERCASE bank (JB) or a BANK-chain (JB-1, EN-MIS.ELD).
    """
    v = str(value or "").strip()
    if not v or len(v) > 160:
        return ""
    if v.startswith("^"):
        if CB_CITE_RE.fullmatch(v) or re.fullmatch(r"\^[A-Za-z]{1,12}", v):
            return cb_norm(v[1:])
        return ""
    if not re.search(r"cite|code|bank|mirror", str(label or "").lower()):
        return ""
    if re.fullmatch(r"[A-Z]{1,12}", v):
        return v
    if re.fullmatch(r"[A-Za-z]{1,12}-[A-Za-z0-9_](?:[A-Za-z0-9_.*-]*[A-Za-z0-9_*])?", v):
        return cb_norm(v)
    return ""


def cb_box_href(code: str) -> str:
    """The box if it is on disk, else its start-it door (the click mints)."""
    return cb_href(code) if cb_box_exists(code) else cb_touch_href(code)


def force_crate_line(text: str, crate: str) -> str:
    """Keep the live crate. Never overwrite with a different one."""
    crate = (crate or "").strip()
    if not crate:
        return text
    raw = note_text(text)
    if not raw.startswith("---\n"):
        return "---\ncrate: " + crate + "\n---\n\n" + raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return text
    head = raw[4:end]
    rest = raw[end + 5 :]
    lines = head.split("\n")
    found = False
    new_lines: list[str] = []
    for line in lines:
        if line.startswith("crate:"):
            found = True
            new_lines.append("crate: " + crate)
        else:
            new_lines.append(line)
    if not found:
        new_lines.insert(0, "crate: " + crate)
    return "---\n" + "\n".join(new_lines) + "\n---\n" + rest


def read_canvas_crate(path: Path) -> str:
    """Crate stamped into canvas JSON metadata.crate (nodes/edges untouched)."""
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return ""
    if not isinstance(data, dict):
        return ""
    meta = data.get("metadata")
    if isinstance(meta, dict):
        return str(meta.get("crate") or "").strip()
    # tolerate a bare top-level crate if an older stamp used it
    return str(data.get("crate") or "").strip()


def apply_canvas_crate(path: Path, crate: str) -> bool:
    """Write metadata.crate into a .canvas file. Never overwrite a live one.
    Keeps nodes/edges; uses tab indent to match typical Obsidian canvas files.
    """
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    meta = data.get("metadata")
    if not isinstance(meta, dict):
        meta = {}
    have = str(meta.get("crate") or data.get("crate") or "").strip()
    if have:
        return False
    meta = dict(meta)
    meta["crate"] = crate
    data["metadata"] = meta
    # drop legacy top-level crate if we are standardizing on metadata
    data.pop("crate", None)
    try:
        dumped = json.dumps(data, ensure_ascii=False, indent="\t") + "\n"
        path.write_text(dumped, encoding="utf-8")
    except OSError:
        return False
    return True


def chip_peek(path: Path) -> dict[str, str]:
    """Tiny indent peek: chip.uid, chip.name, top-level crate. Not a Sophia parser."""
    out = {"uid": "", "name": "", "crate": ""}
    if not path or path.suffix.lower() != ".chip":
        return out
    try:
        raw = note_text(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        out["uid"] = chip_uid_from_name(path.name)
        return out
    meta, _body = parse_fm(raw)
    out["crate"] = str(meta.get("crate") or "").strip()
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        head = raw[4:end] if end >= 0 else raw[4:]
        in_chip = False
        chip_indent = 0
        for line in head.split("\n"):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            indent = len(line) - len(line.lstrip(" "))
            stripped = line.strip()
            if indent == 0 and stripped.lower().startswith("chip:"):
                in_chip = True
                chip_indent = 0
                continue
            if in_chip:
                if indent <= chip_indent:
                    in_chip = False
                elif ":" in stripped:
                    k, v = stripped.split(":", 1)
                    k = k.strip().lower()
                    v = v.strip().strip('"').strip("'")
                    if k == "uid":
                        uid = norm_chip_uid(v)
                        if uid:
                            out["uid"] = uid
                    elif k in ("name", "title") and v and not out["name"]:
                        out["name"] = v
    if not out["uid"]:
        out["uid"] = chip_uid_from_name(path.name)
    return out


def chip_crates_path(path: Path | None = None) -> Path:
    return LIBRARIAN / chip_host_slug(path) / "_chip_crates.yaml"


def _chip_crates_load(path: Path | None = None) -> dict[str, str]:
    p = chip_crates_path(path)
    if not p.is_file():
        return {}
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return {}
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        uid = norm_chip_uid(k)
        crate = norm_crate(v)
        if uid and crate:
            out[uid] = crate
    return out


def _chip_crates_save(data: dict[str, str], path: Path | None = None) -> None:
    dest = chip_crates_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Go crate ledger for guest .chip files. Keyed by chip.uid.", ""]
    for k in sorted(data):
        crate = data.get(k) or ""
        if k and crate:
            lines.append(f"{k}: {crate}")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def chip_crate_get(uid: str, path: Path | None = None) -> str:
    uid = norm_chip_uid(uid)
    if not uid:
        return ""
    with LBR_LOCK:
        return _chip_crates_load(path).get(uid, "")


def chip_crate_set(uid: str, crate: str, path: Path | None = None) -> None:
    uid = norm_chip_uid(uid)
    crate = norm_crate(crate)
    if not uid or not crate:
        return
    with LBR_LOCK:
        data = _chip_crates_load(path)
        data[uid] = crate
        _chip_crates_save(data, path)


def _ensure_chip_crate(path: Path) -> str:
    """Sidecar uid first. Never remint. Courtesy crate: sticker may be restamped."""
    peek = chip_peek(path)
    uid = peek.get("uid") or ""
    if not uid:
        return ""
    on_file = norm_crate(peek.get("crate") or "")
    data = _chip_crates_load(path)
    have = norm_crate(data.get(uid) or "")
    if have:
        if not on_file:
            _chip_sticker(path, have)
        return have
    if on_file:
        data[uid] = on_file
        _chip_crates_save(data, path)
        return on_file
    crate = mint_crate_id()
    data[uid] = crate
    _chip_crates_save(data, path)
    _chip_sticker(path, crate)
    return crate


def file_crate(path: Path) -> str:
    if not path.is_file():
        return ""
    if path.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(path.parent):  # ROSEDOC_WIRE
        return rosedoc_crate(path.parent)
    suf = path.suffix.lower()
    if suf == ".chip":
        peek = chip_peek(path)
        uid = peek.get("uid") or ""
        if uid:
            got = _chip_crates_load(path).get(uid, "")
            if got:
                return got
        return str(peek.get("crate") or "").strip()
    if suf == ".md":
        return str(read_md_meta(path).get("crate") or "").strip()
    if suf == ".canvas":
        return read_canvas_crate(path)
    return ""


def page_crate(target: Path) -> str:
    """Room crate. Shell first. README hangs here."""
    if _rd.is_rosedoc(target):  # ROSEDOC_WIRE: the package is its page
        target = target / _rd.PAGE
    if target.is_dir():
        start = lobby_start(target)
        if start is not None:
            return file_crate(start)
        for name in (INDEX_NAME, INDEX_LEGACY, PAPER_NAME):
            c = file_crate(target / name)
            if c:
                return c
        return ""
    return file_crate(target)


def lore_edge_crates(meta: dict) -> list[str]:
    """Crates this card touches. Born-on first, then edges."""
    out: list[str] = []
    seen: set[str] = set()

    def add(raw: object) -> None:
        c = norm_crate(str(raw or ""))
        if c and c not in seen:
            out.append(c)
            seen.add(c)

    add(meta.get("source_crate"))
    for x in lore_edges_field(meta):
        add(x)
    return out


def lore_reverse_edge_crates(card_crate: str) -> list[str]:
    """Other lore crates that already list this crate (cabinet attach is one-way onto them)."""
    want = norm_crate(card_crate)
    if not want:
        return []
    out: list[str] = []
    seen: set[str] = {want}
    for _mouth, spec in CATALOG.items():
        inbox = spec.get("inbox")
        if inbox is None or not Path(inbox).is_dir():
            continue
        try:
            kids = list(Path(inbox).glob("*.md"))
        except OSError:
            continue
        for p in kids:
            if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                continue
            rec = _lore_edge_rec(p)
            if rec is None:
                continue
            other, edges = rec
            if not other or other in seen:
                continue
            if want in edges:
                out.append(other)
                seen.add(other)
    return out


# MDT_FOUND 20261015: MEM DECK TECH (edde.mdt) keeps its cards as .md files in its own
# library (MEM-DECK-TECH/cards, or the folder its desk/library.json points at). A card's
# "Found in these rooms" list is its frontmatter `found: [crate.X, ...]`. Read it here so
# the room crate shows the card as attached. Read-only: MDT's card file is the one store.
MDT_HOME = Path(os.environ.get("MEM_DECK_TECH_HOME") or (ROOT.parent / "mem-deck-bench"))
MDT_HREF = "http://127.0.0.1:43341/"


def mdt_library() -> Path:
    env = os.environ.get("MEM_LIBRARY", "").strip()
    if env:
        return Path(env)
    try:
        import json as _json
        raw = str((_json.loads((MDT_HOME / "desk" / "library.json").read_text(encoding="utf-8")) or {}).get("library") or "").strip()
    except (OSError, ValueError):
        raw = ""
    return Path(raw) if raw else MDT_HOME / "cards"


def mdt_cards_for(crate: str) -> list[dict]:
    """MDT cards whose found: list names this crate."""
    crate = norm_crate(crate)
    lib = mdt_library()
    if not crate or not lib.is_dir():
        return []
    out: list[dict] = []
    for p in sorted(lib.rglob("*.md"), key=lambda x: x.name.lower()):
        if any(part.startswith(".") for part in p.relative_to(lib).parts):
            continue
        meta = read_md_meta(p)
        raw = meta.get("found")
        items = raw if isinstance(raw, list) else parse_flow_list(str(raw or ""))
        if crate not in {norm_crate(str(x or "")) for x in items}:
            continue
        out.append(
            {
                "title": str(meta.get("title") or p.stem).strip() or p.stem,
                "class": str(meta.get("class") or "").strip(),
                "house": str(meta.get("house") or "").strip(),
                "file": p.name,
                "href": MDT_HREF + ("#" + norm_crate(str(meta.get("crate") or "")) if norm_crate(str(meta.get("crate") or "")) else ""),
                "crate": norm_crate(str(meta.get("crate") or "")),
                "line": str(meta.get("line") or "").strip(),
                "mouth": "mem deck",
                "born": False,
                "found": True,
            }
        )
    return out


def door_for_crate(crate: str) -> dict | None:
    """Title + go.* door for a page crate. None if the crate is not on a note."""
    crate = norm_crate(crate)
    if not crate:
        return None
    door = door_for_path(find_file_by_crate(crate))
    if door is None:
        return None
    door["crate"] = crate
    return door


def apply_lore_source_crate_fm(text: str, source_crate: str | None) -> str:
    """Set or remove source_crate in frontmatter. None/"" removes the key."""
    raw = note_text(text)
    want = norm_crate(str(source_crate or ""))
    if not raw.startswith("---\n"):
        if not want:
            return raw
        return "---\nsource_crate: " + yaml_scalar(want) + "\n---\n\n" + raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return raw
    head = raw[4:end]
    rest = raw[end + 5 :]
    lines = head.split("\n")
    new_lines: list[str] = []
    found = False
    for row in lines:
        if row.startswith("source_crate:"):
            found = True
            if want:
                new_lines.append("source_crate: " + yaml_scalar(want))
        else:
            new_lines.append(row)
    if want and not found:
        new_lines.insert(0, "source_crate: " + yaml_scalar(want))
    return "---\n" + "\n".join(new_lines) + "\n---\n" + rest


def is_event_cite(raw: str) -> bool:
    return bool(event_code_norm(raw))


def era_path_for_crate(crate: str) -> Path | None:
    want = norm_crate(crate)
    if not want:
        return None
    for p in iter_era_notes():
        if norm_crate(str(read_md_meta(p).get("crate") or "")) == want:
            return p
    return None


def eras_for_crate(crate: str) -> list[dict]:
    """Eras this page has been tagged onto, with this sit's when/note."""
    want = norm_crate(crate)
    if not want:
        return []
    by_era: dict[str, dict] = {}
    for row in era_sits_load():
        if norm_crate(str(row.get("crate") or "")) != want:
            continue
        era = norm_crate(str(row.get("era") or ""))
        dest = era_path_for_crate(era)
        rec = era_record(dest) if dest is not None else None
        if rec is None:
            continue
        view = era_sit_view(row) or {}
        item = dict(rec)
        item["sit_id"] = view.get("id") or ""
        item["sit_at"] = view.get("at") or 0
        item["when"] = view.get("when") or rec.get("when") or ""
        item["body"] = view.get("note") or rec.get("body") or ""
        item["snippet"] = (view.get("note") or rec.get("snippet") or "")[:180]
        by_era[era] = item
    hits = list(by_era.values())
    hits.sort(key=lambda h: int(h.get("sit_at") or h.get("at") or 0), reverse=True)
    return hits[:80]


def mint_crate_id() -> str:
    crate_index_bump()  # CARDS_PHASE2_PERF
    return "crate." + os.urandom(8).hex().upper()


def crate_file_for(target: Path) -> Path | None:
    if _rd.is_rosedoc(target):  # ROSEDOC_WIRE: the package is its page
        target = target / _rd.PAGE
    if target.is_file() and target.suffix.lower() in {".md", ".canvas", ".chip"}:
        return target
    if target.is_dir():
        start = lobby_start(target)
        if start is not None:
            return start
        for name in (PAPER_NAME, INDEX_NAME, INDEX_LEGACY):
            p = target / name
            if p.is_file():
                return p
    return None


def ensure_crate(path: Path) -> str:
    """Stamp crate onto this vault page the first time Go opens it. Never overwrite.
    .md -> YAML frontmatter crate:; .canvas -> JSON metadata.crate.
    .chip -> per-host sidecar keyed by chip.uid; courtesy crate: sticker only.
    """
    if not path.is_file():
        return ""
    suf = path.suffix.lower()
    if suf not in {".md", ".canvas", ".chip"}:
        return ""
    if not _in_active_vault(path):
        return ""
    if path.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(path.parent):  # ROSEDOC_WIRE
        return rosedoc_ensure_crate(path.parent)
    if suf == ".chip":
        with LBR_LOCK:
            return _ensure_chip_crate(path)
    have = file_crate(path)
    if have:
        return have
    with LBR_LOCK:
        have = file_crate(path)
        if have:
            return have
        crate = mint_crate_id()
        if suf == ".canvas":
            if not apply_canvas_crate(path, crate):
                # race: someone else stamped, or write failed
                return file_crate(path) or ""
            return crate
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return ""
        have = str(parse_fm(text)[0].get("crate") or "").strip()
        if have:
            return have
        new_text, changed = apply_crate_fm(text, crate)
        if not changed:
            return str(parse_fm(new_text)[0].get("crate") or "").strip() or crate
        try:
            path.write_text(new_text, encoding="utf-8")
        except OSError:
            return ""
        return crate


def apply_crate_fm(text: str, crate: str) -> tuple[str, bool]:
    """Stamp crate into frontmatter. Never overwrite a live one."""
    raw = note_text(text)
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        if end >= 0:
            head = raw[4:end]
            rest = raw[end + 5 :]
            lines = head.split("\n")
            found = False
            new_lines: list[str] = []
            for line in lines:
                if line.startswith("crate:"):
                    found = True
                    cur = line.split(":", 1)[1].strip().strip('"').strip("'")
                    if cur:
                        return text, False
                    new_lines.append("crate: " + crate)
                else:
                    new_lines.append(line)
            if not found:
                new_lines.insert(0, "crate: " + crate)
            return "---\n" + "\n".join(new_lines) + "\n---\n" + rest, True
    return "---\ncrate: " + crate + "\n---\n\n" + raw, True


def crate_issue(pocket_raw: str) -> tuple[int, dict | None, str]:
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _crate_issue(pocket_raw)


def _crate_issue(pocket_raw: str) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = crate_file_for(target)
    if dest is None:
        return 400, None, "no page to stamp"
    before = file_crate(dest)
    crate = ensure_crate(dest)
    if not crate:
        return 500, None, "could not stamp page"
    return 200, {
        "crate": crate,
        "pocket": pocket_key(target),
        "minted": not bool(before),
    }, ""


def _crate_header_href(meta: dict, key: str) -> str:
    want = str(key or "").strip().lower() + "_href"
    for k, raw in (meta or {}).items():
        if str(k).strip().lower() == want:
            return str(raw or "").strip()
    return ""


def _crate_header_val(meta: dict, key: str, raw: object) -> str:
    low = str(key or "").strip().lower()
    if low == "edges":
        items = raw if isinstance(raw, list) else parse_flow_list(str(raw or ""))
        crates = []
        seen: set[str] = set()
        for x in items:
            c = norm_crate(str(x))
            if c and c not in seen:
                crates.append(c)
                seen.add(c)
        if not crates:
            return ""
        bits = [
            f'<a class="tagbay-val" href="{html.escape(crate_href(c), True)}">'
            f"{html.escape(c)}</a>"
            for c in crates
        ]
        return '<span class="tagbay-vals">' + "".join(bits) + "</span>"
    if low in ("crate", "source_crate"):
        c = norm_crate(str(raw or ""))
        if not c:
            return ""
        return (
            '<span class="tagbay-vals">'
            f'<a class="tagbay-val" href="{html.escape(crate_href(c), True)}">'
            f"{html.escape(c)}</a></span>"
        )
    if low in ("tags", "tag"):
        chips = "".join(tag_chip(t) for t in split_tags(str(raw or "")))
        return ('<span class="tagbay-vals">' + chips + "</span>") if chips else ""
    text = str(raw or "").strip().strip('"').strip("'")
    if not text:
        return ""
    as_crate = norm_crate(text)
    if as_crate:
        return (
            '<span class="tagbay-vals">'
            f'<a class="tagbay-val" href="{html.escape(crate_href(as_crate), True)}">'
            f"{html.escape(as_crate)}</a></span>"
        )
    painted = fm_inline(text)
    href = _crate_header_href(meta, key)
    if painted and href.startswith("/") and not href.startswith("//"):
        return (
            '<span class="tagbay-vals">'
            f'<a class="tagbay-val" href="{html.escape(href, True)}">{painted}</a>'
            "</span>"
        )
    outside = outlink_html(href, text) if painted and href else ""
    if outside:
        return '<span class="tagbay-vals">' + outside + "</span>"
    return '<span class="tagbay-vals">' + painted + "</span>"


def _crate_header_items(meta: dict | None) -> str:
    """The paper's YAML â€” the hidden cabinet. Crate ids and tags stay doors."""
    meta = meta or {}
    rows: list[str] = []
    seen: set[str] = set()

    def emit(key: object, raw: object) -> None:
        name = str(key or "").strip()
        low = name.lower()
        if not name or low in seen or low.endswith("_href"):
            return
        seen.add(low)
        val = _crate_header_val(meta, name, raw)
        if not val:
            return
        rows.append(
            '<li class="tagbay-hit">'
            '<div class="tagbay-hit-main">'
            f'<span class="crate-mark">{html.escape(name)}</span>'
            f"{val}"
            "</div></li>"
        )

    for key in CARD_META_ORDER:
        emit(key, meta.get(key))
    for key, raw in meta.items():
        emit(key, raw)
    return "".join(rows)


def faces_of_crate(crate: str) -> list[dict]:
    """Pages that print this crate with {{face:}} / {{card:}}. Cross-host."""
    crate = norm_crate(crate)
    if not crate:
        return []
    out: list[dict] = []
    seen: set[str] = set()
    cidx = _cite_index()  # CITE_CACHE

    def consider(p: Path) -> None:
        facts = _cite_facts(p, _cite_stamp(cidx, p))
        if not facts["ok"]:
            return
        if crate not in facts["faces"]:
            return
        door = door_for_path(p)
        if door is None:
            return
        pocket = str(door.get("pocket") or "")
        if pocket in seen:
            return
        if norm_crate(str(door.get("crate") or "")) == crate:
            return
        seen.add(pocket)
        out.append(door)

    start = HOSTS_ROOT / START_NAME
    if start.is_file():
        consider(start)
    for host in discover_hosts().values():
        if not host.root.is_dir():
            continue
        for p in _cite_walk(cidx, host.root):
            consider(p)
    out.sort(key=lambda d: str(d.get("title") or d.get("pocket") or "").lower())
    return out


def _crate_word_hits(slugs: list[str], role: str = "") -> str:
    items = []
    for slug in slugs:
        slug = tag_slug(slug)
        if not slug:
            continue
        href = tag_href(slug)
        if role and not norm_crate(slug):
            href += "&as=" + quote(role)
        shown = slug
        items.append(
            '<li class="tagbay-hit crate-chip">'
            '<div class="tagbay-hit-main">'
            f"{_tagbay_note(href, shown)}"
            "</div></li>"
        )
    return _tagbay_fold_lis(items)


def _crate_thread_items(threads: list) -> str:
    """Subject word, then a bin per connector with targets as chips."""
    subjects: dict[str, dict[str, list[str]]] = {}
    for t in threads:
        if not isinstance(t, dict):
            continue
        frm = str(t.get("from") or "").strip() or "â€”"
        rel = str(t.get("rel") or "").strip() or "â€”"
        to = str(t.get("to") or "").strip()
        bag = subjects.setdefault(frm, {})
        tos = bag.setdefault(rel, [])
        if to and to not in tos:
            tos.append(to)

    items: list[str] = []
    for frm, bins in sorted(subjects.items(), key=lambda kv: kv[0].lower()):
        bins_html: list[str] = []
        for rel, tos in sorted(bins.items(), key=lambda kv: kv[0].lower()):
            chips = "".join(
                f'<li class="charlie-bin-word">{_charlie_word_link(w)}</li>'
                for w in tos
            )
            if not chips:
                continue
            bins_html.append(
                '<div class="charlie-bin">'
                f'<h3 class="charlie-bin-rel">{_charlie_word_link(rel, "cork-rel")}</h3>'
                f'<ul class="charlie-bin-words">{chips}</ul>'
                "</div>"
            )
        if not bins_html:
            continue
        items.append(
            '<li class="tagbay-hit tagbay-thread-subject">'
            '<div class="tagbay-hit-main">'
            f'<span class="tagbay-chain-subject">{_charlie_word_link(frm)}</span>'
            "</div>"
            f'<div class="charlie-bins">{"".join(bins_html)}</div>'
            "</li>"
        )
    return _tagbay_fold_lis(items)


def _crate_maker_kind(house: str) -> str:
    maker = terminal_shown(lore_maker_shown(house))
    return (maker + " quest card") if maker else "Quest Card"


def _crate_lore_hit(
    *,
    href: str,
    klass: str,
    title: str,
    house: str,
    crate_id: str,
    pocket: str = "",
    li_class: str = "",
) -> str:
    name = title or klass or "lore"
    house_shown = terminal_shown(lore_maker_shown(house))
    deck = (klass or "").strip()
    if deck and name.lower() == deck.lower():
        deck = ""
    note = (
        _tagbay_note(href, name)
        if href
        else f'<span class="tagbay-note">{html.escape(name)}</span>'
    )
    house_bit = (
        f'<span class="crate-house">{html.escape(house_shown)}</span>'
        if house_shown
        else ""
    )
    deck_bit = (
        f'<span class="crate-deck">{html.escape(deck)}</span>' if deck else ""
    )
    extra_cls = (" " + li_class.strip()) if li_class else ""
    return (
        f'<li class="tagbay-hit is-lore{extra_cls}">'
        '<div class="tagbay-hit-main">'
        f"{house_bit}"
        '<span class="crate-kind">quest card</span>'
        f"{deck_bit}"
        f"{note}"
        "</div>"
        f"{_tagbay_meta(pocket, crate_id)}"
        "</li>"
    )


def _crate_lore_items(cards: list[dict]) -> str:
    items = []
    for card in cards:
        items.append(
            _crate_lore_hit(
                href=str(card.get("href") or ""),
                klass=str(card.get("class") or "").strip(),
                title=str(card.get("title") or card.get("file") or "").strip(),
                house=str(card.get("house") or card.get("mouth") or "").strip(),
                crate_id=str(card.get("crate") or "").strip(),
            )
        )
    return "".join(items)


def _crate_field_items(mouth: str, fields: list) -> str:
    items = []
    for f in fields:
        if not isinstance(f, dict):
            continue
        label = str(f.get("label") or "").strip()
        if not label:
            continue
        vals = chip_values(f)
        extra = _catalog_vals(mouth, label, vals)
        href = catalog_field_href(mouth, label)
        items.append(
            '<li class="tagbay-hit">'
            '<div class="tagbay-hit-main">'
            f'<a class="tagbay-field" href="{html.escape(href, True)}">'
            f"{html.escape(label)}</a>"
            f"{extra}"
            "</div></li>"
        )
    return "".join(items)


def _crate_stamp_items(stamps: list) -> str:
    items = []
    for s in stamps:
        if not isinstance(s, dict):
            continue
        title = str(s.get("title") or "").strip()
        when = str(s.get("when") or "").strip()
        title_href = str(s.get("title_href") or tps_href("title", title))
        when_href = str(s.get("when_href") or s.get("unix_href") or "")
        when_bit = (
            f'<a class="tps-hit-when" href="{html.escape(when_href, True)}">'
            f"{html.escape(when)}</a>"
            if when_href and when
            else (f'<span class="tps-hit-when">{html.escape(when)}</span>' if when else "")
        )
        items.append(
            '<li class="tagbay-hit">'
            '<div class="tagbay-hit-main">'
            f'<a class="tps-kind" href="{html.escape(title_href, True)}">'
            f"{html.escape(title)}</a>"
            f"{when_bit}"
            "</div></li>"
        )
    return "".join(items)


def _crate_touch_items(crates: list[str], born: str = "") -> str:
    items = []
    for c in crates:
        c = norm_crate(c)
        if not c:
            continue
        door = door_for_crate(c)
        if door is None:
            items.append(
                '<li class="tagbay-hit">'
                '<div class="tagbay-hit-main">'
                f"<code>{html.escape(c)}</code>"
                "</div></li>"
            )
            continue
        facts = lore_facts_for_path(door.get("path"))
        if facts:
            items.append(
                _crate_lore_hit(
                    href=str(door.get("href") or ""),
                    klass=str(facts.get("class") or ""),
                    title=str(facts.get("title") or ""),
                    house=str(facts.get("house") or ""),
                    crate_id=c,
                    pocket=str(door.get("pocket") or ""),
                )
            )
            continue
        items.append(
            '<li class="tagbay-hit">'
            '<div class="tagbay-hit-main">'
            f'{_tagbay_note(str(door.get("href") or "/"), str(door.get("title") or c))}'
            "</div>"
            f"{_tagbay_meta(str(door.get('pocket') or ''), c)}"
            "</li>"
        )
    return "".join(items)


def _crate_report_body(crate: str) -> str:
    spec = CRATE_BAY
    crate = norm_crate(crate)
    if not crate:
        return (
            f'<article class="tagbay {spec["cls"]}">'
            f'<p class="tagbay-void">no crate.</p></article>'
        )
    door = door_for_crate(crate)
    pocket = str((door or {}).get("pocket") or "")
    title = str((door or {}).get("title") or crate)
    href = str((door or {}).get("href") or "")
    path = (door or {}).get("path")
    env = ""
    page_meta: dict = {}
    lore_self: dict | None = None
    fields_lib: list = []
    fields_detective: list = []
    stamps: list = []
    pins: list[str] = []
    threads: list = []
    hashes: list[str] = []
    others: list[Path] = []
    linked: list[Path] = []
    touches: list[str] = []
    born = ""

    lore_all: list[dict] = []
    for mouth in ("librarian", "detective", "charlie", "developer"):
        for card in lore_cards_for(mouth, crate):
            item = dict(card)
            item["mouth"] = mouth
            lore_all.append(item)
    lore_all.extend(mdt_cards_for(crate))  # MDT_FOUND

    faces = faces_of_crate(crate)

    if door is not None and path is not None:
        with using_pocket(pocket):
            target = path if isinstance(path, Path) else resolve_vault_page(pocket)
            if target is not None:
                env = tps_page_env(target)
                page_meta = read_md_meta(target) if target.is_file() else {}
                if is_lore_card(page_meta):
                    lore_self = lore_facts(page_meta, target)
                meta = page_meta
                touches = lore_edge_crates(meta)
                born = norm_crate(str(meta.get("source_crate") or ""))
                touches = [c for c in touches if c != crate]
                with LBR_LOCK:
                    lib_dest = shelf_file("librarian", target)
                    det_dest = shelf_file("detective", target)
                    tps_dest = shelf_file("tps", target)
                    cha_dest = shelf_file("charlie", target)
                    crate_on = bag_crate(shelf_anchor("librarian", target)) or crate
                    if lib_dest is not None:
                        fields_lib = catalog_payload(
                            "librarian", lib_dest, pocket, crate_on
                        ).get("fields") or []
                    if det_dest is not None:
                        fields_detective = catalog_payload(
                            "detective", det_dest, pocket, crate_on
                        ).get("fields") or []
                    if tps_dest is not None:
                        stamps = tps_payload(tps_dest, pocket, crate_on).get("stamps") or []
                    if cha_dest is not None:
                        blot = blot_read(cha_dest, pocket, "CHARLIE")
                        charlie_normalize(blot)
                        pins = [
                            str(t.get("id") or "")
                            for t in (blot.get("thoughts") or [])
                            if str(t.get("id") or "")
                        ]
                        threads = list(blot.get("threads") or [])
                hashes = hashes_on_pocket(pocket)
                stem = page_name(target) if target.is_file() else ""  # ROSEDOC parity
                if stem:
                    others, linked = uses_of(stem, target)

    def path_hits(paths: list[Path]) -> list[dict]:
        bags = []
        seen: set[str] = set()
        for p in paths:
            d = door_for_path(p)
            if d is None:
                continue
            pk = str(d.get("pocket") or "")
            if not pk or pk == pocket or pk in seen:
                continue
            seen.add(pk)
            bags.append(d)
        return bags

    also = path_hits(others)
    uses = path_hits(linked)

    chests: list[tuple[str, str, int, str]] = []

    def add_chest(label: str, inner: str, n: int, layout: str = "") -> None:
        if n and inner:
            chests.append((label, inner, n, layout))

    headers = _crate_header_items(page_meta)
    add_chest("headers", headers, headers.count("<li "))
    add_chest("librarian", _crate_field_items("librarian", fields_lib), len(fields_lib))
    add_chest("detective", _crate_field_items("detective", fields_detective), len(fields_detective))
    add_chest("tps", _crate_stamp_items(stamps), len(stamps))
    add_chest("noted on", _crate_lore_items(lore_all), len(lore_all), "is-tiles")
    add_chest("touches", _crate_touch_items(touches, born), len(touches), "is-tiles")
    add_chest("as pin", _crate_word_hits(pins, "tag"), len(pins), "is-chips")
    add_chest("as thread", _crate_thread_items(threads), len(threads))
    add_chest("as hash", _crate_word_hits(hashes, "hash"), len(hashes), "is-chips")
    add_chest("uses", _tagbay_page_hits(uses), len(uses))
    add_chest("also this name", _tagbay_page_hits(also), len(also))
    add_chest("as face", _tagbay_page_hits(faces), len(faces))

    if not chests:
        inner = f'<p class="tagbay-void">{html.escape(spec["empty"])}</p>'
    else:
        inner = "".join(
            _tagbay_chest(label, html_inner, n, layout=layout)
            for label, html_inner, n, layout in chests
        )

    shown = html.escape(title)
    if lore_self:
        shown = html.escape(str(lore_self.get("title") or title))
    if href:
        shown = (
            f'<a class="tagbay-note" href="{html.escape(href, True)}">'
            f"{shown}</a>"
        )
    who = spec["who"]
    skin_cls = spec["cls"]
    before_name = ""
    if lore_self:
        who = _crate_maker_kind(str(lore_self.get("house") or ""))
        skin_cls += " is-lore"
        deck = str(lore_self.get("class") or "").strip()
        card_name = str(lore_self.get("title") or "").strip()
        if deck and card_name and deck.lower() == card_name.lower():
            deck = ""
        if deck:
            before_name = f'<p class="crate-deck">{html.escape(deck)}</p>'
    sub_bits = [crate]
    if env and env.lower() != "lorecard":
        sub_bits.append(env)
    if pocket:
        sub_bits.append(pocket)
    sub = (
        f'<p class="tagbay-sub">{html.escape(" Â· ".join(sub_bits))}</p>'
        if sub_bits
        else ""
    )
    return (
        f'<article class="tagbay {skin_cls}">'
        '<header class="tagbay-mast">'
        f'<p class="tagbay-sys"><span>{html.escape(spec["brick"])}</span> '
        f"{html.escape(who)}</p>"
        f"{before_name}"
        f"<h1>{shown}<span class=\"tagbay-cursor\" aria-hidden=\"true\"></span></h1>"
        f"{sub}"
        "</header>"
        f"{inner}"
        "</article>"
    )


def crate_report_fragment(qs: dict) -> bytes:
    try:
        return _crate_report_body(crate_id_from_qs(qs)).encode("utf-8")
    except Exception:
        return b'<p class="tagbay-void">could not build this crate report.</p>'


def crate_report_page(qs: dict) -> bytes:
    crate = crate_id_from_qs(qs)
    spec = CRATE_BAY
    door = door_for_crate(crate) if crate else None
    shown = str((door or {}).get("title") or crate or "crate")
    facts = lore_facts_for_path((door or {}).get("path")) if door else None
    if facts:
        shown = str(facts.get("title") or facts.get("class") or shown)
    try:
        body = _crate_report_body(crate)
    except Exception:
        body = '<p class="tagbay-void">could not build this crate report.</p>'
    return sheet_page(
        shown,
        body,
        spec["accent"],
        spec["skin"],
        spec["mark"],
        extra_css=["/tagbay.css"],
        kind="crate",
    )


def crate_mark_html(crate: str) -> str:
    """Title + crate id — link goes to the living page door, not the old /?k= report."""
    c = norm_crate(crate)
    if not c:
        return html.escape(str(crate or ""))
    door = door_for_crate(c)
    href = str((door or {}).get("href") or "").strip() or crate_href(c)
    label = html.escape(str((door or {}).get("title") or c))
    esc_href = html.escape(href, True)
    esc_c = html.escape(c)
    return (
        f'<a class="card-meta-crate-link" href="{esc_href}">{label}</a>'
        f' <a class="card-meta-crate-id" href="{esc_href}"><code>{esc_c}</code></a>'
    )


def page_lore_crates(target: Path) -> list[str]:
    """Crates whose lore belongs on the Cards shelf: this page, then the shell."""
    out: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        c = norm_crate(str(raw or ""))
        if c and c not in seen:
            out.append(c)
            seen.add(c)

    add(bag_crate(target))
    folder = nearest_index_folder(target)
    if folder is not None:
        add(bag_crate(folder))
    return out


def crate_cite_chip(raw: str) -> str:
    """^crate chip → living page door when known; else fall back to /?k= lookup."""
    c = norm_crate(raw)
    if not c:
        return html.escape("^" + str(raw or ""))
    door = door_for_crate(c)
    href = str((door or {}).get("href") or "").strip() or crate_href(c)
    return (
        f'<a class="cite" href="{html.escape(href, True)}" title="{html.escape(c, True)}">'
        f"^{html.escape(c)}</a>"
    )


def chip_codes_wild_match(a: str, b: str) -> bool:
    """Bag+rest match when either cite leaves the trunk open (* / T* / omit)."""
    pa, pb = chip_code_parse(a), chip_code_parse(b)
    if pa is None or pb is None:
        return False
    if pa["group"] != pb["group"] or pa["number"] != pb["number"]:
        return False
    if not (pa.get("trunk_open") or pb.get("trunk_open")):
        return False
    ra, rb = chip_code_wild_rest(pa["segs"]), chip_code_wild_rest(pb["segs"])
    if ra == rb:
        return True
    if not ra or not rb:
        return ra == rb
    sa, sb = ".".join(ra), ".".join(rb)
    return sa == sb or sa.startswith(sb + ".") or sb.startswith(sa + ".")


def codes_host_root() -> Path | None:
    host = codes_host()
    return host.root if host is not None else None


def codes_host_slug() -> str:
    host = codes_host()
    return host.name if host is not None else CODES_HOST_CANON


def people_host() -> Host | None:
    found = discover_hosts()
    host = found.get(PEOPLE_HOST_SLUG)
    if host is not None:
        return host
    for host in found.values():
        env = str(host.environment or "").strip().lower()
        if env == "people":
            return host
    return None


def people_host_slug() -> str:
    host = people_host()
    return host.name if host is not None else PEOPLE_HOST_SLUG


def people_root() -> Path | None:
    host = people_host()
    return host.root if host is not None else None


def on_people_pad(rel: str = "") -> bool:
    host = people_host()
    return host is not None and active_host() == host.name


def people_code_norm(raw: str) -> str:
    s = (raw or "").strip().upper().replace(" ", "").replace("_", "-")
    s = s.lstrip("^")
    if s.endswith(".MD"):
        s = s[:-3]
    s = s.split(".", 1)[0]
    if not s or not PEOPLE_CODE_RE.fullmatch(s):
        return ""
    group = s.split("-", 1)[0]
    if group in PEOPLE_SKIP_GROUPS:
        return ""
    return s


def is_people_cite(raw: str) -> bool:
    return bool(people_code_norm(raw))


def people_note_href(rel: str) -> str:
    slug = people_host_slug()
    path = (rel or "").replace("\\", "/").strip("/")
    if not path:
        return "/?h=" + quote(slug)
    return "/?h=" + quote(slug) + "&p=" + quote(path, safe="/")


def iter_people_notes() -> list[Path]:
    """KVEN slips live flat under oix.lookup.vens. Filename is the people code."""
    root = people_root()
    if root is None or not root.is_dir():
        return []
    hide = {n.lower() for n in RESERVED_NOTES}
    out: list[Path] = []
    try:
        kids = list(root.iterdir())
    except OSError:
        return []
    for p in kids:
        if not p.is_file() or p.suffix.lower() != ".md":
            continue
        if p.name.lower() in hide:
            continue
        if stash_name(p.name):
            continue
        meta = read_md_meta(p)
        kind = str(meta.get("kind") or "").strip().lower()
        code = people_code_norm(str(meta.get("kven") or meta.get("code") or p.stem))
        if not code and kind not in ("kven", "person", "people", "entity"):
            continue
        out.append(p)  # EN_CITES: entity pages (no LLL-DDD code) are on the roll too
    out.sort(key=lambda p: p.name.lower())
    return out


def people_record(path: Path) -> dict | None:
    root = people_root()
    if root is None:
        return None
    try:
        rel = path.relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    meta, body = parse_fm(text)
    title = str(meta.get("title") or "").strip() or path.stem
    code = people_code_norm(str(meta.get("kven") or meta.get("code") or path.stem))
    own = norm_crate(str(meta.get("crate") or ""))
    return {
        "title": title,
        "code": code,
        "href": people_note_href(rel),
        "rel": rel,
        "crate": own,
        "type": str(meta.get("type") or "").strip(),
        "aliases": _meta_str_list(meta.get("aliases")),
        "matches": _meta_str_list(meta.get("matches")),
        "edges": [people_code_norm(x) for x in _meta_str_list(meta.get("edges")) if people_code_norm(x)],
        "note": str(meta.get("note") or "").strip(),
        "body": hunt_thought_body(body or ""),
    }


def people_search_notes(q: str) -> list[dict]:
    needle = (q or "").strip().lower()
    recs = []
    for p in iter_people_notes():
        rec = people_record(p)
        if not rec:
            continue
        if needle:
            blob = " ".join(
                [
                    str(rec.get("title") or ""),
                    str(rec.get("code") or ""),
                    str(rec.get("type") or ""),
                    str(rec.get("note") or ""),
                    str(rec.get("body") or ""),
                    " ".join(rec.get("aliases") or []),
                    " ".join(rec.get("matches") or []),
                ]
            ).lower()
            if needle not in blob:
                continue
        recs.append(rec)
    recs.sort(key=lambda r: str(r.get("title") or "").lower())
    return recs


def people_search_form() -> str:
    q = html.escape(_PEOPLE_Q.get() or "", True)
    slug = html.escape(people_host_slug(), True)
    return (
        '<form class="tag-search people-search" method="get" action="/">'
        + '<input type="hidden" name="h" value="'
        + slug
        + '">'
        + '<input type="search" name="people" value="'
        + q
        + '" placeholder="a person, a kven" '
        + 'autocomplete="off" spellcheck="false">'
        + '<button type="submit">look</button>'
        + "</form>"
    )


def people_card_html(rec: dict) -> str:
    href = html.escape(str(rec.get("href") or "#"), True)
    title = html.escape(str(rec.get("title") or "person"))
    code = str(rec.get("code") or "").strip()
    kind = str(rec.get("type") or "").strip()
    aka = rec.get("aliases") or []
    parts = [
        '<article class="people-card">',
        '<a class="people-card-title" href="',
        href,
        '">',
        title,
        "</a>",
    ]
    if code:
        parts.append('<p class="people-code">' + html.escape(code) + "</p>")
    if kind:
        parts.append('<p class="people-type">' + html.escape(kind) + "</p>")
    if aka:
        parts.append(
            '<p class="people-aka">' + html.escape(", ".join(aka[:6])) + "</p>"
        )
    parts.append("</article>")
    return "".join(parts)


def people_look_block(rel: str = "", meta: dict | None = None) -> str:
    if not on_people_pad(rel):
        return ""
    q = (_PEOPLE_Q.get() or "").strip()
    meta = meta or {}
    here = (rel or "").replace("\\", "/").strip("/")
    here_path: Path | None = None
    root = people_root()
    leaf = here.split("/")[-1] if here else ""
    if root is not None and leaf and leaf.lower() not in {n.lower() for n in RESERVED_NOTES}:
        cand = root / leaf
        if cand.is_file() and cand.suffix.lower() == ".md" and not stash_name(cand.name):
            here_path = cand  # EN_CITES: entity slips are any page in the bank
    if q:
        recs = people_search_notes(q)
        mark = "on the roll"
        if not recs:
            return (
                '<div class="peoplelook taglook-empty">'
                "nobody on this roll matches "
                + html.escape(q)
                + "</div>"
            )
        items = ["<li>" + people_card_html(rec) + "</li>" for rec in recs]
        return (
            '<div class="peoplelook people-roster">'
            '<div class="peoplelook-mark">'
            + html.escape(mark)
            + "</div>"
            "<ul>"
            + "".join(items)
            + "</ul></div>"
        )
    if here_path is not None:
        rec = people_record(here_path) or {}
        code = str(rec.get("code") or "")
        mine = str(rec.get("href") or "")
        edges = en_linked_edges(here_path)  # EN_CITES: yaml edges + ^cites on this slip
        defer = _PEOPLE_DEFER.get()
        cites: list[dict] = []
        if not defer:
            seen_c: set[str] = {mine}
            for h in notes_with_entity(here_path):  # LEGACY_CITES: only ^EN- cites count
                key = str(h.get("href") or "")
                if key in seen_c:
                    continue
                seen_c.add(key)
                cites.append(h)
        if defer:
            # Same markup as the finished block (linked kven paint now); the
            # cites scan runs in /api/peoplelook and www.js swaps the block in.
            look_url = (
                "/api/peoplelook?h="
                + quote(active_host() or "")
                + "&p="
                + quote(here, safe="/")
            )
            bits = [
                '<div class="peoplelook is-loading" data-lookurl="'
                + html.escape(look_url, True)
                + '">'
            ]
        else:
            bits = ['<div class="peoplelook">']
        if edges:
            bits.append('<div class="peoplelook-mark">linked kven</div><ul class="people-cites">')
            for label, href in edges:
                bits.append(
                    '<li><a class="peoplecode" href="'
                    + html.escape(href, True)
                    + '">^'
                    + html.escape(label)
                    + "</a></li>"
                )
            bits.append("</ul>")
        if defer:
            bits.append(
                '<p class="peoplelook-mark peoplelook-wait">'
                '<span class="codelook-spin" aria-hidden="true"></span> '
                "looking through cites...</p></div>"
            )
            return "".join(bits)
        if cites:
            bits.append('<div class="peoplelook-mark">cited on</div><ul class="people-cites">')
            for hit in cites[:40]:
                href = html.escape(str(hit.get("href") or "#"), True)
                title = html.escape(str(hit.get("title") or hit.get("pocket") or "page"))
                bits.append('<li><a href="' + href + '">' + title + "</a></li>")
            bits.append("</ul>")
        if len(bits) == 1:
            return (
                '<div class="peoplelook taglook-empty">'
                "not cited yet"
                "</div>"
            )
        bits.append("</div>")
        return "".join(bits)
    recs = people_search_notes("")
    if not recs:
        return (
            '<div class="peoplelook taglook-empty">'
            "no people on the roll yet. cite a kven to mint a slip."
            "</div>"
        )
    items = ["<li>" + people_card_html(rec) + "</li>" for rec in recs]
    return (
        '<div class="peoplelook people-roster">'
        '<div class="peoplelook-mark">on the roll</div>'
        "<ul>"
        + "".join(items)
        + "</ul></div>"
    )


def people_write_note(dest: Path, *, own: str, title: str, code: str) -> None:
    lines = [
        "---",
        "crate: " + own,
        "title: " + yaml_scalar(title),
        "kven: " + code,
        "kind: kven",
        "type: person",
        # ENV-STAMP-FIX 20261009: was environment: people (coat now from host shell / kind fallback)
        "---",
        "",
        "# {{title}}",
        "",
    ]
    dest.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def people_code_chip(raw: str) -> str:
    """^MIS-777 is the person slip on oix.lookup.vens, not a compost ZIP."""
    code = people_code_norm(raw)
    if not code:
        return html.escape("^" + str(raw or ""))
    dest = ensure_people_note(code)
    href = people_note_href(code + ".md")
    return (
        '<a class="peoplecode" href="'
        + html.escape(href, True)
        + '" title="'
        + html.escape("^" + code, True)
        + '">^'
        + html.escape(code)
        + "</a>"
    )


def ensure_people_note(code: str) -> Path | None:
    """Mint a flat LLL-DDD.md on oix.lookup.vens. Never a compost MIS/ folder."""
    use = people_code_norm(code)
    if not use:
        return None
    root = people_root()
    if root is None:
        root = HOSTS_ROOT / PEOPLE_HOST_SLUG
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
    dest = root / (use + ".md")
    if dest.is_file():
        return dest
    own = mint_crate_id()
    people_write_note(dest, own=own, title=use, code=use)
    return dest


def en_slug(raw: str) -> str:
    s = str(raw or "").strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9.-]+", "", s)
    s = re.sub(r"-{2,}", "-", s)
    s = re.sub(r"\.{2,}", ".", s).strip("-.")
    return s


def _en_index() -> list[dict]:
    root = people_root()
    if root is None or not root.is_dir():
        return []
    hide = {n.lower() for n in RESERVED_NOTES}
    try:
        kids = sorted(
            (p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".md"
             and p.name.lower() not in hide and not stash_name(p.name)),
            key=lambda p: p.name.lower(),
        )
        sig = tuple((p.name, p.stat().st_mtime_ns) for p in kids)
    except OSError:
        return []
    sig = (str(root),) + sig
    if _EN_INDEX["sig"] == sig:
        return _EN_INDEX["rows"]
    rows: list[dict] = []
    for p in kids:
        try:
            meta = read_md_meta(p)
        except Exception:
            meta = {}
        names = [str(meta.get("title") or ""), str(meta.get("kven") or ""), str(meta.get("entity") or "")]
        names += _meta_str_list(meta.get("aliases")) + _meta_str_list(meta.get("matches"))
        keys = {n.strip().lower() for n in names if n and n.strip()}
        keys |= {en_slug(n) for n in list(keys)}
        keys.discard("")
        rows.append({"path": p, "stem": p.stem.lower(), "slug": en_slug(p.stem), "names": keys})
    _EN_INDEX["sig"] = sig
    _EN_INDEX["rows"] = rows
    return rows


def en_resolve(raw: str) -> Path | None:
    """The slip an ^EN- entity (or a legacy code) names, or None."""
    want = str(raw or "").strip()
    if want[:1] == "^":
        want = want[1:]
    if want[:3].lower() == "en-" and len(want) > 3:
        want = want[3:]
    low = want.lower()
    slug = en_slug(want)
    if not low:
        return None
    rows = _en_index()
    for r in rows:
        if r["stem"] == low:
            return r["path"]
    if slug:
        for r in rows:
            if r["stem"] == slug or r["slug"] == slug:
                return r["path"]
    for r in rows:
        if low in r["names"] or (slug and slug in r["names"]):
            return r["path"]
    # 4. a whole word run inside a name: ^EN-gideon -> title "Gideon Sterling" (not mis -> misery)
    want_t = [t for t in slug.split("-") if t]
    if want_t:
        n = len(want_t)
        for r in rows:
            for name in r["names"]:
                toks = [t for t in en_slug(name).split("-") if t]
                if any(toks[i:i + n] == want_t for i in range(len(toks) - n + 1)):
                    return r["path"]
    return None


def en_touch_href(raw: str) -> str:
    return "/?h=" + quote(people_host_slug()) + "&touch=" + quote(en_slug(raw))


def en_cite_chip(raw: str) -> str:
    """^EN-misery -> the slip it resolves to; unknown -> a dotted mint door."""
    label = "^EN-" + str(raw or "")
    dest = en_resolve(raw)
    root = people_root()
    if dest is not None and root is not None:
        try:
            rel = dest.relative_to(root).as_posix()
        except ValueError:
            rel = dest.name
        href = people_note_href(rel)
        cls = "peoplecode encode"
        tip = POCKET_SCHEME + "." + people_host_slug() + "/" + rel
    else:
        if not en_slug(raw):
            return html.escape(label)
        href = en_touch_href(raw)
        cls = "peoplecode encode is-missing"
        tip = POCKET_SCHEME + "." + people_host_slug() + "/" + en_slug(raw) + ".md (blank - click to start it)"
    return (
        '<a class="' + cls + '" href="' + html.escape(href, True)
        + '" title="' + html.escape(tip, True) + '">' + html.escape(label) + "</a>"
    )


def en_cites_in(text: str) -> list[str]:
    return [m.group(1) for m in EN_CITE_RE.finditer(text or "")]


def en_linked_edges(path: Path) -> list[tuple[str, str]]:
    """'linked kven' for a slip: yaml edges (codes or entity words) plus ^cites in its body."""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    try:
        meta, body = parse_fm(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return out
    root = people_root()

    def add(label: str, dest: Path | None, fallback: str = "") -> None:
        if dest is not None and root is not None:
            try:
                if dest.resolve() == path.resolve():
                    return
                href = people_note_href(dest.relative_to(root).as_posix())
            except (OSError, ValueError):
                return
        elif fallback:
            href = fallback
        else:
            return
        if href in seen:
            return
        seen.add(href)
        out.append((label, href))

    for e in _meta_str_list(meta.get("edges")):
        if en_slug(e):
            word = e[3:] if e[:3].lower() == "en-" else e
            add("EN-" + word, en_resolve(word), en_touch_href(word))
    for w in en_cites_in(body):
        add("EN-" + w, en_resolve(w), en_touch_href(w))
    # LEGACY_CITES: bare ^ABC-123 in a slip body is a glass box, not a linked kven
    return out


def lookup_wiki(title: str) -> tuple[list[Path], list[Path], list[Path]]:
    raw = title.strip().replace("\\", "/")
    needle = wiki_target(raw)
    want_path = raw.lower()[:-3] if raw.lower().endswith(".md") else raw.lower()
    if want_path.endswith(_rd.SUFFIX):  # ROSEDOC parity
        want_path = want_path[: -len(_rd.SUFFIX)]
    want_path = want_path if "/" in raw else ""
    exact: list[Path] = []
    nearby: list[Path] = []
    linked: list[Path] = []
    path_hits: list[Path] = []
    for p in iter_notes():
        rel = p.relative_to(active_vault()).as_posix()[:-3].lower()
        stem = p.stem.lower()
        if is_rosedoc_page(p):  # ROSEDOC: the package name is the page name
            rel = p.parent.relative_to(active_vault()).as_posix()[: -len(_rd.SUFFIX)].lower()
            stem = p.parent.name[: -len(_rd.SUFFIX)].lower()
        stem = wiki_target(stem)  # same fold as the [[name]] (double dashes, colons)
        if want_path and rel == want_path:
            path_hits.append(p)
        if stem == needle:
            exact.append(p)
        elif needle and stem.startswith(needle):
            nearby.append(p)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in WIKI_RE.finditer(text):
            if wiki_target(m.group(1)) == needle:
                linked.append(p)
                break
    if len(path_hits) == 1:
        exact = path_hits
    for p in hall_wiki_hits(needle):
        if p not in exact:
            exact.append(p)
    exact_ids = {id(p) for p in exact}
    linked = [p for p in linked if id(p) not in exact_ids]
    nearby = [p for p in nearby if id(p) not in exact_ids]
    return exact, nearby, linked


def _codes_tps_created(path: Path, code: str, *, minted: bool = False) -> None:
    """Slide compost message time into TPS created. New pages fall back to now."""
    at = _compost_when_unix(code)
    if at is None:
        if not minted:
            return
        at = int(time.time())
    host = codes_host()
    if host is None:
        return
    with using_host(host):
        tps_stamp_quiet(path, "created", at)


def cb_registry() -> dict:
    """Prefix dictionary: {BANK: {meaning, source, dash, dot, levels}} from _banks.yaml."""
    root = codes_host_root()
    if root is None:
        return {}
    path = root / CB_BANKS_FILE
    try:
        st = path.stat()
        sig = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return {}
    if _CB_REG["sig"] == sig:
        return _CB_REG["rows"]
    rows: dict = {}
    cur = None
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z]{1,12})\s*:\s*$", line)
        if m:
            cur = m.group(1).upper()
            rows[cur] = {"prefix": cur}
            continue
        m = re.match(r"^\s+([A-Za-z_]+)\s*:\s*(.*?)\s*$", line)
        if m and cur:
            val = m.group(2)
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
                val = val[1:-1]
            rows[cur][m.group(1).lower()] = val
    _CB_REG["sig"] = sig
    _CB_REG["rows"] = rows
    return rows


def cb_is_glass(bank: str) -> bool:
    bank = (bank or "").upper()
    reg = cb_registry()
    if bank in reg:
        return str(reg[bank].get("source") or "").strip().lower() == "glass"
    return bank in CB_GLASS_DEFAULT


def cb_parse(raw: str) -> dict | None:
    s = str(raw or "").strip().lstrip("^").strip()
    if not s:
        return None
    if re.fullmatch(r"[A-Za-z]{1,12}", s):
        bank = s.upper()
        return {"bank": bank, "levels": [], "code": bank, "glass": cb_is_glass(bank)}
    m = re.fullmatch(r"([A-Za-z]{1,12})-(.+)", s)
    if not m:
        return None
    bank = m.group(1).upper()
    rest = m.group(2)
    if cb_is_glass(bank):
        gp = chip_code_parse(bank + "-" + rest)
        if gp is not None:
            return {"bank": bank, "levels": list(gp["bins"][1:]), "code": gp["code"], "glass": True}
    if "*" in rest:
        return None
    levels = [x for x in re.split(r"[.-]", rest) if x]
    if not levels or not all(_CB_LEVEL_RE.fullmatch(x) for x in levels):
        return None
    return {"bank": bank, "levels": levels, "code": bank + "-" + ".".join(levels), "glass": False}


def cb_norm(raw: str) -> str:
    p = cb_parse(raw)
    return p["code"] if p else ""


def cb_cite_under(cite: str, needle: str, fill_cache: dict[str, str] | None = None) -> bool:
    if chip_cite_under(cite, needle, fill_cache):
        return True
    a, b = str(cite or "").lower(), str(needle or "").lower()
    return bool(a and b) and (a == b or a.startswith(b + "."))


def _cb_child(folder: Path, name: str) -> Path:
    """folder/name, reusing an existing child whose name matches case-insensitively."""
    want = folder / name
    if want.exists():
        return want
    try:
        low = name.lower()
        for kid in folder.iterdir():
            if kid.is_dir() and kid.name.lower() == low:
                return kid
    except OSError:
        pass
    return want


def cb_hand_dir(p: dict) -> tuple[Path | None, str]:
    root = codes_host_root()
    parts = [p["bank"]] + list(p["levels"])
    if root is None:
        return None, "/".join(parts)
    cur = root
    got: list[str] = []
    for part in parts:
        cur = _cb_child(cur, part)
        got.append(cur.name)
    return cur, "/".join(got)


def cb_rel(code: str) -> tuple[str, bool]:
    p = cb_parse(code)
    if p is None:
        return "", False
    if p["glass"] and p["levels"]:
        return chip_code_rel(p["code"])
    if p["glass"]:
        return p["bank"], True
    _d, rel = cb_hand_dir(p)
    return rel, True


def cb_box_exists(code: str) -> bool:
    root = codes_host_root()
    if root is None:
        return False
    rel, is_dir = cb_rel(code)
    if not rel:
        return False
    here = root / rel
    try:
        return (here / PAPER_NAME).is_file() if is_dir else here.is_file()
    except OSError:
        return False


def cb_href(code: str) -> str:
    rel, _d = cb_rel(code)
    slug = codes_host_slug()
    return "/?h=" + quote(slug) + ("&p=" + quote(rel, safe="/") if rel else "")


def cb_touch_href(code: str) -> str:
    return "/?h=" + quote(codes_host_slug()) + "&touch=" + quote(code)


def cb_cite_chip(raw: str) -> str:
    """^EN-MIS.ELD / ^MAL-2-3 / ^OT-001.T01 -> its box. Missing box: dotted, click mints."""
    p = cb_parse(raw)
    if p is None:
        return html.escape("^" + str(raw or ""))
    code = p["code"]
    here = cb_box_exists(code)
    href = cb_href(code) if here else cb_touch_href(code)
    rel, _d = cb_rel(code)
    cls = "chipcode cbcode cb-" + p["bank"].lower() + ("" if here else " is-missing")
    tip = POCKET_SCHEME + "." + codes_host_slug() + "/" + rel + ("" if here else " (empty box - click to start it)")
    return (
        '<a class="' + cls + '" href="' + html.escape(href, True) + '" title="'
        + html.escape(tip, True) + '">^' + html.escape(str(raw)) + "</a>"
    )


def cb_mint_chain(p: dict) -> Path | None:
    """Click-mint a hand chain: an index.md box at the bank and every level."""
    root = codes_host_root()
    if root is None or not root.is_dir():
        return None
    parts = [p["bank"]] + list(p["levels"])
    with LBR_LOCK:
        cur = root
        dest: Path | None = None
        for i, part in enumerate(parts):
            cur = _cb_child(cur, part)
            code = p["bank"] if i == 0 else p["bank"] + "-" + ".".join(p["levels"][:i])
            dest = cur / PAPER_NAME
            _mint_code_node(dest, code, code)  # CABINET_CITES: title is the full code (JB-1), not "1"
    return dest


def cb_page_code(rel: str, meta: dict | None) -> str:
    """The box code a codebay page stands for. CB_PATH_TRUTH: on the codebay the folder
    chain is the code (EN/THE/EDITOR = EN-THE.EDITOR); front matter code: only fills in
    where the path says nothing (glass pages, pages off the codebay)."""
    meta = meta or {}
    fm_code = cb_norm(str(meta.get("code") or ""))
    if on_codes_host():
        parts = [
            x for x in (rel or "").replace("\\", "/").strip("/").split("/")
            if x and x.lower() not in ("index.md", "_shell.md", "index", "_shell")
        ]
        if parts and parts[-1].lower().endswith(".md"):
            parts[-1] = parts[-1][:-3]
        if parts and re.fullmatch(r"[A-Za-z]{1,12}", parts[0]) and not cb_is_glass(parts[0].upper()):
            got = cb_norm(parts[0].upper() + ("-" + ".".join(parts[1:]) if parts[1:] else ""))
            if got:
                return got
    if fm_code:
        return fm_code
    code = chip_code_from_rel(rel or "")
    if on_codes_host():
        parts = [
            x for x in (rel or "").replace("\\", "/").strip("/").split("/")
            if x and x.lower() not in ("index.md", "_shell.md", "index", "_shell")
        ]
        if parts and parts[-1].lower().endswith(".md"):
            parts[-1] = parts[-1][:-3]
        if parts and re.fullmatch(r"[A-Za-z]{1,12}", parts[0]):
            bank = parts[0].upper()
            if not cb_is_glass(bank) or not code:
                code = cb_norm(bank + ("-" + ".".join(parts[1:]) if parts[1:] else "")) or code
    return code


def _cb_first_line(path: Path) -> tuple[str, str]:
    try:
        meta, body = parse_fm(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return "", ""
    title = str(meta.get("title") or "").strip()
    first = ""
    for line in (body or "").splitlines():
        t = line.strip()
        if not t or t.startswith("#") or (t.startswith("{{") and t.endswith("}}")):
            continue
        first = re.sub(r"[*_`]+", "", t)
        break
    if len(first) > 140:
        first = first[:139].rstrip() + "\u2026"
    return title, first


def cb_hand_lead(rel: str, code: str) -> str:
    """Lead for a hand-made box: its child boxes (title + first line), not compost."""
    root = codes_host_root()
    p = cb_parse(code)
    if root is None or p is None:
        return ""
    folder, _r = cb_hand_dir(p)
    rows = []
    try:
        kids = sorted(
            (k for k in folder.iterdir() if k.is_dir() and not stash_name(k.name)),
            key=lambda k: k.name.lower(),
        ) if folder is not None and folder.is_dir() else []
    except OSError:
        kids = []
    for k in kids:
        kid_code = p["bank"] + "-" + ".".join(list(p["levels"]) + [k.name])
        title, first = _cb_first_line(k / PAPER_NAME)
        n_inside = 0
        try:
            n_inside = sum(1 for x in k.iterdir() if x.is_dir() and not stash_name(x.name))
        except OSError:
            pass
        rows.append(
            '<li><a class="chipcode cbcode" href="' + html.escape(cb_href(kid_code), True) + '">'
            + html.escape(k.name) + "</a>"
            + (' <span class="cb-lead-title">' + html.escape(title) + "</span>" if title and title != k.name else "")
            + (' <span class="cb-lead-n">' + str(n_inside) + " inside</span>" if n_inside else "")
            + ('<span class="cb-lead-first">' + html.escape(first) + "</span>" if first else "")
            + "</li>"
        )
    meaning = ""
    if not p["levels"]:
        meaning = str((cb_registry().get(p["bank"]) or {}).get("meaning") or "").strip()
    head = (
        '<p class="compostlook-head">^' + html.escape(code)
        + (" \u00b7 " + html.escape(meaning) if meaning else "")
        + " \u00b7 hand bank</p>"
    )
    if not rows:
        return '<div class="compostlook cb-lead">' + head + '<p class="cb-lead-empty">no boxes inside yet</p></div>'
    return '<div class="compostlook cb-lead">' + head + '<ul class="cb-lead-list">' + "".join(rows) + "</ul></div>"


def _cb_tree_html(folder: Path, bank: str, levels: list[str], depth: int = 0) -> str:
    if depth > 8:
        return ""
    try:
        kids = sorted(
            (k for k in folder.iterdir() if k.is_dir() and not stash_name(k.name)),
            key=lambda k: k.name.lower(),
        )
    except OSError:
        return ""
    if not kids:
        return ""
    out = []
    for k in kids:
        lv = levels + [k.name]
        code = bank + "-" + ".".join(lv)
        title, _f = _cb_first_line(k / PAPER_NAME)
        out.append(
            '<li><a class="chipcode cbcode" href="' + html.escape(cb_href(code), True) + '">^'
            + html.escape(code) + "</a>"
            + (' <span class="cb-lead-title">' + html.escape(title) + "</span>" if title and title != k.name else "")
            + _cb_tree_html(k, bank, lv, depth + 1) + "</li>"
        )
    return '<ul class="cb-tree">' + "".join(out) + "</ul>"


def cb_bank_block(bank: str) -> str:
    """{{codebank}}: every box in one bank, nested (vens = the EN window)."""
    bank = (bank or "").strip().upper()
    root = codes_host_root()
    if not bank or not re.fullmatch(r"[A-Z]{1,12}", bank):
        return '<div class="codelook taglook-empty">set bank: in front matter</div>'
    if root is None:
        return '<div class="codelook taglook-empty">no codebay host yet</div>'
    folder = _cb_child(root, bank)
    meaning = str((cb_registry().get(bank) or {}).get("meaning") or "").strip()
    head = (
        '<p class="compostlook-head"><a class="chipcode cbcode" href="' + html.escape(cb_href(bank), True)
        + '">' + html.escape(bank) + "</a>" + (" \u00b7 " + html.escape(meaning) if meaning else "")
        + " \u00b7 window onto oix." + html.escape(codes_host_slug()) + "/" + html.escape(folder.name) + "</p>"
    )
    tree = _cb_tree_html(folder, bank, []) if folder.is_dir() else ""
    if not tree:
        return '<div class="codelook cb-bank">' + head + '<p class="cb-lead-empty">no boxes yet. cite ^' + html.escape(bank) + '-name and click it to start one.</p></div>'
    return '<div class="codelook cb-bank">' + head + tree + "</div>"


def cb_banks_block() -> str:
    """{{codebanks}}: the prefix dictionary plus any bank folder found on disk."""
    root = codes_host_root()
    reg = cb_registry()
    disk: dict[str, Path] = {}
    if root is not None and root.is_dir():
        try:
            for k in root.iterdir():
                if k.is_dir() and re.fullmatch(r"[A-Za-z]{1,12}", k.name):
                    disk[k.name.upper()] = k
        except OSError:
            pass
    names = list(reg.keys()) + sorted(b for b in disk if b not in reg)
    rows = []
    for b in names:
        r = reg.get(b) or {}
        n = 0
        if b in disk:
            try:
                n = sum(1 for _ in disk[b].rglob(PAPER_NAME)) - (1 if (disk[b] / PAPER_NAME).is_file() else 0)
            except OSError:
                n = 0
        src = str(r.get("source") or ("glass" if b in CB_GLASS_DEFAULT else "hand")).strip().lower()
        lv = " / ".join(x for x in (
            ("dash = " + r["dash"]) if r.get("dash") else "",
            ("dot = " + r["dot"]) if r.get("dot") else "",
            ("levels " + r["levels"]) if r.get("levels") else "",
        ) if x)
        rows.append(
            "<tr><td><a class=\"chipcode cbcode\" href=\"" + html.escape(cb_href(b), True) + "\">" + html.escape(b) + "</a></td>"
            + "<td>" + html.escape(str(r.get("meaning") or "")) + ("" if b in reg else " <em>(not in _banks.yaml)</em>") + "</td>"
            + "<td>" + html.escape(src) + "</td><td>" + html.escape(lv) + "</td><td>" + str(n) + "</td></tr>"
        )
    if not rows:
        return '<div class="codelook taglook-empty">no banks yet</div>'
    return (
        '<div class="codelook cb-banks"><table class="cb-banks-table"><thead><tr>'
        "<th>bank</th><th>meaning</th><th>source</th><th>levels</th><th>boxes</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )


def cb_norm_kept(raw: str) -> str:
    """A code chip_codes_from_blob already found as a ^cite (hand chains stay hand chains)."""
    s = str(raw or "").strip()
    return s if s in _CB_KEPT else ""


def chip_codes_from_blob(blob: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        code = chip_code_norm(raw)
        if code and code not in seen:
            seen.add(code)
            found.append(code)

    for m in CB_CITE_RE.finditer(blob or ""):  # CODEBAY: ^EN-a.b, ^MAL-2-3, ^OT-001.T01 ...
        code = cb_norm(m.group(1))
        if code and code not in seen:
            seen.add(code)
            found.append(code)
            if len(_CB_KEPT) < 200000:
                _CB_KEPT.add(code)
    for piece in CHIP_SPLIT.split(blob or ""):
        add(piece)
    return found


def chip_codes_in_catalog(path: Path | None) -> list[str]:
    """Librarian / Detective field values count as cites, not only the page body."""
    found: list[str] = []
    seen: set[str] = set()
    if path is None:
        return found
    try:
        if not path.exists():
            return found
    except OSError:
        return found
    for mouth in ("librarian", "detective", "developer"):
        dest = shelf_file(mouth, path)
        if dest is None or not dest.is_file():
            continue
        house = str((CATALOG.get(mouth) or {}).get("house") or "LIBRARIAN")
        obj = catalog_read(dest, pocket_key(path), house)
        for f in obj.get("fields") or []:
            if not isinstance(f, dict):
                continue
            for value in chip_values(f):
                for code in chip_codes_from_blob(str(value or "")):
                    if code not in seen:
                        seen.add(code)
                        found.append(code)
    return found


def chip_codes_in_note(meta: dict, body: str, path: Path | None = None) -> list[str]:
    bag = meta or {}
    found: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        code = chip_code_norm(raw) or cb_norm_kept(raw)
        if code and code not in seen:
            seen.add(code)
            found.append(code)

    blob = (body or "") + "\n" + str(bag.get("title") or "")
    for code in chip_codes_from_blob(blob):
        add(code)
    for key in ("code", "chips", "chip", "chipcode", "kven"):
        extra = str(bag.get(key) or "").strip()
        if not extra:
            continue
        add(extra)
        for piece in CHIP_SPLIT.split(extra):
            add(piece)
    for piece in _meta_str_list(bag.get("edges")):
        add(piece)
    for code in chip_codes_in_catalog(path):
        add(code)
    return found


def chip_cite_resolved(code: str, fill_cache: dict[str, str] | None = None) -> str:
    """Open-trunk cite (BAG.B### / BAG.*.B### / BAG.T*.B###) -> real trunk chain on the codes bank.

    Uncut (no trunk on disk holds the rest yet) stays as written. Concrete cites pass through.
    """
    parsed = chip_code_parse(code)
    if parsed is None or not parsed.get("trunk_open"):
        return code
    if fill_cache is not None and code in fill_cache:
        return fill_cache[code]
    try:
        filled = chip_code_fill_wild(code) or code
    except OSError:
        filled = code
    if fill_cache is not None:
        fill_cache[code] = filled
    return filled


def chip_cite_under(cite: str, needle: str, fill_cache: dict[str, str] | None = None) -> bool:
    """True if a cite names this node or an address beneath it.

    Untrunked cites (NT-597.B008) count on the concrete page they resolve to
    (NT-597.T01.B008) and on every hall above it (NT-597.T01, NT-597). citations-repair 20260926-215618
    """
    if not cite or not needle:
        return False
    if cite == needle or cite.startswith(needle + "."):
        return True
    cites = {cite, chip_cite_resolved(cite, fill_cache)}
    needles = {needle, chip_cite_resolved(needle, fill_cache)}
    for a in cites:
        for b in needles:
            if a == b or a.startswith(b + "."):
                return True
    return False


def cite_index_bump() -> None:
    """Something may have written a note: next cite lookup re-checks stamps."""
    _CITE_IDX["at"] = 0.0


def _cite_refresh() -> dict:
    global _CITE_IDX
    old = _CITE_IDX
    old_walks = old.get("walks") or {}
    walks: dict = {}
    stamps: dict = {}
    for host in discover_hosts().values():
        root = host.root
        key = str(root)
        if key in walks:
            continue
        try:
            if not root.is_dir():
                continue
        except OSError:
            continue
        md_rows: list = []
        chip_rows: list = []
        _crate_scan_root(key, md_rows, chip_rows, skip_rosedoc=True)  # ROSEDOC_WIRE
        fp: set = set()
        for path_s, mt, size in md_rows + chip_rows:
            k = os.path.normcase(path_s)
            fp.add(k)
            stamps[k] = (mt, size)
        # ROSEDOC_WIRE: rosedoc pages come from the rosedoc index, not the file walk
        rd_pages = [Path(k) / _rd.PAGE for k in rosedoc_index()["docs"]
                    if k.startswith(key.rstrip("\\/") + os.sep)]
        for p in rd_pages:
            try:
                st = p.stat()
            except OSError:
                continue
            k = os.path.normcase(str(p))
            fp.add(k)
            stamps[k] = (st.st_mtime_ns, st.st_size)
        fp_f = frozenset(fp)
        prev = old_walks.get(key)
        if prev is not None and prev["stable"] and prev["fp"] == fp_f:
            walks[key] = prev
            continue
        lst = [p for p in walk_host_notes(root)
               if not any(part.lower().endswith(_rd.SUFFIX) for part in p.relative_to(root).parts[:-1])]
        stable = all(os.path.normcase(str(p)) in fp_f for p in lst)
        lst += [p for p in rd_pages if p.is_file()]
        walks[key] = {"fp": fp_f, "list": lst, "stable": stable}
    # Lobby notes and start.md sit at the top of ~hosts.
    try:
        with os.scandir(str(HOSTS_ROOT)) as it:
            for e in it:
                try:
                    if e.is_file():
                        st = e.stat()
                        stamps[os.path.normcase(e.path)] = (st.st_mtime_ns, st.st_size)
                except OSError:
                    pass
    except OSError:
        pass
    idx = {
        "at": time.monotonic(),
        "ok": True,
        "gen": int(old.get("gen") or 0) + 1,
        "walks": walks,
        "stamps": stamps,
    }
    _CITE_IDX = idx
    # Forget gone files (list() snapshots the keys; other threads may insert).
    for d in (_CITE_FACTS, _CITE_DOOR):
        for k in list(d):
            if k not in stamps:
                d.pop(k, None)
    for d in (_CITE_CAT, _CITE_POCKET):
        for k in list(d):
            if k[1] not in stamps:
                d.pop(k, None)
    return idx


def _cite_index(fresh: bool = False) -> dict:
    idx = _CITE_IDX
    if not fresh and idx.get("ok") and time.monotonic() - float(idx.get("at") or 0) < _CITE_REFRESH_SEC:
        return idx
    with _CITE_LOCK:
        idx = _CITE_IDX
        if not fresh and idx.get("ok") and time.monotonic() - float(idx.get("at") or 0) < _CITE_REFRESH_SEC:
            return idx
        return _cite_refresh()


def _cite_walk(idx: dict, root: Path) -> list:
    """list(walk_host_notes(root)), from memory while the root's file set holds."""
    w = (idx.get("walks") or {}).get(str(root))
    if w is None or not w["stable"]:
        return list(walk_host_notes(root))
    return w["list"]


def _cite_hash_notes(idx: dict) -> list:
    """iter_hash_notes() for the active host, from the walk memory."""
    root = active_vault()
    if not root.is_dir():
        return []
    if is_lobby():
        return iter_hash_notes()
    # Same hide set as iter_hash_notes.
    hide = {INDEX_NAME, INDEX_LEGACY, START_NAME, RECENT_NAME, ROAM_NAME, "readme.md"}
    return [p for p in _cite_walk(idx, root) if p.name.lower() not in hide]


def _cite_stamp(idx: dict, p: Path):
    got = (idx.get("stamps") or {}).get(os.path.normcase(str(p)))
    if got is not None:
        return got
    try:
        st = os.stat(p)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def _cite_read_facts(p: Path) -> dict:
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"ok": False}
    meta, body = parse_fm(text)
    faces = frozenset(norm_crate(m.group(1)) for m in FACE_CRATE_RE.finditer(body))
    facts = {
        "ok": True,
        # chip_codes_in_note minus the catalog part (added per host later).
        "codes": chip_codes_in_note(meta, body, None),
        "mtitle": str(meta.get("title") or "").strip(),
        "faces": faces,
        "body": str(body or ""),
        "crate": "",
        "label": "",
    }
    if p.suffix.lower() == ".md":
        # read_md_meta reads utf-8-sig: same text minus a leading BOM.
        smeta = parse_fm(text[1:])[0] if text.startswith("\ufeff") else meta
        facts["crate"] = str(smeta.get("crate") or "").strip()
        facts["label"] = str(smeta.get("title", "")).strip()
    return facts


def _cite_facts(p: Path, stamp) -> dict:
    k = os.path.normcase(str(p))
    got = _CITE_FACTS.get(k)
    if got is not None and stamp is not None and got[0] == stamp:
        return got[1]
    facts = _cite_read_facts(p)
    if stamp is not None:
        _CITE_FACTS[k] = (stamp, facts)
    return facts


def _cite_pocket(host: Host, p: Path) -> str:
    k = (host.name, os.path.normcase(str(p)))
    got = _CITE_POCKET.get(k)
    if got is None:
        got = pocket_key(p)
        _CITE_POCKET[k] = got
    return got


def _cite_yaml_stamp(dest: Path | None):
    if dest is None:
        return None
    try:
        st = os.stat(dest)
    except OSError:
        return None
    if (st.st_mode & 0o170000) != 0o100000:
        return None
    return (st.st_mtime_ns, st.st_size)


def _cite_catalog_codes(idx: dict, host: Host, p: Path) -> list[str]:
    """chip_codes_in_catalog(p), remembered on the cabinet yaml stamps."""
    k = (host.name, os.path.normcase(str(p)))
    ent = _CITE_CAT.get(k)
    gen = idx.get("gen")
    if ent is None:
        ent = [tuple(shelf_file(m, p) for m in _CITE_MOUTHS), None, None, []]
        _CITE_CAT[k] = ent
    elif ent[1] == gen:
        return ent[3]
    stamp = tuple(_cite_yaml_stamp(d) for d in ent[0])
    if ent[2] != stamp:
        found: list[str] = []
        seen: set[str] = set()
        for mouth, dest in zip(_CITE_MOUTHS, ent[0]):
            if dest is None or not dest.is_file():
                continue
            house = str((CATALOG.get(mouth) or {}).get("house") or "LIBRARIAN")
            obj = catalog_read(dest, "", house)
            for f in obj.get("fields") or []:
                if not isinstance(f, dict):
                    continue
                for value in chip_values(f):
                    for code in chip_codes_from_blob(str(value or "")):
                        if code not in seen:
                            seen.add(code)
                            found.append(code)
        ent[3] = found
        ent[2] = stamp
    ent[1] = gen
    return ent[3]


def _cite_note_codes(idx: dict, host: Host, p: Path, facts: dict) -> list[str]:
    """chip_codes_in_note(meta, body, p) from memory."""
    codes = facts["codes"]
    cat = _cite_catalog_codes(idx, host, p)
    if not cat:
        return codes
    out = list(codes)
    seen = set(codes)
    for c in cat:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _cite_roots_sig() -> tuple:
    return tuple((name, root_n) for name, _host, _root, root_n in _host_roots_resolved())


def _cite_file_crate(p: Path, stamp) -> str:
    if p.suffix.lower() != ".md":
        return file_crate(p)
    return _cite_facts(p, stamp).get("crate") or ""


def _cite_door(p: Path, stamp, rsig: tuple) -> dict | None:
    """door_for_path(p), remembered per file stamp + host roots (.md only)."""
    if p.suffix.lower() != ".md" or stamp is None:
        return door_for_path(p)
    k = os.path.normcase(str(p))
    got = _CITE_DOOR.get(k)
    if got is not None and got[0] == rsig and got[1] == stamp:
        d = got[2]
    else:
        door = door_for_path(p)
        d = None if door is None else {kk: vv for kk, vv in door.items() if kk != "path"}
        _CITE_DOOR[k] = (rsig, stamp, d)
    if d is None:
        return None
    out = dict(d)
    out["path"] = p
    return out


def _cite_prewarm() -> None:
    """Fill the cite memory once at start so the first lookups are warm."""
    try:
        tok = _REQ_MEMO.set({})
        try:
            notes_with_chip("ZZZ-000")
            crates_search("~cite-cache-prewarm~", 1, "title")
        finally:
            _REQ_MEMO.reset(tok)
    except Exception:
        pass


def cite_prewarm_start() -> None:
    threading.Thread(target=_cite_prewarm, name="cite-prewarm", daemon=True).start()


def pocket_cited_codes() -> set[str]:
    """Chip ZIPs cited in the pocket. go.codes papers do not count as cites of themselves."""
    found: set[str] = set()
    # CITE_CACHE: always re-check stamps here (gc drops papers on this answer).
    cidx = _cite_index(fresh=True)
    hosts = [lobby_host()] + list(discover_hosts().values())
    for host in hosts:
        if host is None:
            continue
        if is_codes_host(host):
            continue
        with using_host(host):
            for p in _cite_hash_notes(cidx):
                facts = _cite_facts(p, _cite_stamp(cidx, p))
                if not facts["ok"]:
                    continue
                for code in _cite_note_codes(cidx, host, p, facts):
                    found.add(code)
    return found


def code_is_held(
    node: str, cited: set[str] | None = None, fill_cache: dict[str, str] | None = None
) -> bool:
    """True if the pocket cites this ZIP, or a deeper address that still needs it."""
    if cited is None:
        cited = pocket_cited_codes()
    parsed = chip_code_parse(node)
    if parsed is None:
        group = chip_code_group(node)
        return bool(group) and any(chip_code_group(c) == group for c in cited)
    node_s = parsed["code"]
    for c in cited:
        if c == node_s or c.startswith(node_s + "."):
            return True
        if chip_codes_wild_match(node_s, c):
            return True
        # Untrunked cite resolved to a real trunk also holds that trunk hall.
        if chip_cite_under(c, node_s, fill_cache):
            return True
    if len(parsed["bins"]) <= 1:
        group = parsed["group"]
        return any(chip_code_group(c) == group for c in cited)
    return False


def gc_unreferenced_codes(keep: Path | None = None) -> list[str]:
    """Drop go.codes papers the pocket no longer cites."""
    host = codes_host()
    root = codes_host_root()
    if host is None or root is None or not root.is_dir():
        return []
    cited = pocket_cited_codes()
    fill_cache: dict[str, str] = {}
    keep_key = ""
    if keep is not None:
        try:
            keep_key = str(keep.resolve())
        except OSError:
            keep_key = str(keep)
    rows: list[tuple[Path, str]] = []
    with using_host(host):
        for p in root.rglob("*.md"):
            if p.name.lower() in {INDEX_NAME, INDEX_LEGACY}:
                continue
            try:
                raw = p.read_text(encoding="utf-8")
            except OSError:
                continue
            meta, _body = parse_fm(raw)
            kind = str(meta.get("kind") or "").strip().lower()
            if kind == "bay":
                continue
            if kind and kind not in ("code", "chip", "chipcode"):
                continue
            rel = p.relative_to(root).as_posix()
            code = note_chip_code(meta, rel, p)
            if not code or code_is_held(code, cited, fill_cache):
                continue
            if keep_key:
                try:
                    if str(p.resolve()) == keep_key:
                        continue
                except OSError:
                    pass
            rows.append((p, code))
        rows.sort(key=lambda row: row[1].count("."), reverse=True)
        dropped: list[str] = []
        with LBR_LOCK:
            for p, code in rows:
                if not p.is_file():
                    continue
                _drop_code_paper(p)
                dropped.append(code)
        return dropped


def code_search_form() -> str:
    return (
        "<form class=\"tag-search\" method=\"get\" action=\"/\">"
        + "<input type=\"hidden\" name=\"h\" value=\"" + html.escape(codes_host_slug(), True) + "\">"
        + "<input type=\"search\" name=\"touch\" placeholder=\"EN-MIS.ELD, MAL-2-3, OT-008.T01\" "
        + "autocomplete=\"off\" spellcheck=\"false\">"
        + "<button type=\"submit\">open</button>"
        + "</form>"
    )


def code_look_block(rel: str, meta: dict | None) -> str:
    meta = meta or {}
    kind = str(meta.get("kind") or "").strip().lower()
    code = cb_page_code(rel, meta)  # CODEBAY
    if not code:
        if on_codes_host():
            return (
                '<div class="codelook taglook-empty">'
                "open a cite to see what referenced this chain</div>"
            )
        return ""
    if kind and kind not in ("code", "chip", "chipcode"):
        if not on_codes_host():
            return ""
    hits = notes_with_chip(code)
    shown = code
    if not hits:
        return (
            '<div class="codelook taglook-empty">'
            "nothing has cited this address yet</div>"
        )
    items = []
    for hit in hits:
        title = str(hit.get("title") or "").strip() or "note"
        href = str(hit.get("href") or "").strip()
        pocket = str(hit.get("pocket") or "").strip()
        items.append(
            "<li><a href=\""
            + html.escape(href, True)
            + "\">"
            + html.escape(title)
            + "</a>"
            + (
                '<span class="hit-path">' + html.escape(pocket) + "</span>"
                if pocket
                else ""
            )
            + "</li>"
        )
    return (
        '<div class="codelook"><p class="codelook-head">cited as ^'
        + html.escape(shown)
        + "</p><ul class=\"dir hits\">"
        + "".join(items)
        + "</ul></div>"
    )


def code_look_placeholder(rel: str, meta: dict | None) -> str:
    """Fast {{codelook}} slot: spinner + data attrs; cites load via /api/codelook."""
    meta = meta or {}
    kind = str(meta.get("kind") or "").strip().lower()
    code = cb_page_code(rel, meta)  # CODEBAY
    if not code:
        if on_codes_host():
            return (
                '<div class="codelook taglook-empty">'
                "open a cite to see what referenced this chain</div>"
            )
        return ""
    if kind and kind not in ("code", "chip", "chipcode"):
        if not on_codes_host():
            return ""
    host = active_host() or ""
    return (
        '<div class="codelook is-loading" data-codelook="1"'
        ' data-h="'
        + html.escape(host, True)
        + '" data-p="'
        + html.escape(rel or "", True)
        + '" data-code="'
        + html.escape(code, True)
        + '">'
        '<span class="codelook-spin" aria-hidden="true"></span>'
        '<span class="codelook-wait">looking through cites...</span>'
        "</div>"
    )


def _codes_note_from_rel(rel: str) -> Path | None:
    seat = safe_rel(rel or "")
    if seat is None:
        return None
    if seat.is_file() and seat.suffix.lower() == ".md":
        return seat
    if seat.is_dir():
        paper = seat / PAPER_NAME
        if paper.is_file():
            return paper
    return None


def _codes_cabinet_page(paper: Path) -> Path:
    """Cabinets hang on the folder for a hall paper, same as TPS."""
    page = paper
    if page.is_file() and (
        is_shell_name(page.name) or page.name.lower() == PAPER_NAME
    ):
        page = page.parent
    return page


def _codes_into_cabinets(
    paper: Path,
    log_code: str,
    *,
    refs: list[str] | None = None,
    energy: list[str] | None = None,
    title: str = "",
    chip_ids: list[str] | None = None,
) -> None:
    """Compost-owned librarian fields rewrite on peek. Charlie only gets face refs/energy."""
    page = _codes_cabinet_page(paper)
    frm = tag_slug(log_code)
    ref_slugs = [tag_slug(t) for t in (refs or []) if tag_slug(t)]
    energy_slugs = [tag_slug(t) for t in (energy or []) if tag_slug(t)]
    title = str(title or "").strip()
    ids = [str(c).strip() for c in (chip_ids or []) if str(c).strip()]
    want: list[tuple[str, str]] = []
    if title:
        want.append(("title", title))
    if ids:
        want.append(("messages", ", ".join(ids)))
    if ref_slugs:
        want.append(("references", ", ".join(ref_slugs)))
    if energy_slugs:
        want.append(("energy", ", ".join(energy_slugs)))
    owned = set(CODES_LIB_OWNED)
    with LBR_LOCK:
        lib_dest = shelf_file("librarian", page)
        if lib_dest is not None:
            pocket = pocket_key(shelf_anchor("librarian", page))
            crate = bag_crate(shelf_anchor("librarian", page))
            obj = catalog_read(lib_dest, pocket, "LIBRARIAN")
            fields = [f for f in (obj.get("fields") or []) if isinstance(f, dict)]
            kept: list[dict] = []
            for f in fields:
                lab = str(f.get("label") or "").strip().lower()
                if lab in owned:
                    continue
                kept.append(f)
            for lab, val in want:
                kept.append({"type": "input", "label": lab, "value": val})
            obj["fields"] = kept
            obj["pocket"] = pocket
            obj["house"] = "LIBRARIAN"
            if crate:
                obj["crate"] = crate
            catalog_write(lib_dest, obj)
        if not frm or (not ref_slugs and not energy_slugs):
            return
        cha_dest = shelf_file("charlie", page)
        if cha_dest is not None:
            pocket = pocket_key(shelf_anchor("charlie", page))
            crate = bag_crate(shelf_anchor("charlie", page))
            blot = blot_read(cha_dest, pocket, "CHARLIE")
            charlie_normalize(blot)
            kept_th: list[dict] = []
            for t in blot.get("threads") or []:
                if not isinstance(t, dict):
                    continue
                if tag_slug(str(t.get("from") or "")) == frm and tag_slug(
                    str(t.get("rel") or "")
                ) in ("references", "energy"):
                    continue
                kept_th.append(t)
            blot["threads"] = kept_th
            if ref_slugs:
                charlie_weave(blot, frm, "references", ", ".join(ref_slugs))
            if energy_slugs:
                charlie_weave(blot, frm, "energy", ", ".join(energy_slugs))
            blot["pocket"] = pocket
            blot["house"] = "CHARLIE"
            if crate:
                blot["crate"] = crate
            blot_write(cha_dest, blot)


def norm_crate(raw: str) -> str:
    s = (raw or "").strip()
    if s.lower().startswith("crate."):
        s = s[6:]
    s = re.sub(r"[^A-Fa-f0-9]", "", s).upper()
    return ("crate." + s) if len(s) == 16 else ""


def crate_index_bump() -> None:
    """A crate was minted or moved: next lookup re-validates the index."""
    _CRATE_GEN[0] += 1
    cite_index_bump()  # CITE_CACHE


def _crate_scan_root(root: str, md_out: list, chip_out: list, skip_rosedoc: bool = False) -> None:
    """walk_host_notes' file set for one root: (path, mtime_ns, size)."""
    try:
        with os.scandir(root) as it:
            entries = list(it)
    except OSError:
        return
    subdirs: list[str] = []
    for e in entries:
        name = e.name
        if name in SKIP or stash_name(name):
            continue
        try:
            is_dir = e.is_dir(follow_symlinks=False)
        except OSError:
            is_dir = False
        low = name.lower()
        if low.endswith(".md") or low.endswith(".chip"):
            try:
                if e.is_file():
                    st = e.stat()
                    row = (e.path, st.st_mtime_ns, st.st_size)
                    (md_out if low.endswith(".md") else chip_out).append(row)
            except OSError:
                pass
        if is_dir and not (skip_rosedoc and low.endswith(_rd.SUFFIX)):  # ROSEDOC_WIRE
            subdirs.append(e.path)
    for d in subdirs:
        _crate_scan_root(d, md_out, chip_out, skip_rosedoc)


def _crate_index_refresh() -> dict:
    global _CRATE_IDX
    roots: list[str] = []
    seen_roots: set[str] = set()
    for host in discover_hosts().values():
        if host.root.is_dir():
            key = str(host.root)
            if key not in seen_roots:
                seen_roots.add(key)
                roots.append(key)
    with _CRATE_IDX_LOCK:
        gen = _CRATE_GEN[0]
        old = _CRATE_IDX.get("files") or {}
        files: dict[str, tuple[int, int, str]] = {}
        by_crate: dict[str, list[tuple[int, int, str]]] = {}
        for ri, root in enumerate(roots):
            md_rows: list = []
            chip_rows: list = []
            _crate_scan_root(root, md_rows, chip_rows, skip_rosedoc=True)
            for path_s, mt, size in md_rows:
                prev = old.get(path_s)
                if prev is not None and prev[0] == mt and prev[1] == size:
                    crate = prev[2]
                else:
                    crate = norm_crate(file_crate(Path(path_s)))
                files[path_s] = (mt, size, crate)
                if crate:
                    by_crate.setdefault(crate, []).append((ri, 0, path_s))
            for path_s, _mt, _size in chip_rows:
                # .chip crates can live in a per-host sidecar: always read live.
                crate = norm_crate(file_crate(Path(path_s)))
                if crate:
                    by_crate.setdefault(crate, []).append((ri, 1, path_s))
        # ROSEDOC_WIRE: rosedoc crates come from the rosedoc index (rosedoc.yaml), not a file scan
        for key, d in rosedoc_index()["docs"].items():
            crate = norm_crate(d.get("crate") or "")
            if not crate:
                continue
            page_s = str(Path(key) / _rd.PAGE)
            ri = next((i for i, r in enumerate(roots) if key.startswith(r.rstrip("\\/") + os.sep)), len(roots))
            try:
                st = os.stat(page_s)
                files[page_s] = (st.st_mtime_ns, st.st_size, crate)
            except OSError:
                continue
            by_crate.setdefault(crate, []).append((ri, 0, page_s))
        new_idx = {
            "files": files,
            "by_crate": by_crate,
            "roots": roots,
            "tie_orders": {},
            "ok": True,
            "gen": gen,
        }
        _CRATE_IDX = new_idx  # swap whole dict: readers never see a half index
        return new_idx


def _crate_index_ready(force: bool = False) -> dict:
    memo = _REQ_MEMO.get()
    gen = _CRATE_GEN[0]
    if (
        not force
        and memo is not None
        and memo.get("crate_gen") == gen
        and _CRATE_IDX.get("ok")
    ):
        return _CRATE_IDX
    idx = _crate_index_refresh()
    if memo is not None:
        memo["crate_gen"] = gen
    return idx


def _crate_index_pick(idx: dict, crate: str) -> tuple[str, str]:
    """('hit', path) | ('miss', '') | ('tie', '')."""
    rows = (idx.get("by_crate") or {}).get(crate)
    if not rows:
        return "miss", ""
    ri0 = min(r[0] for r in rows)
    same = [r for r in rows if r[0] == ri0]
    if len(same) == 1:
        return "hit", same[0][2]
    mds = [r for r in same if r[1] == 0]
    if len(mds) == 1:
        return "hit", mds[0][2]
    return "tie", ""


def _crate_tie_first(idx: dict, crate: str) -> str:
    """Same crate twice in one root: walk_host_notes order decides (md pass, then chip)."""
    rows = (idx.get("by_crate") or {}).get(crate) or []
    if not rows:
        return ""
    ri0 = min(r[0] for r in rows)
    same = [r for r in rows if r[0] == ri0]
    kind0 = min(r[1] for r in same)
    want = {r[2] for r in same if r[1] == kind0}
    roots = idx.get("roots") or []
    if ri0 >= len(roots):
        return ""
    root = Path(roots[ri0])
    pat = "*.md" if kind0 == 0 else "*.chip"
    orders = idx.setdefault("tie_orders", {})
    key = (ri0, pat)
    order = orders.get(key)
    if order is None:
        order = [str(p) for p in root.rglob(pat)]
        orders[key] = order
    for p_s in order:
        if p_s in want:
            return p_s
    return ""


def _crate_hit_still(idx: dict, path_s: str, crate: str) -> bool:
    try:
        st = os.stat(path_s)
    except OSError:
        return False
    rec = (idx.get("files") or {}).get(path_s)
    if rec is not None and rec[0] == st.st_mtime_ns and rec[1] == st.st_size:
        return rec[2] == crate
    return norm_crate(file_crate(Path(path_s))) == crate


def find_file_by_crate(crate: str) -> Path | None:
    """Any host note whose YAML crate matches. Crate ids are unique."""
    crate = norm_crate(crate)
    if not crate:
        return None
    start = HOSTS_ROOT / START_NAME
    if start.is_file():
        if norm_crate(file_crate(start)) == crate:
            return start
    for attempt in (0, 1):
        idx = _crate_index_ready(force=attempt == 1)
        kind, path_s = _crate_index_pick(idx, crate)
        if kind == "tie":
            path_s = _crate_tie_first(idx, crate)
            if not path_s:
                return _find_file_by_crate_walk(crate)
        if kind == "miss":
            if attempt == 0 and _REQ_MEMO.get() is not None and idx.get("gen") != _CRATE_GEN[0]:
                continue
            return None
        if _crate_hit_still(idx, path_s, crate):
            return Path(path_s)
    return _find_file_by_crate_walk(crate)


def _find_file_by_crate_walk(crate: str) -> Path | None:
    """Original full walk (kept for ties and as the reference)."""
    crate = norm_crate(crate)
    if not crate:
        return None
    roots: list[Path] = []
    for host in discover_hosts().values():
        if host.root.is_dir():
            roots.append(host.root)
    start = HOSTS_ROOT / START_NAME
    if start.is_file():
        if norm_crate(file_crate(start)) == crate:
            return start
    for root in roots:
        if not root.is_dir():
            continue
        for p in walk_host_notes(root):
            if norm_crate(file_crate(p)) == crate:
                return p
    return None


def crates_search(q: str, limit: int = 40, mode: str = "all") -> tuple[int, dict | None, str]:
    """BIOS Crates finder: match crate id / title / path / body across host notes."""
    q = str(q or "").strip()
    mode = str(mode or "all").strip().lower()
    if mode not in ("all", "title", "path", "body", "crate"):
        mode = "all"
    try:
        limit = int(limit or 40)
    except (TypeError, ValueError):
        limit = 40
    limit = max(1, min(limit, 200))
    if not q:
        return 200, {"q": "", "mode": mode, "items": []}, ""

    q_low = q.lower()
    # Hex mode only when the query (minus optional crate. prefix) is pure hex --
    # do not strip letters or "aidm"/"Andy" become "AD" and match every crate.
    hex_raw = q.strip()
    if hex_raw.lower().startswith("crate."):
        hex_raw = hex_raw[6:]
    hex_raw = hex_raw.strip()
    looks_hex = bool(hex_raw) and re.fullmatch(r"[A-Fa-f0-9]+", hex_raw) is not None
    hex_only = hex_raw.upper() if looks_hex else ""
    want_full = norm_crate(q)
    use_hex = mode in ("all", "crate")

    roots: list[tuple[str, Path]] = []
    for name, host in discover_hosts().items():
        if host.root.is_dir():
            roots.append((name, host.root))

    scored: list[tuple[int, str, dict]] = []
    seen: set[str] = set()
    body_max = 200 * 1024
    cidx = _cite_index()  # CITE_CACHE
    rsig = _cite_roots_sig()

    def note_body(p: Path) -> str:
        stamp = _cite_stamp(cidx, p)
        if stamp is None or stamp[1] > body_max:
            return ""
        facts = _cite_facts(p, stamp)
        return facts["body"] if facts["ok"] else ""

    def consider(p: Path) -> None:
        stamp = _cite_stamp(cidx, p)
        if stamp is None and not p.is_file():
            return
        crate = norm_crate(_cite_file_crate(p, stamp))
        if not crate:
            return
        if crate in seen:
            return
        door = _cite_door(p, stamp, rsig)
        title = str((door or {}).get("title") or md_list_label(p) or "").strip()
        pocket = str((door or {}).get("pocket") or "").strip()
        href = str((door or {}).get("href") or "").strip()
        try:
            path_s = p.as_posix()
        except Exception:
            path_s = str(p)
        crate_hex = crate[6:] if crate.lower().startswith("crate.") else crate
        crate_hex = crate_hex.upper()

        score = None
        if use_hex and want_full and crate == want_full:
            score = 0
        elif use_hex and looks_hex and hex_only:
            if crate_hex == hex_only:
                score = 0
            elif crate_hex.startswith(hex_only):
                score = 1
            elif hex_only in crate_hex:
                score = 2
        if score is None:
            if mode == "title":
                if q_low in title.lower():
                    score = 4
                else:
                    return
            elif mode == "path":
                if (
                    q_low in pocket.lower()
                    or q_low in path_s.lower()
                    or q_low in p.name.lower()
                ):
                    score = 5
                else:
                    return
            elif mode == "crate":
                if q_low in crate.lower() or (hex_only and hex_only in crate_hex):
                    score = 3
                else:
                    return
            elif mode == "body":
                body = note_body(p)
                if q_low in body.lower():
                    score = 7
                else:
                    return
            else:
                hay = " ".join(
                    [
                        crate.lower(),
                        title.lower(),
                        pocket.lower(),
                        path_s.lower(),
                        p.name.lower(),
                    ]
                )
                if q_low in crate.lower():
                    score = 3
                elif q_low in title.lower():
                    score = 4
                elif (
                    q_low in pocket.lower()
                    or q_low in path_s.lower()
                    or q_low in p.name.lower()
                ):
                    score = 5
                elif q_low in hay:
                    score = 6
                else:
                    return

        seen.add(crate)
        item = {
            "crate": crate,
            "title": title or p.stem,
            "pocket": pocket,
            "href": href,
            "path": path_s,
        }
        scored.append((score, title.lower(), item))

    start = HOSTS_ROOT / START_NAME
    if start.is_file():
        consider(start)
    for _name, root in roots:
        if not root.is_dir():
            continue
        for p in _cite_walk(cidx, root):
            consider(p)

    scored.sort(key=lambda t: (t[0], t[1], t[2].get("crate") or ""))
    items = [t[2] for t in scored[:limit]]
    return 200, {"q": q, "mode": mode, "items": items}, ""


def print_crate_face(raw_id: str, compact: bool = False) -> str:
    crate = norm_crate(raw_id)
    if not crate:
        return '<span class="pic-miss">[no crate]</span>'
    p = find_file_by_crate(crate)
    if p is None:
        return (
            f'<span class="pic-miss">[no crate: {html.escape(crate)}]</span>'
        )
    if compact:
        return paint_face_ref_compact(p, crate)
    painted = paint_face(p)
    if not painted:
        return ""
    if 'class="face"' in painted and "face-ref" not in painted:
        painted = painted.replace(
            'class="face"', 'class="face face-ref"', 1
        )
    return painted


def print_crate_link(raw_id: str, label: str | None = None) -> str:
    """Plain wiki-style door to a crate — title only, not the face/frame."""
    crate = norm_crate(raw_id)
    if not crate:
        return '<span class="pic-miss">[no crate]</span>'
    door = door_for_crate(crate)
    if door is None:
        return (
            f'<span class="pic-miss">[no crate: {html.escape(crate)}]</span>'
        )
    shown = (label or "").strip() or str(door.get("title") or crate)
    href = str(door.get("href") or crate_href(crate))
    return (
        f'<a class="wiki" href="{html.escape(href, True)}">'
        f"{html.escape(shown)}</a>"
    )


def lookup_slug(qs: dict) -> str:
    raw = str((qs.get("h") or [""])[0] or "").strip().lower()
    raw = strip_native_prefix(raw)  # OIX_PREFIX: oix. or go.
    return raw if raw in (LOOKUP_META_SLUG, LOOKUP_CRATE_SLUG) else ""


def lookup_meta_href(label: str = "", value: str = "") -> str:
    href = "/?h=" + LOOKUP_META_SLUG
    if (label or "").strip():
        href += "&f=" + quote(label.strip())
    if (value or "").strip():
        href += "&v=" + quote(value.strip())
    return href


def lookup_crate_href(crate: str) -> str:
    c = norm_crate(crate)
    return "/?h=" + LOOKUP_CRATE_SLUG + ("&c=" + quote(c) if c else "")


def _lookup_gate(unlocked: set[str] | None):
    """allow(path) -> search row (open page) / {} (off-host file) / None (keep out)."""
    idx = _search_index_ready()
    locks = idx.get("locks") or {}
    by_key: dict[str, dict] = {}
    for path_s, ent in (idx.get("files") or {}).items():
        row = ent[2] if ent else None
        if row is not None:
            by_key[os.path.normcase(path_s)] = row
    searchable: list[tuple[str, Path, str]] = []
    for host in _search_hosts():
        try:
            root = host.root.resolve()
        except OSError:
            continue
        searchable.append((host.name, root, os.path.normcase(str(root))))
    tokens = unlocked or set()
    memo: dict[tuple[str, str], bool] = {}

    def open_room(row: dict) -> bool:
        key = (row["host"], row["folder"])
        if key not in memo:
            lock = _search_lock_for(row, locks)
            memo[key] = not (lock and cw_token(row["host"], lock[0], lock[1]) not in tokens)
        return memo[key]

    def allow(p) -> dict | None:
        if p is None:
            return None
        try:
            here = Path(p).resolve()
        except OSError:
            return None
        is_dir = here.is_dir()
        cands = [here / n for n in (INDEX_NAME, PAPER_NAME, INDEX_LEGACY)] if is_dir else [here]
        for c in cands:
            row = by_key.get(os.path.normcase(str(c)))
            if row is not None:
                return row if (not row.get("hidden") and open_room(row)) else None
        here_n = os.path.normcase(str(here))
        for name, root, root_n in searchable:
            if not _under_root(here_n, root_n):
                continue
            if not is_dir and here.suffix.lower() == ".md":
                return None  # a note the index skips (stash / SKIP folders)
            try:
                rel = (here if is_dir else here.parent).relative_to(root).as_posix()
            except ValueError:
                return None
            rel = "" if rel == "." else rel
            return {"host": name} if open_room({"host": name, "folder": rel}) else None
        for _n, _h, root, root_n in _host_roots_resolved():
            if root is not None and _under_root(here_n, root_n):
                return None  # on a host search leaves out (codes, code.glass, show:false)
        try:
            here.relative_to(HOSTS_ROOT.resolve())
            return None  # loose files on the hosts root (start lobby) stay out like search
        except (OSError, ValueError):
            pass
        return {}

    return allow


def _lookup_catalog(allow) -> list[dict]:
    """Every catalog bag (librarian/detective/developer) on an open page."""
    out: list[dict] = []
    for mouth in LOOKUP_MOUTHS:
        spec = SHELF_KIND.get(mouth)
        cat = CATALOG.get(mouth)
        if not spec or not cat:
            continue
        root = spec["root"]
        if not root.is_dir():
            continue
        try:
            base = root.resolve()
        except OSError:
            continue
        for path in sorted(root.rglob("*.yaml")):
            if path.name.lower() == "_suggest.yaml":
                continue
            try:
                path.resolve().relative_to(base)
            except (OSError, ValueError):
                continue
            obj = catalog_read(path, "", cat["house"])
            pocket = str(obj.get("pocket") or "").strip()
            fields: list[tuple[str, list[str]]] = []
            for f in obj.get("fields") or []:
                if not isinstance(f, dict):
                    continue
                lab = str(f.get("label") or "").strip()
                if not lab:
                    continue
                vals = [str(v).strip() for v in chip_values(f) if str(v).strip()]
                if vals:
                    fields.append((lab, vals))
            if not pocket or not fields:
                continue
            with using_pocket(pocket) as host:
                if host is None:
                    continue
                target = resolve_vault_page(pocket)
                row = allow(target) if target is not None else None
                if row is None:
                    continue
                title = str(row.get("title") or "") or pocket_title(pocket)
                href = str(row.get("href") or "") or href_from_pocket(pocket)
                address = str(row.get("address") or "") or pocket
                crate = norm_crate(str(row.get("crate") or "")) or norm_crate(bag_crate(target))
            out.append(
                {
                    "mouth": mouth,
                    "pocket": pocket,
                    "title": title,
                    "href": href,
                    "address": address,
                    "crate": crate,
                    "fields": fields,
                }
            )
    # ROSEDOC 20261016: cab meta that lives in <slug>.rosedoc/meta.yaml (io/ab/dx)
    rd_house = {"librarian": "io", "detective": "ab", "developer": "dx"}
    for doc in (rosedoc_index().get("docs") or {}).values():
        folder = Path(doc["folder"])
        target = folder / _rd.PAGE
        try:
            row = allow(target)
        except Exception:
            row = None
        if row is None:
            continue
        pocket, href0 = _rd_where(folder)
        for mouth in LOOKUP_MOUTHS:
            sec = (doc.get("meta") or {}).get(rd_house.get(mouth, "")) or {}
            fields = []
            for f in sec.get("fields") or []:
                if not isinstance(f, dict):
                    continue
                lab = str(f.get("label") or "").strip()
                vals = [str(v).strip() for v in chip_values(f) if str(v).strip()]
                if lab and vals:
                    fields.append((lab, vals))
            if not fields:
                continue
            out.append(
                {
                    "mouth": mouth,
                    "pocket": pocket,
                    "title": str(row.get("title") or "") or doc.get("title") or folder.name,
                    "href": str(row.get("href") or "") or href0,
                    "address": str(row.get("address") or "") or pocket,
                    "crate": norm_crate(doc.get("crate") or ""),
                    "fields": fields,
                }
            )
    return out


def _lookup_a(href: str, text: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return f'<a{c} href="{html.escape(href, True)}">{html.escape(text)}</a>'


def _lookup_value_html(label: str, value: str, hit: bool = False) -> str:
    c = norm_crate(value)
    href = lookup_crate_href(c) if c else lookup_meta_href(label, value)
    out = _lookup_a(href, value, "golook-val golook-hit" if hit else "golook-val")
    code = "" if c else cb_value_code(label, value)
    if code:  # CABINET_CITES: a cite value also opens its codebay box
        out += " " + _lookup_a(cb_box_href(code), "\u2192 ^" + code, "golook-val chipcode cbcode")
    return out


def _lookup_join(parts: list[str]) -> str:
    return '<span class="golook-dot"> \u00b7 </span>'.join(parts)


def _lookup_section(kind: str, crumb_tail: str, body: list[str], inline: bool = False) -> str:
    slug = LOOKUP_META_SLUG if kind == "meta" else LOOKUP_CRATE_SLUG
    head = [
        f'<section class="golook golook-{kind}" aria-label="{kind} lookup">',
        _LOOKUP_STYLE,
        '<p class="golook-crumb">' + _lookup_a("/?h=" + slug, POCKET_SCHEME + "." + slug) + crumb_tail + "</p>",
    ]
    s = "\n".join(head + body + ["</section>"])
    # inline: one line, so a _shell.md token stays a single HTML block through markdown
    if inline:
        # a <div> wrapper keeps markdown from wrapping the section in <p>
        return '<div class="golook-door">' + s.replace("\r", " ").replace("\n", " ") + "</div>"
    return s


def lookup_meta_form(label: str = "", value: str = "") -> str:
    return (
        '<form class="golook-form" method="get" action="/">'
        f'<input type="hidden" name="h" value="{LOOKUP_META_SLUG}">'
        f'<input name="f" placeholder="field" value="{html.escape((label or "").strip(), True)}" aria-label="field">'
        f'<input name="v" placeholder="value" value="{html.escape((value or "").strip(), True)}" aria-label="value">'
        "<button>look</button></form>"
    )


def lookup_crate_form(value: str = "") -> str:
    return (
        '<form class="golook-form" method="get" action="/">'
        f'<input type="hidden" name="h" value="{LOOKUP_CRATE_SLUG}">'
        f'<input name="c" placeholder="crate.XXXXXXXXXXXXXXXX" value="{html.escape((value or "").strip(), True)}" aria-label="crate">'
        "<button>look</button></form>"
    )


def _lookup_recent_crates(allow, limit: int = 12) -> str:
    """Newest-touched open pages that carry a crate (search index mtimes; read-only)."""
    files = (_search_index_ready().get("files") or {})
    ranked = sorted(
        ((ent[0], p, ent[2]) for p, ent in files.items() if ent and isinstance(ent[2], dict) and ent[2].get("crate")),  # ROSEDOC: skip #rosedoc extra rows
        key=lambda t: t[0],
        reverse=True,
    )
    rows: list[str] = []
    seen: set[str] = set()
    for _mt, p, row in ranked:
        c = row["crate"]
        if c in seen or str(row.get("host") or "") in (LOOKUP_META_SLUG, LOOKUP_CRATE_SLUG):
            continue
        if allow(p) is None:
            continue
        seen.add(c)
        rows.append(
            '<li class="golook-row">'
            + _lookup_a(lookup_crate_href(c), str(row.get("title") or c), "golook-key")
            + '<span class="golook-n"></span>'
            + f'<span class="golook-wide"><span class="golook-sub">{html.escape(c)}</span> '
            + f'<span class="golook-addr">{html.escape(str(row.get("address") or ""))}</span></span></li>'
        )
        if len(rows) >= limit:
            break
    if not rows:
        return ""
    return "<h2>recently touched crates</h2>" + '<ol class="golook-rows">' + "".join(rows) + "</ol>"


def _lookup_shell(kind: str, crumb_tail: str, body: list[str], chrome: str) -> bytes:
    slug = LOOKUP_META_SLUG if kind == "meta" else LOOKUP_CRATE_SLUG
    return page(
        POCKET_SCHEME + "." + slug,
        _lookup_section(kind, crumb_tail, body),
        "#6e6254",
        "lookup",
        POCKET_SCHEME + "." + slug,
        librarian=False,
        body_class="golook-page",
        chrome=chrome,
    )


def _lookup_meta_parts(
    label: str, value: str, unlocked: set[str] | None = None, with_form: bool = True
) -> tuple:
    """`/?h=lookup.meta&f=<field>&v=<value>` - catalog meta across open pages."""
    label = (label or "").strip()[:200]
    value = (value or "").strip()[:300]
    allow = _lookup_gate(unlocked)
    bags = _lookup_catalog(allow)
    want_f = norm_chip(label) if label else ""
    want_v = norm_chip(value) if value else ""
    out: list[str] = [lookup_meta_form(label, value)] if with_form else []
    tail = ""
    if label:
        tail += '<span class="golook-dot"> / </span>' + _lookup_a(lookup_meta_href(label), label)
    if value:
        tail += '<span class="golook-dot"> = </span>' + html.escape(value)
    if not label and not value:
        fields: dict[str, dict] = {}
        for b in bags:
            for lab, vals in b["fields"]:
                ent = fields.setdefault(norm_chip(lab), {"label": lab, "values": set(), "pages": set()})
                ent["pages"].add(b["href"])
                ent["values"].update(norm_chip(v) for v in vals)
        out.append(f'<h2>{len(fields)} field{"s" if len(fields) != 1 else ""}</h2>')
        if fields:
            out.append('<ol class="golook-rows">')
            for _k, ent in sorted(fields.items(), key=lambda kv: kv[1]["label"].lower()):
                np_, nv = len(ent["pages"]), len(ent["values"])
                out.append(
                    '<li class="golook-row">'
                    + _lookup_a(lookup_meta_href(ent["label"]), ent["label"], "golook-key")
                    + f'<span class="golook-n">{np_}</span>'
                    + f'<span class="golook-sub golook-wide">{np_} page{"s" if np_ != 1 else ""}'
                    + f' \u00b7 {nv} value{"s" if nv != 1 else ""}</span></li>'
                )
            out.append("</ol>")
        else:
            out.append('<p class="golook-empty">no catalog meta on any open page yet.</p>')
    elif label and not value:
        values: dict[str, dict] = {}
        for b in bags:
            for lab, vals in b["fields"]:
                if norm_chip(lab) != want_f:
                    continue
                for v in vals:
                    ent = values.setdefault(norm_chip(v), {"value": v, "pages": {}})
                    ent["pages"].setdefault(b["href"], b["title"])
        out.append(
            f'<h2>{html.escape(label)} \u00b7 {len(values)} value{"s" if len(values) != 1 else ""}</h2>'
        )
        if values:
            out.append('<ol class="golook-rows">')
            for _k, ent in sorted(values.items(), key=lambda kv: kv[1]["value"].lower())[:LOOKUP_ROW_CAP]:
                pages = sorted(ent["pages"].items(), key=lambda kv: str(kv[1]).lower())
                out.append(
                    '<li class="golook-row">'
                    + _lookup_value_html(label, ent["value"])
                    + f'<span class="golook-n">{len(pages)}</span>'
                    + '<span class="golook-wide golook-pages">'
                    + _lookup_join([_lookup_a(h, t) for h, t in pages])
                    + "</span></li>"
                )
            out.append("</ol>")
        else:
            out.append('<p class="golook-empty">no open page carries this field.</p>')
    else:
        hits: list[tuple[dict, str, list[str]]] = []
        for b in bags:
            for lab, vals in b["fields"]:
                if want_f and norm_chip(lab) != want_f:
                    continue
                if not any(norm_chip(v) == want_v for v in vals):
                    continue
                hits.append((b, lab, vals))
        hits.sort(key=lambda h: (h[0]["title"].lower(), h[1].lower()))
        out.append(f'<h2>{len(hits)} page{"s" if len(hits) != 1 else ""}</h2>')
        more: list[str] = []
        if label:
            more.append(_lookup_a(lookup_meta_href(label), "all " + label + " values"))
            more.append(_lookup_a(lookup_meta_href("", value), "this value in any field"))
        if norm_crate(value):
            more.append(_lookup_a(lookup_crate_href(value), "open crate"))
        v_code = cb_value_code(label or "cite", value)
        if v_code:  # CABINET_CITES
            more.append(_lookup_a(cb_box_href(v_code), "open box ^" + v_code, "chipcode cbcode"))
        if more:
            out.append('<p class="golook-sub">' + _lookup_join(more) + "</p>")
        if hits:
            out.append('<ol class="golook-rows">')
            for b, lab, vals in hits[:LOOKUP_ROW_CAP]:
                vals_h = _lookup_join([_lookup_value_html(lab, v, norm_chip(v) == want_v) for v in vals])
                out.append(
                    '<li class="golook-row">'
                    + _lookup_a(b["href"], b["title"], "golook-key")
                    + '<span class="golook-n">'
                    + _lookup_a(lookup_meta_href(lab), lab, "golook-field")
                    + "</span>"
                    + '<span class="golook-wide">'
                    + vals_h
                    + f' <span class="golook-addr">{html.escape(b["address"])}</span></span></li>'
                )
            out.append("</ol>")
        else:
            out.append('<p class="golook-empty">no open page carries this value.</p>')
    chrome = "lookup \u00b7 meta" + (" \u00b7 " + label if label else "") + (" = " + value if value else "")
    return "meta", tail, out, chrome


def peek_esc(text: str) -> str:
    return html.escape(text or "", True).translate(_PEEK_MD_ESC)


def peek_clean_text(body: str) -> str:
    """Markdown note -> plain paragraphs (blank-line separated)."""
    t = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = re.sub(r"\{\{[^{}]*\}\}", " ", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    t = re.sub(r"\[\[([^\]|]*)\|([^\]]*)\]\]", r"\2", t)
    t = re.sub(r"\[\[([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"(?m)^\s{0,3}(#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)", "", t)
    t = re.sub(r"(?<![\w&])#(?=[\w-])", "", t)
    t = re.sub(r"(\*\*|__|\*|_|~~|`)(?=\S)(.+?)(?<=\S)\1", r"\2", t)
    paras = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"\n\s*\n", t)]
    return "\n\n".join(x for x in paras if x)


def _on_codebay(path) -> bool:
    """CODEBAY_HOME: the file sits on the ~hosts/lookup.codebay host."""
    try:
        Path(path).resolve().relative_to((HOSTS_ROOT / "lookup.codebay").resolve())
        return True
    except (OSError, ValueError, TypeError):
        return False


def _lookup_crate_parts(raw: str, unlocked: set[str] | None = None, with_form: bool = True) -> tuple:
    """`/?h=lookup.crate&c=<crate>` - one crate: page, meta, catalog, cards, notes, pins, where attached."""
    raw = (raw or "").strip()[:120]
    crate = norm_crate(raw)
    allow = _lookup_gate(unlocked)
    out: list[str] = [lookup_crate_form(crate or raw)] if with_form else []
    tail = ('<span class="golook-dot"> / </span>' + html.escape(crate)) if crate else ""

    def kv_rows(rows: list[tuple[str, str]]) -> None:
        out.append('<ol class="golook-rows golook-kv">')
        for k_h, v_h in rows:
            out.append(f'<li class="golook-row"><span class="golook-key">{k_h}</span><span>{v_h}</span></li>')
        out.append("</ol>")

    if not crate:
        if raw:
            out.append('<p class="golook-empty">not a crate id.</p>')
        else:
            out.append('<p class="golook-empty">pick a crate: paste a crate id, or open one below.</p>')
            out.append(_lookup_recent_crates(allow))
        return ("crate", tail, out, "lookup \u00b7 crate")
    door = door_for_crate(crate)
    path = door.get("path") if door else None
    row = allow(path) if path is not None else None
    if door is not None and row is None and _on_codebay(path):
        row = {}  # CODEBAY_HOME 20261015: codebay pages are node connectors, so their crates have a home
    if door is not None and row is None:
        out.append('<p class="golook-empty">no open page carries this crate.</p>')
        return ("crate", tail, out, "lookup \u00b7 crate \u00b7 " + crate)
    pocket = str((door or {}).get("pocket") or "")
    meta: dict = {}
    shelves: list[tuple[str, list]] = []
    pins: list[str] = []
    threads: list[dict] = []
    if door is not None:
        title = str(row.get("title") or door.get("title") or crate)
        href = str(row.get("href") or door.get("href") or "")
        out.append('<h1 class="golook-title">' + (_lookup_a(href, title) if href else html.escape(title)) + "</h1>")
        out.append(
            f'<p class="golook-sub">{html.escape(crate)} \u00b7 <span class="golook-addr">{html.escape(str(row.get("address") or pocket))}</span></p>'
        )
        if path is not None and Path(path).suffix.lower() == ".md":
            meta = read_md_meta(Path(path))
        with using_pocket(pocket) as host:
            target = resolve_vault_page(pocket) if host is not None else None
            if target is not None:
                for mouth in LOOKUP_MOUTHS:
                    sp = shelf_file(mouth, target)
                    if sp is None or not sp.is_file():
                        continue
                    obj = catalog_read(sp, pocket, CATALOG[mouth]["house"])
                    fl = [f for f in obj.get("fields") or [] if isinstance(f, dict) and str(f.get("label") or "").strip()]
                    if fl:
                        shelves.append((mouth, fl))
                sp = shelf_file("charlie", target)
                if sp is not None and sp.is_file():
                    blot = blot_read(sp, pocket, "CHARLIE")
                    for t in blot.get("thoughts") or []:
                        w = str(t.get("id") or t.get("leaf") or "").strip()
                        if w:
                            pins.append(w)
                    threads = [t for t in blot.get("threads") or [] if isinstance(t, dict)]
    else:
        out.append(f'<h1 class="golook-title">{html.escape(crate)}</h1>')
        out.append('<p class="golook-sub">not printed on an open page</p>')
    facts = lore_facts_for_path(Path(path)) if path is not None else None
    if facts:
        bits = [html.escape(str(facts.get(k) or "")) for k in ("class", "house") if str(facts.get(k) or "").strip()]
        if bits:
            out.append('<p class="golook-sub">card \u00b7 ' + " \u00b7 ".join(bits) + "</p>")
    rows: list[tuple[str, str]] = []
    for k, v in meta.items():
        kl = str(k).strip().lower()
        if kl in CODEWORD_KEYS or kl in ("crate", "title"):
            continue
        vals = v if isinstance(v, list) else [v]
        parts = []
        for one in vals:
            s = "" if one is None else str(one).strip()
            if not s:
                continue
            parts.append(_lookup_a(lookup_crate_href(s), s) if norm_crate(s) else html.escape(s))
        if parts:
            rows.append((html.escape(str(k)), _lookup_join(parts)))
    if rows:
        out.append("<h2>meta</h2>")
        kv_rows(rows)
    for mouth, fl in shelves:
        out.append(f"<h2>{html.escape(terminal_shown(mouth))} catalog</h2>")
        kv_rows(
            [
                (
                    _lookup_a(lookup_meta_href(str(f.get("label")).strip()), str(f.get("label")).strip()),
                    _lookup_join([_lookup_value_html(str(f.get("label")).strip(), v) for v in chip_values(f)]) or "",
                )
                for f in fl
            ]
        )
    cards: list[str] = []
    for mouth in LOOKUP_MOUTHS + ("charlie",):
        spec = CATALOG.get(mouth)
        if not spec:
            continue
        for card in lore_cards_for(mouth, crate):
            if allow(spec["inbox"] / str(card.get("file") or "")) is None:
                continue
            side = " \u00b7 ".join(x for x in (card.get("class"), card.get("house")) if x)
            cards.append(
                '<li class="golook-row">'
                + _lookup_a(str(card.get("href") or ""), str(card.get("title") or card.get("file")), "golook-key")
                + f'<span class="golook-n">{"born" if card.get("born") else "edge"}</span>'
                + f'<span class="golook-wide">{html.escape(side)}'
                + (f' <span class="golook-sub">{html.escape(str(card.get("line")))}</span>' if card.get("line") else "")
                + "</span></li>"
            )
    for card in mdt_cards_for(crate):  # MDT_FOUND
        side = " \u00b7 ".join(x for x in (card.get("class"), card.get("house"), "mem deck") if x)
        cards.append(
            '<li class="golook-row">'
            + _lookup_a(str(card.get("href") or ""), str(card.get("title") or card.get("file")), "golook-key")
            + '<span class="golook-n">found</span>'
            + f'<span class="golook-wide">{html.escape(side)}'
            + (f' <span class="golook-sub">{html.escape(str(card.get("line")))}</span>' if card.get("line") else "")
            + "</span></li>"
        )
    if cards:
        out.append("<h2>cards \u00b7 lore</h2>")
        out.append('<ol class="golook-rows">' + "".join(cards) + "</ol>")
    notes = _lookup_blotter(crate, allow)
    if notes:
        out.append("<h2>blotter notes</h2>")
        out.append('<ol class="golook-rows">')
        for i, n in enumerate(notes):
            pk = n.get("peek")
            tid = f"peek-blot-{i}"
            link = _lookup_a(n["href"], n["title"], "golook-key") if n["href"] else html.escape(n["title"])
            if pk and n["href"]:
                link = link.replace("<a ", f'<a data-peek="{tid}" ', 1)
            out.append(
                '<li class="golook-row">'
                + link
                + (blotter_peek_template(tid, pk) if pk and n["href"] else "")
                + f'<span class="golook-n">{html.escape(n["bank"][:3])}</span>'
                + f'<span class="golook-addr golook-wide">{html.escape(n["address"])}'
                + ("" if n["born"] else " \u00b7 edge")
                + "</span></li>"
            )
        out.append("</ol>")
        if any(n.get("peek") and n["href"] for n in notes):
            out.append(BLOTTER_PEEK_JS)
    if pins or threads:
        # CRATE_BINS 20261009: words row as before; threads binned (relation / word / list).
        tl = [
            tuple(str(t.get(x) or "").strip() for x in ("from", "rel", "to"))
            for t in threads
        ]
        tl = [t for t in tl if t[0] or t[2]]
        out.append(
            "<h2>pinned"
            + (crate_bins_toggle_html() if tl else "")
            + "</h2>"
        )
        prow: list[tuple[str, str]] = []
        if pins:
            prow.append(("words", _lookup_join([_lookup_a(tag_href(w), w) for w in pins])))
        if prow:
            kv_rows(prow)
        if tl:
            out.append(crate_bins_html(tl))
    attached: list[str] = []
    try:
        faces = faces_of_crate(crate)
    except Exception:
        faces = []
    for d in faces:
        r = allow(d.get("path"))
        if r is None:
            continue
        attached.append(
            '<li class="golook-row">'
            + _lookup_a(str(r.get("href") or d.get("href") or ""), str(r.get("title") or d.get("title") or ""), "golook-key")
            + '<span class="golook-n">face</span>'
            + f'<span class="golook-addr golook-wide">{html.escape(str(r.get("address") or d.get("pocket") or ""))}</span></li>'
        )
    for b in _lookup_catalog(allow):
        for lab, vals in b["fields"]:
            if any(norm_crate(v) == crate for v in vals) and b["crate"] != crate:
                attached.append(
                    '<li class="golook-row">'
                    + _lookup_a(b["href"], b["title"], "golook-key")
                    + '<span class="golook-n">meta</span>'
                    + '<span class="golook-wide">'
                    + _lookup_a(lookup_meta_href(lab), lab, "golook-field")
                    + f' <span class="golook-addr">{html.escape(b["address"])}</span></span></li>'
                )
    out.append("<h2>attached on</h2>")
    if attached:
        out.append('<ol class="golook-rows">' + "".join(attached) + "</ol>")
    else:
        out.append('<p class="golook-empty">not printed or named on another open page.</p>')
    return ("crate", tail, out, "lookup \u00b7 crate \u00b7 " + crate)


def crate_bins_toggle_html() -> str:
    btns = "".join(
        f'<button type="button" class="crate-bin-btn" data-crate-bin="{k}"'
        + (' aria-pressed="true"' if k == "rel" else ' aria-pressed="false"')
        + f">{html.escape(lab)}</button>"
        for k, lab in CRATE_BIN_MODES
    )
    return '<span class="crate-bin-toggle" role="group" aria-label="bin threads">' + btns + "</span>"


def crate_bins_html(tl: list[tuple[str, str, str]], href_fn=None) -> str:
    href_fn = href_fn or tag_href  # TAGS_PLAIN 20261009: tag pages pass tag_page_href

    def word_a(w: str, cls: str) -> str:
        return _lookup_a(href_fn(w), w, cls) if w else '<span class="crate-bin-none">\u2014</span>'

    def rel_h(r: str) -> str:
        return '<span class="crate-bin-rel">' + html.escape(r or "\u2014") + "</span>"

    # from-word -> relation -> [targets] (pin order, deduped)
    tree: dict[str, dict[str, list[str]]] = {}
    shown: dict[str, str] = {}
    for a, r, b in tl:
        ka = a.lower()
        shown.setdefault(ka, a)
        rels = tree.setdefault(ka, {})
        tos = rels.setdefault(r, [])
        if b and b.lower() not in {x.lower() for x in tos}:
            tos.append(b)
    keys = sorted(tree, key=lambda k: (k == "", k))

    def chips(tos: list[str]) -> str:
        return '<span class="crate-bin-chips">' + "".join(word_a(b, "crate-bin-chip") for b in tos) + "</span>"

    def rels_of(ka: str) -> list[str]:
        return sorted(tree[ka], key=lambda r: (r == "", r.lower()))

    # (A) by relation
    rel_rows = []
    for ka in keys:
        for r in rels_of(ka):
            tos = tree[ka][r]
            rel_rows.append(
                '<li class="crate-bin">'
                + '<span class="crate-bin-head">' + word_a(shown[ka], "crate-bin-from")
                + '<span class="crate-bin-sep"> \u00b7 </span>' + rel_h(r) + "</span>"
                + chips(tos)
                + f'<span class="crate-bin-n">{len(tos)}</span>'
                + "</li>"
            )
    rel_block = '<ul class="crate-bin-list crate-bins-rel">' + "".join(rel_rows) + "</ul>"
    # (B) by starting word
    cards = []
    for ka in keys:
        n = sum(len(v) for v in tree[ka].values())
        inner = "".join(
            '<li class="crate-bin-relrow">' + rel_h(r) + chips(tree[ka][r]) + "</li>"
            for r in rels_of(ka)
        )
        cards.append(
            '<li class="crate-bin-card">'
            + '<p class="crate-bin-card-head">' + word_a(shown[ka], "crate-bin-from")
            + f'<span class="crate-bin-n">{n}</span></p>'
            + '<ul class="crate-bin-card-rels">' + inner + "</ul></li>"
        )
    word_block = '<ul class="crate-bin-cards crate-bins-word">' + "".join(cards) + "</ul>"
    # list: the old one-row-per-thread view, pin order
    flat = "".join(
        '<li class="golook-row"><span class="golook-key">thread</span><span>'
        + (_lookup_a(href_fn(a), a) if a else "")
        + f' <span class="golook-dot">\u2014{html.escape(r)}\u2192</span> '
        + (_lookup_a(href_fn(b), b) if b else "")
        + "</span></li>"
        for a, r, b in tl
    )
    list_block = '<ol class="golook-rows golook-kv crate-bins-list">' + flat + "</ol>"
    return (
        '<div class="crate-bins" data-crate-bin-mode="rel">'
        + rel_block + word_block + list_block
        + "</div>" + CRATE_BINS_JS
    )


def cb_view_toggle_html(cur: str, plain_href: str, bureau_href: str, docked: bool = False) -> str:
    def one(k: str, href: str) -> str:
        on = ' aria-current="true"' if k == cur else ""
        return f'<a class="tags-view-opt" data-cb-view="{k}" href="{html.escape(href, True)}"{on}>{k}</a>'

    cls = "tags-view-toggle cb-view-toggle" + (" is-docked" if docked else "")
    return (
        f'<nav class="{cls}" aria-label="codebay view">'
        + one("plain", plain_href)
        + '<span class="tags-view-dot"> \u00b7 </span>'
        + one("bureau", bureau_href)
        + "</nav>"
        + CB_VIEW_JS
    )


def _cb_box_text(paper: Path) -> str:
    """The box's own writing, rendered, minus the '# {{code}}' heading line."""
    try:
        meta, src = parse_fm(paper.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return ""
    lines = (src or "").replace("\r\n", "\n").split("\n")
    while lines and (not lines[0].strip() or lines[0].strip() in ("# {{code}}", "# {{title}}")):
        lines.pop(0)
    text = "\n".join(lines).strip()
    if not text:
        return ""
    try:
        return fill_slots(md_lite(text, paper.parent), paper.parent, auto=False, crumb_rel="", meta=meta)
    except Exception:
        return "<p>" + html.escape(text) + "</p>"


def cb_box_paper(rel_n: str) -> Path | None:
    """An existing codebay box page (index.md, kind: code) under the codebay root, else None."""
    root = codes_host_root()
    rel_n = (rel_n or "").replace("\\", "/").strip("/")
    if root is None or not rel_n or ".." in rel_n.split("/"):
        return None
    here = root / rel_n
    paper = here / PAPER_NAME if here.is_dir() else here
    try:
        paper.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    if not paper.is_file() or paper.name.lower() != PAPER_NAME.lower():
        return None
    try:
        meta = parse_fm(paper.read_text(encoding="utf-8", errors="replace"))[0]
    except OSError:
        return None
    if str(meta.get("kind") or "").strip().lower() != "code":
        return None
    return paper


def cb_desk_html(rel_n: str, paper: Path) -> str:
    """The codebay box desk: the shared {{editable}} desk, dressed as box insights."""
    try:
        text = paper.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    body = ed_parts(text)["body"]
    code = cb_page_code(rel_n, {}) or rel_n
    shown = _cb_box_text(paper) if body.strip() else ""
    view = shown or (
        '<p class="cb-desk-empty">nothing written in this box yet. Click here (or write) to start: '
        "what is ^" + html.escape(code) + ", where did it show up, what do you know?</p>"
    )
    return ed_desk_html(codes_host_slug(), rel_n.strip("/"), paper, view,
                        kicker="insights \u00b7 ^" + code,
                        placeholder="what do you know about ^" + code + "?", extra_class="is-box")


def cb_desk_inject(blob: bytes, desk: bytes) -> bytes:
    """Seat the desk in the box card: it replaces the paper's own rendered writing
    (between the card's <h1> and its first .blot), else sits before the look-through."""
    blob = blob.replace(b"<html ", b'<html data-codebay-box="1" ', 1)
    card = blob.find(b'<div class="card">')
    h1 = blob.find(b"</h1>", card) if card != -1 else -1
    blot = blob.find(b'<div class="blot">', h1) if h1 != -1 else -1
    if card != -1 and h1 != -1 and blot != -1:
        h1 += len(b"</h1>")
        return blob[:h1] + desk + blob[blot:]
    at = blob.find(b'<div class="look-wrap">')
    if at != -1:
        return blob[:at] + desk + blob[at:]
    at = blob.find(b'<main id="browserWindow">')
    if at != -1:
        at += len(b'<main id="browserWindow">')
        return blob[:at] + desk + blob[at:]
    return blob


def cb_plain_page(rel_n: str, toggle: str) -> bytes:
    slug = codes_host_slug()
    root = codes_host_root()
    rel_n = (rel_n or "").strip("/")
    parts = [x for x in rel_n.split("/") if x and x.lower() not in ("index.md", "_shell.md")]
    crumb = _lookup_a("/?h=" + quote(slug) + "&view=plain", POCKET_SCHEME + "." + slug)
    acc: list[str] = []
    for part in parts:
        acc.append(part)
        crumb += '<span class="golook-dot"> / </span>' + _lookup_a(
            "/?h=" + quote(slug) + "&p=" + quote("/".join(acc), safe="/") + "&view=plain", part
        )
    out: list[str] = [
        '<section class="golook golook-codebay tags-plain cb-plain" aria-label="codebay">',
        _LOOKUP_STYLE,
        '<div class="tags-plain-top"><p class="golook-crumb">' + crumb + "</p>" + toggle + "</div>",
        '<div class="tags-plain-search">' + code_search_form() + "</div>",
    ]
    title = "codebay"
    if root is None or not root.is_dir():
        out.append('<h1 class="golook-title">codebay</h1><p class="golook-empty">no oix.lookup.codebay host yet.</p>')
    elif not parts:
        banks = [k for k in sorted(root.iterdir(), key=lambda k: k.name.upper())
                 if k.is_dir() and re.fullmatch(r"[A-Za-z]{1,12}", k.name)]
        n_box = 0
        for k in banks:
            try:
                n_box += sum(1 for _ in k.rglob(PAPER_NAME))
            except OSError:
                pass
        out.append('<h1 class="golook-title">codebay</h1>')
        out.append('<p class="golook-sub tags-plain-counts">' + f"{len(banks)} bank{'' if len(banks) == 1 else 's'} \u00b7 {n_box} box{'' if n_box == 1 else 'es'}" + "</p>")
        out.append("<h2>banks</h2>")
        out.append(cb_banks_block())
        out.append("<h2>tree</h2>")
        rows = []
        for k in banks:
            b = k.name.upper()
            rows.append(
                '<li><a class="chipcode cbcode" href="' + html.escape(cb_href(b), True) + '">' + html.escape(b) + "</a>"
                + _cb_tree_html(k, b, []) + "</li>"
            )
        out.append('<ul class="cb-tree cb-tree-top">' + "".join(rows) + "</ul>" if rows else '<p class="golook-empty">no banks yet.</p>')
    else:
        here = root / rel_n
        paper = here / PAPER_NAME if here.is_dir() else here
        meta: dict = {}
        if paper.is_file():
            try:
                meta = parse_fm(paper.read_text(encoding="utf-8", errors="replace"))[0]
            except OSError:
                meta = {}
        code = cb_page_code(rel_n, meta)
        cbp = cb_parse(code)
        exists = paper.is_file()
        title = "^" + code if code else parts[-1]
        out.append('<h1 class="golook-title">' + html.escape(title) + "</h1>")
        sub: list[str] = []
        if cbp is not None:
            reg = cb_registry().get(cbp["bank"]) or {}
            if reg.get("meaning"):
                sub.append(str(reg["meaning"]))
            sub.append("glass bank" if cbp["glass"] else "hand bank")
        crate = norm_crate(str(meta.get("crate") or "")) if exists else ""
        kids = []
        if here.is_dir():
            try:
                kids = sorted((k for k in here.iterdir() if k.is_dir() and not stash_name(k.name)), key=lambda k: k.name.lower())
            except OSError:
                kids = []
        sub.append(f"{len(kids)} inside")
        if crate:
            sub.insert(0, crate)
        out.append('<p class="golook-sub tags-plain-counts">' + html.escape(" \u00b7 ".join(sub)) + "</p>")
        if not exists:
            out.append(
                '<p class="golook-empty">this box is empty: nothing on disk at '
                + html.escape(POCKET_SCHEME + "." + slug + "/" + rel_n) + " yet.</p>"
            )
            if code:
                out.append(
                    '<p><a class="chipcode cbcode is-missing" href="' + html.escape(cb_touch_href(code), True)
                    + '">start ^' + html.escape(code) + "</a> makes an index.md box at every level.</p>"
                )
        else:
            text = _cb_box_text(paper)
            if text:
                out.append("<h2>box</h2>")
                out.append('<div class="tags-plain-insight">' + text + "</div>")
        out.append("<h2>inside</h2>")
        if kids and cbp is not None:
            rows = []
            for k in kids:
                kc = cbp["bank"] + "-" + ".".join(list(cbp["levels"]) + [k.name])
                t, first = _cb_first_line(k / PAPER_NAME)
                try:
                    n_in = sum(1 for x in k.iterdir() if x.is_dir() and not stash_name(x.name))
                except OSError:
                    n_in = 0
                wide = " \u00b7 ".join(x for x in ((t if t and t != k.name else ""), first) if x)
                rows.append(
                    '<li class="golook-row">'
                    + _lookup_a(cb_href(kc) + "&view=plain", k.name, "golook-key")
                    + f'<span class="golook-n">{n_in} inside</span>'
                    + f'<span class="golook-wide">{html.escape(wide)}</span></li>'
                )
            out.append(_tags_rows(rows))
        else:
            out.append('<p class="golook-empty">no boxes inside yet.</p>')
        if cbp is not None:
            bank_dir = _cb_child(root, cbp["bank"])
            tree = _cb_tree_html(bank_dir, bank_dir.name.upper(), []) if bank_dir.is_dir() else ""
            out.append("<h2>tree \u00b7 " + html.escape(cbp["bank"]) + "</h2>")
            out.append(tree or '<p class="golook-empty">no boxes in this bank yet.</p>')
        out.append("<h2>cited as</h2>")
        hits = notes_with_chip(code) if code else []
        if hits:
            rows = []
            for h in hits:
                rows.append(
                    '<li class="golook-row">'
                    + _lookup_a(str(h.get("href") or ""), str(h.get("title") or "note"), "golook-key")
                    + '<span class="golook-n">cite</span>'
                    + f'<span class="golook-addr golook-wide">{html.escape(str(h.get("pocket") or ""))}</span></li>'
                )
            out.append(_tags_rows(rows))
        else:
            out.append('<p class="golook-empty">nothing has cited this address yet.</p>')
    out.append("</section>")
    return page(
        title,
        "\n".join(out),
        "#3a5a6e",
        "lookup",
        POCKET_SCHEME + "." + slug + ("/" + rel_n if rel_n else ""),
        librarian=False,
        body_class="golook-page cb-plain-page",
        chrome="codebay \u00b7 " + title if title != "codebay" else "codebay",
    )


def lookup_meta_page(label: str, value: str, unlocked: set[str] | None = None) -> bytes:
    """Built-in `/?h=lookup.meta` page (used when no ~hosts/lookup.meta folder exists)."""
    kind, tail, out, chrome = _lookup_meta_parts(label, value, unlocked)
    return _lookup_shell(kind, tail, out, chrome)


def lookup_crate_page(raw: str, unlocked: set[str] | None = None) -> bytes:
    """Built-in `/?h=lookup.crate` page (used when no ~hosts/lookup.crate folder exists)."""
    kind, tail, out, chrome = _lookup_crate_parts(raw, unlocked)
    return _lookup_shell(kind, tail, out, chrome)


def lookup_meta_block(label: str = "", value: str = "", unlocked: set[str] | None = None, with_form: bool = True) -> str:
    """{{metalook}}: the lookup.meta body for f/v (field index when empty)."""
    kind, tail, out, _chrome = _lookup_meta_parts(label, value, unlocked, with_form)
    return _lookup_section(kind, tail, out, inline=True)


def lookup_crate_block(raw: str = "", unlocked: set[str] | None = None, with_form: bool = True) -> str:
    """{{cratelook}}: the lookup.crate body for c= (pick box + recent crates when empty)."""
    kind, tail, out, _chrome = _lookup_crate_parts(raw, unlocked, with_form)
    return _lookup_section(kind, tail, out, inline=True)


def lookup_fill_tokens(body: str) -> str:
    """{{metasearch}} {{metalook}} {{cratesearch}} {{cratelook}} for fill_slots."""
    st = _LOOKUP_Q.get() or {}
    f, v, c = str(st.get("f") or ""), str(st.get("v") or ""), str(st.get("c") or "")
    unlocked = st.get("unlocked")
    apart = "{{metasearch}}" in body
    if apart:
        body = body.replace("{{metasearch}}", lookup_meta_form(f, v))
    if "{{metalook}}" in body:
        body = body.replace("{{metalook}}", lookup_meta_block(f, v, unlocked, with_form=not apart))
    apart = "{{cratesearch}}" in body
    if apart:
        body = body.replace("{{cratesearch}}", lookup_crate_form(norm_crate(c) or c))
    if "{{cratelook}}" in body:
        body = body.replace("{{cratelook}}", lookup_crate_block(c, unlocked, with_form=not apart))
    return body
