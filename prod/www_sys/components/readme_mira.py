"""OIX component: readme_mira. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def readme_dest_for_folder(folder: Path) -> Path | None:
    """README_IN_FOLDER 20261015: a folder's README.md lives in that folder's root (MIRA reads/mints it there).
    ROAM hosts are skipped (20261015): no room letter for an exterior folder."""
    host = _CURRENT_HOST.get()
    if host is not None and (host.kind == "roam" or host_is_exterior(host)):
        return None
    try:
        vault = active_vault().resolve()
        page = folder.resolve()
    except OSError:
        return None
    if not is_vault_root(page):
        try:
            page.relative_to(vault)
        except ValueError:
            return None
    dest = page / "README.md"
    if (page / SKY_LETTER).is_file():  # SKYSHARED: README.sky first
        dest = page / SKY_LETTER
    elif not dest.is_file() and new_pages_kind() == "sky":  # a letter not yet minted: new_pages picks the kind
        dest = page / SKY_LETTER
    if ".." in dest.parts:
        return None
    return dest


def readme_resolve(target: Path) -> tuple[Path, Path] | None:
    """Room letter. Nearest existing README.md walking up; else the nearest _index."""
    folder = nearest_index_folder(target)
    if folder is None:
        return None
    nearest_dest = readme_dest_for_folder(folder)
    if nearest_dest is None:
        return None
    try:
        vault = active_vault().resolve()
        cur = folder.resolve()
    except OSError:
        return None
    while True:
        dest = readme_dest_for_folder(cur)
        if dest is not None and dest.is_file():
            return cur, dest
        if is_vault_root(cur):
            return folder, nearest_dest
        parent = cur.parent
        if parent == cur:
            return folder, nearest_dest
        try:
            parent.relative_to(vault)
        except ValueError:
            return folder, nearest_dest
        cur = parent


def readme_get(pocket_raw: str) -> tuple[int, dict | None, str]:
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_get(pocket_raw)


def _readme_get(pocket_raw: str) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    found = readme_resolve(target)
    if found is None:
        host = _CURRENT_HOST.get()
        if host is not None and (host.kind == "roam" or host_is_exterior(host)):
            # ROAM_QUIET_README 20261015: roam rooms get a quiet empty letter (no file read or made)
            folder = nearest_index_folder(target) or (target if target.is_dir() else target.parent)
            return 200, _readme_payload(folder, folder / "README.md", "", target), ""
        return 400, None, "not a vault page"
    folder, dest = found
    body = ""
    if dest.is_file():
        try:
            body = dest.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read room letter"
    return 200, _readme_payload(folder, dest, body, target), ""


def readme_put(pocket_raw: str, body: str) -> tuple[int, dict | None, str]:
    body = note_text(body or "")
    if len(body) > README_MAX:
        return 413, None, "room letter too long"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_put(pocket_raw, body)


def _readme_put(pocket_raw: str, body: str) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    found = readme_resolve(target)
    if found is None:
        return 400, None, "not a vault page"
    folder, dest = found
    with LBR_LOCK:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body, encoding="utf-8")
    obj = _readme_payload(folder, dest, body, target)
    return 200, obj, ""


def _letter_font_slugs() -> set[str]:
    """Known --font-* slugs from mats/styles/fonts.css (cached)."""
    global _LETTER_FONT_SLUGS
    if _LETTER_FONT_SLUGS is not None:
        return _LETTER_FONT_SLUGS
    slugs: set[str] = set()
    path = STYLES / "fonts.css"
    try:
        css = path.read_text(encoding="utf-8")
    except OSError:
        css = ""
    for m in re.finditer(r"--font-([\w-]+)\s*:", css):
        slugs.add(m.group(1).lower())
    if "bitter" not in slugs:
        slugs.add("bitter")
    _LETTER_FONT_SLUGS = slugs
    return slugs


def resolve_letter_font(name: str | None) -> str:
    """Map room-letter FM font: to a fonts.css slug; blank/unknown -> bitter."""
    raw = str(name or "").strip().lower()
    if not raw:
        return _LETTER_FONT_DEFAULT
    raw = raw.replace(" ", "").replace("_", "-")
    while raw.startswith("--"):
        raw = raw[2:]
    while raw.startswith("font-"):
        raw = raw[5:]
    raw = raw.strip("-")
    if not raw:
        return _LETTER_FONT_DEFAULT
    if raw in _letter_font_slugs():
        return raw
    return _LETTER_FONT_DEFAULT


def _readme_payload(folder: Path, dest: Path, body: str, target: Path) -> dict:
    pocket = pocket_key(folder)
    here_folder = nearest_index_folder(target) or folder
    here_dest = readme_dest_for_folder(here_folder)
    meta, md_body = parse_fm(body or "")
    letter_font = resolve_letter_font(meta.get("font") if meta else None)
    obj = {
        "house": "BIOS",
        "pocket": pocket,
        "crate": page_crate(folder),
        "body": body,
        "body_html": md_lite(md_body, here_folder),
        "letter_font": letter_font,
        "route": pocket,
        "face": "room",
        "local_letter": bool(here_dest and here_dest.is_file()),
    }
    page = page_note_payload(target)
    if page is not None:
        obj["page"] = page
    coat = coat_payload(target, dest)
    if coat is not None:
        obj["coat"] = coat
    obj["chip_guest"] = is_guest_paper_path(target)
    return obj


def readme_page_put(
    pocket_raw: str, headers: str, markdown: str, which: str = ""
) -> tuple[int, dict | None, str]:
    headers = (headers or "").replace("\r\n", "\n").replace("\r", "\n")
    markdown = (markdown or "").replace("\r\n", "\n").replace("\r", "\n")
    if len(headers) + len(markdown) > README_MAX:
        return 413, None, "page too long"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_page_put(pocket_raw, headers, markdown, which)


def _readme_page_put(
    pocket_raw: str, headers: str, markdown: str, which: str = ""
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = page_note_file(target, which)
    if dest is None:
        return 400, None, "no page file"
    if is_guest_paper_path(dest):
        return 400, None, "guest chip"
    found = readme_resolve(target)
    if found is None:
        return 400, None, "not a vault page"
    folder, room_dest = found
    mint = False
    with LBR_LOCK:
        try:
            old = dest.read_text(encoding="utf-8")
        except OSError:
            old = ""
        live = file_crate(dest) if dest.is_file() else ""
        if not live:
            live = str(parse_fm(old)[0].get("crate") or "").strip()
        text = join_note(headers, markdown)
        if live and not is_rosedoc_page(dest):  # ROSEDOC_WIRE: a rosedoc's crate stays in rosedoc.yaml
            text = force_crate_line(text, live)
        elif is_rosedoc_page(dest):
            text = drop_fm_key(text, "crate")[0]
        # ENV-STAMP-FIX 20261009: environment lives on _shell.md / ~readme only. A page save
        # may keep or edit an environment: the file already had, never add one.
        env_dropped = False
        if dest.name.lower() != SHELL_FILE_NAME.lower():
            old_env = str(parse_fm(old)[0].get("environment") or "").strip()
            if not old_env:
                text, env_dropped = drop_fm_key(text, "environment")
        dest.parent.mkdir(parents=True, exist_ok=True)
        write_note(dest, text)
        mint = not live
        room_body = ""
        if room_dest.is_file():
            try:
                room_body = room_dest.read_text(encoding="utf-8")
            except OSError:
                room_body = ""
    if mint:
        ensure_crate(dest)
    obj = _readme_payload(folder, room_dest, room_body, target)
    page = page_note_payload(target, which)
    if page is not None:
        obj["page"] = page
    obj["face"] = "page"
    if env_dropped:
        obj["note"] = "environment: belongs on the shell or room letter - not kept on the page"
    return 200, obj, ""


def readme_note_rename(
    pocket_raw: str, new_title: str, which: str = ""
) -> tuple[int, dict | None, str]:
    """Rename the open page file from the BIOS face. Keeps crate + body."""
    new_title = (new_title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not new_title:
        return 400, None, "need a name"
    fname = note_filename(new_title)
    if not fname:
        return 400, None, "bad name"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_note_rename(pocket_raw, fname, which, new_title)


def _readme_note_rename(
    pocket_raw: str, fname: str, which: str, new_title: str
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = page_note_file(target, which)
    if dest is None or not dest.is_file():
        return 400, None, "no page file"
    if is_guest_paper_path(dest):
        return 400, None, "guest chip"
    if dest.name.lower() in {n.lower() for n in RESERVED_NOTES}:
        return 400, None, "reserved page"
    if is_rosedoc_page(dest):  # ROSEDOC_WIRE: renaming a rosedoc page moves its package
        pkg = dest.parent
        new_stem = rosedoc_free_stem(pkg.parent, rosedoc_slug(new_title) or Path(fname).stem, mine=pkg)
        if not new_stem:
            return 409, None, "could not name the page"
        found = readme_resolve(pkg)
        if found is None:
            return 400, None, "not a vault page"
        room_folder, room_dest = found
        with LBR_LOCK:
            try:
                pkg = rosedoc_rename(pkg, new_stem, new_title)
            except OSError:
                return 500, None, "could not rename"
        out = pkg / _rd.PAGE
        room_body = ""
        if room_dest.is_file():
            try:
                room_body = room_dest.read_text(encoding="utf-8")
            except OSError:
                room_body = ""
        obj = _readme_payload(room_folder, room_dest, room_body, out)
        page = page_note_payload(out, which)
        if page is not None:
            obj["page"] = page
        obj["face"] = "page"
        obj["file"] = pkg.name
        obj["href"] = page_href(pkg.relative_to(active_vault()).as_posix())
        obj["pocket"] = pocket_key(out)
        return 200, obj, ""
    folder = dest.parent
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    new_path = folder / fname
    try:
        same = new_path.resolve() == dest.resolve()
    except OSError:
        same = False
    if not same:
        try:
            for p in folder.iterdir():
                if p.name.lower() == fname.lower() and p.resolve() != dest.resolve():
                    return 409, None, "already a page by that name"
        except OSError:
            return 500, None, "could not read folder"
    found = readme_resolve(target if same else dest)
    if found is None:
        # resolve against current dest
        found = readme_resolve(dest)
    if found is None:
        return 400, None, "not a vault page"
    room_folder, room_dest = found
    with LBR_LOCK:
        try:
            text = dest.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read page"
        meta = parse_fm(text)[0]
        live_title = str(meta.get("title") or "").strip()
        if not live_title or live_title == dest.stem:
            text = patch_fm_keys(text, {"title": yaml_scalar(new_title)})
        if same:
            dest.write_text(text, encoding="utf-8")
            out = dest
        else:
            if new_path.exists() and new_path.resolve() != dest.resolve():
                return 409, None, "already a page by that name"
            # Windows case-only rename via temp
            if dest.name.lower() == fname.lower() and dest.name != fname:
                mid = folder / (fname + ".__renaming__")
                if mid.exists():
                    return 500, None, "rename busy"
                dest.replace(mid)
                mid.replace(new_path)
            else:
                dest.replace(new_path)
            new_path.write_text(text, encoding="utf-8")
            out = new_path
            rename_page_shelves(dest, out)
        room_body = ""
        if room_dest.is_file():
            try:
                room_body = room_dest.read_text(encoding="utf-8")
            except OSError:
                room_body = ""
    rel = out.relative_to(active_vault()).as_posix()
    obj = _readme_payload(room_folder, room_dest, room_body, out)
    page = page_note_payload(out, which)
    if page is not None:
        obj["page"] = page
    obj["face"] = "page"
    obj["file"] = out.name
    obj["href"] = page_href(rel)
    obj["pocket"] = pocket_key(out)
    return 200, obj, ""


def readme_note_add(pocket_raw: str, title: str) -> tuple[int, dict | None, str]:
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "need a name"
    fname = note_filename(title)
    if fname is None:
        stem = note_stem(title)
        if stem and (stem + ".md").lower() in {n.lower() for n in RESERVED_NOTES}:
            return 400, None, "that's paper or shell â€” Keep on page"
        return 400, None, "need a name"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_note_add(pocket_raw, title, fname)


def _readme_note_add(
    pocket_raw: str, title: str, fname: str
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    folder = clay_folder(target)
    if folder is not None and _rd.is_rosedoc(folder):  # ROSEDOC_WIRE: beside the package, not in it
        folder = folder.parent
    if folder is None or not folder.is_dir():
        return 400, None, "not a vault page"
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    dest = folder / fname
    # ROSEDOC_WIRE: folder = slug of the Title; a clash gets -2, -3
    stem = rosedoc_free_stem(folder, rosedoc_slug(title) or Path(fname).stem)
    if not stem:
        return 409, None, "could not name the page"
    crate = mint_crate_id()
    text = (
        "---\n"
        "crate: " + crate + "\n"
        "title: " + yaml_scalar(title) + "\n"
        "---\n\n"
        "# {{title}}\n"
    )
    page_file = _rd.PAGE
    if new_pages_kind() == "sky":  # SKYSHARED: mypi.yaml new_pages: sky (default) mints file.sky
        text = text.replace("# {{title}}\n", "# <field: title>\n")
        page_file = ROSE_SKY
    with LBR_LOCK:  # ROSEDOC_WIRE: the new page is a <slug>.rosedoc package
        try:
            pkg = rosedoc_mint_page(folder, stem, title, crate, text, page_file)
        except FileExistsError:
            return 409, None, "already a page by that name"
        except OSError:
            return 500, None, "could not write"
        dest = pkg / page_file
    rel = pkg.relative_to(active_vault()).as_posix()
    return 200, {
        "file": pkg.name,
        "href": page_href(rel),
        "pocket": pocket_key(dest),
        "crate": crate,
    }, ""


def readme_folder_rename(pocket_raw: str, title: str) -> tuple[int, dict | None, str]:
    """Rename the hall (folder) you are standing in from the BIOS."""
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "need a name"
    stem = note_stem(title)
    if not stem or WIN_DEVICE.match(stem):
        return 400, None, "need a name"
    if stem.lower() in {n.lower().removesuffix(".md") for n in RESERVED_NOTES}:
        return 400, None, "reserved name"
    if stem.startswith(".") or stem.startswith("~"):
        return 400, None, "name can't start with . or ~"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_folder_rename(pocket_raw, title, stem)


def _readme_folder_rename(
    pocket_raw: str, title: str, stem: str
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    folder = clay_folder(target)
    if folder is None or not folder.is_dir():
        return 400, None, "not a vault page"
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    try:
        vault = active_vault().resolve()
        folder_r = folder.resolve()
    except OSError:
        return 500, None, "could not resolve folder"
    if folder_r == vault:
        return 400, None, "can't rename the host root"
    parent = folder.parent
    dest = parent / stem
    try:
        same = dest.resolve() == folder_r
    except OSError:
        same = False
    if not same:
        try:
            for p in parent.iterdir():
                if p.name.lower() == stem.lower() and p.resolve() != folder_r:
                    return 409, None, "already something by that name"
        except OSError:
            return 500, None, "could not read parent"
    # standing relative path (file or dir) for href rewrite after move
    try:
        old_folder_rel = folder_r.relative_to(vault).as_posix()
        if target.is_file():
            old_stand_rel = target.resolve().relative_to(vault).as_posix()
        else:
            old_stand_rel = old_folder_rel
    except (ValueError, OSError):
        return 500, None, "not inside vault"
    with LBR_LOCK:
        try:
            if same:
                out = folder
            elif folder.name.lower() == stem.lower() and folder.name != stem:
                mid = parent / (stem + ".__renaming__")
                if mid.exists():
                    return 500, None, "rename busy"
                folder.rename(mid)
                mid.rename(dest)
                out = dest
            else:
                if dest.exists():
                    return 409, None, "already something by that name"
                folder.rename(dest)
                out = dest
        except OSError:
            return 500, None, "could not rename folder"
        # best-effort: rewrite old hall path prefix in notes under this vault
        try:
            new_folder_rel = out.resolve().relative_to(vault).as_posix()
        except (ValueError, OSError):
            new_folder_rel = stem
        if old_folder_rel != new_folder_rel:
            _rewrite_folder_refs(vault, old_folder_rel, new_folder_rel)
    # new standing href
    if old_stand_rel == old_folder_rel:
        new_stand = new_folder_rel
    elif old_stand_rel.startswith(old_folder_rel + "/"):
        new_stand = new_folder_rel + old_stand_rel[len(old_folder_rel) :]
    else:
        new_stand = new_folder_rel
    return 200, {
        "ok": True,
        "folder": out.name,
        "title": title,
        "href": page_href(new_stand, is_dir=not str(new_stand).lower().endswith((".md", ".chip", ".canvas"))),
        "pocket": pocket_key(out if not str(new_stand).lower().endswith((".md", ".chip", ".canvas")) else (vault / new_stand)),
        "old": old_folder_rel,
        "rel": new_folder_rel,
    }, ""


def readme_shell_add(pocket_raw: str, title: str = "") -> tuple[int, dict | None, str]:
    """Mint a local `_shell.md` subshell for the open folder (BIOS +shell).

    Nested halls sit in the parent shell's {{paper}} hole via {{subshell}}.
    They collect a crate/catalog bag without becoming the dress room.
    Does not recurse into children. Refuses if this folder already has a shell.
    """
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_shell_add(pocket_raw, title)


def _readme_shell_add(pocket_raw: str, title: str) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    folder = clay_folder(target)
    if folder is None or not folder.is_dir():
        return 400, None, "not a vault page"
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    if lobby_start(folder) is not None:
        return 400, None, "start lobby has its own face"
    dest = folder / INDEX_NAME
    if dest.is_file() or has_shell(folder):  # SKYSHARED: a _shell.sky counts too
        return 409, None, "this folder already has a shell"
    sky_mint = new_pages_kind() == "sky"  # SKYSHARED: mypi.yaml new_pages: sky (default) mints _shell.sky
    if sky_mint:
        dest = folder / SKY_SHELL
    name = title or folder.name or "shell"
    crate = mint_crate_id()
    text = (
        "---\n"
        "crate: " + crate + "\n"
        "title: " + yaml_scalar(name) + "\n"
        "---\n\n"
        + ("<insert: subshell>\n" if sky_mint else "{{subshell}}\n")
    )
    with LBR_LOCK:
        if dest.exists():
            return 409, None, "this folder already has a shell"
        try:
            dest.write_text(text, encoding="utf-8", newline="\n")
        except OSError:
            return 500, None, "could not write shell"
    rel = ""
    try:
        rel = "" if is_vault_root(folder) else folder.relative_to(active_vault()).as_posix()
    except ValueError:
        rel = ""
    return (
        200,
        {
            "ok": True,
            "file": dest.name,
            "folder": folder.name,
            "dir": rel,
            "href": page_href(rel, is_dir=True),
            "pocket": pocket_key(folder),
            "crate": crate,
        },
        "",
    )


def readme_letter_add(pocket_raw: str, title: str = "") -> tuple[int, dict | None, str]:
    """Mint a room letter for the nearest `_shell` hall. Manual — +shell does not."""
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_letter_add(pocket_raw, title)


def _readme_letter_add(pocket_raw: str, title: str) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    folder = nearest_index_folder(target)
    if folder is None:
        return 400, None, "not a vault page"
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    if lobby_start(folder) is not None:
        return 400, None, "start lobby has its own face"
    dest = readme_dest_for_folder(folder)
    if dest is None:
        return 400, None, "not a vault page"
    if dest.is_file():
        return 409, None, "this room already has a letter"
    name = title or folder.name or "room"
    crate = mint_crate_id()
    text = (
        "---\n"
        "crate: " + crate + "\n"
        "title: " + yaml_scalar(name) + "\n"
        "---\n\n"
        "# " + name + "\n\n"
        "how we use this space.\n"
    )
    with LBR_LOCK:
        if dest.exists():
            return 409, None, "this room already has a letter"
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8", newline="\n")
        except OSError:
            return 500, None, "could not write room letter"
    return _readme_get(pocket_raw)


def readme_folder_add(pocket_raw: str, title: str) -> tuple[int, dict | None, str]:
    """Make a new subfolder (hall) in the open pocket from the BIOS."""
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "need a name"
    stem = note_stem(title)
    if not stem or WIN_DEVICE.match(stem):
        return 400, None, "need a name"
    if stem.lower() in {n.lower().removesuffix(".md") for n in RESERVED_NOTES}:
        return 400, None, "reserved name"
    if stem.startswith(".") or stem.startswith("~"):
        return 400, None, "name can't start with . or ~"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_folder_add(pocket_raw, title, stem)


def _readme_folder_add(
    pocket_raw: str, title: str, stem: str
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    folder = clay_folder(target)
    if folder is None or not folder.is_dir():
        return 400, None, "not a vault page"
    if not _in_active_vault(folder):
        return 400, None, "not a vault page"
    dest = folder / stem
    try:
        for p in folder.iterdir():
            if p.name.lower() == stem.lower():
                return 409, None, "already something by that name"
    except OSError:
        return 500, None, "could not read folder"
    with LBR_LOCK:
        if dest.exists():
            return 409, None, "already something by that name"
        # Bare directory only — no `_shell.md` face. Nested +folder used to
        # mint crumbback/title/dir/files `_index`, which wrap_in_shell then stuffed
        # into the ancestor {{paper}} (yellow kraft / double paper under tags).
        # Opening a folder without _index hits render_folder's else: h1 + file_list,
        # then one wrap_in_shell into the parent. Host create still mints real
        # shells via mint_zone_room_letter elsewhere.
        dest.mkdir(parents=False, exist_ok=False)
    rel = dest.relative_to(active_vault()).as_posix()
    return 200, {
        "folder": stem,
        "href": page_href(rel),
        "pocket": pocket_key(dest),
    }, ""


def mint_zone_room_letter(
    folder: Path, title: str = "", env: str | None = None
) -> str:
    """New _index zone → own room letter + environment coat (best practice).

    Dress lives on the room letter, not on the shell _index. Folder-add and
    zone setup call this so each hall can wear a different coat without
    fighting the room-letter model.
    """
    dest = readme_dest_for_folder(folder)
    if dest is None:
        return ""
    env = env_name(env) or env_name(folder.name) or ""
    if not env:
        return ""
    ensure_style_file(env)
    title = (title or folder.name or env).strip() or env
    if not dest.is_file():
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            crate = mint_crate_id()
            text = (
                "---\n"
                "crate: "
                + crate
                + "\n"
                "title: "
                + yaml_scalar(title)
                + "\n"
                "environment: "
                + env
                + "\n"
                "---\n\n"
                "# {{title}}\n\n"
                "how we use this space.\n"
            )
            if is_sky_path(dest):  # SKYSHARED: a README.sky letter
                text = text.replace("# {{title}}\n", "# <field: title>\n")
            dest.write_text(text, encoding="utf-8")
        except OSError:
            return ""
    else:
        stamp_room_environment(dest, env)
    return env


def readme_coat_put(
    pocket_raw: str, css_body: str, which: str = ""
) -> tuple[int, dict | None, str]:
    css_body = (css_body or "").replace(chr(13) + chr(10), chr(10)).replace(chr(13), chr(10))
    if len(css_body) > COAT_MAX:
        return 413, None, "coat css too long"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _readme_coat_put(pocket_raw, css_body, which)


def _readme_coat_put(
    pocket_raw: str, css_body: str, which: str = ""
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    want = (which or "").strip().lower()
    found0 = readme_resolve(target)
    room_dest0 = found0[1] if found0 else None
    local_room = zone_room_env(room_dest0)
    room_env = local_room or zone_room_env_walk(target)
    shell_env = zone_shell_env(target)
    page_env = zone_page_env(target)
    if want in ("page", "override") and page_env:
        env = page_env
    else:
        env = room_env or shell_env or page_env
    if not env:
        return 400, None, "no environment on this zone (set environment: on the room letter)"
    dest = style_file_for(env)
    if dest is None:
        dest = STYLES / f"{env}.css"
    try:
        STYLES.mkdir(parents=True, exist_ok=True)
    except OSError:
        return 500, None, "could not open styles"
    with LBR_LOCK:
        try:
            dest.write_text(css_body, encoding="utf-8")
        except OSError:
            return 500, None, "could not write coat"
        key = env.lower()
        if key in _ENV_CSS_STRIP:
            _ENV_CSS_STRIP.pop(key, None)
    # only promote env onto room letter when room has none yet
    if want not in ("page", "override") and room_dest0 is not None and not local_room and env:
        stamp_room_environment(room_dest0, env)
    found = readme_resolve(target)
    if found is None:
        return 400, None, "not a vault page"
    folder, room_dest = found
    room_body = ""
    if room_dest.is_file():
        try:
            room_body = room_dest.read_text(encoding="utf-8")
        except OSError:
            room_body = ""
    obj = _readme_payload(folder, room_dest, room_body, target)
    obj["face"] = "coat"
    return 200, obj, ""


def face_letter(label: str) -> str:
    for ch in str(label or ""):
        if ch.isalnum():
            return ch.upper()
    return "*"


def letter_favicon_href(letter: str, fill: str = "#111111") -> str:
    ch = html.escape(face_letter(letter))
    fill = html.escape(fill if fill.startswith("#") else "#111111")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
        f'<rect width="16" height="16" fill="{fill}"/>'
        f'<text x="8" y="12.2" text-anchor="middle" font-size="11" '
        f'font-family="sans-serif" font-weight="700" fill="#fff">{ch}</text>'
        "</svg>"
    )
    return "data:image/svg+xml," + quote(svg)


def help_list_pages() -> list[dict]:
    """Editable field-manual pages under ~help/."""
    root = HELP_ROOT
    root.mkdir(parents=True, exist_ok=True)
    pages: list[dict] = []
    try:
        files = sorted(root.glob("*.md"), key=lambda p: (p.name.lower() != "_index.md", p.name.lower()))
    except OSError:
        files = []
    for p in files:
        slug = p.stem
        title = slug if slug != "_index" else "help"
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
            meta, _ = parse_fm(text)
            t = str(meta.get("title") or "").strip()
            if t:
                title = t
        except OSError:
            pass
        pages.append({"slug": slug, "title": title, "file": p.name})
    return pages


def help_path(slug: str) -> Path | None:
    s = env_name(slug) or ""
    if not s:
        return None
    # allow _index
    if slug.strip().lower() in ("_index", "index", "help"):
        s = "_index"
    path = (HELP_ROOT / f"{s}.md").resolve()
    try:
        path.relative_to(HELP_ROOT.resolve())
    except ValueError:
        return None
    return path


def help_get(page_raw: str = "") -> tuple[int, dict | None, str]:
    HELP_ROOT.mkdir(parents=True, exist_ok=True)
    pages = help_list_pages()
    if not pages:
        return 200, {"house": "HELP", "pages": [], "slug": "", "title": "", "body": "", "body_html": ""}, ""
    want = (page_raw or "").strip()
    if not want:
        want = pages[0]["slug"]
    path = help_path(want)
    if path is None:
        return 400, None, "bad help page"
    if not path.is_file():
        # fall back to first
        want = pages[0]["slug"]
        path = help_path(want)
        if path is None or not path.is_file():
            return 200, {"house": "HELP", "pages": pages, "slug": "", "title": "", "body": "", "body_html": ""}, ""
    try:
        body = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 500, None, "could not read help"
    meta, src = parse_fm(body)
    title = str(meta.get("title") or path.stem).strip()
    obj = {
        "house": "HELP",
        "pages": pages,
        "slug": path.stem,
        "title": title,
        "body": body,
        "body_html": md_lite(src if meta else body, path.parent),
    }
    return 200, obj, ""


def help_put(page_raw: str, body: str) -> tuple[int, dict | None, str]:
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    if len(body) > HELP_MAX:
        return 413, None, "help page too long"
    path = help_path(page_raw)
    if path is None:
        return 400, None, "bad help page"
    HELP_ROOT.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(body, encoding="utf-8")
    except OSError:
        return 500, None, "could not write help"
    return help_get(path.stem)
