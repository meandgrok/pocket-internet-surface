"""OIX component: notes_blotter. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


@dataclass(frozen=True)
class BlotterBank:
    """Page-level slip shelf: detective blotter, or librarian twin."""

    slug: str
    kind: str
    environment: str
    mouth: str
    q_name: str
    look_mark: str
    look_miss: str
    search_ph: str
    search_btn: str
    # DEV_SHELF_FULLNOTES: shelf dress, off unless a bank opts in.
    # ref_compact - the page a shelf hangs on prints as a slim outlink, not its full face
    # faces_full  - shelf slips print their full rendered note body, not a snippet card
    ref_compact: bool = False
    faces_full: bool = False


def blotter_spec(bank: str = "detective") -> BlotterBank:
    return BLOTTER_BANKS.get((bank or "").strip().lower()) or BLOTTER_BANKS["detective"]


def blotter_root(bank: str = "detective") -> Path:
    spec = blotter_spec(bank)
    if spec.slug == "detective":
        return DETECTIVE_HOST
    if spec.slug == "librarian":
        return LIBRARIAN_HOST
    if spec.slug == "developer":
        return DEVELOPER_HOST
    return HOSTS_ROOT / spec.slug


def blotter_bank_for_path(path: Path) -> str:
    try:
        here = path.resolve()
    except OSError:
        return "detective"
    for name in BLOTTER_BANKS:
        root = blotter_root(name)
        try:
            here.relative_to(root.resolve())
            return name
        except (OSError, ValueError):
            continue
    return "detective"


def blotter_shelf_spec(folder: Path | None) -> BlotterBank | None:
    """Bank whose root holds this folder - None off the blotters (no detective fallback)."""
    if folder is None:
        return None
    try:
        here = folder.resolve()
    except OSError:
        return None
    for name, spec in BLOTTER_BANKS.items():
        try:
            here.relative_to(blotter_root(name).resolve())
            return spec
        except (OSError, ValueError):
            continue
    return None


def is_blotter_note(meta: dict | None, bank: str | None = None) -> bool:
    meta = meta or {}
    kind = str(meta.get("kind") or "").strip().lower()
    env = str(meta.get("environment") or "").strip().lower()
    src = norm_crate(str(meta.get("source_crate") or ""))
    if bank:
        spec = blotter_spec(bank)
        return kind == spec.kind or (env == spec.environment and bool(src))
    kinds = {b.kind for b in BLOTTER_BANKS.values()}
    envs = {b.environment for b in BLOTTER_BANKS.values()}
    return kind in kinds or (env in envs and bool(src))


def hunt_case_rel(target: Path, bank: str = "detective") -> str:
    """Folder under the blotter host for slips born on this page."""
    spec = blotter_spec(bank)
    root = blotter_root(bank)
    host = host_for_path(target)
    name = host.name if host is not None else (active_host() or "start")
    if name == spec.slug:
        here = target.parent if target.is_file() else target
        try:
            rel = here.resolve().relative_to(root.resolve()).as_posix()
        except (OSError, ValueError):
            rel = ""
        return rel.strip("/")
    ctx = using_host(host) if host is not None else using_host(None)
    with ctx:
        key = pocket_key(target)
    _host, rel = split_pocket(key)
    rel = (rel or "").replace("\\", "/").strip("/")
    reserved = {n.lower() for n in RESERVED_NOTES}
    if rel.lower().endswith(".md"):
        parent, leaf = (rel.rsplit("/", 1) if "/" in rel else ("", rel))
        if leaf.lower() in reserved:
            rel = parent
        else:
            rel = (parent + "/" + Path(leaf).stem).strip("/")
    return (name + "/" + rel).strip("/")


def hunt_unique_path(folder: Path, fname: str) -> Path:
    dest = folder / fname
    if not dest.exists():
        return dest
    stem = Path(fname).stem
    for i in range(2, 80):
        cand = folder / f"{stem}-{i}.md"
        if not cand.exists():
            return cand
    return folder / f"{stem}-{int(time.time())}.md"


def hunt_note_href(rel: str, bank: str = "detective") -> str:
    spec = blotter_spec(bank)
    host = get_host(spec.slug)
    if host is None:
        return "/?h=" + quote(spec.slug)
    with using_host(host):
        return page_href(rel)


def iter_hunt_notes(bank: str = "detective") -> list[Path]:
    root = blotter_root(bank)
    if not root.is_dir():
        return []
    hide = {n.lower() for n in RESERVED_NOTES}
    out: list[Path] = []
    for p in root.rglob("*.md"):
        parts = p.relative_to(root).parts
        if any(part in SKIP or stash_name(part) for part in parts):
            continue
        if p.name.lower() in hide:
            continue
        out.append(p)
    return out


def hunt_thought_body(body: str) -> str:
    lines = (body or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].strip() == "# {{title}}":
        i += 1
        if i < len(lines) and not lines[i].strip():
            i += 1
    return "\n".join(lines[i:]).strip()


def hunt_path_for_crate(crate: str, bank: str = "detective") -> Path | None:
    want = norm_crate(crate)
    if not want:
        return None
    for p in iter_hunt_notes(bank):
        meta = read_md_meta(p)
        if norm_crate(str(meta.get("crate") or "")) == want:
            return p
    return None


def hunt_created_at(path: Path, meta: dict | None = None) -> int:
    raw = str((meta or {}).get("tps") or "").strip()
    try:
        at = int(float(raw))
        if at > 0:
            return at
    except (TypeError, ValueError):
        pass
    try:
        return int(path.stat().st_mtime)
    except OSError:
        return 0


def hunt_record(path: Path, bank: str | None = None) -> dict | None:
    if not path.is_file():
        return None
    use = bank or blotter_bank_for_path(path)
    root = blotter_root(use)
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
    at = hunt_created_at(path, meta)
    when = tps_when(at) if at else ""
    return {
        "title": title,
        "href": hunt_note_href(rel, use),
        "rel": rel,
        "crate": norm_crate(str(meta.get("crate") or "")),
        "source_crate": norm_crate(str(meta.get("source_crate") or "")),
        "from": str(meta.get("from") or "").strip(),
        "mindset": str(meta.get("mindset") or "").strip(),
        "at": at,
        "when": when,
        "body": hunt_thought_body(body or ""),
        "snippet": " ".join(
            ln
            for ln in (body or "").splitlines()
            if ln.strip() and ln.strip() != "# {{title}}"
        )[:180],
    }


def hunts_for_crate(crate: str, bank: str = "detective") -> list[dict]:
    want = norm_crate(crate)
    if not want:
        return []
    hits: list[dict] = []
    for p in iter_hunt_notes(bank):
        meta = read_md_meta(p)
        src = norm_crate(str(meta.get("source_crate") or ""))
        edges = [
            norm_crate(x) for x in parse_flow_list(str(meta.get("edges") or ""))
        ]
        if src != want and want not in edges:
            continue
        rec = hunt_record(p, bank)
        if rec:
            hits.append(rec)
    hits.extend(rec for _f, _n, rec in rosedoc_notes_for(bank, crate=want))  # ROSEDOC_WIRE: cabinet.notes
    hits.sort(key=lambda h: int(h.get("at") or 0), reverse=True)
    return hits[:80]


def hunt_search_notes(q: str, bank: str = "detective") -> list[dict]:
    needle = (q or "").strip().lower()
    if not needle:
        return []
    hits: list[dict] = []
    for p in iter_hunt_notes(bank):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        meta, body = parse_fm(text)
        blob = " ".join(
            [
                str(meta.get("title") or ""),
                str(meta.get("mindset") or ""),
                str(meta.get("from") or ""),
                body or "",
            ]
        ).lower()
        if needle not in blob:
            continue
        rec = hunt_record(p, bank)
        if rec:
            hits.append(rec)
    hits.extend(rec for _f, _n, rec in rosedoc_notes_for(bank, q=needle))  # ROSEDOC_WIRE: cabinet.notes
    hits.sort(key=lambda h: int(h.get("at") or 0), reverse=True)
    return hits[:40]


def hunt_search_form(bank: str = "detective") -> str:
    spec = blotter_spec(bank)
    q = html.escape(_HUNT_Q.get() or "", True)
    return (
        '<form class="tag-search" method="get" action="/">'
        + '<input type="hidden" name="h" value="'
        + html.escape(spec.slug, True)
        + '">'
        + '<input type="search" name="'
        + html.escape(spec.q_name, True)
        + '" value="'
        + q
        + '" placeholder="'
        + html.escape(spec.search_ph, True)
        + '" '
        + 'autocomplete="off" spellcheck="false">'
        + '<button type="submit">'
        + html.escape(spec.search_btn)
        + "</button>"
        + "</form>"
    )


def paint_hunt_slip_meta(hit: dict) -> str:
    """When / mindset / from — same strip search results use."""
    parts: list[str] = ['<div class="hunt-slip-meta">']
    when = str(hit.get("when") or "").strip()
    if when:
        parts.append('<time class="hunt-when">' + html.escape(when) + "</time>")
    mind = str(hit.get("mindset") or "").strip()
    if mind:
        parts.append('<span class="hunt-mind">' + html.escape(mind) + "</span>")
    frm = str(hit.get("from") or "").strip()
    if frm:
        parts.append('<span class="hit-from">' + html.escape(frm) + "</span>")
    parts.append("</div>")
    if len(parts) == 2:
        return ""
    return "".join(parts)


# DEV_SHELF_FULLNOTES: full=True (faces_full shelves) - body is the whole
# rendered note and the card wears hunt-slip-full.
def paint_hunt_slip(
    hit: dict,
    n: int = 1,
    *,
    link_title: bool = True,
    body: str | None = None,
    full: bool = False,
) -> str:
    """One blotter slip card — shared by hunt search, shelf faces, and open pages."""
    n = ((int(n) - 1) % 3) + 1
    href = html.escape(str(hit.get("href") or ""), True)
    title = html.escape(str(hit.get("title") or "slip"))
    klass = f"hunt-slip hunt-slip-n{n}" + (" hunt-slip-full" if full else "")
    parts: list[str] = [
        f'<article class="{klass}">',
    ]
    if link_title and href:
        parts.append(f'<a class="hunt-slip-title" href="{href}">{title}</a>')
    else:
        parts.append(f'<span class="hunt-slip-title">{title}</span>')
    snip = (body if body is not None else str(hit.get("snippet") or "")).strip()
    if snip:
        # body may already be HTML (open page); snippets stay escaped
        if body is not None:
            parts.append('<div class="hunt-slip-body">' + snip + "</div>")
        else:
            parts.append('<p class="hunt-slip-body">' + html.escape(snip) + "</p>")
    parts.append(paint_hunt_slip_meta(hit))
    parts.append("</article>")
    return "".join(parts)


def hunt_slip_full_body(path: Path) -> str | None:
    """DEV_SHELF_FULLNOTES: a shelf slip's whole note, rendered like its open page.

    Same md_lite + fill_slots pass the open-slip view uses; the leading <h1>
    (# {{title}}) is dropped because the card prints its own linked title.
    None -> caller falls back to the snippet card.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(active_vault()).as_posix()
    except (OSError, ValueError):
        return None
    meta, body = parse_fm(text)
    tok = _FACES_FULL_DEPTH.set(_FACES_FULL_DEPTH.get() + 1)
    try:
        inner = fill_slots(
            md_lite(body, path.parent), path.parent, auto=False, crumb_rel=rel, meta=meta
        )
    except Exception:
        return None
    finally:
        _FACES_FULL_DEPTH.reset(tok)
    inner = inner.replace("{{uses}}", "").replace("{{bags}}", "")
    raw = (inner or "").strip()
    m = re.match(r"(<h1\b[^>]*>)(.*?)(</h1>)", raw, re.I | re.S)
    if m:
        raw = raw[m.end() :].strip()
    return raw


def wrap_hunt_open_page(inner: str, hit: dict) -> str:
    """Open slip: title + body like search, mindset strip under the thought."""
    meta = paint_hunt_slip_meta(hit)
    raw = (inner or "").lstrip()
    m = re.match(r"(<h1\b[^>]*>)(.*?)(</h1>)", raw, re.I | re.S)
    if m:
        title_html = m.group(2)
        rest = raw[m.end() :]
        return (
            '<article class="hunt-slip hunt-slip-open hunt-slip-n1">'
            + '<span class="hunt-slip-title">'
            + title_html
            + "</span>"
            + rest
            + meta
            + "</article>"
        )
    return (
        '<article class="hunt-slip hunt-slip-open hunt-slip-n1">'
        + raw
        + meta
        + "</article>"
    )


def hunt_look_block(bank: str = "detective") -> str:
    spec = blotter_spec(bank)
    q = (_HUNT_Q.get() or "").strip()
    if active_host() != spec.slug:
        return ""
    if not q:
        return ""
    hits = hunt_search_notes(q, bank)
    if not hits:
        return (
            '<div class="huntlook taglook-empty">'
            + spec.look_miss
            + html.escape(q)
            + "</div>"
        )
    items: list[str] = []
    for i, hit in enumerate(hits):
        items.append("<li>" + paint_hunt_slip(hit, n=(i % 3) + 1) + "</li>")
    return (
        '<div class="huntlook">'
        '<div class="huntlook-mark">'
        + html.escape(spec.look_mark)
        + "</div>"
        "<ul>"
        + "".join(items)
        + "</ul></div>"
    )


def hunt_ensure_case_paper(
    folder: Path,
    source_crate: str = "",
    bank: str = "detective",
    face_crate: str = "",
) -> None:
    """Page shelf paper: source page face (if known) + slips in this folder only."""
    spec = blotter_spec(bank)
    try:
        root = blotter_root(bank).resolve()
        here = folder.resolve()
        if here == root:
            return
        here.relative_to(root)
    except (OSError, ValueError):
        return
    paper = folder / PAPER_NAME
    if paper.is_file():
        return
    crate = mint_crate_id()
    src = norm_crate(source_crate)
    face = norm_crate(face_crate) or src
    lines = [
        "---",
        "crate: " + crate,
        "title: " + yaml_scalar(folder.name),
        # ENV-STAMP-FIX 20261009: no environment: on pages. The coat comes from the cabinet
        # host's _shell.md / ~readme; page_fallback_env() covers hosts with none.
    ]
    if src:
        lines.append("source_crate: " + src)
    lines.extend(["---", ""])
    if face:
        lines.append("{{face:" + face + "}}")
        lines.append("")
    lines.append("{{faces}}")
    lines.append("")
    try:
        paper.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    except OSError:
        return


def hunt_shelf_rel_from_label(from_label: str) -> str:
    """Map a slip `from:` label to a go.detective-relative page shelf path."""
    s = (from_label or "").strip().replace("\\", "/")
    s = strip_native_prefix(s)  # OIX_PREFIX: oix. or go.
    s = s.strip("/")
    if not s:
        return ""
    low = s.lower()
    for leaf in ("/index.md", "/_shell.md", "/_index.md"):
        if low.endswith(leaf):
            return s[: -len(leaf)].strip("/")
    if low.endswith(".md"):
        parent, leaf = (s.rsplit("/", 1) if "/" in s else ("", s))
        return (parent + "/" + Path(leaf).stem).strip("/")
    return s


def hunt_migrate_page_shelves() -> dict:
    """Move hall-flat hunt slips into page shelves using `from` / source_crate."""
    moved = 0
    skipped = 0
    ensured = 0
    errors: list[str] = []
    for p in list(iter_hunt_notes()):
        meta = read_md_meta(p)
        kind = str(meta.get("kind") or "").strip().lower()
        src = norm_crate(str(meta.get("source_crate") or ""))
        if kind != "hunt" and not src:
            skipped += 1
            continue
        from_label = str(meta.get("from") or "").strip()
        shelf = hunt_shelf_rel_from_label(from_label)
        if not shelf and src:
            src_file = find_file_by_crate(src)
            if src_file is not None:
                shelf = hunt_case_rel(src_file)
        if not shelf:
            skipped += 1
            continue
        dest_folder = DETECTIVE_HOST.joinpath(*shelf.split("/"))
        try:
            same = p.parent.resolve() == dest_folder.resolve()
        except OSError:
            same = False
        if same:
            before = (dest_folder / PAPER_NAME).is_file()
            hunt_ensure_case_paper(dest_folder, source_crate=src)
            if not before and (dest_folder / PAPER_NAME).is_file():
                ensured += 1
            skipped += 1
            continue
        try:
            dest_folder.mkdir(parents=True, exist_ok=True)
            dest = hunt_unique_path(dest_folder, p.name)
            shutil.move(str(p), str(dest))
            hunt_ensure_case_paper(dest_folder, source_crate=src)
            moved += 1
            ensured += 1
        except OSError as exc:
            errors.append(f"{p}: {exc}")
    return {"moved": moved, "skipped": skipped, "ensured": ensured, "errors": errors}


def hunt_add(
    pocket_raw: str, title: str, body: str, mindset: str = "", bank: str = "detective"
) -> tuple[int, dict | None, str]:
    """Mint a thought slip on the blotter host, hanging on the page you were on."""
    spec = blotter_spec(bank)
    root = blotter_root(bank)
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    mindset = (mindset or "").replace("\r\n", " ").replace("\r", " ").strip()
    if len(body) > LEAF_MAX:
        return 413, None, "thought too long"
    if len(title) > 120:
        title = title[:120].rstrip()
    if not title:
        title = (body.split("\n", 1)[0].strip() if body else "")[:80]
    if not title:
        return 400, None, "need a thought"
    fname = note_filename(title)
    if not fname:
        return 400, None, "bad name"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        target = resolve_vault_page(pocket_raw)
        if target is None:
            return 400, None, "not a vault page"
        _rd_folder = rosedoc_page_of(target)
        if _rd_folder is not None:  # ROSEDOC_WIRE: the note goes in the package's cabinet.notes
            rosedoc_ensure_crate(_rd_folder)
            note = _rd.add_note(_rd_folder, _BANK_HOUSE.get(bank, "ab"), title, body, classification=mindset)
            rosedoc_index_bump()
            obj = catalog_view(spec.mouth, target) or {"hunts": [], "fields": [], "lore": []}
            obj["hunt"] = rosedoc_note_record(_rd_folder, note, bank)
            return 200, obj, ""
        src_file = crate_file_for(target) or (target if target.is_file() else None)
        if src_file is None:
            return 400, None, "no crate on this page"
        source_crate = ensure_crate(src_file)
        if not source_crate:
            return 400, None, "no crate on this page"
        src_meta = read_md_meta(src_file) if src_file.is_file() else {}
        face_crate = source_crate
        nested = norm_crate(str(src_meta.get("source_crate") or ""))
        if nested and is_blotter_note(src_meta):
            face_crate = nested
        case_rel = hunt_case_rel(target, bank)
        from_label = (POCKET_SCHEME + "." + case_rel) if case_rel else (lore_from_room(target) or "")
        at = int(time.time())
        own = mint_crate_id()
        folder = root.joinpath(*case_rel.split("/")) if case_rel else root
        folder.mkdir(parents=True, exist_ok=True)
        hunt_ensure_case_paper(
            folder, source_crate=source_crate, bank=bank, face_crate=face_crate
        )
        dest = hunt_unique_path(folder, fname)
        lines = [
            "---",
            "crate: " + own,
            "title: " + yaml_scalar(title),
            "kind: " + spec.kind,
            # ENV-STAMP-FIX 20261009: was "environment: " + spec.environment (hunt/stacks/developer),
            # which beat the host shell forever. kind: still marks the slip.
            "source_crate: " + source_crate,
            "edges: [" + source_crate + "]",
            "from: " + yaml_scalar(from_label),
            "tps: " + str(at),
        ]
        if mindset:
            lines.append("mindset: " + yaml_scalar(mindset))
        lines.extend(["---", "", "# {{title}}", ""])
        if body:
            lines.append(body)
            lines.append("")
        with LBR_LOCK:
            write_note(dest, "\n".join(lines))
        blot_host = get_host(spec.slug)
        rec = None
        if blot_host is not None:
            with using_host(blot_host):
                tps_stamp_quiet(dest, "created", at)
                rec = hunt_record(dest, bank)
        if rec is None:
            rec = hunt_record(dest, bank)
        obj = catalog_view(spec.mouth, target)
        if obj is None:
            obj = {"hunts": [], "fields": [], "lore": []}
        obj["hunt"] = rec or {
            "title": title,
            "href": hunt_note_href(
                dest.relative_to(root.resolve()).as_posix(), bank
            ),
        }
        return 200, obj, ""


def hunt_blot(pocket_raw: str, bank: str = "detective") -> dict:
    spec = blotter_spec(bank)
    with using_pocket(pocket_raw) as host:
        target = resolve_vault_page(pocket_raw) if host is not None else None
        obj = catalog_view(spec.mouth, target) if target is not None else None
    if obj is None:
        obj = {"hunts": [], "fields": [], "lore": []}
    return obj


def hunt_drop_sidecars(dest: Path, bank: str = "detective") -> None:
    spec = blotter_spec(bank)
    blot_host = get_host(spec.slug)
    if blot_host is None:
        return
    with using_host(blot_host):
        for kind in ("tps", "librarian", "detective", "charlie", "developer"):
            y = shelf_file(kind, dest)
            if y is not None and y.is_file():
                try:
                    y.unlink()
                except OSError:
                    pass


def hunt_prune_empty(folder: Path, bank: str = "detective") -> None:
    stop = blotter_root(bank).resolve()
    try:
        cur = folder.resolve()
    except OSError:
        return
    while cur != stop:
        try:
            if not cur.is_dir() or any(cur.iterdir()):
                break
            parent = cur.parent
            cur.rmdir()
            cur = parent
        except OSError:
            break


def hunt_save(
    pocket_raw: str,
    crate: str,
    title: str,
    body: str,
    mindset: str = "",
    bank: str = "detective",
) -> tuple[int, dict | None, str]:
    spec = blotter_spec(bank)
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    mindset = (mindset or "").replace("\r\n", " ").replace("\r", " ").strip()
    if len(body) > LEAF_MAX:
        return 413, None, "thought too long"
    if len(title) > 120:
        title = title[:120].rstrip()
    if not title:
        title = (body.split("\n", 1)[0].strip() if body else "")[:80]
    if not title:
        return 400, None, "need a thought"
    if str(crate or "").strip().startswith("n-"):  # ROSEDOC_WIRE: a note in cabinet.notes
        hit = rosedoc_find_note(crate)
        if hit is None:
            return 404, None, "no such slip"
        folder, _notes, _i = hit
        with _rd.lock_for(folder):
            notes = _rd.read_notes(folder)
            for n in notes:
                if n.get("note_id") == str(crate).strip():
                    n["title"] = title
                    n["body"] = body
                    if mindset:
                        n["classification"] = mindset
                    else:
                        n.pop("classification", None)
                    note = n
                    break
            else:
                return 404, None, "no such slip"
            _rd.write_notes(folder, notes)
        rosedoc_index_bump()
        obj = hunt_blot(pocket_raw, bank)
        obj["hunt"] = rosedoc_note_record(folder, note, bank)
        return 200, obj, ""
    dest = hunt_path_for_crate(crate, bank)
    if dest is None:
        return 404, None, "no such slip"
    try:
        text = dest.read_text(encoding="utf-8")
    except OSError:
        return 404, None, "no such slip"
    meta, _old = parse_fm(text)
    own = norm_crate(str(meta.get("crate") or crate))
    source_crate = norm_crate(str(meta.get("source_crate") or ""))
    edges_raw = str(meta.get("edges") or "").strip()
    if not edges_raw and source_crate:
        edges_raw = "[" + source_crate + "]"
    from_label = str(meta.get("from") or "").strip()
    at = hunt_created_at(dest, meta)
    fname = note_filename(title)
    if not fname:
        return 400, None, "bad name"
    lines = [
        "---",
        "crate: " + own,
        "title: " + yaml_scalar(title),
        "kind: " + spec.kind,
    ]
    # ENV-STAMP-FIX 20261009: never add environment: on save; keep one the slip already carries.
    old_env = env_name(str(meta.get("environment") or "")) or ""
    if old_env:
        lines.append("environment: " + old_env)
    if source_crate:
        lines.append("source_crate: " + source_crate)
    if edges_raw:
        lines.append("edges: " + edges_raw)
    if from_label:
        lines.append("from: " + yaml_scalar(from_label))
    if at:
        lines.append("tps: " + str(at))
    if mindset:
        lines.append("mindset: " + yaml_scalar(mindset))
    lines.extend(["---", "", "# {{title}}", ""])
    if body:
        lines.append(body)
        lines.append("")
    new_text = "\n".join(lines)
    want = dest.parent / fname
    with LBR_LOCK:
        if want.resolve() != dest.resolve():
            fresh = hunt_unique_path(dest.parent, fname)
            hunt_drop_sidecars(dest, bank)
            write_note(fresh, new_text)
            try:
                dest.unlink()
            except OSError:
                pass
            dest = fresh
            blot_host = get_host(spec.slug)
            if blot_host is not None and at:
                with using_host(blot_host):
                    tps_stamp_quiet(dest, "created", at)
        else:
            write_note(dest, new_text)
    rec = hunt_record(dest, bank)
    obj = hunt_blot(pocket_raw, bank)
    obj["hunt"] = rec or {"title": title}
    return 200, obj, ""


def hunt_drop(
    pocket_raw: str, crate: str, bank: str = "detective"
) -> tuple[int, dict | None, str]:
    if str(crate or "").strip().startswith("n-"):  # ROSEDOC_WIRE: a note in cabinet.notes
        hit = rosedoc_find_note(crate)
        if hit is None:
            return 404, None, "no such slip"
        folder = hit[0]
        with _rd.lock_for(folder):
            notes = [n for n in _rd.read_notes(folder) if n.get("note_id") != str(crate).strip()]
            _rd.write_notes(folder, notes)
        rosedoc_index_bump()
        return 200, hunt_blot(pocket_raw, bank), ""
    dest = hunt_path_for_crate(crate, bank)
    if dest is None:
        return 404, None, "no such slip"
    folder = dest.parent
    hunt_drop_sidecars(dest, bank)
    try:
        dest.unlink()
    except OSError:
        return 500, None, "could not drop"
    hunt_prune_empty(folder, bank)
    obj = hunt_blot(pocket_raw, bank)
    return 200, obj, ""


def bullet_key(inner: str) -> str:
    return BULLET_KEYS.get((inner or "").strip(), "")


def parse_bullet_line(line: str) -> dict | None:
    """Obsidian `- [x] text` or bujo `- x text`. Unknown brackets stay ordinary lists."""
    m = BULLET_BRACKET_RE.match(line)
    if m:
        key = bullet_key(m.group(3))
        if not key:
            return None
        return {
            "style": "bracket",
            "inner": m.group(3),
            "key": key,
            "lead": m.group(1) + m.group(2),
            "gap": m.group(4),
            "rest": m.group(5),
        }
    m = BULLET_BARE_RE.match(line)
    if m:
        key = bullet_key(m.group(3))
        if not key:
            return None
        return {
            "style": "bare",
            "inner": m.group(3),
            "key": key,
            "lead": m.group(1) + m.group(2),
            "gap": " ",
            "rest": m.group(4),
        }
    return None


def format_bullet_line(parsed: dict, inner: str) -> str:
    rest = parsed.get("rest") or ""
    lead = parsed.get("lead") or "- "
    if parsed.get("style") == "bracket":
        gap = parsed.get("gap") if parsed.get("gap") is not None else " "
        if rest and not gap:
            gap = " "
        return f"{lead}[{inner}]{gap}{rest}".rstrip()
    if rest:
        return f"{lead}{inner} {rest}".rstrip()
    return f"{lead}{inner}".rstrip()


def bullet_li_html(
    text: str, cls: str, eid: str, mark: str, index: int | None, inline
) -> str:
    classes = ["bullet", f"is-{mark}"]
    if cls:
        classes.append(cls)
    bits = [f'class="{html.escape(" ".join(classes), True)}"']
    if eid:
        bits.append(f'id="{html.escape(eid, True)}"')
    bits.append(f'data-mark="{html.escape(mark, True)}"')
    if index is not None:
        bits.append(f'data-i="{index}"')
        bits.append('role="checkbox"')
        bits.append(f'aria-checked="{"true" if mark == "done" else "false"}"')
        bits.append('tabindex="0"')
    return f"<li {' '.join(bits)}>" + inline(text) + "</li>"


def iter_toggle_bullets(body: str):
    """Same skip rules as md_lite: fences, quotes, tables. Yields (line_index, parsed)."""
    fence = False
    for i, line in enumerate((body or "").replace("\r\n", "\n").split("\n")):
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if line.lstrip().startswith(">") or line.lstrip().startswith("|"):
            continue
        parsed = parse_bullet_line(line)
        if parsed and parsed["key"] in BULLET_TOGGLE:
            yield i, parsed


def toggle_nth_bullet(body: str, index: int) -> tuple[str, bool]:
    lines = (body or "").replace("\r\n", "\n").split("\n")
    for n, (i, parsed) in enumerate(iter_toggle_bullets(body)):
        if n != index:
            continue
        inner = "x" if parsed["key"] == "task" else "."
        lines[i] = format_bullet_line(parsed, inner)
        return "\n".join(lines), True
    return body, False


def bullet_toggle(pocket_raw: str, index) -> tuple[int, dict | None, str]:
    try:
        n = int(index)
    except (TypeError, ValueError):
        return 400, None, "no such bullet"
    if n < 0:
        return 400, None, "no such bullet"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _bullet_toggle(pocket_raw, n)


def _bullet_toggle(pocket_raw: str, index: int) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = page_note_file(target)
    if dest is None or not dest.is_file() or dest.suffix.lower() != ".md":
        return 400, None, "not a note"
    with LBR_LOCK:
        try:
            text = dest.read_text(encoding="utf-8-sig")
        except OSError:
            return 500, None, "could not read note"
        raw = note_text(text)
        head, body = "", raw
        if raw.startswith("---\n"):
            end = raw.find("\n---\n", 4)
            if end >= 0:
                head = raw[: end + 5]
                body = raw[end + 5 :]
        new_body, found = toggle_nth_bullet(body, index)
        if not found:
            return 404, None, "no such bullet"
        out = head + new_body
        if not out.endswith("\n"):
            out += "\n"
        try:
            dest.write_text(out, encoding="utf-8")
        except OSError:
            return 500, None, "could not write note"
    return 200, {"ok": True, "i": index}, ""


def _lookup_blotter(crate: str, allow) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for bank in BLOTTER_BANKS:
        root = blotter_root(bank)
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*.md")):
            if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                continue
            key = os.path.normcase(str(p))
            if key in seen:
                continue
            meta = read_md_meta(p)
            if not is_blotter_note(meta, bank):
                continue
            src = norm_crate(str(meta.get("source_crate") or ""))
            try:
                edges = lore_edge_crates(meta)
            except Exception:
                edges = []
            if src != crate and crate not in edges:
                continue
            seen.add(key)
            row = allow(p)
            if row is None:
                continue
            door = door_for_path(p) or {}
            out.append(
                {
                    "bank": bank,
                    "title": str(row.get("title") or door.get("title") or p.stem),
                    "href": str(row.get("href") or door.get("href") or ""),
                    "address": str(row.get("address") or door.get("pocket") or ""),
                    "born": src == crate,
                    "peek": blotter_peek_data(p, bank),  # BLOTTER_PEEK 20261009
                }
            )
    for bank in BLOTTER_BANKS:  # ROSEDOC_WIRE: cabinet.notes of the rosedoc with this crate
        for folder, _n, rec in rosedoc_notes_for(bank, crate=crate):
            if allow(folder / _rd.PAGE) is None:
                continue
            out.append(
                {
                    "bank": bank,
                    "title": rec["title"],
                    "href": rec["href"],
                    "address": rec["from"],
                    "born": True,
                    "peek": rosedoc_note_peek(rec, bank),
                }
            )
    return out


def blotter_peek_data(path: Path, bank: str) -> dict | None:
    try:
        rec = hunt_record(path, bank)
    except Exception:
        rec = None
    if not rec:
        return None
    text = peek_clean_text(str(rec.get("body") or ""))
    cut = len(text) > PEEK_BODY_MAX
    if cut:
        text = text[:PEEK_BODY_MAX].rsplit(" ", 1)[0].rstrip(" ,.;:") + "\u2026"
    fields = []
    for key in ("mindset", "from"):
        v = str(rec.get(key) or "").strip()
        if v and len(v) <= PEEK_FIELD_MAX:
            fields.append((key, v))
    return {
        "title": str(rec.get("title") or path.stem),
        "cabinet": terminal_shown(bank),
        "when": str(rec.get("when") or ""),
        "fields": fields,
        "text": text,
    }


def blotter_peek_template(tid: str, pk: dict) -> str:
    head = (
        '<span class="peek-head"><span class="peek-title">' + peek_esc(pk["title"]) + "</span>"
        + '<span class="peek-cab">' + peek_esc(pk["cabinet"]) + "</span></span>"
    )
    meta = ""
    if pk.get("when"):
        meta += '<span class="peek-when">' + peek_esc(pk["when"]) + "</span>"
    if pk.get("fields"):
        meta += "".join(
            '<span class="peek-field"><span class="peek-k">' + peek_esc(k) + '</span> <span class="peek-v">' + peek_esc(v) + "</span></span>"
            for k, v in pk["fields"]
        )
    if meta:
        meta = '<span class="peek-meta">' + meta + "</span>"
    paras = [x for x in (pk.get("text") or "").split("\n\n") if x]
    body = (
        '<span class="peek-body">' + "".join('<span class="peek-p">' + peek_esc(x) + "</span>" for x in paras) + "</span>"
        if paras
        else '<span class="peek-body peek-empty">no words on this note yet</span>'
    )
    return f'<template class="peek-tpl" id="{tid}">' + head + meta + body + "</template>"
