"""OIX component: shells_render. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def strip_native_prefix(raw: str) -> str:
    """OIX_PREFIX: drop a leading oix. or go. (either spelling) from a pocket/host string."""
    return NATIVE_PREFIX_RE.sub("", raw or "", count=1)


def bar_nicks() -> dict[str, str]:
    """Jump-bar word -> host slug, or go/roam/recent lobbies. Folder names always work."""
    out: dict[str, str] = {}
    for slug in discover_hosts():
        s = host_slug(slug)
        if s:
            out[s] = s
    for slug, host in discover_hosts().items():
        if host.kind == "roam":
            out["roam." + slug] = slug
    # Lobbies win over a host accidentally named go/roam/start.
    out["start"] = "start"
    out["go"] = "start"
    out["oix"] = "start"
    out["recent"] = "recent"
    out["roam"] = "roam"
    if not HOSTS_FILE.is_file():
        return out
    try:
        aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
    except OSError:
        return out
    for name, meta in aliases.items():
        slug = host_slug(name) or host_slug(str(meta.get("folder") or ""))
        if not slug:
            continue
        raw = str(meta.get("bar") or "").replace(",", " ")
        for word in raw.split():
            w = word.strip().lower().strip(".")
            if w.endswith(".md"):
                w = w[:-3]
            if w:
                out[w] = slug
    out["start"] = "start"
    out["go"] = "start"
    out["oix"] = "start"
    out["recent"] = "recent"
    out["roam"] = "roam"
    return out


def roam_source_path(raw: str) -> Path | None:
    """Yaml source: is the allowlist. Create the directory if it is missing."""
    s = (raw or "").strip().strip('"').strip("'")
    if not s or "://" in s.replace("\\", "/"):
        return None
    p = Path(s).expanduser()
    try:
        p = p.resolve()
    except OSError:
        return None
    if p.exists() and not p.is_dir():
        return None
    if not p.exists():
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
    if not p.is_dir():
        return None
    return p


def lobby_host() -> Host:
    return Host("", HOSTS_ROOT, "start")


def is_lobby() -> bool:
    spec = _CURRENT_HOST.get()
    return spec is not None and spec.name == ""


def lobby_note_rel(raw: str) -> str | None:
    """Lobby files (roam.md, recent.md, start). None if this is a host path."""
    leaf = (raw or "").replace("\\", "/").strip("/")
    if not leaf or "/" in leaf:
        return None
    low = leaf.lower()
    if low in ("roam", ROAM_NAME.lower()):
        return ROAM_NAME
    if low in ("recent", RECENT_NAME.lower()):
        return RECENT_NAME
    if low in ("start", START_NAME.lower(), "go", "oix"):
        return ""
    return None


def page_href(rel: str = "", is_dir: bool = False) -> str:
    p = (rel or "").replace("\\", "/").strip("/")
    host = active_host()
    if not host:
        stem = p.lower()
        if stem.endswith(".md"):
            stem = stem[:-3]
        if not stem or stem in ("start", "go", "oix"):
            return "/"
        if stem == "roam" or p.lower() == ROAM_NAME:
            return "/?p=roam"
        return "/?p=" + quote(p, safe="/")
    href = "/?h=" + quote(host)
    if p:
        href += "&p=" + quote(p, safe="/")
    return href


def value_door_href(mouth: str, label: str, value: str) -> str:
    """A crate id is a crate door. A cite / code is its codebay box. Anything else is the catalog ledger."""
    crate = norm_crate(value)
    if crate:
        return crate_href(crate)
    code = cb_value_code(label, value)
    if code:
        return cb_box_href(code)
    return catalog_field_href(mouth, label, value)


def outlink_html(url: str, label: str = "") -> str:
    href = outlink_ok(url)
    if not href:
        return ""
    shown = (label or "").strip()
    if not shown:
        shown = urlparse(href).netloc or href
    return (
        f'<a class="outlink" href="{html.escape(href, True)}" '
        f'data-outlink="1" rel="noopener noreferrer" title="outside the pocket">'
        f"{html.escape(shown)}</a>"
    )


def rom_launch_html(rid: str, label: str = "") -> str:
    rid = rom_id_ok(rid)
    if not rid:
        return ""
    shown = (label or "").strip() or rid
    return (
        f'<a class="rom-launch" href="#" data-rom="{html.escape(rid, True)}" '
        f'title="open in Deck Host">{html.escape(shown)}</a>'
    )


def html_asset_href(rel: str) -> str:
    p = (rel or "").replace("\\", "/").strip("/")
    host = active_host()
    if not host:
        return "/h/" + quote(p, safe="/")
    return "/h/" + quote(format_pocket(host, p).rstrip("/"), safe="/")


def kid_href(p: Path) -> str:
    """Lobby folders are go.* doors. Inside a host they are ordinary paths."""
    try:
        r = p.relative_to(active_vault()).as_posix()
    except ValueError:
        return "/"
    if p.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(p.parent):  # ROSEDOC_WIRE: link the package
        r = p.parent.relative_to(active_vault()).as_posix()
    if is_lobby() and p.is_dir():
        slug = host_slug(p.name)
        if slug:
            return "/?h=" + quote(slug)
    return page_href(r)


def strip_zone_leaf_rel(rel: str) -> str:
    """Drop a trailing `_shell.md` / leftover `_index.md` / paper name from a path."""
    rel = (rel or "").replace("\\", "/").strip("/")
    if not rel:
        return ""
    extra = {"start", START_NAME}
    if rel.lower() in _ZONE_LEAF | extra:
        return ""
    parts = [p for p in rel.split("/") if p]
    if parts and parts[-1].lower() in _ZONE_LEAF:
        parts = parts[:-1]
    return "/".join(parts)


def is_shell_name(name: str) -> bool:
    return str(name or "").lower() in {INDEX_NAME, INDEX_LEGACY, SKY_SHELL}  # SKYSHARED: _shell.sky too


def shell_path(folder: Path) -> Path:
    """`_shell.sky` (SKYSHARED: Sky first), else canonical `_shell.md`, else leftover `_index.md`, else the path to mint."""
    sky_shell = folder / SKY_SHELL
    if sky_shell.is_file():
        return sky_shell
    modern = folder / INDEX_NAME
    if modern.is_file():
        return modern
    legacy = folder / INDEX_LEGACY
    if legacy.is_file():
        return legacy
    return modern


def has_shell(folder: Path) -> bool:
    return (folder / INDEX_NAME).is_file() or (folder / INDEX_LEGACY).is_file() or (folder / SKY_SHELL).is_file()


def desk_href_ok(href: str) -> bool:
    href = (href or "").strip()
    if not href.startswith("/") or href.startswith("//") or len(href) > 500:
        return False
    try:
        u = urlparse(href)
    except ValueError:
        return False
    if u.scheme or u.netloc or u.path != "/":
        return False
    pairs = parse_qsl(u.query, keep_blank_values=True)
    if any(k in LAST_BLOCK for k, _ in pairs):
        return False
    return True


def desk_href_from_url(path: str) -> str | None:
    try:
        u = urlparse(path)
    except ValueError:
        return None
    if u.path != "/":
        return None
    pairs = parse_qsl(u.query, keep_blank_values=True)
    if any(k in LAST_BLOCK for k, _ in pairs):
        return None
    kept = [(k, v) for k, v in pairs if k not in ("_cb", "home")]
    if not kept:
        return "/"
    href = "/?" + urlencode(kept)
    return href if desk_href_ok(href) else None


def resolve_vault_page(raw: str) -> Path | None:
    _name, rel = split_pocket(raw)
    if not rel:
        root = active_vault()
        return root if root.is_dir() else None
    target = safe_rel(rel)
    rel_l = rel.lower()
    known_note = rel_l.endswith(".md") or rel_l.endswith(".chip")
    # SKYSHARED lookup: x.md asked for and x.sky beside it -> x.sky; a bare name tries x.sky, then x.rosedoc,
    # then the old x.md / x.chip below (a page with only .md / rosedoc resolves exactly as before)
    target = page_twin(target)
    if (target is None or not target.exists()) and not known_note and not rel_l.endswith(SKY_EXT):
        for _ext in (SKY_EXT, _rd.SUFFIX):
            _alt = safe_rel(rel + _ext)
            if _alt is not None and _alt.exists() and (_ext == SKY_EXT or _rd.is_rosedoc(_alt)):
                target = _alt
                break
    if (target is None or not target.exists()) and not known_note:
        alt = safe_rel(rel + ".md")
        if alt is not None and alt.exists():
            target = alt
        else:
            alt = safe_rel(rel + ".chip")
            if alt is not None and alt.exists():
                target = alt
    if target is None or not target.exists():  # ROSEDOC 20261016: old page address -> <slug>.rosedoc
        stem = rel[:-3] if rel_l.endswith(".md") else rel
        alt = safe_rel(stem.rstrip("/") + _rd.SUFFIX)
        if alt is not None and _rd.is_rosedoc(alt):
            target = alt
    if target is None or not target.exists():
        # leftover `_index.md` after the `_shell.md` rename
        leaf = Path((rel or "").replace("\\", "/")).name.lower()
        if leaf == INDEX_LEGACY:
            parent = str(Path((rel or "").replace("\\", "/")).parent).replace("\\", "/")
            alt_rel = (parent + "/" + INDEX_NAME).strip("/") if parent not in (".", "") else INDEX_NAME
            alt = safe_rel(alt_rel)
            if alt is not None and alt.exists():
                target = alt
    if target is None or not target.exists():
        return None
    _rd_folder = rosedoc_page_of(target)  # ROSEDOC_WIRE: the package is one page
    if _rd_folder is not None:
        return rosedoc_paper(_rd_folder)  # SKYSHARED: file.sky, else file.md
    if target.is_file() and (
        is_shell_name(target.name) or target.name.lower() in (PAPER_NAME, SKY_PAPER)
    ):
        return target.parent
    return target


def rename_page_shelves(old_page: Path, new_page: Path) -> list[str]:
    """BIOS page rename: move filename-matched cabinet twins (~librarian/~tps/~detective/~charlie/~developer).

    Sidecars are vault-relative .yaml mirrors of the .md name. Also rewrite pocket:.
    Skips missing cabinets and destination collisions. Returns kinds that moved.
    """
    moved: list[str] = []
    try:
        if old_page.resolve() == new_page.resolve():
            return moved
    except OSError:
        pass
    if rosedoc_page_of(old_page) is not None:  # ROSEDOC_WIRE: shelves live inside the package
        return moved
    new_pocket = pocket_key(new_page)
    for kind, spec in SHELF_KIND.items():
        if spec.get("scope") != "page":
            continue
        old_yaml = shelf_file(kind, old_page)
        new_yaml = shelf_file(kind, new_page)
        if old_yaml is None or new_yaml is None:
            continue
        if not old_yaml.is_file():
            continue
        try:
            same_yaml = old_yaml.resolve() == new_yaml.resolve()
        except OSError:
            same_yaml = False
        if same_yaml:
            try:
                _shelf_retarget_pocket(kind, new_yaml, new_pocket)
            except OSError:
                pass
            continue
        if new_yaml.exists():
            try:
                if new_yaml.resolve() != old_yaml.resolve():
                    # already a sidecar for the new name — leave both alone
                    continue
            except OSError:
                continue
        try:
            new_yaml.parent.mkdir(parents=True, exist_ok=True)
            if old_yaml.name.lower() == new_yaml.name.lower() and old_yaml.name != new_yaml.name:
                mid = old_yaml.with_name(new_yaml.name + ".__renaming__")
                if mid.exists():
                    continue
                old_yaml.replace(mid)
                mid.replace(new_yaml)
            else:
                old_yaml.replace(new_yaml)
            _shelf_retarget_pocket(kind, new_yaml, new_pocket)
            moved.append(kind)
        except OSError:
            continue
    return moved


def page_note_file(target: Path, which: str = "") -> Path | None:
    files = folder_clay_files(target)
    if not files:
        if target.is_file() and target.suffix.lower() == ".md":
            return target
        return None
    want = (which or "").strip().lower()
    if want:
        for kind, path in files:
            if kind == want:
                return path
        return None
    return files[0][1]


def page_note_payload(target: Path, which: str = "") -> dict | None:
    files = folder_clay_files(target)
    if not files:
        dest = page_note_file(target, which)
        if dest is None:
            return None
        files = [("note", dest)]
    here_folder = clay_folder(target)
    pages: list[dict] = []
    for kind, path in files:
        item = clay_payload(path, kind, here_folder=here_folder)
        if item:
            pages.append(item)
    if not pages:
        return None
    want = (which or "").strip().lower()
    chosen = pages[0]
    if want:
        for item in pages:
            if item.get("kind") == want:
                chosen = item
                break
    chosen = dict(chosen)
    chosen["pages"] = pages
    return chosen


def lobby_start(folder: Path) -> Path | None:
    """start.md is the lobby front door, not a shell/paper pair."""
    if is_lobby() and is_vault_root(folder):
        p = folder / START_NAME
        if p.is_file():
            return p
    return None


def is_chip_path(path: Path | None) -> bool:
    return bool(path) and str(getattr(path, "suffix", "")).lower() == ".chip"


def is_html_guest_path(path: Path | None) -> bool:
    """Live .html / .htm: listed and opened as a rendered frame on the paper."""
    if not path:
        return False
    try:
        if not path.is_file():
            return False
    except OSError:
        return False
    return str(getattr(path, "suffix", "")).lower() in HTML_EXT


def is_guest_paper_path(path: Path | None) -> bool:
    return is_chip_path(path) or is_text_guest_path(path) or is_html_guest_path(path)


def html_guest_inner(rel: str, name: str) -> str:
    """Frame the live page. CSS / pictures / fonts next to it load via /h/."""
    src = html_asset_href(rel)
    return (
        '<article class="guest-html-sheet">'
        '<iframe class="guest-html-frame" src="'
        + html.escape(src, True)
        + '" sandbox="allow-scripts allow-popups allow-forms allow-modals" '
        'referrerpolicy="no-referrer" title="'
        + html.escape(name, True)
        + '"></iframe></article>'
    )


def norm_chip_uid(raw: str) -> str:
    s = str(raw or "").strip().strip('"').strip("'")
    m = CHIP_UID_RE.fullmatch(s)
    if not m:
        return ""
    return m.group(1).lower() + "[" + m.group(2) + "]"


def chip_uid_from_name(name: str) -> str:
    stem = Path(name).stem
    m = CHIP_STEM_RE.match(stem)
    return norm_chip_uid(m.group(0)) if m else ""


def chip_uid(path: Path) -> str:
    return chip_peek(path).get("uid") or ""


def chip_host_slug(path: Path | None = None) -> str:
    if path is not None:
        spec = host_for_path(path)
        if spec is not None and spec.name:
            return spec.name
    return active_host() or ""


def _chip_sticker(path: Path, crate: str) -> None:
    crate = norm_crate(crate)
    if not crate or not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    new_text, changed = apply_crate_fm(text, crate)
    if not changed:
        return
    try:
        path.write_text(new_text, encoding="utf-8")
    except OSError:
        return


def zone_room_env(room_dest: Path | None) -> str:
    """Best-practice coat name: environment: on the room letter (~readme)."""
    if room_dest is None or not room_dest.is_file():
        return ""
    return env_name(str(read_md_meta(room_dest).get("environment") or "")) or ""


def zone_room_env_walk(target: Path | None) -> str:
    """Room-letter coat walking ancestors — nested boxes inherit the host letter."""
    if target is None:
        return ""
    folder = nearest_index_folder(target)
    if folder is None:
        return ""
    try:
        vault = active_vault().resolve()
        cur = folder.resolve()
    except OSError:
        return ""
    while True:
        dest = readme_dest_for_folder(cur)
        if dest is not None and dest.is_file():
            e = zone_room_env(dest)
            if e:
                return e
        if is_vault_root(cur):
            return ""
        parent = cur.parent
        if parent == cur:
            return ""
        try:
            parent.relative_to(vault)
        except ValueError:
            return ""
        cur = parent


def zone_shell_env(target: Path | None) -> str:
    """Fallback coat: environment on nearest _index, walking ancestors.

    Nested +folder boxes have no local environment — inherit the host coat
    (e.g. mausoleum/TOOLS picks up mausoleum) instead of minting a stub.
    """
    if target is None:
        return ""
    folder = nearest_index_folder(target)
    if folder is None:
        return ""
    try:
        vault = active_vault().resolve()
        cur = folder.resolve()
    except OSError:
        return ""
    while True:
        shell = shell_path(cur)
        if shell.is_file():
            e = env_name(str(read_md_meta(shell).get("environment") or "")) or ""
            if e:
                return e
        if is_vault_root(cur):
            return ""
        parent = cur.parent
        if parent == cur:
            return ""
        try:
            parent.relative_to(vault)
        except ValueError:
            return ""
        cur = parent


def zone_page_env(target: Path | None) -> str:
    """Optional note-level environment override (dress: page can still win)."""
    if target is None or not target.is_file():
        return ""
    name = target.name.lower()
    if name in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME, SKY_SHELL, SKY_PAPER}:
        return ""
    return env_name(str(read_md_meta(target).get("environment") or "")) or ""


def dress_environment(
    target: Path | None,
    page_meta: dict | None = None,
    shell_meta: dict | None = None,
) -> str:
    """Live coat name: page override, else room letter (walk up), else shell (walk up)."""
    if page_meta:
        e = env_name(str(page_meta.get("environment") or ""))
        if e:
            return e
    pe = zone_page_env(target)
    if pe:
        return pe
    re_ = zone_room_env_walk(target)
    if re_:
        return re_
    if shell_meta:
        e = env_name(str(shell_meta.get("environment") or ""))
        if e:
            return e
    got = zone_shell_env(target)
    if got:
        return got
    spec = _CURRENT_HOST.get()
    if spec is not None and spec.environment:
        return env_name(spec.environment) or ""
    return page_fallback_env(target, page_meta)


def page_fallback_env(target: Path | None, meta: dict | None = None) -> str:
    """ENV-STAMP-FIX 20261009: coat for a cabinet note / case paper that nothing else dresses."""
    m = meta
    if m is None and target is not None and target.is_file():
        try:
            m = read_md_meta(target)
        except Exception:
            m = None
    kind = str((m or {}).get("kind") or "").strip().lower()
    if kind in KIND_FALLBACK_ENV:
        return KIND_FALLBACK_ENV[kind]
    folder = target.parent if (target is not None and target.is_file()) else target
    try:
        spec = blotter_shelf_spec(folder) if folder is not None else None
    except Exception:
        spec = None
    if spec is not None and spec.environment:
        return env_name(spec.environment) or ""
    return ""


def _coat_file_payload(env: str, source: str, mint: bool = False) -> dict | None:
    env = env_name(env) or ""
    if not env:
        return None
    path = style_file_for(env)
    if mint and (path is None or not path.is_file()):
        path = ensure_style_file(env)
    body = ""
    exists = bool(path and path.is_file())
    if exists:
        try:
            body = path.read_text(encoding="utf-8")
        except OSError:
            body = ""
            exists = False
    return {
        "kind": "coat",
        "env": env,
        "file": f"{env}.css",
        "css": body,
        "exists": exists,
        "source": source,
    }


def coat_payload(target: Path, room_dest: Path | None = None) -> dict | None:
    """BIOS coat: room letter environment first, then shell, then page override.

    Live dress still loads ONE stylesheet (page env if set, else shell/room).
    Nested boxes with empty local letters inherit the ancestor coat and surface
    that name in BIOS so inheritance is visible (not a blank coat pane).
    """
    local_room = zone_room_env(room_dest)
    room_env = local_room or zone_room_env_walk(target)
    shell_env = zone_shell_env(target)
    page_env = zone_page_env(target)
    # primary name: room letter wins (best practice)
    primary_env = room_env or shell_env or page_env
    if not primary_env:
        return None
    inherited = bool(room_env and not local_room)
    source = (
        "room"
        if room_env
        else "shell"
        if shell_env
        else "page"
    )
    primary = _coat_file_payload(primary_env, source, mint=True)
    if primary is None:
        return None
    if inherited:
        primary["inherited"] = True
    if page_env and primary_env.lower() != page_env.lower():
        override = _coat_file_payload(page_env, "page", mint=False)
        if override is not None:
            primary["page_override"] = {
                "env": override["env"],
                "file": override["file"],
                "exists": override["exists"],
                "source": "page",
            }
            primary["page_override_css"] = override["css"]
    return primary


def door_for_path(p: Path | None) -> dict | None:
    """Title + go.* door for a note path. None if it is not under a host."""
    if p is None or not p.is_file():
        return None
    title = md_list_label(p)
    crate = str(file_crate(p) or "").strip()
    try:
        here = p.resolve()
    except OSError:
        return None
    start = HOSTS_ROOT / START_NAME
    if start.is_file():
        try:
            if here == start.resolve():
                return {
                    "crate": crate,
                    "title": title,
                    "pocket": "/",
                    "href": "/",
                    "path": p,
                }
        except OSError:
            pass
    here_n = os.path.normcase(str(here))
    for name, host, root, root_n in _host_roots_resolved():
        if root is None or not _under_root(here_n, root_n):
            continue
        try:
            rel = here.relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        if is_rosedoc_page(p):  # ROSEDOC parity: the door is the package, not its file.md
            rel = rel.rsplit("/", 1)[0] if "/" in rel else rel
        pocket = format_pocket(name, rel)
        return {
            "crate": crate,
            "title": title,
            "pocket": pocket,
            "href": href_from_pocket(pocket),
            "path": p,
        }
    return None


def env_css_strip(env: str) -> str:
    """Hex from the room skin: --strip, then --card-strip, then --accent, then --stamp."""
    key = (env_name(env) or "").lower()
    if not key or key == "lorecard":
        return ""
    if key in _ENV_CSS_STRIP:
        return _ENV_CSS_STRIP[key]
    path = style_file_for(key)
    got = ""
    if path is not None:
        vars_map = _style_vars(path)

        def resolve(raw: str, hops: int = 0) -> str:
            raw = str(raw or "").strip()
            hexv = css_color_to_hex(raw)
            if hexv:
                return hexv
            if hops > 4:
                return ""
            m = CSS_VAR.match(raw)
            if not m:
                return ""
            return resolve(vars_map.get(m.group(1).lower(), ""), hops + 1)

        for token in ("strip", "card-strip", "accent", "stamp"):
            got = resolve(vars_map.get(token, ""))
            if got:
                break
    _ENV_CSS_STRIP[key] = got
    return got


def env_strip(env: str) -> str:
    key = (env_name(env) or "").lower()
    if not key or key == "lorecard":
        return ""
    return env_css_strip(key) or ENV_STRIP.get(key, "")


def meta_strip_hex(meta: dict | None) -> str:
    """YAML strip: or color: â€” a #hex, or a named hue."""
    meta = meta or {}
    for key in ("strip", "color"):
        raw = str(meta.get(key) or "").strip()
        if not raw:
            continue
        hexv = css_color_to_hex(raw)
        if hexv:
            return hexv
        low = raw.lower()
        if low in COLORS:
            return COLORS[low]
        for name in COLORS:
            if name in low.split():
                return COLORS[name]
    return ""


def room_strip_for_page(path: Path | None) -> str:
    """Hall this page sits in: environment CSS, then that room's YAML hex."""
    if path is None:
        return ""
    try:
        here = path if path.is_file() else path
    except OSError:
        here = path
    meta = read_md_meta(here) if here.is_file() else {}
    got = env_strip(str(meta.get("environment") or ""))
    if got:
        return got
    room = nearest_index_folder(here)
    if room is not None:
        for fname in (INDEX_NAME, INDEX_LEGACY, PAPER_NAME):
            rm = read_md_meta(room / fname)
            got = env_strip(str(rm.get("environment") or ""))
            if got:
                return got
            got = meta_strip_hex(rm)
            if got:
                return got
    return meta_strip_hex(meta)


def norm_chip(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").strip()).lower()


def door_face_html(label: str, meta: dict | None, yaml_icon: str = "") -> str:
    """Small avatar on a {{doors}} card. Picture if icon/cover resolves; else a letter tile."""
    name = icon_name(meta) or (yaml_icon or "").strip() or cover_name(meta)
    found = media_src(name) if name else None
    if found:
        src, _fname = found
        return (
            f'<img class="door-face" src="{html.escape(src, True)}" alt="" '
            f'aria-hidden="true">'
        )
    letter = face_letter(label)
    hue = ""
    color = str((meta or {}).get("color") or "").strip()
    if color.startswith("#") and len(color) in (4, 7):
        hue = color
    if not hue:
        n = sum(ord(c) for c in (label or "x"))
        hues = ("#1a1a2e", "#4a1c1c", "#1c3a1c", "#1c2a4a", "#3a2a12", "#3a1a3a")
        hue = hues[n % len(hues)]
    return (
        f'<span class="door-face is-letter" aria-hidden="true" '
        f'style="background:{html.escape(hue, True)}">{html.escape(letter)}</span>'
    )


def door_hue(meta: dict | None, label: str = "") -> str:
    """Lobby niche tint: YAML color/strip, else the room coat, else the letter hash."""
    got = css_hex(card_strip_color(meta, hop=False))
    if got:
        return got
    n = sum(ord(c) for c in (label or "x"))
    hues = ("#1a1a2e", "#4a1c1c", "#1c3a1c", "#1c2a4a", "#3a2a12", "#3a1a3a")
    return hues[n % len(hues)]


def page_icon_link(here: Path | None) -> str:
    """<link rel=icon> for this host (start.md on the lobby)."""
    meta: dict = {}
    label = ""
    yaml_icon = ""
    try:
        if is_lobby():
            start = HOSTS_ROOT / START_NAME
            if start.is_file():
                meta = read_md_meta(start) or {}
                label = str(meta.get("title") or "start")
        else:
            root = active_vault()
            loaded = load_index(root)
            if loaded:
                meta = loaded[0] or {}
                label = str(meta.get("title") or root.name)
            else:
                label = active_host() or POCKET_SCHEME
            slug = host_slug(active_host() or "")
            if slug:
                yaml_icon = host_icon_map().get(slug, "")
    except Exception:
        return ""
    name = icon_name(meta) or yaml_icon
    found = media_src(name) if name else None
    if found:
        href = found[0]
        return f'<link rel="icon" href="{html.escape(href, True)}">\n'
    return f'<link rel="icon" href="{letter_favicon_href(label)}">\n'


def chip_values(field: dict) -> list[str]:
    kind = str(field.get("type") or "input").strip().lower()
    val = field.get("value")
    if kind == "bool":
        return ["yes"] if val in (True, "true", "1", 1, "yes", "on") else ["no"]
    if kind == "time":
        try:
            t = int(val)
            stamp = datetime.fromtimestamp(t)
            if stamp.hour or stamp.minute or stamp.second:
                return [stamp.strftime("%Y-%m-%d %H:%M")]
            return [stamp.strftime("%Y-%m-%d")]
        except (TypeError, ValueError, OSError):
            s = str(val or "").strip()
            return [s] if s else []
    text = ("" if val is None else str(val)).replace("\r\n", "\n").strip()
    if not text:
        return []
    if kind in ("input", "textbox") and ("," in text or ";" in text):
        parts = [p for p in CHIP_SPLIT.split(text) if p]
        return parts or [text]
    return [text]


def chip_values_html(vals: list[str], mouth: str, label: str) -> str:
    """Join multi-value chip links with a visible separator (not smashed)."""
    parts: list[str] = []
    for i, value in enumerate(vals):
        if i:
            parts.append('<span class="chip-sep">, </span>')
        href = value_door_href(mouth, label, value)
        if active_host() == TAGS_HOST_SLUG and not norm_crate(value):
            # on go.lookup.tags a chip opens its word page (same route as {{tagsearch}})
            href = "/?h=" + quote(TAGS_HOST_SLUG) + "&touch=" + quote(value)
        code = "" if norm_crate(value) else cb_value_code(label, value)
        parts.append(
            '<a class="chip-value' + (" chip-code" if code else "") + '" href="'
            + html.escape(href, True)
            + '"' + (' title="' + html.escape(POCKET_SCHEME + "." + codes_host_slug() + "/" + cb_rel(code)[0], True) + '"' if code else "")
            + ">"
            + html.escape(value)
            + "</a>"
        )
        if code:  # CABINET_CITES: the meta ledger stays one small click away
            parts.append(
                '<a class="chip-meta-alt" href="' + html.escape(catalog_field_href(mouth, label, value), True)
                + '" title="meta lookup: ' + html.escape(label + " = " + value, True) + '">\u2261</a>'
            )
    return "".join(parts)


def slot_page(folder: Path, rel: str | None) -> Path:
    if rel:
        hit = safe_rel(rel)
        if hit is not None and hit.exists():
            return hit
    return folder


def meta_chips(folder: Path, rel: str | None, mouth: str | None = None) -> str:
    """Print this page's catalog as clickable chips. Group identical field labels."""
    mouth = mouth_canon(mouth or "librarian")
    if mouth == "tps":
        return tps_meta_chips(folder, rel)
    if mouth not in ("librarian", "detective", "developer"):
        mouth = "librarian"
    target = slot_page(folder, rel)
    dest = shelf_file(mouth, target)
    if dest is None:
        return ""
    house = CATALOG[mouth]["house"]
    obj = catalog_read(dest, pocket_key(target), house)
    grouped: dict[str, list[str]] = {}
    order: list[str] = []
    for f in obj.get("fields") or []:
        if not isinstance(f, dict):
            continue
        label = str(f.get("label") or "").strip()
        if not label:
            continue
        if label not in grouped:
            grouped[label] = []
            order.append(label)
        for value in chip_values(f):
            v = str(value or "").strip()
            if v and v not in grouped[label]:
                grouped[label].append(v)
    chips: list[str] = []
    for label in order:
        vals = grouped.get(label) or []
        if not vals:
            continue
        bit = one_meta_chip_html(mouth, label, vals)
        if bit:
            chips.append(bit)
    if not chips:
        return ""
    return wrap_meta_chips(mouth, chips)


def one_meta_chip_html(mouth: str, label: str, vals: list[str]) -> str:
    """One label→value chip atom (shared by {{meta}} drops and {{chip:…}})."""
    label = (label or "").strip()
    vals = [str(v or "").strip() for v in (vals or []) if str(v or "").strip()]
    if not label or not vals:
        return ""
    mouth = mouth_canon(mouth or "librarian")
    if mouth == "tps":
        label_href = tps_href("title", label)
        values_html = "".join(
            (
                ('<span class="chip-sep">, </span>' if i else "")
                + (
                    '<a class="chip-value" href="'
                    + html.escape(tps_href("when", when), True)
                    + '">'
                    + html.escape(when)
                    + "</a>"
                    if when
                    else ""
                )
            )
            for i, when in enumerate(vals)
        )
    else:
        label_href = catalog_field_href(mouth, label)
        values_html = chip_values_html(vals, mouth, label)
    if not values_html:
        return ""
    multi = " chip-group" if len(vals) > 1 else ""
    return (
        f'<span class="chip{multi}">'
        '<a class="chip-label" href="'
        + html.escape(label_href, True)
        + '">'
        + html.escape(label)
        + '</a><span class="chip-values">'
        + values_html
        + "</span></span>"
    )


def wrap_meta_chips(mouth: str, chips: list[str], *, lone: bool = False) -> str:
    if not chips:
        return ""
    mouth = mouth_canon(mouth or "librarian")
    klass = "chips chips-" + html.escape(mouth, True)
    if lone:
        klass += " chips-lone"
    if mouth == "all" or mouth == "cabinets":
        klass = "chips chips-all"
        if lone:
            klass += " chips-lone"
    return '<span class="' + klass + '">' + "".join(chips) + "</span>"


def meta_slot_html(folder: Path, rel: str | None, who: str | None) -> str:
    """Resolve {{meta}} / {{meta:mouth}}. Bare meta/chips = every cabinet."""
    raw = (who or "").strip().lower()
    if not raw or raw in ("all", "cabinets", "every"):
        return meta_chips_all(folder, rel)
    if raw in ("lib", "librarian", "library"):
        return meta_chips(folder, rel, "librarian")
    if raw in ("det", "detective", "agent", "agt"):
        return meta_chips(folder, rel, "detective")
    if raw in ("dev", "developer"):
        return meta_chips(folder, rel, "developer")
    if raw == "tps":
        return meta_chips(folder, rel, "tps")
    return meta_chips(folder, rel, raw)


def meta_chips_all(folder: Path, rel: str | None) -> str:
    """Every cabinet's chips in one quiet strip (lib, detective, developer, tps)."""
    chips: list[str] = []
    for mouth in ("librarian", "detective", "developer", "tps"):
        block = meta_chips(folder, rel, mouth)
        if not block:
            continue
        # unwrap outer <span class="chips …">…</span> so all share one strip
        inner = block
        if inner.startswith("<span ") and inner.endswith("</span>"):
            gt = inner.find(">")
            if gt > 0:
                inner = inner[gt + 1 : -len("</span>")]
        if inner:
            chips.append(inner)
    if not chips:
        return ""
    return wrap_meta_chips("all", chips)


def pocket_bar(rel: str, is_dir: bool = False) -> str:
    host = active_host()
    p = (rel or "").replace("\\", "/").strip("/")
    if p.lower().endswith(".md"):
        p = p[:-3]
    elif p.lower().endswith(SKY_EXT):  # SKYSHARED: the bar names a .sky page without its extension too
        p = p[: -len(SKY_EXT)]
    if not host:
        stem = p.lower()
        if not stem or stem in ("start", "go", "oix"):
            return POCKET_SCHEME
        if stem == "recent":
            return "recent"
        if stem == "roam":
            return "roam"
        bar = POCKET_SCHEME + "/" + p
        if is_dir:
            bar += "/"
        return bar
    if not p:
        return format_pocket(host)
    bar = format_pocket(host, p).rstrip("/")
    if is_dir:
        bar += "/"
    return bar


def page_marks_html(meta: dict | None) -> str:
    words = parse_mark_words(meta)
    if not words:
        return ""
    defs, aliases = marks_registry()
    stamps: list[dict[str, str]] = []
    seen: set[str] = set()
    for w in words:
        hit = resolve_mark(w, defs, aliases)
        if hit is None or hit["id"] in seen:
            continue
        seen.add(hit["id"])
        stamps.append(hit)
    if not stamps:
        return ""
    bits = ['<div class="go-marks" aria-hidden="true">']
    for i, st in enumerate(stamps):
        rot = _stamp_rot(st["id"] + str(i))
        bits.append(
            f'<span class="go-stamp ink-{html.escape(st["ink"], True)}" '
            f'style="--stamp-rot:{rot}deg">{html.escape(st["label"])}</span>'
        )
    bits.append("</div>")
    return "".join(bits)


def md_list_label(p: Path) -> str:
    """List label: frontmatter title if present, else the filename without .md."""
    if p.suffix.lower() == ".chip":
        name = str(chip_peek(p).get("name") or "").strip()
        return name or p.stem
    if is_text_guest_path(p) or is_html_guest_path(p):
        return p.name
    title = str(read_md_meta(p).get("title", "")).strip()
    return title or p.stem


def env_name(raw: str | None) -> str | None:
    if not raw:
        return None
    name = str(raw).strip()
    if name.startswith("[[") and name.endswith("]]"):
        name = name[2:-2].strip()
        if "|" in name:
            name = name.split("|", 1)[0].strip()
    if name.lower().endswith(".css"):
        name = name[:-4]
    if not ENV_NAME.fullmatch(name):
        return None
    return name


def coat_link_href(env: str | None) -> str:
    """Live coat sheet with mtime cache-bust so Keep restyles without a gray reload."""
    stem = env_name(env)
    if not stem:
        return ""
    ver = "0"
    try:
        path = STYLES / f"{stem}.css"
        if path.is_file():
            ver = str(int(path.stat().st_mtime))
    except OSError:
        pass
    return f"/styles/{html.escape(stem, True)}.css?v={ver}"


def coat_styles_doors(env: str | None) -> bool:
    """DOORS_PLAIN: True when the env coat sheet has door rules (.world / .worlds / door-).

    Read once per path + mtime. A coat with no door rules leaves {{doors}} on the
    plain-list default (dress.css html[data-dress="plain"]).
    """
    stem = env_name(env)
    if not stem:
        return False
    path = STYLES / f"{stem}.css"
    try:
        mt = path.stat().st_mtime
    except OSError:
        return False
    key = str(path)
    hit = _COAT_DOORS_CACHE.get(key)
    if hit is not None and hit[0] == mt:
        return hit[1]
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    found = bool(_COAT_DOOR_RE.search(text))
    _COAT_DOORS_CACHE[key] = (mt, found)
    return found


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
        s = s[m.end() :]
    return s, " ".join(classes), eid


def md_row_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "`":
            j = s.find("`", i + 1)
            if j < 0:
                buf.append(s[i:])
                break
            buf.append(s[i : j + 1])
            i = j + 1
            continue
        if ch == "[" and i + 1 < n and s[i + 1] == "[":
            j = s.find("]]", i + 2)
            if j < 0:
                buf.append(ch)
                i += 1
                continue
            buf.append(s[i : j + 2])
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
        left = bit.startswith(":")
        right = bit.endswith(":")
        if left and right:
            aligns.append("center")
        elif right:
            aligns.append("right")
        elif left:
            aligns.append("left")
        else:
            aligns.append("")
    return aligns or None


def md_table_html(lines: list[str], inline, index: int | None = None) -> str:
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
        if len(row) < width:
            return row + [""] * (width - len(row))
        return row[:width]

    def cells(row: list[str], tag: str) -> str:
        bits = []
        for i, text in enumerate(pad(row)):
            al = aligns[i] if i < len(aligns) else ""
            cls = f' class="is-{al}"' if al else ""
            bits.append(
                f"<{tag}{cls} data-md=\""
                + html.escape(text, True)
                + f"\">"
                + inline(text)
                + f"</{tag}>"
            )
        return "".join(bits)

    wrap_attr = ""
    if index is not None:
        wrap_attr = f' data-table-i="{index}" data-live="1"'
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
    """Remove <!-- ... --> from markdown before render. Fenced ``` blocks kept intact."""
    if not src or "<!--" not in src:
        return src
    parts = re.split(r"(```[\s\S]*?```)", src)
    out: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
        else:
            out.append(_HTML_COMMENT_RE.sub("", part))
    return "".join(out)


def md_lite(src: str, base: Path | None = None) -> str:
    if is_sky_src(src):  # SKYSHARED: a .sky body paints with the shared Sky module
        return sky_md_lite(sky_unmark(src), base)
    src = strip_html_comments(src)
    lines = src.replace("\r\n", "\n").split("\n")
    # Final enters at EOF are editor noise — they mint trailing md-gap and
    # leave empty space under shell / paper designs. Leading blanks already skip.
    while lines and not str(lines[-1]).strip():
        lines.pop()
    out: list[str] = []
    buf: list[str] = []
    open_divs = 0
    open_spans = 0

    fence: list[str] | None = None
    fence_kind: str = ""
    table: list[str] | None = None
    table_i = 0
    in_quote = False
    in_list = False
    bullet_i = 0

    def end_quote() -> None:
        nonlocal in_quote
        if in_quote:
            out.append("</blockquote>")
            in_quote = False

    def end_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def start_list() -> None:
        nonlocal in_list
        if not in_list:
            out.append('<ul class="bullets">')
            in_list = True

    def flush() -> None:
        if not buf:
            return
        # soft break: line ending in two spaces -> <br> (classic markdown)
        parts: list[str] = []
        for i, line in enumerate(buf):
            if i < len(buf) - 1 and line.endswith("  "):
                parts.append(line.rstrip() + "\x00BR\x00")
            else:
                parts.append(line)
        joined = "\n".join(parts)
        para, cls, eid = take_dress(joined)
        # BR_TIGHT 20261010: the join newline after a hard break is eaten, so pre-wrap
        # paper (.go-shell p) shows one break, not br + newline (the blank-line ladder).
        html_para = inline(para).replace("\x00BR\x00\n", "<br>").replace("\x00BR\x00", "<br>")
        out.append(f"<p{html_attrs(cls, eid)}>" + html_para + "</p>")
        buf.clear()

    def flush_fence() -> None:
        nonlocal fence, fence_kind
        if fence is None:
            return
        body = html.escape("\n".join(fence))
        # bare ``` = code; ```ascii = art plate; ```card = mono slip (class mono-card — not .lorecard)
        kind = (fence_kind or "code").strip().lower()
        if kind in ("ascii", "art"):
            cls = "ascii"
        elif kind in ("card", "bizcard", "slip"):
            cls = "mono-card"
        else:
            cls = "code"
            if kind and kind not in ("code", "txt", "text", ""):
                # unknown language still code, keep tag as extra class if safe
                safe = re.sub(r"[^a-z0-9_-]+", "", kind)[:24]
                if safe and safe != "code":
                    cls = f"code lang-{safe}"
        out.append(f"<pre class='{cls}'><code>{body}</code></pre>")
        fence = None
        fence_kind = ""

    def flush_table() -> None:
        nonlocal table, table_i
        if table is None:
            return
        out.append(md_table_html(table, inline, table_i))
        table_i += 1
        table = None

    def inline(s: str) -> str:
        held: list[str] = []

        def hold(bit: str) -> str:
            held.append(bit)
            return f"\x00@{len(held) - 1}@\x00"

        s = re.sub(
            r"`([^`]+)`",
            lambda m: hold("<code>" + html.escape(m.group(1)) + "</code>"),
            s,
        )
        s = IMG_EMBED_RE.sub(
            lambda m: hold(img_tag(m.group(1), m.group(2) or "")),
            s,
        )
        s = IMG_TOKEN_RE.sub(
            lambda m: hold(img_tag(m.group(1), m.group(2) or "")),
            s,
        )
        s = OUTLINK_RE.sub(
            lambda m: hold(outlink_html(m.group(1), m.group(2) or "")),
            s,
        )
        s = DEF_TOKEN_RE.sub(  # DICTIONARY
            lambda m: hold(def_link_html(m.group(1), m.group(2) or "")),
            s,
        )
        s = ROM_TOKEN_RE.sub(
            lambda m: hold(rom_launch_html(m.group(1), m.group(2) or "")),
            s,
        )
        s = LINK_CRATE_RE.sub(
            lambda m: hold(print_link_token(m.group(1), m.group(2), m.group(3) or "")),  # POCKET_LINK_GO_HOST
            s,
        )
        s = IMG_MD_RE.sub(
            lambda m: hold(img_tag(m.group(2), m.group(1) or "")),
            s,
        )
        s = MD_LINK_RE.sub(
            lambda m: hold(print_md_link(m.group(1), m.group(2), base)),
            s,
        )
        s = re.sub(
            r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
            lambda m: hold(
                f'<a class="wiki" href="{html.escape(wiki_href(m.group(1)), True)}">'
                f"{html.escape(m.group(2) or m.group(1))}</a>"
            ),
            s,
        )
        s = TAG_RE.sub(lambda m: hold(tag_chip(m.group(1))), s)
        s = DICT_SIGIL_RE.sub(lambda m: hold(def_link_html(m.group(1), m.group(1), "$")), s)  # DICTIONARY
        s = CITE_CRATE_RE.sub(lambda m: hold(crate_cite_chip(m.group(1))), s)
        s = CB_CITE_RE.sub(lambda m: hold(cb_cite_chip(m.group(1))), s)  # CODEBAY: EN/EV/OT/MAL/bare codes
        s = SPAN_RE.sub(
            lambda m: hold(f"<span{html_attrs(*parse_spec(m.group(1) or ''))}>")
            + m.group(2)
            + hold("</span>"),
            s,
        )
        s = DIV_INLINE_RE.sub(
            lambda m: hold(f"<div{html_attrs(*parse_spec(m.group(1)))}>")
            + m.group(2)
            + hold("</div>"),
            s,
        )
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
        s = re.sub(
            r"(?<![A-Za-z0-9*_])_([^_\n]+?)_(?![A-Za-z0-9*_])",
            r"<em>\1</em>",
            s,
        )
        s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
        return re.sub(r"\x00@(\d+)@\x00", lambda m: held[int(m.group(1))], s)

    for line in lines:
        if fence is not None:
            if line.strip().startswith("```"):
                flush_fence()
            else:
                fence.append(line)
            continue
        if line.strip().startswith("```"):
            end_quote()
            end_list()
            flush()
            flush_table()
            fence = []
            # language tag on opening fence: ```ascii / ```card / ```python
            tag = line.strip()[3:].strip()
            fence_kind = tag.split()[0] if tag else ""
            continue
        if line.lstrip().startswith("|"):
            end_quote()
            end_list()
            flush()
            if table is None:
                table = []
            table.append(line)
            continue
        flush_table()
        quoted = line.lstrip().startswith(">")
        if quoted:
            end_list()
            flush()
            if not in_quote:
                out.append('<blockquote class="window">')
                in_quote = True
            q = re.sub(r"^\s*>\s?", "", line)
            if q.strip():
                text, cls, eid = take_dress(q)
                out.append(f"<p{html_attrs(cls, eid)}>" + inline(text) + "</p>")
            continue
        end_quote()
        raw = line.strip()
        if (
            FACE_CRATE_RE.fullmatch(raw)
            or LINK_CRATE_RE.fullmatch(raw)
            or DOORS_SLOT_RE.fullmatch(raw)
            or META_SLOT_RE.fullmatch(raw)
            or RECENT_SLOT_RE.fullmatch(raw)
            or TREE_SLOT_RE.fullmatch(raw)
            or raw
            in (
                "{{images}}",
                "{{slides}}",
                "{{files}}",
                "{{spines}}",
                "{{dir}}",
                "{{list}}",
                "{{dirtree}}",
                "{{tree}}",
                "{{faces}}",
                "{{cards}}",
                "{{shelf}}",
                "{{cover}}",
                "{{jacket}}",
                "{{edges}}",
                "{{headers}}",
            )
        ):
            end_list()
            flush()
            while out and "md-gap" in out[-1]:
                out.pop()
            out.append(raw)
            continue
        span_open = SPAN_LINE.match(raw)
        if span_open:
            end_list()
            flush()
            spec = span_open.group(1) or ""
            rest = span_open.group(2) or ""
            attrs = html_attrs(*parse_spec(spec))
            close_m = SPAN_CLOSE_INLINE.search(rest)
            if close_m:
                inner = rest[: close_m.start()]
                after = rest[close_m.end() :]
                out.append(f"<span{attrs}>" + inline(inner) + "</span>")
                if after.strip():
                    buf.append(after)
            elif rest.strip():
                out.append(f"<span{attrs}>" + inline(rest) + "</span>")
            else:
                out.append(f"<span{attrs}>")
                open_spans += 1
            continue
        if SPAN_CLOSE.match(raw):
            end_list()
            flush()
            if open_spans:
                out.append("</span>")
                open_spans -= 1
            continue
        opened = DIV_OPEN.match(raw)
        if opened:
            end_list()
            flush()
            spec = opened.group(1)
            rest = opened.group(2) or ""
            close_m = DIV_CLOSE_INLINE.search(rest)
            if close_m:
                inner = rest[: close_m.start()]
                after = rest[close_m.end() :]
                out.append(
                    f"<div{html_attrs(*parse_spec(spec))}>"
                    + inline(inner)
                    + "</div>"
                )
                if after.strip():
                    buf.append(after)
            else:
                out.append(f"<div{html_attrs(*parse_spec(spec))}>")
                open_divs += 1
                if rest.strip():
                    out.append(inline(rest))
            continue
        if DIV_CLOSE.match(raw):
            end_list()
            flush()
            if open_divs:
                out.append("</div>")
                open_divs -= 1
            continue
        hm = HEADING_RE.match(line)
        if hm:
            end_list()
            flush()
            n = min(max(len(hm.group(1)), 1), 6)
            text, cls, eid = take_dress(hm.group(2).strip())
            out.append(f"<h{n}{html_attrs(cls, eid)}>" + inline(text) + f"</h{n}>")
        elif line.strip() == "---":
            end_list()
            flush()
            out.append("<hr>")
        elif BULLET_LIST_RE.match(line):
            flush()
            start_list()
            parsed = parse_bullet_line(line)
            if parsed:
                text, cls, eid = take_dress(parsed["rest"])
                mark = parsed["key"]
                idx = None
                if mark in BULLET_TOGGLE:
                    idx = bullet_i
                    bullet_i += 1
                out.append(bullet_li_html(text, cls, eid, mark, idx, inline))
            else:
                text, cls, eid = take_dress(re.sub(r"^[-*]\s+", "", line))
                out.append(f"<li{html_attrs(cls, eid)}>" + inline(text) + "</li>")
        elif not line.strip():
            end_list()
            flush()
            # Micro-doc letter spacing only at top level, between real content.
            # Inside {{div}} shells, blanks are readable structure only — an
            # md-gap there becomes a grid/flex child and collapses bay yards.
            # Leading blanks (before anything is emitted) also become a visible
            # top gap on Tags/Glen; skip those so coats can kiss the chrome.
            if open_divs == 0 and out:
                prev = out[-1]
                if prev.startswith("<p") and "md-gap" not in prev:
                    out.append('<p class="md-gap" aria-hidden="true"></p>')
        else:
            end_list()
            buf.append(line)
    flush()
    flush_fence()
    flush_table()
    end_quote()
    end_list()
    while open_spans:
        out.append("</span>")
        open_spans -= 1
    while open_divs:
        out.append("</div>")
        open_divs -= 1
    gap = '<p class="md-gap" aria-hidden="true"></p>'
    while out and out[-1] == gap:
        out.pop()
    return "\n".join(out)


def chip_code_is_trunk_wild(seg: str) -> bool:
    """Trunk slot not yet sealed: * or T* (optional three-slot form)."""
    s = (seg or "").strip().upper()
    return s in ("*", "T*")


def chip_code_is_trunk_seg(seg: str) -> bool:
    return bool(re.fullmatch(r"T\d+", seg or "", re.I)) or chip_code_is_trunk_wild(seg)


def chip_code_is_branch_seg(seg: str) -> bool:
    return bool(re.fullmatch(r"B\d+", seg or "", re.I))


def chip_code_parse(raw: str) -> dict | None:
    """One chain address: group-number, then trunk / branch / leaf.

    OT-008.T01.B002.L03 -> group OT, log 008, trunk T01, branch B002, leaf L03.
    OT-008.B002 -> bag + branch only (trunk omitted; preferred pre-timber cite).
    OT-008.*.B002 or OT-008.T*.B002 -> same idea with an explicit wild trunk slot.
    Groups are OT, NT, ONT, or any letter prefix. Dots are depth, not extra cites.
    """
    s = (raw or "").strip().lstrip("^").strip()
    if not s or not CHIP_CODE_BODY_RE.fullmatch(s):
        return None
    bits = [p.upper() for p in s.split(".") if p]
    head = bits[0]
    if "-" not in head:
        return None
    group, number = head.split("-", 1)
    if not group or not number:
        return None
    segs = bits[1:]
    trunk_wild = bool(segs) and chip_code_is_trunk_wild(segs[0])
    trunk_omit = bool(segs) and chip_code_is_branch_seg(segs[0])
    trunk_open = trunk_wild or trunk_omit
    code = head if not segs else head + "." + ".".join(segs)
    return {
        "group": group,
        "number": number,
        "segs": segs,
        "code": code,
        "display": [head] + segs,
        "bins": [group, number] + segs,
        "trunk_wild": trunk_wild,
        "trunk_omit": trunk_omit,
        "trunk_open": trunk_open,
    }


def chip_code_wild_rest(segs: list[str]) -> list[str]:
    """Segs under the bag after skipping a trunk slot (* / T* / T01).

    Bare BAG.B### has no trunk slot — the segs themselves are the rest.
    """
    if not segs:
        return []
    if chip_code_is_trunk_wild(segs[0]) or re.fullmatch(r"T\d+", segs[0] or "", re.I):
        return list(segs[1:])
    return list(segs)


def chip_code_fill_wild(raw: str) -> str:
    """If trunk is open, pick the lowest real T## under the bag that holds the rest."""
    parsed = chip_code_parse(raw)
    if parsed is None or not parsed.get("trunk_open"):
        return chip_code_norm(raw)
    root = codes_host_root()
    if root is None:
        return parsed["code"]
    bag = root / parsed["group"] / parsed["number"]
    rest = chip_code_wild_rest(parsed["segs"])
    if not rest:
        return parsed["group"] + "-" + parsed["number"]
    if not bag.is_dir():
        return parsed["code"]
    hits: list[str] = []
    try:
        kids = sorted(bag.iterdir(), key=lambda p: p.name.upper())
    except OSError:
        return parsed["code"]
    for child in kids:
        if not child.is_dir() or not re.fullmatch(r"T\d+", child.name, re.I):
            continue
        cur = child
        ok = True
        for j, seg in enumerate(rest):
            last = j == len(rest) - 1
            try:
                if last and chip_code_is_line(seg):
                    if not (cur / (seg + ".md")).is_file():
                        ok = False
                        break
                else:
                    nxt = cur / seg
                    if not nxt.is_dir():
                        ok = False
                        break
                    cur = nxt
            except OSError:
                ok = False
                break
        if ok:
            hits.append(child.name.upper())
    if not hits:
        return parsed["code"]
    filled = parsed["group"] + "-" + parsed["number"] + "." + hits[0]
    if rest:
        filled += "." + ".".join(rest)
    return chip_code_norm(filled) or filled


def chip_code_norm(raw: str) -> str:
    parsed = chip_code_parse(raw)
    return parsed["code"] if parsed else ""


def chip_code_group(raw: str) -> str:
    s = (raw or "").strip().lstrip("^").strip().upper()
    if re.fullmatch(r"[A-Z]{1,12}", s):
        return s
    parsed = chip_code_parse(raw)
    return parsed["group"] if parsed else ""


def chip_code_parts(code: str) -> list[str]:
    parsed = chip_code_parse(code)
    return list(parsed["display"]) if parsed else []


def chip_code_chain(code: str) -> list[str]:
    parts = chip_code_parts(code)
    acc: list[str] = []
    out: list[str] = []
    for part in parts:
        acc.append(part)
        out.append(".".join(acc))
    return out


def chip_code_is_line(seg: str) -> bool:
    return bool(re.fullmatch(r"L\d+", seg or "", re.I))


def chip_code_at_bins(bins: list[str]) -> str:
    if not bins:
        return ""
    if len(bins) == 1:
        return bins[0]
    head = bins[0] + "-" + bins[1]
    if len(bins) == 2:
        return head
    return head + "." + ".".join(bins[2:])


def chip_code_rel(code: str) -> tuple[str, bool]:
    """Path under go.codes: GROUP/NUMBER/T../B../Lxx.md. Leaf is a file; else a hall.

    Open trunk (* / T* / bare BAG.B###): resolve to a real trunk when bag+rest
    exist; else the bag hall. Never returns a literal * or T* folder, and never
    parks a branch directly under the bag.
    """
    parsed = chip_code_parse(code)
    if parsed is None:
        group = chip_code_group(code)
        if group:
            return group, True
        return "", False
    if parsed.get("trunk_open"):
        filled = chip_code_fill_wild(parsed["code"])
        filled_p = chip_code_parse(filled)
        if filled_p is not None and not filled_p.get("trunk_open"):
            parsed = filled_p
        else:
            return parsed["group"] + "/" + parsed["number"], True
    bins = parsed["bins"]
    last = bins[-1]
    if parsed["segs"] and chip_code_is_line(last):
        return "/".join(bins[:-1] + [last + ".md"]), False
    return "/".join(bins), True


def chip_code_from_rel(rel: str) -> str:
    here = (rel or "").replace("\\", "/").strip("/")
    if here.lower().endswith(".md"):
        here = here[:-3]
    parts = [
        p
        for p in here.split("/")
        if p and p.lower() not in {"index", "_shell", "_index"}
    ]
    if not parts:
        return ""
    if len(parts) == 1 and re.fullmatch(r"[A-Za-z]{1,12}", parts[0]):
        return parts[0].upper()
    if re.fullmatch(r"[A-Za-z]{1,12}-\d{1,8}", parts[0], re.I):
        return chip_code_norm(".".join(parts))
    if (
        len(parts) >= 2
        and re.fullmatch(r"[A-Za-z]{1,12}", parts[0])
        and re.fullmatch(r"\d{1,8}", parts[1])
    ):
        return chip_code_norm(parts[0] + "-" + parts[1] + (
            ("." + ".".join(parts[2:])) if len(parts) > 2 else ""
        ))
    return ""


def chip_code_href(code: str) -> str:
    rel, _is_dir = chip_code_rel(code)
    slug = codes_host_slug()
    if not rel:
        return "/?h=" + quote(slug)
    return "/?h=" + quote(slug) + "&p=" + quote(rel, safe="/")


def note_chip_code(meta: dict | None, rel: str = "", path: Path | None = None) -> str:
    """Full ZIP on a codes paper: YAML code:, else path OT/001/T01/B006."""
    meta = meta or {}
    code = chip_code_norm(str(meta.get("code") or ""))
    if code:
        return code
    if path is not None:
        try:
            rel = path.relative_to(active_vault()).as_posix()
        except ValueError:
            pass
    return chip_code_from_rel(rel or "")


def chip_code_chip(raw: str) -> str:
    """One cite, one link to that exact node. Dots are the address, not extra doors."""
    if is_event_cite(raw):
        return event_code_chip(raw)
    # LEGACY_CITES 20261011: bare ^ABC-123 is a glass box now, not a vens person. Only ^EN- feeds vens.
    parsed = chip_code_parse(raw)
    if parsed is None:
        return html.escape("^" + str(raw or ""))
    code = parsed["code"]
    href = chip_code_href(code)  # CODEBAY: nothing mints on view
    return (
        '<a class="chipcode" href="'
        + html.escape(href, True)
        + '" title="'
        + html.escape("^" + code, True)
        + '">^'
        + html.escape(code)
        + "</a>"
    )


def ensure_en_page(raw: str) -> Path | None:
    """Click-mint for an unknown ^EN- entity: <slug>.md, same slip as a person mint."""
    found = en_resolve(raw)
    if found is not None:
        return found
    if people_code_norm(raw):
        return ensure_people_note(raw)  # ^EN-MIS-777 mints the legacy MIS-777.md slip
    slug = en_slug(raw)
    if not slug or slug.startswith("."):
        return None
    root = people_root()
    if root is None:
        root = HOSTS_ROOT / PEOPLE_HOST_SLUG
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
    dest = root / (slug + ".md")
    if dest.name.lower() in {n.lower() for n in RESERVED_NOTES}:
        return None
    if dest.is_file():
        return dest
    title = str(raw or "").strip()
    if title[:1] == "^":
        title = title[1:]
    if title[:3].lower() == "en-":
        title = title[3:]
    lines = [
        "---",
        "crate: " + mint_crate_id(),
        "title: " + yaml_scalar(title or slug),
        "entity: " + yaml_scalar(slug),
        "kind: kven",
        "type: entity",
        "---",
        "",
        "# {{title}}",
        "",
    ]
    dest.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    _EN_INDEX["sig"] = None
    return dest


def wiki_page(query: str, exact: list[Path], nearby: list[Path], linked: list[Path]) -> bytes:
    q = html.escape(query)
    bits = [f"<h1>[[{q}]]</h1>"]
    if exact:
        bits.append("<h2>this name</h2>" + hit_list(exact))
    if nearby:
        bits.append("<h2>nearby names</h2>" + hit_list(nearby))
    if linked:
        bits.append("<h2>linked from</h2>" + hit_list(linked))
    if not exact and not nearby and not linked:
        bits.append("<p>no file by that name, and nobody wikilinked it.</p>")
    return page(
        f"[[{query}]]",
        "\n".join(bits),
        "#6e6254",
        "query",
        pocket_bar(""),
        librarian=False,
    )


def def_link_html(raw: str, label: str = "", sigil: str = "") -> str:
    """DICTIONARY: {{def:word|label}} / $word -> dotted dictionary link (a.def)."""
    word = dict_word_slug(raw)
    shown = (label or "").strip() or (str(raw or "").strip())
    if not word:
        return html.escape(sigil + shown)
    href, exists = dict_href(word)
    cls = "def" if exists else "def is-missing"
    tip = POCKET_SCHEME + "." + DICT_HOST_SLUG + "/" + word + ("" if exists else " (blank - click to start it)")
    return (
        f'<a class="{cls}" href="{html.escape(href, True)}" data-def="{html.escape(word, True)}" '
        f'title="{html.escape(tip, True)}">{html.escape(shown)}</a>'
    )


def notes_with_chip(prefix: str) -> list[dict]:
    """Notes that cited this chain node, or a deeper address under it."""
    fill_cache: dict[str, str] = {}
    cbp = cb_parse(prefix)  # CODEBAY: hand chains roll up too
    group = ""
    needle = ""
    if cbp is None:
        return []
    if cbp["levels"] or cbp["glass"]:
        needle = cbp["code"]
    else:
        group = cbp["bank"]
    hits: list[dict] = []
    seen: set[str] = set()
    cidx = _cite_index()  # CITE_CACHE
    hosts = [lobby_host()] + list(discover_hosts().values())
    for host in hosts:
        if host is None:
            continue
        if is_codes_host(host):
            continue
        with using_host(host):
            # Hall papers (index.md) count as cites — same set as pocket_cited_codes.
            for p in _cite_hash_notes(cidx):
                pocket = _cite_pocket(host, p)
                if not pocket or pocket in seen:
                    continue
                facts = _cite_facts(p, _cite_stamp(cidx, p))
                if not facts["ok"]:
                    continue
                codes = _cite_note_codes(cidx, host, p, facts)
                if needle:
                    ok = any(cb_cite_under(c, needle, fill_cache) for c in codes)
                else:
                    ok = any(c.upper().startswith(group + "-") for c in codes)
                if not ok:
                    continue
                seen.add(pocket)
                hits.append(
                    {
                        "pocket": pocket,
                        "title": facts["mtitle"]
                        or pocket_title(pocket)
                        or p.stem,
                        "href": href_from_pocket(pocket)
                        if host.name
                        else page_href(p.relative_to(active_vault()).as_posix()),
                        "crate": file_crate(p),
                    }
                )
    return hits


def _drop_code_paper(path: Path) -> None:
    """Unlink a codes paper, its cabinet twins, and empty parent folders."""
    page = path
    if path.is_file() and path.name.lower() == PAPER_NAME:
        page = path.parent
    for kind in SHELF_KIND:
        dest = shelf_file(kind, page)
        if dest is None or not dest.is_file():
            continue
        try:
            dest.unlink()
        except OSError:
            pass
    try:
        path.unlink()
    except OSError:
        return
    folder = path.parent
    root = codes_host_root()
    while root is not None and folder != root:
        try:
            next(folder.iterdir())
            break
        except StopIteration:
            try:
                folder.rmdir()
            except OSError:
                break
            folder = folder.parent
        except OSError:
            break


def _compost_face(y: sqlite3.Connection, group: str, serial: int):
    row = y.execute(
        """
        SELECT face_id, title, working_title, bag_code, tags_json, energy_json,
               testament, face_serial, msg_count, create_time, create_date_utc
        FROM faces
        WHERE face_serial = ? AND UPPER(COALESCE(testament, '')) = ?
        LIMIT 1
        """,
        (serial, group),
    ).fetchone()
    if row:
        return row
    return y.execute(
        """
        SELECT face_id, title, working_title, bag_code, tags_json, energy_json,
               testament, face_serial, msg_count, create_time, create_date_utc
        FROM faces
        WHERE bag_code LIKE ? OR bag_code = ?
        LIMIT 1
        """,
        (f"%-{group}-{serial:03d}", f"{group}-{serial:03d}"),
    ).fetchone()


def compost_message_html(meta: dict | None, rel: str = "") -> str:
    meta = meta or {}
    code = chip_code_norm(str(meta.get("code") or ""))
    if not code:
        code = chip_code_from_rel(rel or "")
    text = _compost_message_text(code)
    if not text:
        return ""
    return '<div class="compost-msg">' + html.escape(text) + "</div>"


def _header_set_tags(headers: str, slugs: list[str], *, replace: bool = False) -> str:
    lines = (headers or "").split("\n") if headers else []
    have: list[str] = []
    out: list[str] = []
    for line in lines:
        if line.lower().startswith("tags:"):
            have.extend(split_tags(line.split(":", 1)[1]))
            continue
        out.append(line)
    seen: set[str] = set()
    merged: list[str] = []
    for raw in ([] if replace else have) + list(slugs):
        word = tag_slug(raw)
        if not word or word in seen:
            continue
        seen.add(word)
        merged.append(word)
    if merged:
        out.append("tags: " + ", ".join(merged))
    return "\n".join(out)


def _strip_code_paper_stock(markdown: str) -> tuple[str, list[str]]:
    """Drop the mint blurb and hash-only lines. Return leftover body + pulled slugs."""
    pulled: list[str] = []
    kept: list[str] = []
    for line in (markdown or "").split("\n"):
        stripped = line.strip()
        if stripped == CODE_PAPER_BLURB:
            continue
        if stripped and HASH_ONLY_LINE_RE.match(stripped):
            for m in TAG_RE.finditer(stripped):
                word = tag_slug(m.group(1))
                if word:
                    pulled.append(word)
            continue
        kept.append(line)
    body = "\n".join(kept).strip()
    if not body:
        body = "# {{code}}"
    return body + "\n", pulled


def _compost_chip_ids(
    y: sqlite3.Connection | None,
    face_id: str,
    start_seq: int | None = None,
    end_seq: int | None = None,
) -> list[str]:
    """Yard message chip_ids in this ZIP, seq order. One seq if start==end."""
    if y is None or not face_id:
        return []
    try:
        if start_seq is None:
            rows = y.execute(
                "SELECT chip_id FROM messages WHERE face_id=? ORDER BY seq",
                (face_id,),
            )
        else:
            en = end_seq if end_seq is not None else start_seq
            rows = y.execute(
                """
                SELECT chip_id FROM messages
                WHERE face_id=? AND seq BETWEEN ? AND ?
                ORDER BY seq
                """,
                (face_id, start_seq, en),
            )
    except sqlite3.Error:
        return []
    out: list[str] = []
    for row in rows:
        try:
            cid = str(row["chip_id"] or "").strip()
        except (KeyError, IndexError, TypeError):
            cid = str(row[0] or "").strip() if row else ""
        if cid:
            out.append(cid)
    return out


def recent_limit(raw: str | None) -> int:
    n = RECENT_COUNT
    if raw is not None and str(raw).strip().isdigit():
        n = int(raw)
    return max(1, min(n, RECENT_CAP))


def recent_hits(limit: int | str | None = None) -> list[dict]:
    n = recent_limit(str(limit) if limit is not None else None)
    ranked: list[tuple[float, Path]] = []
    for p in iter_mtime_notes():
        try:
            at = p.stat().st_mtime
        except OSError:
            continue
        ranked.append((at, p))
    ranked.sort(key=lambda t: t[0], reverse=True)
    hits: list[dict] = []
    for at, p in ranked[:n]:
        door = door_for_path(p)
        title = ""
        href = ""
        pocket = ""
        if door is not None:
            title = str(door.get("title") or "").strip()
            href = str(door.get("href") or "").strip()
            pocket = str(door.get("pocket") or "").strip()
        if not href:
            try:
                rel = p.relative_to(HOSTS_ROOT.resolve()).as_posix()
            except (OSError, ValueError):
                continue
            with using_host(lobby_host()):
                href = page_href(rel)
                title = md_list_label(p) if p.suffix.lower() == ".md" else p.stem
                if p.name.lower() == START_NAME:
                    pocket = POCKET_SCHEME
                elif p.name.lower() == ROAM_NAME:
                    pocket = "roam"
                elif p.name.lower() == RECENT_NAME:
                    pocket = "recent"
                else:
                    pocket = "go/" + p.stem
        stamp = datetime.fromtimestamp(int(at)).strftime("%b %d %H:%M")
        hits.append(
            {
                "title": title or p.stem,
                "href": href or "/",
                "pocket": pocket,
                "when": stamp,
            }
        )
    return hits


def recent_block(limit: int | str | None = None) -> str:
    hits = recent_hits(limit)
    if not hits:
        return '<div class="recentlook taglook-empty">no notes have been kept yet</div>'
    items = []
    for hit in hits:
        path = str(hit.get("pocket") or "").strip()
        when = str(hit.get("when") or "").strip()
        bits = []
        if when:
            bits.append('<time class="hit-when">' + html.escape(when) + "</time>")
        bits.append(
            "<a href=\""
            + html.escape(str(hit.get("href") or "/"), True)
            + "\">"
            + html.escape(str(hit.get("title") or "note"))
            + "</a>"
        )
        if path:
            bits.append('<span class="hit-path">' + html.escape(path) + "</span>")
        items.append("<li>" + "".join(bits) + "</li>")
    return (
        '<div class="recentlook"><ul class="dir hits">'
        + "".join(items)
        + "</ul></div>"
    )


def injector_form_html(
    land: str,
    fields: list[tuple[str, str, str]],
    folder: Path,
    crumb_rel: str | None,
) -> str:
    # Standing = the page that owns the recipe. When the open crumb is a note,
    # that note (not its parent folder index) must supply insert_parse_recipe —
    # otherwise a hidden injector sheet's clay is ignored and only the title lands.
    # land:here still files into clay_folder(standing) = the note's parent hall.
    standing = ""
    try:
        if crumb_rel:
            here = (crumb_rel or "").replace("\\", "/").strip("/")
            seat = safe_rel(here) if here else None
            if seat is not None and seat.is_file():
                standing = pocket_key(seat)
            else:
                standing = pocket_key(folder_from_rel(crumb_rel, folder) or folder)
        else:
            standing = pocket_key(folder)
    except OSError:
        standing = pocket_key(folder)
    land = (land or "here").strip() or "here"
    bits = [
        '<form class="pg-injector" method="post" action="/api/insert">',
        '<input type="hidden" name="pocket" value="'
        + html.escape(standing, True)
        + '">',
        '<input type="hidden" name="land" value="' + html.escape(land, True) + '">',
    ]
    for kind, name, label in fields:
        shown = html.escape(label or name.replace("-", " "))
        fid = "inj-" + html.escape(name, True)
        bits.append('<label class="pg-injector-row" for="' + fid + '">')
        bits.append('<span class="pg-injector-label">' + shown + "</span>")
        if kind == "textarea":
            bits.append(
                '<textarea class="pg-injector-field" id="'
                + fid
                + '" name="f_'
                + html.escape(name, True)
                + '" rows="4" required></textarea>'
            )
        else:
            bits.append(
                '<input class="pg-injector-field" id="'
                + fid
                + '" type="text" name="f_'
                + html.escape(name, True)
                + '" autocomplete="off" spellcheck="false" required>'
            )
        bits.append("</label>")
    bits.append('<button type="submit">post</button>')
    bits.append("</form>")
    return "".join(bits)


def headers_block(meta: dict) -> str:
    if not meta:
        return ""
    rows = "".join(
        fm_row(k, str(v))
        for k, v in meta.items()
        if k.lower() != "crate" and not str(k).lower().endswith("_href")
    )
    if not rows:
        return ""
    return (
        "<details class='headers'>"
        "<summary>headers</summary>"
        f"<dl class='fm'>{rows}</dl>"
        "</details>"
    )


def load_index(folder: Path) -> tuple[dict, str] | None:
    p = shell_path(folder)
    if not p.is_file():
        return None
    return read_page_fm(p)  # SKYSHARED: a _shell.sky body comes back marked as Sky


def nearest_index_folder(page: Path | None) -> Path | None:
    """Closest folder that has `_shell.md` (or leftover `_index.md`), walking up."""
    if page is None:
        return None
    cur = page
    try:
        if cur.is_file():
            cur = cur.parent
    except OSError:
        return None
    try:
        vault = active_vault().resolve()
        cur = cur.resolve()
    except OSError:
        return None
    while True:
        if has_shell(cur):
            return cur
        if is_vault_root(cur):
            return cur
        parent = cur.parent
        if parent == cur:
            return cur
        try:
            cur.relative_to(vault)
        except ValueError:
            return None
        cur = parent


def nearest_index_title(folder: Path | None) -> str:
    """Closest `_shell.md` title walking up from this folder (the shell, not vault root)."""
    if folder is None:
        return ""
    cur = folder
    try:
        if cur.is_file():
            cur = cur.parent
    except OSError:
        cur = active_vault()
    while True:
        loaded = load_index(cur)
        if loaded:
            t = str(loaded[0].get("title", "")).strip()
            if t:
                return t
        if is_vault_root(cur):
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    return active_host()


def header_label(host: str, page_title: str) -> str:
    """Window bar: nearest _index title, then this page's title."""
    site = str(host or "").strip()
    page = str(page_title or "").strip()
    if not page:
        return site or active_host()
    if not site or site == page:
        return page
    return f"{site} | {page}"


def kid_order_num(p: Path) -> float:
    """Frontmatter order: for notes (and folder shells). Missing → +inf (after numbered)."""
    meta: dict = {}
    if p.is_dir():
        shell = shell_path(p)
        if shell.is_file():
            meta = read_md_meta(shell)
    elif p.suffix.lower() == ".md":
        meta = read_md_meta(p)
    raw = meta.get("order", meta.get("sort", ""))
    if raw is None or str(raw).strip() == "":
        return float("inf")
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return float("inf")


def kid_sort_key(p: Path) -> tuple:
    """Folders first; within group, frontmatter order: then title/name."""
    ord_n = kid_order_num(p)
    if p.is_dir():
        return (0, ord_n, p.name.lower(), p.name.lower())
    if p.suffix.lower() in {".md", ".chip"} or is_text_guest_path(p) or is_html_guest_path(p):
        return (1, ord_n, md_list_label(p).lower(), p.name.lower())
    return (1, ord_n, p.stem.lower(), p.name.lower())


def visible_kids(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    if _rd.is_rosedoc(folder):  # ROSEDOC_WIRE: package parts are not pages; list its room
        return visible_kids(folder.parent)
    kids = []
    for p in folder.iterdir():
        if p.name in SKIP or stash_name(p.name):
            continue
        if p.name.lower() in {n.lower() for n in RESERVED_NOTES}:
            continue
        if p.is_file() and p.name.lower() in MACHINE_FILES:
            continue
        if is_lobby() and p.name.lower() in {START_NAME, RECENT_NAME, ROAM_NAME, "readme.md"}:
            continue
        if path_list_hidden(p):
            continue
        if _rd.is_rosedoc(p):  # ROSEDOC_WIRE: list the package as its page
            kids.append(rosedoc_paper(p))  # SKYSHARED: file.sky, else file.md
            continue
        if p.suffix.lower() == ".md" and p.is_file() and p.with_suffix(SKY_EXT).is_file():
            continue  # SKYSHARED: x.sky and x.md are one page; the .sky is listed
        if (
            p.is_dir()
            or p.suffix.lower() in {".md", ".canvas", ".chip", SKY_EXT}
            or is_text_guest_path(p)
            or is_html_guest_path(p)
        ):
            kids.append(p)
    kids.sort(key=kid_sort_key)
    return kids


def door_slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s if s and ENV_NAME.fullmatch(s) else ""


def _connected_lobby_door(
    host: Host,
    here_n: str,
    pins: dict[str, int],
    icons: dict[str, str],
    is_chips: bool,
    i: int,
    *,
    scheme: str,
) -> dict:
    """Start {{doors}} card for a yaml-connected host (roam.* or exterior go.*)."""
    slug = host.name
    scheme_n = (scheme or "go").strip().lower() or "go"
    scheme_shown = POCKET_SCHEME if scheme_n == "go" else scheme_n  # OIX_PREFIX: class stays door-go
    n = 0
    if host.root.is_dir():
        n = sum(
            1
            for p in walk_host_notes(host.root)
            if p.name.lower() not in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}
        )
    classes = ["world", f"door-n{i}", f"door-{scheme_n}"]
    if is_chips:
        classes.append("door-chip")
    ds = door_slug(slug)
    if slug:
        classes.append(f"door-{ds or slug}")
    if here_n == slug or here_n.startswith(slug + "/"):
        classes.append("on")
    pin_rank = pins.get(slug)
    if pin_rank is not None:
        classes.append("door-pinned")
    # Same door face fields as go.*: shell frontmatter (_shell.md) via load_index.
    # host.title / environment still come from _hosts.yaml for the roam hook.
    meta: dict = {}
    loaded = load_index(host.root)
    if loaded:
        meta = loaded[0] or {}
    label = str(meta.get("title") or host.title or slug).strip() or slug
    section = str(meta.get("section") or meta.get("neighborhood") or "").strip()
    deck = ""
    if not is_chips:
        for key in ("deck", "blurb", "lede", "description", "summary"):
            raw = str(meta.get(key) or "").strip()
            if raw:
                deck = raw
                break
        if not deck:
            deck = scheme_shown + "." + slug
    bits = [f"<strong>{html.escape(label)}</strong>"]
    if deck:
        bits.append(f"<span class='door-deck'>{html.escape(deck)}</span>")
        classes.append("has-deck")
    if not is_chips:
        bits.append(f"<span class='note-details'>{n}</span>")
    yaml_icon = icons.get(slug, "")
    face = door_face_html(label, meta, yaml_icon)
    classes.append("has-face")
    hue = door_hue(meta, label)
    href = "/?h=" + quote(slug)
    card = (
        f'<a class="{html.escape(" ".join(classes), True)}" '
        f'href="{html.escape(href, True)}" '
        f'data-door="{html.escape(slug, True)}"'
        + (f' data-section="{html.escape(section, True)}"' if section else "")
        + f' style="--door-hue:{html.escape(hue, True)}"'
        + ">"
        + face
        + "<span class='door-copy'>"
        + "".join(bits)
        + "</span>"
        + "</a>"
    )
    return {
        "card": card,
        "section": section,
        "pin": pin_rank,
        "name": slug.lower(),
        "label": label.lower(),
    }


def _roam_lobby_door(
    host: Host,
    here_n: str,
    pins: dict[str, int],
    icons: dict[str, str],
    is_chips: bool,
    i: int,
) -> dict:
    return _connected_lobby_door(
        host, here_n, pins, icons, is_chips, i, scheme="roam"
    )


def navbar_links(folder: Path, here: str = "") -> str:
    """Lightweight auto folder nav for the current hall — not door cards."""
    here_n = (here or "").replace("\\", "/").strip("/").lower()
    bits: list[str] = ['<nav class="pg-navbar">']
    for p in visible_kids(folder):
        if not p.is_dir():
            continue
        try:
            rel = p.relative_to(active_vault()).as_posix()
        except ValueError:
            rel = p.name
        cls = (
            ' class="on"'
            if here_n and rel.replace("\\", "/").strip("/").lower() == here_n
            else ""
        )
        bits.append(
            '<a'
            + cls
            + ' href="'
            + html.escape(kid_href(p), True)
            + '">'
            + html.escape(p.name)
            + "</a>"
        )
    bits.append("</nav>")
    if len(bits) == 2:
        return '<nav class="pg-navbar"></nav>'
    return "".join(bits)


def navbar_files(folder: Path, here: str = "") -> str:
    """Same strip as navbar_links, but lists files in this hall — not folders."""
    here_n = (here or "").replace("\\", "/").strip("/").lower()
    bits: list[str] = ['<nav class="pg-navbar">']
    for p in visible_kids(folder):
        if p.is_dir():
            continue
        try:
            rel = p.relative_to(active_vault()).as_posix()
        except ValueError:
            rel = p.name
        cls = (
            ' class="on"'
            if here_n and rel.replace("\\", "/").strip("/").lower() == here_n
            else ""
        )
        label = md_list_label(p) if p.suffix.lower() in {".md", ".canvas", ".chip"} else p.name
        bits.append(
            '<a'
            + cls
            + ' href="'
            + html.escape(kid_href(p), True)
            + '">'
            + html.escape(label)
            + "</a>"
        )
    bits.append("</nav>")
    if len(bits) == 2:
        return '<nav class="pg-navbar"></nav>'
    return "".join(bits)


def _dirtree_rel(p: Path) -> str:
    try:
        rel = p.relative_to(active_vault()).as_posix()
    except ValueError:
        rel = p.name
    rel = rel.replace("\\", "/").strip("/").lower()
    if p.is_file() and rel.endswith(".md"):
        rel = rel[:-3]
    elif p.is_file() and rel.endswith(".chip"):
        rel = rel[:-5]
    return rel


def _dirtree_here(here: str) -> str:
    n = (here or "").replace("\\", "/").strip("/").lower()
    if n.endswith(".md"):
        n = n[:-3]
    elif n.endswith(".chip"):
        n = n[:-5]
    return n


def _dirtree_on(p: Path, here_n: str) -> bool:
    if not here_n:
        return False
    rel = _dirtree_rel(p)
    if not rel:
        return False
    if p.is_dir():
        return here_n == rel or here_n.startswith(rel + "/")
    return here_n == rel


def paint_face(path: Path, meta: dict | None = None, src: str | None = None) -> str:
    if meta is None or src is None:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        meta, src = parse_fm(text)
    meta = dict(meta or {})
    meta["maker"] = card_maker(meta)
    inner = md_lite(src, path.parent)
    try:
        rel = path.relative_to(active_vault()).as_posix()
    except ValueError:
        rel = path.name
    room = path.parent
    if META_SLOT_RE.search(inner):
        def _meta_slot(m: re.Match[str]) -> str:
            return meta_slot_html(room, rel, m.group(1))

        inner = META_SLOT_RE.sub(_meta_slot, inner)
    if CABINET_FIELD_RE.search(inner):
        def _cabinet_field(m: re.Match[str]) -> str:
            return catalog_field_token(room, rel, m.group(1), m.group(2))

        inner = CABINET_FIELD_RE.sub(_cabinet_field, inner)
    if CHIP_FIELD_RE.search(inner):
        def _chip_field(m: re.Match[str]) -> str:
            return catalog_chip_token(room, rel, m.group(1), m.group(2))

        inner = CHIP_FIELD_RE.sub(_chip_field, inner)
    inner = stamp_lorecard_strip(fill_fields(inner, meta), meta)
    crate = str(meta.get("crate") or "").strip()
    klass = str(meta.get("class") or "").strip()
    stem = html.escape(page_name(path), True)  # ROSEDOC parity
    crate_attr = f' data-crate="{html.escape(crate, True)}"' if crate else ""
    class_attr = f' data-class="{html.escape(klass, True)}"' if klass else ""
    card_attr = ' data-card="1"' if is_card_note(meta) else ""
    door = door_for_path(path)
    href = str((door or {}).get("href") or "").strip() or kid_href(path)
    href_attr = f' data-href="{html.escape(href, True)}"' if href else ""
    strip = css_hex(card_strip_color(meta)) if is_card_note(meta) else ""
    style = f' style="--card-strip:{strip}"' if strip else ""
    door_bits = ' role="link" tabindex="0"' if href else ""
    return (
        f'<article class="face" data-face="{stem}"{crate_attr}{class_attr}{card_attr}{href_attr}'
        f"{style}{door_bits}>{inner}</article>"
    )


def face_deck_key(meta: dict | None) -> str:
    """The label a card sorts under â€” class first, then untitled."""
    meta = meta or {}
    klass = str(meta.get("class") or "").strip()
    if klass:
        return klass
    if is_card_note(meta):
        return "unfiled"
    return ""


def face_created_at(path: Path) -> int:
    """TPS stamp titled created (newest if several); else disk mtime."""
    dest = shelf_file("tps", path)
    if dest is not None:
        try:
            obj = tps_read(dest, pocket_key(path))
        except Exception:
            obj = None
        best = 0
        if isinstance(obj, dict):
            for s in obj.get("stamps") or []:
                if not isinstance(s, dict):
                    continue
                if str(s.get("title") or "").strip().lower() != "created":
                    continue
                try:
                    at = int(s.get("at") or 0)
                except (TypeError, ValueError):
                    continue
                if at > best:
                    best = at
        if best > 0:
            return best
    try:
        return int(path.stat().st_mtime)
    except OSError:
        return 0


def face_list(folder: Path, sort: str = "") -> str:
    """Print each note as a face. Hunt slips wear search-style blotter cards.

    sort: "" (class → title → name) | "created" (TPS created newest first, flat).
    """
    sort_n = (sort or "").strip().lower()
    by_created = sort_n in ("created", "create", "tps", "tps-created")  # FACES_CREATED_SORT
    if not by_created and tray_folder_mouth(folder):
        wall = paint_tray_wall(folder)  # CARDS_PHASE2: square faces + class jump chips
        if wall:
            return wall
    shelf = blotter_shelf_spec(folder)  # DEV_SHELF_FULLNOTES
    full = bool(shelf and shelf.faces_full) and _FACES_FULL_DEPTH.get() == 0

    def _slip(hit: dict, n: int) -> str:
        whole = hit.get("full_html") if full else None
        if whole is None:
            return paint_hunt_slip(hit, n=n)
        return paint_hunt_slip(hit, n=n, body=whole, full=True)

    rows: list[tuple[str, str, str, Path, dict, str]] = []
    hunt_hits: list[dict] = []
    flat: list[tuple[int, str, str]] = []  # (-at, name, html) when by_created
    hide = {n.lower() for n in RESERVED_NOTES}
    for p in visible_kids(folder):
        if not p.is_file() or p.suffix.lower() not in {".md", ".chip"}:
            continue
        if p.name.lower() in hide:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        meta, body = parse_fm(text)
        kind = str(meta.get("kind") or "").strip().lower()
        if is_blotter_note(meta):
            rec = hunt_record(p)
            if not rec:
                continue
            if full:
                rec["full_html"] = hunt_slip_full_body(p)
            if by_created:
                at = int(rec.get("at") or 0) or face_created_at(p)
                # paint later after sort so n (slip style) follows order
                flat.append((-at, p.name.lower(), ("hunt", rec)))
            else:
                hunt_hits.append(rec)
            continue
        painted = paint_face(p, meta, body)
        if not painted:
            continue
        if by_created:
            at = face_created_at(p)
            flat.append((-at, p.name.lower(), ("face", painted)))
            continue
        deck = face_deck_key(meta)
        title = str(meta.get("title") or p.stem).strip() or p.stem
        if p.suffix.lower() == ".chip":
            title = str(chip_peek(p).get("name") or "").strip() or title
        rows.append((deck.lower(), title.lower(), p.name.lower(), p, meta, painted))
    if by_created:
        if not flat:
            return "<p>no notes here.</p>"
        flat.sort(key=lambda r: (r[0], r[1]))
        bits: list[str] = []
        hunt_i = 0
        for _neg, _name, payload in flat:
            kind, data = payload
            if kind == "hunt":
                hunt_i += 1
                bits.append(_slip(data, (hunt_i % 3) + 1))
            else:
                bits.append(data)
        faces_cls = "faces faces-full" if full and hunt_i else "faces"
        return f'<div class="{faces_cls}">' + "".join(bits) + "</div>"
    chunks: list[str] = []
    if hunt_hits:
        hunt_hits.sort(key=lambda h: int(h.get("at") or 0), reverse=True)
        slips = [_slip(hit, (i % 3) + 1) for i, hit in enumerate(hunt_hits)]
        hunt_cls = "hunt-faces hunt-faces-full" if full else "hunt-faces"
        chunks.append(f'<div class="{hunt_cls}">' + "".join(slips) + "</div>")
    if rows:
        rows.sort(key=lambda r: (r[0] == "", r[0], r[1], r[2]))
        current: str | None = None
        opened = False
        for deck_l, _title_l, _name_l, _p, meta, painted in rows:
            deck = face_deck_key(meta)
            if not opened or deck != current:
                if opened:
                    chunks.append("</section>")
                current = deck
                opened = True
                if deck:
                    label = html.escape(deck)
                    chunks.append(
                        f'<section class="face-deck" data-class="{label}">'
                        f'<h2 class="face-deck-label">{label}</h2>'
                    )
                else:
                    chunks.append('<section class="face-deck is-loose">')
            chunks.append(painted)
        if opened:
            chunks.append("</section>")
    if not chunks:
        return "<p>no notes here.</p>"
    faces_cls = "faces faces-full" if full and hunt_hits else "faces"
    return f'<div class="{faces_cls}">' + "".join(chunks) + "</div>"


def tray_shell_line(folder: Path) -> str:
    """The tray shell's own words (lines without slots), shown as the tagline."""
    try:
        text = (folder / INDEX_NAME).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    _meta, body = parse_fm(text)
    words = [ln.strip() for ln in body.splitlines() if ln.strip() and "{{" not in ln]
    return " ".join(words)


def wrap_tray_room(inner: str, path: Path, meta: dict | None) -> str:
    """Dress an open lore card as still-in-the-tray: stage + rail + mouth + hinterland."""
    if not is_card_note(meta):
        return inner
    mouth = tray_mouth_of(path)
    if not mouth:
        return inner
    folder = path.parent
    rows = tray_rail_rows(folder)
    rail = paint_tray_rail(folder, path, rows)
    hinter = paint_tray_hinterland(meta, path)
    mouth_e = html.escape(mouth)
    trays_href = html.escape("/?h=trays", True)
    mouth_href = html.escape(f"/?h=trays&p={mouth}", True)
    # CARDS_PHASE2: flip through the tray in rail order (class -> title).
    pos = -1
    try:
        here = path.resolve()
        for i, row in enumerate(rows):
            try:
                if row[3].resolve() == here:
                    pos = i
                    break
            except OSError:
                continue
    except OSError:
        pos = -1
    flip = ""
    if pos >= 0 and len(rows) > 1:
        prev_row = rows[pos - 1]
        next_row = rows[(pos + 1) % len(rows)]

        def _flip_a(row: tuple, cls: str, arrow: str) -> str:
            title = str(row[4].get("title") or row[3].stem).strip() or row[3].stem
            href = html.escape(_tray_card_href(row[3]), True)
            return (
                f'<a class="tray-flip-btn {cls}" href="{href}" title="{html.escape(title, True)}">'
                f"{arrow}</a>"
            )

        flip = (
            '<nav class="tray-flip" aria-label="flip through this tray">'
            + _flip_a(prev_row, "is-prev", "&larr; prev")
            + f'<span class="tray-flip-pos">{pos + 1} / {len(rows)}</span>'
            + _flip_a(next_row, "is-next", "next &rarr;")
            + "</nav>"
        )
    return (
        f'<div class="tray-room" data-mouth="{mouth_e}" style="{tray_accent_style(mouth)}">'
        f'<header class="tray-mouth" data-mouth="{mouth_e}">'
        f'<nav class="tray-mouth-crumbs" aria-label="tray path">'
        f'<a class="tray-mouth-up" href="{trays_href}">{html.escape(TRAY_TITLE)}</a>'
        f'<span class="tray-mouth-sep" aria-hidden="true">/</span>'
        f'<a class="tray-mouth-name" href="{mouth_href}">{mouth_e}</a>'
        f"</nav>"
        f"{flip}"
        f"</header>"
        f'<div class="tray-stage">'
        f'<div class="tray-focus">{inner}</div>'
        f"{hinter}"
        f"</div>"
        f'<aside class="tray-rail" data-mouth="{mouth_e}">{rail}</aside>'
        "<script>(function(){var r=document.querySelector('.tray-room .tray-rail');"
        "var h=r&&r.querySelector('.tray-index-item.is-here');if(!h)return;"
        "var t=h.getBoundingClientRect().top-r.getBoundingClientRect().top+r.scrollTop;"
        "r.scrollTop=Math.max(0,t-r.clientHeight/3);})();</script>"
        f"</div>"
    )


def paint_face_ref_compact(p: Path, crate: str = "") -> str:
    """DEV_SHELF_FULLNOTES: the page a shelf hangs on as a slim outlink - title + where, no body."""
    door = door_for_path(p) or {}
    title = str(door.get("title") or "").strip() or p.stem
    href = str(door.get("href") or "").strip() or kid_href(p)
    where = str(door.get("pocket") or "").strip()
    for tail in ("/" + PAPER_NAME, "/" + INDEX_NAME, ".md"):
        if where.lower().endswith(tail.lower()):
            where = where[: -len(tail)]
            break
    stem = html.escape(page_name(p), True)  # ROSEDOC parity
    crate_attr = f' data-crate="{html.escape(crate, True)}"' if crate else ""
    href_e = html.escape(href, True)
    href_attr = f' data-href="{href_e}"' if href else ""
    link = (
        f'<a class="face-ref-link" href="{href_e}">{html.escape(title)}</a>'
        if href
        else f'<span class="face-ref-link">{html.escape(title)}</span>'
    )
    meta = f'<span class="face-ref-where">{html.escape(where)}</span>' if where else ""
    return (
        f'<article class="face face-ref face-ref-compact" data-face="{stem}"'
        f"{crate_attr}{href_attr}>{link}{meta}</article>"
    )


def codeword_gate_page(
    *,
    title: str = "locked",
    rel: str = "",
    wrong: bool = False,
    here: Path | None = None,
    shell_rel: str | None = None,
) -> bytes:
    is_dir = False
    folder: Path | None = None
    if here is not None:
        try:
            if here.is_dir():
                is_dir = True
                folder = here
            elif here.is_file():
                folder = here.parent
        except OSError:
            folder = None
    # Wear the locking shell's environment coat (ineffable, mausoleum, …).
    environment = None
    accent = "#6e6254"
    try:
        vault = active_vault()
        shell_folder = None
        if shell_rel is not None:
            s = str(shell_rel).replace("\\", "/").strip("/")
            shell_folder = vault if not s else (vault / s)
        elif folder is not None:
            shell_folder = folder
        if shell_folder is not None and shell_folder.is_dir():
            loaded = load_index(shell_folder)
            if loaded:
                meta = loaded[0]
                environment = str(meta.get("environment") or "").strip() or None
                title = str(meta.get("title") or "").strip() or title
                strip = env_css_strip(environment) if environment else ""
                if strip:
                    accent = strip
    except OSError:
        pass
    bar = pocket_bar(rel, is_dir)
    action = page_href(rel, is_dir=is_dir)
    body = codeword_gate_body(wrong=wrong, action=action)
    crumb = folder_crumbs(rel) if rel else ""
    vault_key = pocket_key(here) if here is not None else None
    return page(
        title,
        body,
        accent,
        crumb,
        bar,
        environment=environment,
        here=folder,
        vault=vault_key,
        librarian=True,
        body_class="is-cw-gate",
        mark="oix:lock",
    )


def paper_off(meta: dict) -> bool:
    return str(meta.get("shell", "")).strip().lower() in {
        "none",
        "off",
        "no",
        "false",
        "0",
    }


def has_paper_slot(src: str) -> bool:
    if is_sky_src(src):  # SKYSHARED
        return bool(_skylang and _skylang.SKY_PAPER_RE.search(src))
    return "{{paper}}" in src or "{{insertdata}}" in src


def has_subshell_slot(src: str) -> bool:
    if is_sky_src(src):  # SKYSHARED
        return bool(_skylang and _skylang.SKY_SUBSHELL_RE.search(src))
    return "{{subshell}}" in src


def load_paper(folder: Path) -> tuple[dict, str] | None:
    p = first_file(folder, PAPER_NAMES)  # SKYSHARED: index.sky, then index.md
    if p is None:
        return None
    return read_page_fm(p)


def find_shell(folder: Path) -> tuple[Path, dict, str] | None:
    cur = folder
    while True:
        loaded = load_index(cur)
        if loaded:
            meta, src = loaded
            if not paper_off(meta) and has_paper_slot(src):
                return cur, meta, src
        if is_vault_root(cur):
            return None
        parent = cur.parent
        if parent == cur:
            return None
        cur = parent


def find_subshells(
    folder: Path, stop: Path | None
) -> list[tuple[Path, dict, str]]:
    """`_shell.md` files between here and the dress shell that nest via {{subshell}}.

    Innermost first. A {{paper}} shell is the dress room, not a subshell.
    """
    out: list[tuple[Path, dict, str]] = []
    try:
        cur = folder.resolve()
        stop_r = stop.resolve() if stop is not None else None
    except OSError:
        return out
    while True:
        if stop_r is not None and cur == stop_r:
            break
        loaded = load_index(cur)
        if loaded:
            meta, src = loaded
            if (
                not paper_off(meta)
                and has_subshell_slot(src)
                and not has_paper_slot(src)
            ):
                out.append((cur, meta, src))
        if is_vault_root(cur):
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    return out


def place_paper(shell_html: str, inner: str) -> str:
    return place_hole(shell_html, inner, PAPER_HOLE)


def shell_dress(shell_meta: dict | None, page_meta: dict | None) -> dict:
    """What a shell's tokens read: the open page's front matter over the room's own."""
    dress = dict(shell_meta or {})
    for k, v in (page_meta or {}).items():
        if k in SHELL_OWN or v is None:
            continue
        if isinstance(v, str) and not v.strip():
            continue
        dress[k] = v
    return dress


def wear_shell(
    shell_src: str,
    shell_folder: Path,
    inner: str,
    page_rel: str,
    shell_meta: dict | None = None,
    page_meta: dict | None = None,
    hole: re.Pattern[str] | None = None,
) -> str:
    dressed = fill_slots(
        md_lite(shell_src, shell_folder),
        shell_folder,
        auto=False,
        crumb_rel=page_rel,
        meta=shell_dress(shell_meta, page_meta),
    )
    return settle_compost_message(place_hole(dressed, inner, hole or PAPER_HOLE))


def wrap_in_shell(folder: Path, inner: str, page_rel: str, meta: dict | None = None) -> tuple[str, dict | None]:
    if meta and paper_off(meta):
        return inner, None
    if is_card_note(meta):
        return inner, None
    found = find_shell(folder)
    stop = found[0] if found else None
    last_sub: dict | None = None
    for sub_folder, sub_meta, sub_src in find_subshells(folder, stop):
        inner = wear_shell(
            sub_src,
            sub_folder,
            inner,
            page_rel,
            sub_meta,
            meta,
            SUBSHELL_HOLE,
        )
        last_sub = sub_meta
    if not found:
        return inner, last_sub
    shell_folder, shell_meta, shell_src = found
    return wear_shell(shell_src, shell_folder, inner, page_rel, shell_meta, meta), shell_meta


def shell_crumbs(rel: str, folder: Path | None = None, meta: dict | None = None) -> str:
    """Trail from the nearest paper-shell folder to here. No shell â†’ full {{crumb}} trail."""
    here = crumb_folder(rel, folder)
    found = None if (meta and paper_off(meta)) else find_shell(here)
    if not found or is_vault_root(found[0]):
        return folder_crumbs(rel)
    shell_rel = found[0].relative_to(active_vault()).as_posix()
    parts = Path(rel.replace("\\", "/")).parts if rel else ()
    shell_parts = Path(shell_rel.replace("\\", "/")).parts
    if not parts or parts[: len(shell_parts)] != shell_parts:
        return folder_crumbs(rel)
    return crumb_join(parts, start=len(shell_parts) - 1)


def ed_page_desk(folder: Path, rel: str, inner: str) -> str:
    """OIX_EDITABLE: wrap a rendered {{editable}} paper in the shared desk (codebay boxes
    already wear their own seat of the same desk in the bureau view)."""
    paper = first_file(folder, PAPER_NAMES) or folder / PAPER_NAME  # SKYSHARED
    if on_codes_host() and cb_box_paper(rel) is not None:
        return inner
    return ed_desk_html(active_host(), rel, paper, inner)


def render_folder(folder: Path) -> bytes:
    sight_stage(folder)
    if not folder.exists():
        return page("gone", "<p>this chip is not cited in the pocket anymore.</p>", "#6e6254", "", pocket_bar(""), librarian=False)
    rel = "" if is_vault_root(folder) else folder.relative_to(active_vault()).as_posix()
    extras = ["/index.css"] if (SYS / "index.css").is_file() else []
    loaded = load_index(folder)
    paper = load_paper(folder)
    crumb = folder_crumbs(rel)
    bar = pocket_bar(rel, True)

    if loaded and has_paper_slot(loaded[1]) and not paper_off(loaded[0]):
        shell_meta, shell_src = loaded
        inner = ""
        inner_meta: dict = {}
        if paper:
            inner_meta, inner_src = paper
            inner_src, ed_raws = ed_blocks_mark(inner_src)  # OIX_EDBLOCKS
            inner_src, editable = ed_strip(inner_src)
            editable = editable and not ed_raws
            inner = fill_slots(
                md_lite(inner_src, folder), folder, auto=False, crumb_rel=rel, meta=inner_meta
            )
            inner = wear_compost_message(inner, inner_meta, rel)
            inner = ed_blocks_wear(inner, ed_raws, rel)
            if editable:
                inner = ed_page_desk(folder, rel, inner)
        title = (
            str(inner_meta.get("title") or "").strip()
            or str(shell_meta.get("title") or "").strip()
            or (folder.name if rel else "root")
        )
        env = dress_environment(folder, inner_meta, shell_meta)
        body = wear_shell(shell_src, folder, inner, rel, shell_meta, inner_meta)
        return page(
            title,
            body,
            accent_for(rel, inner_meta or shell_meta),
            crumb,
            bar,
            env,
            extras,
            here=folder,
            vault=pocket_key(folder),
            stamps=page_marks_html(inner_meta),
        )

    meta: dict = {}
    if paper:
        meta, src = paper
        title = meta.get("title") or (folder.name if rel else "root")
        src, ed_raws = ed_blocks_mark(src)  # OIX_EDBLOCKS
        src, editable = ed_strip(src)
        editable = editable and not ed_raws
        body = fill_slots(md_lite(src, folder), folder, auto=False, crumb_rel=rel, meta=meta)
        body = wear_compost_message(body, meta, rel)
        body = ed_blocks_wear(body, ed_raws, rel)
        if editable:
            body = ed_page_desk(folder, rel, body)
        env = meta.get("environment")
    elif loaded and not has_subshell_slot(loaded[1]):
        meta, src = loaded
        title = meta.get("title") or (folder.name if rel else "root")
        body = fill_slots(md_lite(src, folder), folder, meta=meta)
        env = meta.get("environment")
    elif not rel:
        spec = _CURRENT_HOST.get()
        title = (spec.title if spec else "") or active_host()
        if is_lobby():
            body = f"<h1>{html.escape(title)}</h1>" + door_cards(folder)
            env = None
        else:
            env = (spec.environment if spec else None) or None
            listing = file_list(folder, "all")
            body = f"<h1>{html.escape(title)}</h1>" + listing
    else:
        title = folder.name
        env = dress_environment(folder)
        hunt_hall = env_name(env) in ("hunt", "era") or active_host() in (
            "detective",
            "era",
        )
        listing = face_list(folder) if hunt_hall else file_list(folder, "all")
        body = f"<h1>{html.escape(folder.name)}</h1>" + listing
        env = env or None

    body, shell_meta = wrap_in_shell(folder, body, rel, meta)
    if shell_meta:
        env = env or shell_meta.get("environment")
    if not env:
        env = page_fallback_env(folder, meta) or None  # ENV-STAMP-FIX 20261009
    return page(
        title,
        body,
        accent_for(rel, meta),
        crumb,
        bar,
        env,
        extras,
        here=folder,
        vault=pocket_key(folder),
        stamps=page_marks_html(meta),
    )


def page(
    title: str,
    body: str,
    accent: str,
    crumb: str,
    bar: str = "/",
    environment: str | None = None,
    extra_css: list[str] | None = None,
    here: Path | None = None,
    vault: str | None = None,
    librarian: bool = True,
    body_class: str = "",
    mark: str = "oix:go",
    chrome: str | None = None,
    strip: str | None = None,
    extra_js: list[str] | None = None,
    stamps: str = "",
) -> bytes:
    shown = (chrome or "").strip() or header_label(nearest_index_title(here), title)
    skin = env_name(environment)
    extra = ""
    extra += '<link rel="stylesheet" href="/styles/fonts.css">\n'
    # lorecard traveler preloads like fonts — planted crate faces dress on any host
    extra += '<link rel="stylesheet" href="/styles/lorecard.css?v=20260914210700">\n'
    if skin:
        extra += f'<link rel="stylesheet" href="{coat_link_href(skin)}">\n'
    extra += '<link rel="stylesheet" href="/librarian.css?v=20261010154500">\n'
    for href in extra_css or []:
        extra += f'<link rel="stylesheet" href="{html.escape(href, True)}">\n'
    html_attrs = f'data-pocket="{html.escape(bar, True)}"'
    if not skin or not coat_styles_doors(skin):
        # DOORS_PLAIN: no coat, or a coat without door rules -> dress.css shows {{doors}} as a plain list
        html_attrs += ' data-dress="plain"'
    # cute pin mark in www chrome URL bar when this go.* is pinned on start
    try:
        _pin_host = active_host()
        if _pin_host and _pin_host in host_pin_map():
            html_attrs += ' data-pinned="1"'
    except Exception:
        pass
    if librarian and vault is not None:
        vault_attr = vault if str(vault).strip("/") else "/"
        html_attrs += f' data-vault="{html.escape(vault_attr, True)}"'
        if here is not None:
            route_folder = nearest_index_folder(here)
            if route_folder is not None:
                route = pocket_key(route_folder).lstrip("/")
                html_attrs += f' data-route="{html.escape(route, True)}"'
    else:
        html_attrs += ' data-librarian="off"'
    body_attr = f' class="{html.escape(body_class, True)}"' if body_class else ""
    extra_scripts = ""
    for href in extra_js or []:
        extra_scripts += f'<script src="{html.escape(href, True)}"></script>\n'
    nicks_js = json.dumps(bar_nicks(), separators=(",", ":"), ensure_ascii=True).replace(
        "<", "\\u003c"
    )
    schemes_js = json.dumps(
        host_scheme_map(), separators=(",", ":"), ensure_ascii=True
    ).replace("<", "\\u003c")
    extra_scripts = (
        "<script>window.pocketBarNicks="
        + nicks_js
        + ";window.pocketHostSchemes="
        + schemes_js
        + ";</script>\n"
        + extra_scripts
    )
    root = f"--note-accent: {accent};"
    hue = css_hex(strip or "")
    hue_css = f"<style>:root {{ --card-strip: {hue}; }}</style>\n" if hue else ""
    html_out = f"""<!doctype html>
<html lang="en" {html_attrs}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(shown)}</title>
{page_icon_link(here)}<!-- Classic www chrome (pocket-go / pocket-pi www.css), restored as the default. The OIX desk chrome is still at /oix-www.css. -->
<link rel="stylesheet" href="/www.css?v=20260928193000">
<link rel="stylesheet" href="/dress.css?v=20261014171500">
<style>:root {{ {root} }}</style>
{extra}{hue_css}</head>
<body{body_attr}>
<header class="wwwExplorer_chrome" data-deck-chrome data-deck-controls="deep,min,max,close">
  <div class="wwwExplorer_windowTitleBar" data-deck-drag>
    <button type="button" class="wwwExplorer_mark" data-deck-menu data-mark="{html.escape(mark, True)}" title="Menu">OIX</button>
    <span class="wwwExplorer_title" data-deck-drag>{html.escape(shown)}</span>
    <div class="wwwExplorer_win" data-deck-window-controls aria-label="Window"></div>
  </div>
  <div class="wwwExplorer_linkBar">
    <button type="button" data-webbar="back" title="Back" aria-label="Back">
      <svg viewBox="0 0 16 16" aria-hidden="true"><polygon points="11,2.5 4,8 11,13.5"/></svg>
    </button>
    <button type="button" data-webbar="forward" title="Forward" aria-label="Forward">
      <svg viewBox="0 0 16 16" aria-hidden="true"><polygon points="5,2.5 12,8 5,13.5"/></svg>
    </button>
    <button type="button" data-webbar="home" title="Home" aria-label="Home">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 8 L8 2.5 L14 8"/><path d="M4.2 7.5 V13.2 H7 V10 H9 V13.2 H11.8 V7.5"/></svg>
    </button>
    <button type="button" id="REFRESH" data-webbar="refresh"
            title="Refresh Â· Shift/Ctrl+click = hard refresh" aria-label="Refresh">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 8a5 5 0 1 1-1.4-3.4" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><polygon points="13.5,1.5 13.8,6.2 9.2,5.2"/></svg>
    </button>
        <button type="button" id="jumpPin" data-webbar="pin" title="Pin this page to jump bar" aria-label="Pin page" aria-pressed="false">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.5 L9.2 5.8 L13.5 6.2 L10.2 9.1 L11.2 13.5 L8 11.2 L4.8 13.5 L5.8 9.1 L2.5 6.2 L6.8 5.8 Z" fill="currentColor"/></svg>
    </button>
<span id="wwwBar" class="linkSlug" tabindex="0" role="textbox" spellcheck="false" title="click to type · Enter or GO">{html.escape(bar)}</span>
    <button type="button" id="GO" data-webbar="go">GO!</button>
  </div>
  <div id="jumpBar" class="wwwJumpBar" hidden aria-label="Jump bookmarks"></div>
  <div id="workTabs" class="wwwWorkTabs" hidden aria-label="Working tabs"></div>
</header>
<div class="wwwExplorer_stage">
<div class="go-shell">
  {stamps}<main id="browserWindow">
{body}
  </main>
</div>
</div>
<footer class="wwwExplorer_status"><span id="wwwStatus">Done</span></footer>
<script src="/www.js?v=20261015204500"></script>
<script src="/librarian.js?v=20261010154500"></script>
{extra_scripts}</body></html>"""
    return html_out.encode("utf-8")


def canvas_page(target: Path, rel: str) -> bytes:
    """Read-only Obsidian .canvas board viewer."""
    raw = target.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {"nodes": [], "edges": [], "_error": "invalid canvas json"}
    if not isinstance(data, dict):
        data = {"nodes": [], "edges": []}
    data.setdefault("nodes", [])
    data.setdefault("edges", [])
    payload = json.dumps(data, ensure_ascii=False)
    # Embed as text inside script â€” escape </script> breakouts
    safe = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("</", "<\\/")
    title = target.stem.replace("-", " ").replace("_", " ").strip() or "canvas"
    body = (
        '<div class="canvas-shell">'
        '<div class="canvas-toolbar">'
        f"<span>{html.escape(title)}</span>"
        '<button type="button" id="canvas-fit">fit</button>'
        '<button type="button" id="canvas-zoom-out">-</button>'
        '<span id="canvas-zoom-label">100%</span>'
        '<button type="button" id="canvas-zoom-in">+</button>'
        '<span style="opacity:.6;margin-left:auto">pan Â· wheel zoom Â· read-only</span>'
        "</div>"
        '<div id="canvas-viewport" class="canvas-viewport">'
        '<div id="canvas-world" class="canvas-world"></div>'
        "</div>"
        f'<script type="application/json" id="canvas-data">{safe}</script>'
        "</div>"
    )
    return page(
        title,
        body,
        "#2a3f3d",
        folder_crumbs(rel),
        pocket_bar(rel),
        environment="canvas",
        extra_css=["/canvas.css"],
        here=target.parent,
        vault=pocket_key(target),
        librarian=True,
        body_class="is-canvas",
        mark="oix:canvas",
        extra_js=["/canvas.js"],
    )


def sheet_page(
    title: str,
    body: str,
    accent: str,
    body_class: str,
    mark: str,
    extra_css: list[str] | None = None,
    kind: str = "crate",
    strip: str | None = None,
) -> bytes:
    """Lookup window: a report sheet. No www address bar, no explorer, no DESK."""
    extra = ""
    for href in extra_css or []:
        extra += f'<link rel="stylesheet" href="{html.escape(href, True)}">\n'
    shown = html.escape(title)
    sheet = html.escape((kind or "crate").strip().lower() or "crate")
    root = f"--note-accent: {accent};"
    hue = css_hex(strip or "")
    hue_css = f"<style>:root {{ --card-strip: {hue}; }}</style>\n" if hue else ""
    html_out = f"""<!doctype html>
<html lang="en" data-librarian="off" data-sheet="{sheet}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{shown}</title>
<link rel="stylesheet" href="/www.css?v=20260928193000">
<style>:root {{ {root} }}</style>
{extra}{hue_css}</head>
<body class="{html.escape(body_class, True)} is-sheet">
<header class="sheet-cap" data-deck-chrome data-deck-controls="min,close">
  <div class="sheet-cap-bar" data-deck-drag>
    <span class="sheet-cap-mark" data-mark="{html.escape(mark, True)}">OIX</span>
    <span class="sheet-cap-title" data-deck-drag>{shown}</span>
    <div class="wwwExplorer_win" data-deck-window-controls aria-label="Window"></div>
  </div>
</header>
<main id="browserWindow" class="sheet-face">
{body}
</main>
<script src="/librarian.js?v=20261010154500"></script>
</body></html>"""
    return html_out.encode("utf-8")


def missing_host_page(name: str) -> bytes:
    slug = host_slug(name) or (name or "???").strip()
    shown = format_pocket(slug).rstrip("/") if discover_hosts().get(slug) else POCKET_SCHEME + "." + slug
    body = (
        f"<h1>{html.escape(shown)}</h1>"
        "<p>that room isn't in the pocket yet!! "
        "a folder under ~hosts with that name makes an oix.* door (old go.* addresses still work). "
        "kind: roam and source: in _hosts.yaml connects an exterior folder as roam.{slug}. "
        "it isn't missing forever. it just isn't here <em>now</em>.</p>"
    )
    return page(shown, body, "#6e6254", shown, shown + "/", "www", librarian=False)


def hosts_roam_connect(
    slug_raw: str = "",
    source_raw: str = "",
    title_raw: str = "",
    env_raw: str = "",
) -> tuple[int, dict | None, str]:
    """Connect an exterior folder as roam.{slug}. Does not mint ~hosts/{slug}."""
    title = (title_raw or "").strip()
    raw_slug = (slug_raw or "").strip()
    if not raw_slug and title:
        rough = re.sub(r"[^A-Za-z0-9_-]+", "-", title.lower()).strip("-_")
        raw_slug = rough
    slug = host_slug(raw_slug)
    if not slug:
        return 400, None, "need a roam name (letters, numbers, dot, - _)"
    if slug in RESERVED_HOST_SLUGS:
        return 400, None, "reserved host name"
    existing = discover_hosts().get(slug)
    if existing is not None:
        if existing.kind == "roam":
            return 409, None, "roam." + slug + " already exists"
        return 409, None, POCKET_SCHEME + "." + slug + " already exists"
    native = HOSTS_ROOT / slug
    if native.is_dir():
        return 409, None, POCKET_SCHEME + "." + slug + " already exists"
    root = roam_source_path(source_raw)
    if root is None:
        return 400, None, "need a source folder"
    if not title:
        title = slug
    env = env_name(str(env_raw or "")) or ""
    keys = {
        "kind": "roam",
        "source": yaml_source_scalar(str(root)),
        "title": yaml_scalar(title),
    }
    if env:
        keys["environment"] = env
    with LBR_LOCK:
        ok, err = hosts_yaml_update(slug, set_keys=keys)
    if not ok:
        return 500, None, err or "could not connect roam"
    return hosts_get(slug)


def sidecar_page(house: str) -> bytes:
    """Second window for one blotter. Follows the deck's vault path."""
    title, accent, brick = SIDECAR_HOUSES[house]
    card_css = (
        '''<link rel="stylesheet" href="/dress.css?v=20261014171500">\n'''
        '''<link rel="stylesheet" href="/styles/lorecard.css?v=20260914210700">\n'''
        if house == "cards"
        else ""
    )
    grip = ""
    html_out = f"""<!doctype html>
<html lang="en" data-sidecar="{html.escape(house, True)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="/www.css?v=20260928193000">
<link rel="stylesheet" href="/styles/fonts.css">
<style>:root {{ --note-accent: {accent}; }}</style>
<link rel="stylesheet" href="/librarian.css?v=20261010154500">
{card_css}</head>
<body class="is-sidecar">
<header class="wwwExplorer_chrome" data-deck-chrome data-deck-controls="min,close">
  <div class="wwwExplorer_windowTitleBar" data-deck-drag>
    <button type="button" class="wwwExplorer_mark" data-deck-menu data-mark="{html.escape(brick, True)}" title="Menu">OIX</button>
    <span class="wwwExplorer_title" id="sidecarTitle" data-deck-drag>/</span>
    <div class="wwwExplorer_win" data-deck-window-controls aria-label="Window"></div>
  </div>
</header>
<div class="wwwExplorer_stage"></div>
{grip}<script src="/librarian.js?v=20261010154500"></script>
</body></html>"""
    return html_out.encode("utf-8")


def _search_index_refresh() -> dict:
    global _SEARCH_IDX
    hosts = _search_hosts()
    with _SEARCH_IDX_LOCK:
        old = _SEARCH_IDX.get("files") or {}
        files: dict[str, tuple] = {}
        rows: list[dict] = []
        locks: dict[tuple[str, str], str] = {}
        claimed: set[str] = set()
        for host in hosts:
            root = host.root.resolve()
            md_rows: list = []
            _crate_scan_root(str(root), md_rows, [])
            for path_s, mt, size in md_rows:
                key = path_s.lower()
                if key in claimed:
                    continue
                claimed.add(key)
                prev = old.get(path_s)
                if prev is not None and len(prev) == 3 and prev[0] == mt and prev[1] == size and prev[2] is not None and prev[2]["host"] == host.name:
                    row = prev[2]
                else:
                    row = _search_read_row(host, root, path_s)
                files[path_s] = (mt, size, row)
                if row is None:
                    continue
                rows.append(row)
                if row.get("rd"):  # ROSEDOC_SEARCH: notes, CU words, meta, marker title
                    xkey = path_s + "#rosedoc"
                    stamp = _rd_search_stamp(Path(row["rd"]))
                    xprev = old.get(xkey)
                    if xprev is not None and xprev[0] == stamp and xprev[1] is row:
                        extra = xprev[2]
                    else:
                        extra = _rd_search_rows(row)
                    files[xkey] = (stamp, row, extra)
                    rows.extend(extra)
                if row["file_is_shell"] and row["codeword"]:
                    lk = (host.name, row["folder"])
                    # _shell.md beats a leftover _index.md, like shell_path().
                    if lk not in locks or Path(path_s).name.lower() == INDEX_NAME.lower():
                        locks[lk] = row["codeword"]
        new_idx = {"files": files, "rows": rows, "locks": locks, "at": time.monotonic(), "ok": True}
        _SEARCH_IDX = new_idx
        return new_idx


def _search_index_ready() -> dict:
    idx = _SEARCH_IDX
    if idx.get("ok") and time.monotonic() - float(idx.get("at") or 0) < _SEARCH_REFRESH_SEC:
        return idx
    return _search_index_refresh()


def _search_mark_html(text: str, marks: list[list[int]]) -> str:
    out: list[str] = []
    pos = 0
    for s, n in marks:
        if s < pos or s >= len(text):
            continue
        out.append(html.escape(text[pos:s]))
        out.append("<mark>" + html.escape(text[s : s + n]) + "</mark>")
        pos = s + n
    out.append(html.escape(text[pos:]))
    return "".join(out)


def ed_strip(src: str) -> tuple[str, bool]:
    """Markdown with every {{editable}} gone (own-line tokens take their line)."""
    src = sky_ed_pre(src)  # SKYSHARED: Sky's <editable> line is the same marker
    if EDIT_TOKEN not in (src or ""):
        return src, False
    out = [ln.replace(EDIT_TOKEN, "") for ln in src.split("\n") if ln.strip() != EDIT_TOKEN]
    return "\n".join(out), True


# OIX_EDBLOCKS 20261015: paired {{editable}} ... {{/editable}} blocks on any ~hosts page
# (rosedoc file.md too). Each block gets its own small edit button; a save rewrites only
# that block's lines (matched by block order) and refuses if the file changed underneath.
# Markers must sit on their own lines. A lone {{editable}} (no close) keeps the old
# whole-body desk on index.md.
ED_CLOSE = "{{/editable}}"
_EDB_OPEN_RE = re.compile(r"<p>\s*oixedbopen(\d+)x\s*</p>")
_EDB_CLOSE_RE = re.compile(r"<p>\s*oixedbclose(\d+)x\s*</p>")
_EDB_ANY_RE = re.compile(r"oixedb(?:open|close)\d+x")


def ed_pairs(lines: list[str]) -> list[tuple[int, int]]:
    """(open, close) line indexes of each paired block, in order. Nesting is not allowed:
    an open inside an open restarts the block."""
    out: list[tuple[int, int]] = []
    at = -1
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s == EDIT_TOKEN:
            at = i
        elif s == ED_CLOSE and at >= 0:
            out.append((at, i))
            at = -1
    return out


def _ed_fm_split(t: str) -> tuple[str, str]:
    if t.startswith("---\n") or t.startswith("---\r\n"):
        for sep in ("\n---\n", "\n---\r\n"):
            end = t.find(sep, 3)
            if end >= 0:
                return t[: end + len(sep)], t[end + len(sep):]
    return "", t


def ed_blocks_mark(src: str) -> tuple[str, list[str]]:
    """Swap each block's marker lines for render sentinels; return the raw block texts."""
    src = sky_ed_pre(src)  # SKYSHARED: <editable> ... </> blocks in a .sky body
    if ED_CLOSE not in (src or ""):
        return src, []
    lines = src.split("\n")
    pairs = ed_pairs(lines)
    if not pairs:
        return src, []
    raws: list[str] = []
    out = list(lines)
    for k, (a, b) in enumerate(pairs):
        raws.append("\n".join(ln.rstrip("\r") for ln in lines[a + 1 : b]))
        out[a] = f"\n\noixedbopen{k}x\n\n"
        out[b] = f"\n\noixedbclose{k}x\n\n"
    return "\n".join(out), raws


def ed_target(host_name: str, rel: str):
    """The .md file a desk save for (host, rel) writes. (status, path | None, error)."""
    host_name = (host_name or "").strip()
    host = get_host(host_name) if host_name else None
    if host is None:
        return 400, None, "no such host"
    rel = (rel or "").replace("\\", "/").strip()
    bits = [b for b in rel.split("/") if b]
    if rel.startswith("/") or ":" in rel or any(b in ("..", ".") for b in bits) or "\x00" in rel:
        return 400, None, "not a page path"
    try:
        hosts = HOSTS_ROOT.resolve()
        root = host.root.resolve()
        root.relative_to(hosts)
        target = root.joinpath(*bits) if bits else root
        if target.is_dir() and _rd.is_rosedoc(target):
            target = target / _rd.PAGE
        elif target.is_dir():
            target = target / PAPER_NAME
        target = target.resolve()
        target.relative_to(root)
    except (OSError, ValueError):
        return 403, None, "outside ~hosts"
    if target.suffix.lower() != ".md" or not target.is_file():
        return 404, None, "no such page"
    return 200, target, ""


def ed_blocks_wear(view: str, raws: list[str], rel: str) -> str:
    """Turn the sentinels into block sections with their own edit buttons."""
    if not raws:
        return view
    host = active_host()
    st, target, _err = ed_target(host, rel)
    ver = ""
    if target is not None:
        try:
            ver = ed_version(target.read_bytes())
        except OSError:
            ver = ""
    opened: set[int] = set()

    def _open(m: re.Match) -> str:
        k = int(m.group(1))
        if not ver or k >= len(raws):
            return ""
        opened.add(k)
        return (
            '<section class="oix-edblock" data-oix-edblock data-h="' + html.escape(host, True)
            + '" data-p="' + html.escape(rel, True) + '" data-v="' + ver + '" data-i="' + str(k) + '">'
            '<button type="button" class="cb-desk-btn oix-edblock-btn" data-edb-edit title="edit this block">edit</button>'
            '<form class="oix-edblock-form" hidden><textarea name="body" spellcheck="true" rows="8">'
            + html.escape(raws[k]).replace("{", "&#123;").replace("}", "&#125;") + "</textarea>"
            '<div class="cb-desk-actions"><span class="cb-desk-note" aria-live="polite"></span>'
            '<span class="cb-desk-hint">ctrl+enter keeps \u00b7 esc lets go</span>'
            '<button type="button" class="cb-desk-btn" data-edb-cancel>cancel</button>'
            '<button type="submit" class="cb-desk-btn is-keep">keep</button></div></form>'
            '<div class="oix-edblock-view">'
        )

    def _close(m: re.Match) -> str:
        return "</div></section>" if int(m.group(1)) in opened else ""

    view = _EDB_OPEN_RE.sub(_open, view)
    view = _EDB_CLOSE_RE.sub(_close, view)
    view = _EDB_ANY_RE.sub("", view)  # a sentinel that landed mid-paragraph just goes
    return view + (ED_BLOCK_JS if opened else "")


def page_block_save(host_name: str, rel: str, ver: str, idx, body: str) -> tuple[int, dict | None, str]:
    """POST /api/page/block: rewrite only block #idx of a page's {{editable}} blocks."""
    st, target, err = ed_target(host_name, rel)
    if target is None:
        return st, None, err
    try:
        k = int(idx)
    except (TypeError, ValueError):
        return 400, None, "bad block"
    body = note_text(body or "")
    if len(body) > ED_DESK_MAX:
        return 413, None, "too long"
    with LBR_LOCK:
        try:
            raw = target.read_bytes()
        except OSError:
            return 500, None, "could not read page"
        if (ver or "") != ed_version(raw):
            return 409, None, ("this page changed since you opened it, so nothing was kept. "
                               "Your words are still in the box: copy them, reload, and try again.")
        text = raw.decode("utf-8")  # strict: never rewrite a file we cannot round-trip
        bom = text.startswith("\ufeff")
        if bom:
            text = text[1:]
        fm, rest = _ed_fm_split(text)
        lines = rest.split("\n")
        pairs = ed_pairs(lines)
        if not (0 <= k < len(pairs)):
            return 409, None, "that block is not on the page anymore. Reload and try again."
        a, b = pairs[k]
        cr = "\r" if lines[a].endswith("\r") else ""
        new = body.strip("\n").split("\n") if body.strip("\n") else []
        new = [ln + cr for ln in new]
        out = ("\ufeff" if bom else "") + fm + "\n".join(lines[: a + 1] + new + lines[b:])
        data = out.encode("utf-8")
        target.write_bytes(data)
    cite_index_bump()
    return 200, {"ok": True, "v": ed_version(data)}, ""


def ed_version(raw: bytes) -> str:
    return hashlib.sha1(raw).hexdigest()[:16]


def ed_parts(raw_text: str) -> dict:
    """Split a page into its verbatim front matter block, heading, editable body and
    where the token line sat (index into body lines; -1 = end)."""
    t = note_text(raw_text)
    fm = ""
    rest = t
    if t.startswith("---\n"):
        end = t.find("\n---\n", 4)
        if end >= 0:
            fm, rest = t[: end + 5], t[end + 5 :]
        elif t.endswith("\n---"):
            fm, rest = t + "\n", ""
    lines = rest.split("\n")
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    head = ""
    if i < len(lines) and lines[i].lstrip().startswith("# "):
        head, lines = lines[i], lines[i + 1 :]
    else:
        lines = lines[i:]
    while lines and not lines[0].strip():
        lines.pop(0)
    has = EDIT_TOKEN in rest
    at = -1
    body_lines: list[str] = []
    skip_blank = False
    for ln in lines:
        if ln.strip() == EDIT_TOKEN:
            if at == -1:
                at = len(body_lines)
            # the token's paragraph gap folds away with it (re-made on save)
            while body_lines and not body_lines[-1].strip():
                body_lines.pop()
            if at > len(body_lines):
                at = len(body_lines)
            skip_blank = True
            continue
        if skip_blank and not ln.strip():
            continue
        if skip_blank and body_lines:
            body_lines.append("")
        skip_blank = False
        body_lines.append(ln.replace(" " + EDIT_TOKEN, "").replace(EDIT_TOKEN, ""))
    while body_lines and not body_lines[-1].strip():
        body_lines.pop()
    if at >= len(body_lines):
        at = -1
    elif at == 0 and not body_lines:
        at = -1
    return {"fm": fm, "head": head, "body": "\n".join(body_lines), "token": has, "at": at}


def ed_join(parts: dict, body: str) -> str:
    lines = note_text(body or "").strip("\n").split("\n") if (body or "").strip() else []
    if parts.get("token"):
        at = int(parts.get("at", -1))
        if 0 <= at <= len(lines):
            # at counts the lines kept above the token; seat it after that paragraph
            while 0 < at < len(lines) and lines[at].strip():
                at += 1
            pre, post = lines[:at], lines[at:]
            while pre and not pre[-1].strip():
                pre.pop()
            while post and not post[0].strip():
                post.pop(0)
            lines = pre + ([""] if pre else []) + [EDIT_TOKEN] + ([""] if post else []) + post
        else:
            if lines:
                lines.append("")
            lines.append(EDIT_TOKEN)
    out = parts.get("fm") or ""
    if parts.get("head"):
        out += ("\n" if out else "") + parts["head"] + "\n"
    if lines:
        out += ("\n" if out else "") + "\n".join(lines) + "\n"
    return out


def ed_desk_html(host: str, rel: str, paper: Path, view: str, *, kicker: str = "editable",
                 placeholder: str = "write here", extra_class: str = "") -> str:
    try:
        raw = paper.read_bytes()
    except OSError:
        return view
    parts = ed_parts(raw.decode("utf-8", errors="replace"))
    return (
        '<section class="cb-desk oix-desk' + (" " + extra_class if extra_class else "") + '" data-oix-desk data-h="'
        + html.escape(host, True) + '" data-p="' + html.escape(rel, True) + '" data-v="' + ed_version(raw)
        + '" aria-label="editable page">'
        '<div class="cb-desk-bar"><span class="cb-desk-kicker">' + html.escape(kicker) + "</span>"
        '<button type="button" class="cb-desk-btn" data-cb-edit>write</button></div>'
        '<div class="cb-desk-view">' + view + "</div>"
        '<form class="cb-desk-form" hidden><textarea name="body" spellcheck="true" rows="14" placeholder="'
        + html.escape(placeholder, True) + '">' + html.escape(parts["body"]) + "</textarea>"
        '<div class="cb-desk-actions"><span class="cb-desk-note" aria-live="polite"></span>'
        '<span class="cb-desk-hint">ctrl+enter keeps \u00b7 esc lets go</span>'
        '<button type="button" class="cb-desk-btn" data-cb-cancel>cancel</button>'
        '<button type="submit" class="cb-desk-btn is-keep">keep</button></div></form>'
        "</section>" + ED_DESK_JS
    )


def page_body_save(host_name: str, rel: str, ver: str, body: str) -> tuple[int, dict | None, str]:
    """POST /api/page/body: rewrite only the body of an {{editable}} .md page in ~hosts."""
    host_name = (host_name or "").strip()
    host = get_host(host_name) if host_name else None
    if host is None:
        return 400, None, "no such host"
    rel = (rel or "").replace("\\", "/").strip()
    bits = [b for b in rel.split("/") if b]
    if rel.startswith("/") or ":" in rel or any(b in ("..", ".") for b in bits) or "\x00" in rel:
        return 400, None, "not a page path"
    try:
        hosts = HOSTS_ROOT.resolve()
        root = host.root.resolve()
        root.relative_to(hosts)
        target = root.joinpath(*bits) if bits else root
        if target.is_dir() and _rd.is_rosedoc(target):  # ROSEDOC_WIRE: the package's page
            target = target / _rd.PAGE
        elif target.is_dir():
            target = target / PAPER_NAME
        target = target.resolve()
        target.relative_to(root)
    except (OSError, ValueError):
        return 403, None, "outside ~hosts"
    if target.suffix.lower() != ".md" or not target.is_file():
        return 404, None, "no such page"
    body = note_text(body or "")
    if len(body) > ED_DESK_MAX:
        return 413, None, "too long"
    with LBR_LOCK:
        try:
            raw = target.read_bytes()
        except OSError:
            return 500, None, "could not read page"
        text = raw.decode("utf-8", errors="replace")
        allowed = EDIT_TOKEN in text
        if not allowed and is_codes_host(host):
            with using_host(host):
                box = cb_box_paper("/".join(bits))
            allowed = box is not None and box.resolve() == target
        if not allowed:
            return 403, None, "this page is not marked {{editable}}"
        if (ver or "") != ed_version(raw):
            return 409, None, ("this page changed since you opened it, so nothing was kept. "
                               "Your words are still in the box: copy them, reload, and try again.")
        out = ed_join(ed_parts(text), body)
        if raw.startswith(b"\xef\xbb\xbf"):
            out = "\ufeff" + out
        if b"\r\n" in raw:
            out = out.replace("\n", "\r\n")
        data = out.encode("utf-8")
        target.write_bytes(data)
    cite_index_bump()
    return 200, {"ok": True, "v": ed_version(data)}, ""


GOFIND_SUB_CSS = """<style>
.gofind-where{display:inline-block;margin:1px 0 0;padding:0 6px;border:1px solid var(--line,#808080);border-radius:2px;color:var(--mute,#404040);font-size:.72em;letter-spacing:.02em}
.gofind-subs{list-style:none;margin:4px 0 0 14px;padding:0 0 0 10px;border-left:1px dotted var(--line,#808080)}
.gofind-sub{margin:3px 0 6px}
.gofind-sub-title{font-size:.92em}
.gofind-sub-title::before{content:"note: ";color:var(--mute,#404040);font-size:.85em}
.go-shell .gofind-sub .gofind-snip{margin:1px 0 0;font-size:.84em;color:var(--mute,#404040)}
.gofind-also{margin-top:2px;color:var(--mute,#404040);font-size:.75em;font-style:italic}
</style>"""


def _gofind_subs_html(it: dict) -> str:
    subs = it.get("subs") or []
    if not subs:
        return ""
    out = ['<ol class="gofind-subs">']
    for s in subs:
        t_h = _search_mark_html(s.get("title") or "", s.get("title_marks") or [])
        s_h = _search_mark_html(s.get("snippet") or "", s.get("marks") or [])
        out.append(
            '<li class="gofind-sub"><a class="gofind-sub-title" href="' + html.escape(s["href"], True) + '">'
            + t_h + "</a>" + (f'<p class="gofind-snip">{s_h}</p>' if s_h else "") + "</li>"
        )
    out.append("</ol>")
    return "".join(out)


def rosedoc_note_open_html(folder, note_id: str) -> str:
    """ROSEDOC_SEARCH_SUBS: the note a search sub-result points at, opened at the top of its page."""
    note_id = (note_id or "").strip()
    if not note_id:
        return ""
    for n in _rd.read_notes(folder):
        if str(n.get("note_id") or "") != note_id:
            continue
        title = str(n.get("title") or note_id)
        cls = str(n.get("classification") or "").strip()
        body = str(n.get("body") or "")
        return (
            '<aside class="oix-note-open" id="' + html.escape(note_id, True) + '" aria-label="note">'
            '<style>.oix-note-open{margin:0 0 14px;padding:8px 12px;border-left:3px solid var(--accent,#7b4aa8);background:#00000009;scroll-margin-top:12px}'
            '.oix-note-open .k{font-size:.72em;color:var(--mute,#404040);letter-spacing:.04em;text-transform:uppercase}'
            '.oix-note-open h2{margin:2px 0 4px;font-size:1.05em}.oix-note-open .b{white-space:pre-wrap;margin:0}'
            '.oix-note-open .c{font-size:.8em;color:var(--mute,#404040);font-style:italic}</style>'
            '<div class="k">note \u00b7 ' + html.escape(str(n.get("house") or "")) + "</div>"
            "<h2>" + html.escape(title) + "</h2>"
            + (f'<div class="c">{html.escape(cls)}</div>' if cls else "")
            + '<p class="b">' + html.escape(body) + "</p></aside>"
        )
    return ""


def find_page(q: str, unlocked: set[str] | None = None) -> bytes:
    """Server-side `/?find=` results. Rendered via page(); no desk memory."""
    q = (q or "").strip()[:300]
    res = search_run(q, 50, unlocked) if q else {"items": [], "total": 0, "ms": 0.0, "terms": []}
    bits = ['<section class="gofind" aria-label="search results">']
    items = res.get("items") or []
    total = int(res.get("total") or 0)
    if q:
        shown = len(items)
        more = f" (showing {shown})" if total > shown else ""
        bits.append(
            f'<p class="gofind-count">{total} note{"s" if total != 1 else ""} for '
            f'<b>{html.escape(q)}</b>{more} \u00b7 {res.get("ms", 0)} ms</p>'
        )
    if items:
        bits.append(GOFIND_SUB_CSS)  # ROSEDOC_SEARCH_SUBS
        bits.append('<ol class="gofind-list">')
        for i, it in enumerate(items):
            title_h = _search_mark_html(it["title"], it.get("title_marks") or [])
            snip_h = _search_mark_html(it.get("snippet") or "", it.get("marks") or [])
            host_bits = html.escape(it.get("host_title") or it.get("host") or "")
            if it.get("crate"):
                host_bits += ' \u00b7 <span class="gofind-crate">' + html.escape(it["crate"]) + "</span>"
            bits.append(
                f'<li class="gofind-hit" data-i="{i}">'
                f'<a class="gofind-title" href="{html.escape(it["href"], True)}">{title_h}</a>'
                f'<div class="gofind-addr" title="{html.escape(it["address"], True)}">{html.escape(it["address"])}</div>'
                + (f'<div class="gofind-where">{html.escape(it["where"])}</div>' if it.get("where") else "")
                + (f'<p class="gofind-snip">{snip_h}</p>' if snip_h else "")
                + _gofind_subs_html(it)
                + (f'<div class="gofind-also">also in: {html.escape(", ".join(it["also"]))}</div>' if it.get("also") else "")
                + f'<div class="gofind-meta">{host_bits}</div></li>'
            )
        bits.append("</ol>")
    elif q:
        bits.append(
            '<p class="gofind-empty">nothing in the go rooms matches that. '
            'try fewer words, or a "quoted phrase".</p>'
        )
    bits.append(
        '<p class="gofind-tip">words must all appear \u00b7 "quoted phrase" \u00b7 '
        '<kbd>/</kbd> bar \u00b7 <kbd>\u2191</kbd><kbd>\u2193</kbd> pick \u00b7 <kbd>Enter</kbd> open \u00b7 '
        '<kbd>Ctrl</kbd>+<kbd>Enter</kbd> work tab</p>'
    )
    bits.append("</section>")
    label = ("?" + q) if q else "?"
    return page(
        label,
        "\n".join(bits),
        "#6e6254",
        "search",
        label,
        librarian=False,
        body_class="gofind-page",
        chrome=("search \u00b7 " + q) if q else "search",
    )
