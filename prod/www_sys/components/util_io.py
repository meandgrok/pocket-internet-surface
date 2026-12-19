"""OIX component: util_io. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def stash_name(name: str) -> bool:
    """Tilde and dot names stay off lists. Underscore folders sort to the top on purpose."""
    return bool(name) and name[0] in ".~"


def pocket_canon(raw: str) -> str:
    """OIX_PREFIX: go.{host}/… and oix.{host}/… are the same pocket; show the oix. spelling."""
    s = str(raw or "")
    if NATIVE_PREFIX_RE.match(s.strip()):
        s = s.strip()
        return POCKET_SCHEME + "." + strip_native_prefix(s)
    return s


@dataclass(frozen=True)
class Host:
    name: str
    root: Path
    title: str = ""
    kind: str = "go"
    environment: str = ""


def host_slug(name: str) -> str:
    s = (name or "").strip().lower()
    return s if s and HOST_SLUG.fullmatch(s) else ""


def remap_legacy_inbox(name: str, rel: str) -> tuple[str, str]:
    name_n = (name or "").strip().lower()
    if name_n in CODES_LEGACY_SLUGS and name_n not in discover_hosts():
        # go.codes/OT/001 -> go.code.glass/OT/001 (legacy codes bank name).
        bank = codes_host()
        if bank is not None:
            return bank.name, rel
    if name_n == EVENT_HOST_SLUG and name_n not in discover_hosts():
        # CODEBAY 20261011: oix.code.event/EV-001.md -> oix.lookup.codebay/EV/001
        bank = codes_host()
        if bank is not None:
            stem = (rel or "").replace("\\", "/").strip("/")
            if stem.lower().endswith(".md"):
                stem = stem[:-3]
            if stem.lower() in ("", "index"):
                return bank.name, "EV"
            code = cb_norm(stem)
            return bank.name, (cb_rel(code)[0] if code else "EV")
    if name_n in PEOPLE_HOST_LEGACY and name_n not in discover_hosts():
        return PEOPLE_HOST_SLUG, rel  # VENS_RENAME 20261011: oix.code.people/... -> oix.lookup.vens/...
    if name_n in DICT_HOST_LEGACY and name_n not in discover_hosts():
        return DICT_HOST_SLUG, rel  # DICT_RENAME 20261010: oix.see.dictionary/... -> oix.dictionary/...
    parts = [p for p in (rel or "").replace("\\", "/").strip("/").split("/") if p]
    if name_n == "inbox":
        if not parts:
            return name, rel
        dest = INBOX_LEGACY_HOME.get(parts[0].lower())
        if not dest:
            return name, rel
        parts[0] = mouth_canon(parts[0])
        return dest, "/".join(parts)
    if name_n == "trays" and parts:
        canon = mouth_canon(parts[0])
        if canon != parts[0].lower() and canon in (
            "librarian",
            "detective",
            "charlie",
            "tps",
            "developer",
        ):
            parts[0] = canon
            return name, "/".join(parts)
    return name, rel


def load_hosts_map(text: str) -> dict[str, dict[str, str]]:
    """Optional ~hosts/_hosts.yaml. Folders still resolve with no file.

    Keys: folder, title, pin (int order - lower floats higher on lobby doors),
    show (bool-ish; hide from start {{doors}} when false),
    icon (host face filename; aliases favicon, avatar, faveicon),
    bar (extra jump-bar words, comma or space; folder name already works).
    kind: roam + source: connect an exterior markdown folder as roam.{slug}.
    kind: go + source: same folder, but the door is go.{slug} (a code bay, not roam).
    environment: optional coat when a roam hall has no _shell.md.
    Aliases into show: active, visible. Aliases into bar: nick, nicks.
    Aliases into environment: env, coat.
    """
    out: dict[str, dict[str, str]] = {}
    current = ""
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  ") and ":" in line and current:
            k, v = line.strip().split(":", 1)
            k = k.strip().lower()
            v = v.strip().strip('"').strip("'")
            if k in ("as", "root"):
                k = "folder"
            if k in ("active", "visible"):
                k = "show"
            if k in ("favicon", "avatar", "faveicon"):
                k = "icon"
            if k in ("nick", "nicks"):
                k = "bar"
            if k in ("env", "coat"):
                k = "environment"
            if k in ("folder", "title", "pin", "show", "icon", "bar", "kind", "source", "environment") and v != "":
                out.setdefault(current, {})[k] = v
            continue
        if line[0] not in " \t" and ":" in line:
            k, v = line.split(":", 1)
            current = k.strip()
            v = v.strip().strip('"').strip("'")
            out.setdefault(current, {})
            if v:
                out[current]["folder"] = v
    return out


def host_pin_map() -> dict[str, int]:
    """go.* slug -> pin rank from _hosts.yaml. Missing = unpinned."""
    if not HOSTS_FILE.is_file():
        return {}
    try:
        aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {}
    out: dict[str, int] = {}
    for name, meta in aliases.items():
        slug = host_slug(name)
        if not slug:
            continue
        raw = str(meta.get("pin") or "").strip()
        if not raw:
            continue
        try:
            out[slug] = int(raw)
        except ValueError:
            continue
    return out


def _parse_show_flag(raw: str) -> bool | None:
    """Parse show/active/visible. None = unset / unknown."""
    s = str(raw or "").strip().lower()
    if not s:
        return None
    if s in ("0", "no", "off", "false", "hidden", "hide", "n"):
        return False
    if s in ("1", "yes", "on", "true", "shown", "show", "y"):
        return True
    return None


def host_show_map() -> dict[str, bool]:
    """go.* slug -> explicit show flag from _hosts.yaml. Missing key = default shown."""
    if not HOSTS_FILE.is_file():
        return {}
    try:
        aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {}
    out: dict[str, bool] = {}
    for name, meta in aliases.items():
        slug = host_slug(name)
        if not slug:
            continue
        flag = _parse_show_flag(str(meta.get("show") or ""))
        if flag is None:
            continue
        out[slug] = flag
    return out


def host_icon_map() -> dict[str, str]:
    """go.* slug -> icon filename from _hosts.yaml."""
    if not HOSTS_FILE.is_file():
        return {}
    try:
        aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {}
    out: dict[str, str] = {}
    for name, meta in aliases.items():
        slug = host_slug(name)
        if not slug:
            continue
        raw = str(meta.get("icon") or "").strip()
        if raw:
            out[slug] = raw
    return out


def host_is_shown(slug: str) -> bool:
    """True unless _hosts.yaml sets show: false (etc.) for this go.* slug."""
    s = host_slug(slug) or (slug or "").strip().lower()
    if not s:
        return True
    return host_show_map().get(s, True)


def note_list_hidden(meta: dict | None) -> bool:
    """Frontmatter hide from dir/files/tree. hidden:true / show:false / hide:true."""
    meta = meta or {}
    for key in ("hidden", "hide", "list", "listed", "show", "visible"):
        if key not in meta:
            continue
        flag = _parse_show_flag(str(meta.get(key) or ""))
        if flag is None:
            continue
        if key in ("hidden", "hide"):
            # hidden:true => hide; hidden:false => show
            return flag is True
        if key in ("list", "listed", "show", "visible"):
            # show:false / listed:false => hide
            return flag is False
    return False


def path_list_hidden(p: Path) -> bool:
    """True if this vault file should stay off dir/files/tree listings."""
    try:
        if not p.is_file():
            return False
    except OSError:
        return False
    if p.suffix.lower() not in {".md", ".canvas"}:
        return False
    # Reserved papers already filtered elsewhere; still honor flag if set.
    try:
        return note_list_hidden(read_md_meta(p))
    except Exception:
        return False


def _hosts_folder_alias_slugs() -> dict[str, str]:
    """Map disk folder name/path (lower) -> alias go.* slug when they differ."""
    if not HOSTS_FILE.is_file():
        return {}
    try:
        aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {}
    out: dict[str, str] = {}
    for name, meta in aliases.items():
        slug = host_slug(name)
        if not slug:
            continue
        folder = str(meta.get("folder") or "").strip().replace("\\", "/")
        if not folder:
            continue
        base = folder.rstrip("/").split("/")[-1]
        base_l = base.lower()
        if base_l and host_slug(base) != slug:
            out[base_l] = slug
        out[folder.lower()] = slug
    return out


def meta_host_kind(meta: dict | None) -> str:
    """kind: roam, or a source: path without kind: go, makes a connected library."""
    meta = meta or {}
    k = str(meta.get("kind") or "").strip().lower()
    if k == "go":
        return "go"
    if k == "roam":
        return "roam"
    if str(meta.get("source") or "").strip():
        return "roam"
    return "go"


def host_scheme_of(host: Host | None) -> str:
    """Address scheme shown for a host: roam, or POCKET_SCHEME (oix) for native hosts.
    Host.kind stays "go" internally (OIX_PREFIX only changes what is shown)."""
    if host is not None and (host.kind or "go").strip().lower() == "roam":
        return "roam"
    return POCKET_SCHEME


def active_kind() -> str:
    spec = _CURRENT_HOST.get()
    if spec is None or not spec.name:
        return POCKET_SCHEME
    return host_scheme_of(spec)


def pocket_scheme(name: str = "") -> str:
    slug = host_slug(name) if name else active_host()
    if not slug:
        spec = _CURRENT_HOST.get()
        if spec is not None and spec.name:
            return host_scheme_of(spec)
        return POCKET_SCHEME
    spec = _CURRENT_HOST.get()
    if spec is not None and spec.name == slug:
        return host_scheme_of(spec)
    found = discover_hosts().get(slug)
    return host_scheme_of(found)


def format_pocket(name: str, rel: str = "") -> str:
    """oix.{host}/rel or roam.{host}/rel (OIX_PREFIX; go.{host} still reads). Empty host is a lobby path."""
    slug = (name or "").strip()
    path = (rel or "").replace("\\", "/").strip("/")
    if not slug:
        return ("/" + path) if path else "/"
    base = pocket_scheme(slug) + "." + slug
    return base + "/" + path if path else base + "/"


def host_scheme_map() -> dict[str, str]:
    return {slug: host_scheme_of(h) for slug, h in discover_hosts().items()}


def discover_hosts() -> dict[str, Host]:
    """A folder under ~hosts is go.{name}. kind: roam + source: is roam.{name}."""
    memo = _REQ_MEMO.get()  # CARDS_PHASE2_PERF: once per GET request
    if memo is not None:
        got = memo.get("hosts")
        if got is None:
            got = _discover_hosts()
            memo["hosts"] = got
        return dict(got)
    return _discover_hosts()


def _discover_hosts() -> dict[str, Host]:
    found: dict[str, Host] = {}
    aliases: dict[str, dict[str, str]] = {}
    if HOSTS_FILE.is_file():
        try:
            aliases = load_hosts_map(HOSTS_FILE.read_text(encoding="utf-8"))
        except OSError:
            aliases = {}
    if HOSTS_ROOT.is_dir():
        try:
            hosts_root = HOSTS_ROOT.resolve()
        except OSError:
            hosts_root = HOSTS_ROOT
        for child in sorted(HOSTS_ROOT.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir():
                continue
            if stash_name(child.name) or child.name in SKIP:
                continue
            slug = host_slug(child.name)
            if not slug or slug in LOBBY_HOST_SLUGS:
                continue
            found[slug] = Host(slug, child, child.name)
        for name, meta in aliases.items():
            slug = host_slug(name)
            if not slug or slug in LOBBY_HOST_SLUGS:
                continue
            src = str(meta.get("source") or "").strip()
            if src:
                root = roam_source_path(src)
                if root is None:
                    continue
                title = str(meta.get("title") or "").strip() or slug
                env = env_name(str(meta.get("environment") or "")) or ""
                kind = meta_host_kind(meta)
                found[slug] = Host(slug, root, title, kind, env)
                continue
            folder = str(meta.get("folder") or name).strip() or name
            root = (HOSTS_ROOT / folder).resolve()
            try:
                root.relative_to(hosts_root)
            except ValueError:
                continue
            if not root.is_dir():
                continue
            title = str(meta.get("title") or "").strip() or found.get(slug, Host(slug, root)).title or slug
            found[slug] = Host(slug, root, title)
    else:
        for name, meta in aliases.items():
            slug = host_slug(name)
            src = str(meta.get("source") or "").strip()
            if not src:
                continue
            root = roam_source_path(src)
            if root is None:
                continue
            title = str(meta.get("title") or "").strip() or slug
            env = env_name(str(meta.get("environment") or "")) or ""
            kind = meta_host_kind(meta)
            found[slug] = Host(slug, root, title, kind, env)
    return found


def get_host(name: str) -> Host | None:
    s = (name or "").strip().lower()
    if not s:
        return lobby_host()
    slug = host_slug(s)
    if not slug:
        return None
    found = discover_hosts()
    host = found.get(slug)
    if host is None and slug in CODES_LEGACY_SLUGS:
        # Old go.codes / go.codes.glass links land on the codes bank (go.code.glass).
        host = codes_host()
    return host


def active_host() -> str:
    spec = _CURRENT_HOST.get()
    return spec.name if spec is not None else ""


def active_vault() -> Path:
    spec = _CURRENT_HOST.get()
    return spec.root if spec is not None else HOSTS_ROOT


@contextmanager
def using_host(host: Host | None):
    if host is None:
        yield None
        return
    tok = _CURRENT_HOST.set(host)
    try:
        yield host
    finally:
        _CURRENT_HOST.reset(tok)


def split_pocket(raw: str) -> tuple[str, str]:
    """Address or shelf pocket -> (host, rel). Empty host is the start page."""
    s = (raw or "").replace("\\", "/").strip()
    lobby = lobby_note_rel(s)
    if lobby is not None:
        return "", lobby
    m = GO_PREFIX.match(s)
    if m:
        rel = strip_zone_leaf_rel(m.group(2) or "")
        return remap_legacy_inbox(m.group(1).lower(), rel)
    rel = strip_zone_leaf_rel(s)
    return remap_legacy_inbox("", rel)


def pocket_host_bin(pocket: str) -> str:
    """Chest label for a page: go.{host} / roam.{host}, or start."""
    name, _rel = split_pocket(pocket)
    if not name:
        return "start"
    return format_pocket(name).rstrip("/")


def parse_request_pocket(qs: dict) -> tuple[str, str]:
    h = host_slug(unquote((qs.get("h") or [""])[0]))
    if h and NATIVE_PREFIX_RE.match(h) and h not in discover_hosts():
        h = host_slug(strip_native_prefix(h))  # OIX_PREFIX: ?h=oix.slug / ?h=go.slug
    p = unquote((qs.get("p") or [""])[0])
    if h in LOBBY_HOST_SLUGS:
        if h == "roam":
            extra = lobby_note_rel(p)
            return "", extra if extra is not None else ROAM_NAME
        if h == "recent":
            extra = lobby_note_rel(p)
            return "", extra if extra is not None else RECENT_NAME
        return "", ""
    name, rel = split_pocket(p)
    if h:
        name = h
        if not GO_PREFIX.match((p or "").replace("\\", "/").strip()):
            rel = strip_zone_leaf_rel(p)
    return remap_legacy_inbox(name, rel)


@contextmanager
def using_pocket(raw: str):
    name, _rel = split_pocket(raw)
    with using_host(get_host(name)) as host:
        yield host


def href_from_pocket(pocket: str) -> str:
    name, rel = split_pocket(pocket)
    host = get_host(name)
    if host is None:
        return "/"
    with using_host(host):
        return page_href(rel)


def wiki_href(query: str) -> str:
    host = active_host()
    if not host:
        return "/?q=" + quote(query)
    return "/?h=" + quote(host) + "&q=" + quote(query)


def outlink_ok(raw: str) -> str:
    """http(s) only. Empty if the string is not a real outside URL."""
    s = (raw or "").strip()
    if not s or len(s) > 2000 or any(c in s for c in "\n\r\t "):
        return ""
    try:
        u = urlparse(s)
    except Exception:
        return ""
    if u.scheme not in ("http", "https") or not u.netloc:
        return ""
    return s


def rom_id_ok(raw: str) -> str:
    s = (raw or "").strip()
    if not ROM_ID_RE.match(s):
        return ""
    return s


def rom_port_up(port: int) -> bool:
    url = f"http://127.0.0.1:{int(port)}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=0.6) as r:
            return 200 <= int(getattr(r, "status", 200) or 200) < 500
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def launch_rom(rid: str) -> dict:
    """Spawn a ROM's run-in-deck-host.py — same glass the ROM Launcher opens."""
    rid = rom_id_ok(rid)
    if not rid:
        return {"ok": False, "error": "id required"}
    rec = rom_recipe(rid)
    if not rec or not rec.get("run_script"):
        return {"ok": False, "error": "no launch recipe (coming soon?)"}
    if rec.get("coming_soon"):
        return {"ok": False, "error": "coming soon"}
    script = ALICE / str(rec["run_script"])
    if not script.is_file():
        return {"ok": False, "error": "run script missing"}
    port = rec.get("port")
    already = bool(port and rom_port_up(int(port)))
    log_path = ROOT / "prod" / "rom-launch.log"
    log_f = open(log_path, "a", encoding="utf-8", errors="replace")
    log_f.write(f"\n--- launch {rid} ---\n{script}\n")
    if already:
        log_f.write(f"(server already warm on :{port} — still opening glass)\n")
    log_f.flush()
    kwargs: dict = {
        "cwd": str(script.parent),
        "stdout": log_f,
        "stderr": subprocess.STDOUT,
    }
    if sys.platform == "win32":
        cf = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        cf |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        kwargs["creationflags"] = cf
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen([sys.executable, str(script)], **kwargs)
    msg = (
        f"glass pid={proc.pid} · server already warm on :{port}"
        if already
        else f"launched pid={proc.pid}"
    )
    return {
        "ok": True,
        "already": already,
        "pid": proc.pid,
        "port": port,
        "id": rid,
        "message": msg,
    }


def _mats_img_reply(dest: Path, root: Path, reused: bool) -> dict:
    rel = dest.resolve().relative_to(root).as_posix()
    return {
        "ok": True,
        "name": rel,
        "token": "{{img:%s}}" % rel,
        "css": 'url("/i/%s")' % quote(rel, safe="/"),
        "reused": bool(reused),
    }


def _mats_same_picture(path: Path, raw: bytes, digest: bytes) -> bool:
    import hashlib

    try:
        if not path.is_file() or path.stat().st_size != len(raw):
            return False
        return hashlib.sha256(path.read_bytes()).digest() == digest
    except OSError:
        return False


def save_mats_img(name: str, data: bytes, src: str = "") -> dict:
    """Copy a picture into mats/imgs and return the {{img:}} call.

    The same bytes already in the store are used again, under the name they
    already have. A drag whose path is that store file is that file. A same
    stem with different bytes is left alone; the new file gets a suffix.
    """
    import hashlib

    if not isinstance(data, (bytes, bytearray)):
        return {"ok": False, "error": "nothing to store"}
    raw = bytes(data)
    if not raw or len(raw) > 8 * 1024 * 1024:
        return {"ok": False, "error": "that picture is empty or too large"}
    leaf = Path(str(name or "").replace("\\", "/")).name
    leaf = leaf.split("?")[0].strip().strip(".")
    ext = Path(leaf).suffix.lower()
    if ext not in IMAGE_EXT:
        return {"ok": False, "error": "that is not a picture the pocket can show"}
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(leaf).stem).strip(".-")[:60] or "image"
    try:
        MATS_IMGS.mkdir(parents=True, exist_ok=True)
        root = MATS_IMGS.resolve()
    except OSError:
        return {"ok": False, "error": "the img store is not there"}
    digest = hashlib.sha256(raw).digest()
    candidate = stem + ext
    with LBR_LOCK:
        came_from = None
        if src:
            try:
                came_from = Path(str(src)).expanduser().resolve()
                came_from.relative_to(root)
            except (OSError, ValueError):
                came_from = None
            if came_from is not None and came_from.suffix.lower() not in IMAGE_EXT:
                came_from = None
            if came_from is not None and _mats_same_picture(came_from, raw, digest):
                return _mats_img_reply(came_from, root, True)
        named = None
        other = None
        try:
            found = list(MATS_IMGS.rglob("*"))
        except OSError:
            found = []
        for p in found:
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXT:
                continue
            try:
                p.resolve().relative_to(root)
            except (OSError, ValueError):
                continue
            if not _mats_same_picture(p, raw, digest):
                continue
            if p.name.lower() == (stem + ext).lower() or p.name.lower() == leaf.lower():
                named = p
                break
            if other is None:
                other = p
        hit = named or other
        if hit is not None:
            return _mats_img_reply(hit, root, True)
        n = 2
        while True:
            dest = (MATS_IMGS / candidate).resolve()
            try:
                dest.relative_to(root)
            except ValueError:
                return {"ok": False, "error": "that name will not sit in the img store"}
            if not dest.exists():
                break
            candidate = "%s-%d%s" % (stem, n, ext)
            n += 1
            if n > 500:
                return {"ok": False, "error": "too many pictures with that name"}
        try:
            dest.write_bytes(raw)
        except OSError:
            return {"ok": False, "error": "could not write the picture"}
    return _mats_img_reply(dest, root, False)


def img_href(rel: str) -> str:
    p = (rel or "").replace("\\", "/").strip("/")
    host = active_host()
    if not host:
        return "/i/" + quote(p, safe="/")
    return "/i/" + quote(format_pocket(host, p).rstrip("/"), safe="/")


def mats_img_href(p: Path) -> str:
    rel = p.relative_to(MATS_IMGS).as_posix()
    return "/i/" + quote(rel, safe="/")


def find_mats_img(name: str) -> Path | None:
    raw = (name or "").strip().replace("\\", "/").strip("/")
    if not raw or "://" in raw or ".." in Path(raw).parts:
        return None
    if not MATS_IMGS.is_dir():
        return None
    try:
        root = MATS_IMGS.resolve()
    except OSError:
        return None
    if "/" in raw:
        target = (MATS_IMGS / raw).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            return None
        if target.is_file() and target.suffix.lower() in IMAGE_EXT:
            return target
    needle = Path(raw).name.lower()
    hits: list[Path] = []
    for p in MATS_IMGS.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXT:
            continue
        if p.name.lower() != needle:
            continue
        try:
            p.relative_to(root)
        except ValueError:
            continue
        hits.append(p)
    if not hits:
        return None
    hits.sort(key=lambda x: x.as_posix().lower())
    return hits[0]


def css_hex(raw: str) -> str:
    s = str(raw or "").strip()
    return s if HEX_COLOR.fullmatch(s) else ""


def been_clean(raw) -> list[str]:
    if isinstance(raw, dict):
        raw = raw.get("been", [])
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for x in raw:
        if not isinstance(x, str) or not x.startswith("/") or len(x) > 500:
            continue
        if "code.tags" in x.lower():
            # TAGS_RENAME: old go.code.tags keys (e.g. from a browser's stored list) fold into lookup.tags
            x = re.sub(r"([?&]h=)(?:(?:oix|go)\.)?code\.tags(?=&|$)", r"\g<1>" + TAGS_HOST_SLUG, x, flags=re.I)
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out[-BEEN_MAX:]


def been_load() -> list[str]:
    with BEEN_LOCK:
        if not BEEN_FILE.is_file():
            return []
        try:
            return been_clean(json.loads(BEEN_FILE.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            return []


def been_save(keys: list[str]) -> list[str]:
    clean = been_clean(keys)
    with BEEN_LOCK:
        BEEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        BEEN_FILE.write_text(json.dumps({"been": clean}, indent=0) + "\n", encoding="utf-8")
    return clean


def jumps_href_ok(href: str) -> bool:
    href = (href or "").strip()
    if not href.startswith("/") or href.startswith("//") or len(href) > 500:
        return False
    try:
        u = urlparse(href)
    except ValueError:
        return False
    return not (u.scheme or u.netloc)


def jumps_clean(raw) -> list[dict]:
    if isinstance(raw, dict):
        raw = raw.get("jumps") or raw.get("bookmarks") or []
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        href = str(item.get("href") or "").strip()
        label = str(item.get("label") or "").strip()
        if not label or not jumps_href_ok(href):
            continue
        if href in seen:
            continue
        seen.add(href)
        out.append({"label": label[:80], "href": href})
        if len(out) >= JUMPS_MAX:
            break
    return out


def jumps_load() -> tuple[bool, list[dict]]:
    """(disk_exists, jumps). Missing file is not an empty bar — client may seed."""
    with JUMPS_LOCK:
        if not JUMPS_FILE.is_file():
            return False, []
        try:
            return True, jumps_clean(json.loads(JUMPS_FILE.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            return False, []


def jumps_save(items) -> list[dict]:
    clean = jumps_clean(items)
    with JUMPS_LOCK:
        JUMPS_FILE.parent.mkdir(parents=True, exist_ok=True)
        JUMPS_FILE.write_text(
            json.dumps({"jumps": clean}, indent=2) + "\n", encoding="utf-8"
        )
    return clean


def last_load() -> str:
    with LAST_LOCK:
        if not LAST_FILE.is_file():
            return ""
        try:
            data = json.loads(LAST_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return ""
    href = ""
    if isinstance(data, dict):
        href = str(data.get("href") or "")
    elif isinstance(data, str):
        href = data
    href = href.strip()
    if href in ("", "/") or not desk_href_ok(href):
        return ""
    return href


def last_save(href: str) -> str:
    href = desk_href_from_url(href) or ""
    if not href or not desk_href_ok(href):
        return last_load()
    with LAST_LOCK:
        LAST_FILE.parent.mkdir(parents=True, exist_ok=True)
        LAST_FILE.write_text(json.dumps({"href": href}, indent=0) + "\n", encoding="utf-8")
    return href


def take_launch_restore() -> bool:
    global _LAST_RESTORED
    with LAST_LOCK:
        if _LAST_RESTORED:
            return False
        _LAST_RESTORED = True
        return True


def parse_sigils(leaf: str) -> dict[str, list[str]]:
    tags: list[str] = []
    namespaces: list[str] = []
    times: list[str] = []
    cites: list[str] = []
    buckets = {"#": tags, "$": namespaces, "@": times, "^": cites}
    seen = {"#": set(), "$": set(), "@": set(), "^": set()}
    for m in SIGIL_RE.finditer(leaf or ""):
        sig, tok = m.group(1), m.group(2)
        if tok in seen[sig]:
            continue
        seen[sig].add(tok)
        buckets[sig].append(tok)
    return {
        "tags": tags,
        "namespaces": namespaces,
        "times": times,
        "cites": cites,
    }


def yaml_scalar(s: str) -> str:
    if s == "":
        return '""'
    if s.strip() != s or any(c in s for c in ":#{}[]&*!|>%@`'\",\n"):
        return json.dumps(s, ensure_ascii=False)
    return s


def yaml_source_scalar(s: str) -> str:
    """Write a disk path for source:. Keep C:\\Users unquoted so load_hosts_map
    does not strip quotes and leave doubled backslashes."""
    s = (s or "").strip().strip('"').strip("'")
    if not s:
        return '""'
    if any(c in s for c in "#{}[]&*!|>%@`'\","):
        return json.dumps(s.replace("\\", "/"), ensure_ascii=False)
    return s


def yaml_str_list(items: list[str]) -> str:
    if not items:
        return "[]"
    return "[" + ", ".join(yaml_scalar(x) for x in items) + "]"


def parse_flow_list(raw: str) -> list[str]:
    s = (raw or "").strip()
    if not s or s == "[]":
        return []
    if s.startswith("["):
        try:
            v = json.loads(s)
        except json.JSONDecodeError:
            v = None
        if isinstance(v, list):
            return [str(x) for x in v if str(x)]
        inner = s[1:-1].strip() if s.endswith("]") else s[1:].strip()
        if not inner:
            return []
        return [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
    return [s.strip().strip('"').strip("'")] if s else []


def note_text(text: str) -> str:
    """Normalize a vault note so --- fences parse.

    Grok / Windows writers often stamp a UTF-8 BOM (U+FEFF, or the
    latin-1 ghost ï»¿). That makes BIOS miss the opening fence, so YAML
    lands in the markdown box (red gutter on ---) instead of headers.
    """
    raw = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    while raw.startswith("\ufeff"):
        raw = raw[1:]
    if raw.startswith("ï»¿"):
        raw = raw[3:]
    return raw


def split_note(text: str) -> tuple[str, str]:
    """Front matter (no fences) and the markdown body."""
    raw = note_text(text)
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        if end >= 0:
            return raw[4:end].strip("\n"), raw[end + 5 :].lstrip("\n")
    return "", raw


def join_note(headers: str, markdown: str) -> str:
    h = note_text(headers or "").strip("\n")
    b = note_text(markdown or "")
    if not h.strip() and b.startswith("---\n"):
        h, b = split_note(b)
        h = (h or "").strip("\n")
    if h.startswith("---"):
        h = h[3:].lstrip("\n")
    if h.endswith("\n---"):
        h = h[: -4].rstrip("\n")
    if h.strip():
        out = "---\n" + h.strip() + "\n---\n"
        return out + (("\n" + b) if b else "")
    return b


def write_note(path: Path, text: str) -> None:
    """UTF-8, no BOM, LF. Bots/Windows like to stamp a BOM that breaks --- fences."""
    raw = note_text(text)
    if raw and not raw.endswith("\n"):
        raw += "\n"
    path.write_bytes(raw.encode("utf-8"))


def patch_fm_keys(text: str, updates: dict[str, str]) -> str:
    """Rewrite named YAML keys. Never touches `crate:` — call force_crate_line for that."""
    raw = note_text(text)
    if not updates or not raw.startswith("---\n"):
        return text
    end = raw.find("\n---\n", 4)
    if end < 0:
        return text
    head = raw[4:end]
    rest = raw[end + 5 :]
    pending = dict(updates)
    pending.pop("crate", None)
    new_lines: list[str] = []
    for line in head.split("\n"):
        if ":" in line and not line.startswith(" "):
            k = line.split(":", 1)[0].strip()
            if k == "crate":
                new_lines.append(line)
                continue
            if k in pending:
                new_lines.append(k + ": " + pending.pop(k))
                continue
        new_lines.append(line)
    for k, v in pending.items():
        if k == "crate":
            continue
        new_lines.append(k + ": " + v)
    return "---\n" + "\n".join(new_lines) + "\n---\n" + rest


def drop_fm_key(text: str, key: str) -> tuple[str, bool]:
    """ENV-STAMP-FIX 20261009: remove top-level `key:` lines from a note's front matter only."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    if not lines or lines[0].strip() != "---":
        return text, False
    out = [lines[0]]
    dropped = False
    i = 1
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "---":
            out.extend(lines[i:])
            return nl.join(out), dropped
        if re.match(r"^" + re.escape(key) + r"\s*:", ln):
            dropped = True
            i += 1
            # drop indented continuation lines of the same key
            while i < len(lines) and lines[i][:1] in (" ", "\t") and lines[i].strip() != "---":
                i += 1
            continue
        out.append(ln)
        i += 1
    return text, False


def note_stem(title: str) -> str:
    s = (title or "").replace("\r", " ").replace("\n", " ").strip()
    s = s.replace("\\", " ").replace("/", " ")
    s = re.sub(r'[<>:"|?*]', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    if s.lower().endswith(".md"):
        s = s[:-3].rstrip(" .")
    if len(s) > 120:
        s = s[:120].rstrip(" .")
    return s


def note_filename(title: str) -> str | None:
    stem = note_stem(title)
    if not stem or WIN_DEVICE.match(stem):
        return None
    name = stem + ".md"
    if name.lower() in {n.lower() for n in RESERVED_NOTES}:
        return None
    if stash_name(name):
        return None
    return name


def _rewrite_folder_refs(vault: Path, old_rel: str, new_rel: str) -> None:
    """Rewrite hall path strings in markdown under the vault (best-effort)."""
    old = (old_rel or "").replace("\\", "/").strip("/")
    new = (new_rel or "").replace("\\", "/").strip("/")
    if not old or old == new:
        return
    # patterns: path as folder segment in links / wiki / plain
    needles = [
        (old + "/", new + "/"),
        (old + ".md", new + ".md"),  # unlikely for folder
    ]
    for path in vault.rglob("*.md"):
        try:
            if not path.is_file():
                continue
            # skip deep noise
            name = path.name
            if name.startswith(".") or name.startswith("~"):
                continue
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        orig = text
        for a, b in needles:
            if a in text:
                text = text.replace(a, b)
        # bare path as query p=
        text = text.replace("p=" + old + "/", "p=" + new + "/")
        text = text.replace("p=" + old + "&", "p=" + new + "&")
        text = text.replace("p=" + old + '"', "p=" + new + '"')
        if text != orig:
            try:
                path.write_text(text, encoding="utf-8")
            except OSError:
                pass


def librarian_file(target: Path) -> Path | None:
    return shelf_file("librarian", target)


def pocket_key(target: Path) -> str:
    if target.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(target.parent):  # ROSEDOC_WIRE: <slug>.rosedoc
        target = target.parent
    root = active_vault().resolve()
    host = active_host()
    try:
        page = target.resolve()
    except OSError:
        return format_pocket(host) if host else "/"
    if is_vault_root(page):
        rel = ""
    else:
        try:
            rel = page.relative_to(root).as_posix()
        except ValueError:
            return format_pocket(host) if host else "/"
    if not host:
        if not rel or rel.lower() in ("start", START_NAME):
            return "/"
        return "/" + rel
    return format_pocket(host, rel)


def is_text_guest_path(path: Path | None) -> bool:
    """Plain .py / .txt / source: listed and opened as read-only guest paper."""
    if not path:
        return False
    try:
        if not path.is_file():
            return False
    except OSError:
        return False
    suf = str(getattr(path, "suffix", "")).lower()
    if not suf or suf in IMAGE_EXT or suf in HTML_EXT or suf in {".md", ".canvas", ".chip"}:
        return False
    return suf in TEXT_NOTE_EXT


def text_guest_inner(target: Path) -> str:
    """Escaped <pre> sheet. Clay tokens in the file stay literal."""
    suf = target.suffix.lower()
    lang = re.sub(r"[^a-z0-9]+", "", suf.lstrip("."))[:16]
    try:
        raw = target.read_bytes()
    except OSError:
        return "<p>could not read this file.</p>"
    if b"\x00" in raw[:8192]:
        return "<p>binary file - not shown.</p>"
    clipped = False
    if len(raw) > TEXT_NOTE_MAX:
        raw = raw[:TEXT_NOTE_MAX]
        clipped = True
    text = raw.decode("utf-8", errors="replace")
    if text.startswith("\ufeff"):
        text = text[1:]
    cls = "code guest-text"
    if lang:
        cls += " lang-" + lang
    bits = [
        '<article class="guest-text-sheet">',
        '<p class="guest-text-name">' + html.escape(target.name) + "</p>",
        "<pre class='" + cls + "'><code>" + html.escape(text) + "</code></pre>",
    ]
    if clipped:
        bits.append(
            '<p class="guest-text-clip">shown first '
            + str(TEXT_NOTE_MAX)
            + " bytes</p>"
        )
    bits.append("</article>")
    return "".join(bits)


def parse_librarian_time(raw: str) -> int | None:
    s = (raw or "").strip()
    if not s:
        return int(time.time())
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    iso = s.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(iso).timestamp())
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%m/%d/%Y",
        "%m/%d/%Y %H:%M",
        "%d/%m/%Y",
        "%d/%m/%Y %H:%M",
    ):
        try:
            return int(datetime.strptime(s, fmt).timestamp())
        except ValueError:
            continue
    return None


def ensure_style_file(env: str) -> Path | None:
    """Mint mats/styles/{env}.css if the coat name is known but the sheet is missing."""
    env = env_name(env) or ""
    if not env:
        return None
    path = style_file_for(env)
    if path is None:
        path = STYLES / f"{env}.css"
    if path.is_file():
        return path
    try:
        STYLES.mkdir(parents=True, exist_ok=True)
        path.write_text("/* coat: %s — minted by BIOS */" % env + chr(10), encoding="utf-8")
    except OSError:
        return None
    return path


def css_color_to_hex(raw: str) -> str:
    s = str(raw or "").strip()
    if HEX_COLOR.fullmatch(s):
        return s
    m = CSS_RGB.fullmatch(s)
    if m:
        return "#{:02x}{:02x}{:02x}".format(
            int(m.group(1)), int(m.group(2)), int(m.group(3))
        )
    return ""


def _css_root_block(text: str) -> str:
    m = CSS_ROOT.search(text or "")
    if not m:
        return ""
    i = m.end() - 1
    depth = 0
    for j, ch in enumerate(text[i:], i):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1 : j]
    return ""


def _style_vars(path: Path, depth: int = 0) -> dict[str, str]:
    if depth > 3 or not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    out: dict[str, str] = {}
    for imp in CSS_IMPORT.findall(text):
        name = Path(str(imp).split("?")[0]).name
        if not name.lower().endswith(".css"):
            continue
        other = path.parent / name
        if other.is_file():
            for k, v in _style_vars(other, depth + 1).items():
                out.setdefault(k, v)
    for m in CSS_DECL.finditer(_css_root_block(text)):
        out[m.group(1).lower()] = m.group(2).strip()
    return out


def style_file_for(name: str) -> Path | None:
    want = (name or "").strip().lower() + ".css"
    if not want or want == ".css" or not STYLES.is_dir():
        return None
    direct = STYLES / want
    if direct.is_file():
        return direct
    for p in STYLES.iterdir():
        if p.is_file() and p.name.lower() == want:
            return p
    return None


def pocket_title(pocket: str) -> str:
    target = resolve_vault_page(pocket)
    if target is None:
        return (pocket or "").strip("/") or "/"
    if target.is_dir():
        t = (
            str(read_md_meta(shell_path(target)).get("title") or "").strip()
            or str(read_md_meta(target / PAPER_NAME).get("title") or "").strip()
        )
        return t or target.name
    t = str(read_md_meta(target).get("title") or "").strip()
    return t or target.stem


def onto_name(pocket: str) -> str:
    p = (pocket or "").replace("\\", "/").strip("/")
    name = p.split("/")[-1] if p else pocket
    if name.lower().endswith(".md"):
        name = name[:-3]
    return name or pocket or "this page"


def _in_active_vault(path: Path) -> bool:
    try:
        path.resolve().relative_to(active_vault().resolve())
        return True
    except (OSError, ValueError):
        return False


def _pocket_shop(pocket: str) -> str:
    """Short host name for a pocket path — go.cast/Andy.md → cast."""
    p = (pocket or "").replace("\\", "/").strip("/")
    low = p.lower()
    if NATIVE_PREFIX_RE.match(low):
        p = strip_native_prefix(p)
    elif low.startswith("roam."):
        p = p[5:]
    host = p.split("/")[0].strip()
    if host.lower().endswith(".md"):
        host = host[:-3]
    return host


def _host_roots_resolved() -> list[tuple[str, Host, Path | None, str]]:
    """CARDS_PHASE2_PERF: (slug, host, resolved root, normcase root) in discover order."""
    memo = _REQ_MEMO.get()
    if memo is not None:
        got = memo.get("host_roots")
        if got is not None:
            return got
    out: list[tuple[str, Host, Path | None, str]] = []
    for name, host in discover_hosts().items():
        try:
            root = host.root.resolve()
        except OSError:
            out.append((name, host, None, ""))
            continue
        out.append((name, host, root, os.path.normcase(str(root))))
    if memo is not None:
        memo["host_roots"] = out
    return out


def _under_root(here_n: str, root_n: str) -> bool:
    """Necessary condition for Path.relative_to on normalized absolute paths."""
    if not root_n:
        return False
    if here_n == root_n:
        return True
    base = root_n if root_n.endswith(("\\", "/")) else root_n + os.sep
    return here_n.startswith(base)


def host_for_path(p: Path | None) -> Host | None:
    if p is None:
        return None
    try:
        here = p.resolve()
    except OSError:
        return None
    here_n = os.path.normcase(str(here))
    for _name, host, root, root_n in _host_roots_resolved():
        if root is None or not _under_root(here_n, root_n):
            continue
        try:
            here.relative_to(root)
            return host
        except (OSError, ValueError):
            continue
    return None


def librarian_get(pocket_raw: str) -> tuple[int, dict | None, str]:
    return shelf_get("librarian", pocket_raw)


def librarian_add(pocket_raw: str, leaf: str) -> tuple[int, dict | None, str]:
    return shelf_add("librarian", pocket_raw, leaf)


def librarian_update(pocket_raw: str, thought_id: str, leaf: str) -> tuple[int, dict | None, str]:
    return shelf_update("librarian", pocket_raw, thought_id, leaf)


def librarian_delete(pocket_raw: str, thought_id: str) -> tuple[int, dict | None, str]:
    return shelf_delete("librarian", pocket_raw, thought_id)


def safe_rel(rel: str) -> Path | None:
    rel = rel.replace("\\", "/").strip("/")
    if not rel or ".." in Path(rel).parts:
        return None
    root = active_vault()
    first = Path(rel).parts[0]
    if is_lobby() and host_slug(first) and (HOSTS_ROOT / first).is_dir():
        return None
    target = (root / rel).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    if any(part in SKIP for part in target.relative_to(root).parts):
        return None
    return target


def normalize_media_name(name: str) -> str:
    """Strip wiki wrappers and legacy Obsidian vault prefixes from image paths."""
    raw = (name or "").strip().replace("\\", "/").strip("/")
    if raw.startswith("[[") and raw.endswith("]]"):
        raw = raw[2:-2].split("|", 1)[0].strip().replace("\\", "/").strip("/")
    # Carl's AB migration left old Meta-System roots in banner paths.
    for prefix in ("XX. Meta-System/", "Meta-System/"):
        if raw.lower().startswith(prefix.lower()):
            raw = raw[len(prefix) :].lstrip("/")
            break
    return raw


def find_media_by_suffix(rel: str) -> Path | None:
    """Match Repo/Images/... under a nested Obsidian vault (e.g. AB/KDE-555/)."""
    rel = (rel or "").replace("\\", "/").strip("/")
    if not rel or ".." in Path(rel).parts:
        return None
    root = active_vault()
    if not root.is_dir() or is_lobby():
        return None
    needle = rel.lower()
    hits: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXT:
            continue
        try:
            parts = p.relative_to(root).parts
            pr = p.relative_to(root).as_posix()
        except ValueError:
            continue
        if any(part in SKIP for part in parts):
            continue
        pl = pr.lower()
        if pl == needle or pl.endswith("/" + needle):
            hits.append(p)
    if not hits:
        return None
    hits.sort(key=lambda x: x.as_posix().lower())
    return hits[0]


def find_media(name: str) -> Path | None:
    raw = normalize_media_name(name)
    if not raw or "://" in raw:
        return None
    found = find_mats_img(raw)
    if found is not None:
        return found
    if "/" in raw:
        target = safe_rel(raw)
        if target is not None and target.is_file() and target.suffix.lower() in IMAGE_EXT:
            return target
        nested = find_media_by_suffix(raw)
        if nested is not None:
            return nested
    needle = Path(raw).name.lower()
    hits: list[Path] = []
    root = active_vault()
    if root.is_dir():
        walk = root.iterdir() if is_lobby() else root.rglob("*")
        for p in walk:
            if is_lobby():
                continue
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXT:
                continue
            if p.name.lower() != needle:
                continue
            if any(part in SKIP for part in p.relative_to(root).parts):
                continue
            hits.append(p)
    if not hits:
        return None
    hits.sort(key=lambda x: x.as_posix().lower())
    return hits[0]


def media_src(name: str) -> tuple[str, str] | None:
    """Resolved picture href and filename, or None."""
    p = find_media(name)
    if p is None:
        return None
    try:
        p.resolve().relative_to(MATS_IMGS.resolve())
        src = mats_img_href(p)
    except (ValueError, OSError):
        rel = p.relative_to(active_vault()).as_posix()
        src = img_href(rel)
    return src, p.name


def img_tag(name: str, alt: str = "") -> str:
    found = media_src(name)
    if found is None:
        label = html.escape(name.strip() or "picture")
        return f'<span class="pic-miss">[no picture: {label}]</span>'
    src, fname = found
    label = (alt or "").strip() or fname
    img = (
        f'<img class="pic" src="{html.escape(src, True)}" '
        f'alt="{html.escape(label, True)}">'
    )
    # Click-through like jacket-zoom: in-pocket lightbox (www/librarian JS).
    return (
        f'<a class="pic-zoom" href="{html.escape(src, True)}" '
        f'title="open image">'
        f'{img}</a>'
    )


def cover_name(meta: dict | None) -> str:
    meta = meta or {}
    raw = str(
        meta.get("cover") or meta.get("jacket") or meta.get("banner") or ""
    ).strip()
    # Obsidian sometimes stores [[file|alt]] in front matter.
    if raw.startswith("[[") and raw.endswith("]]"):
        raw = raw[2:-2].split("|", 1)[0].strip()
    return raw


def icon_name(meta: dict | None) -> str:
    """Host face / favicon filename. Not the jacket (cover:)."""
    meta = meta or {}
    raw = str(
        meta.get("icon")
        or meta.get("favicon")
        or meta.get("avatar")
        or meta.get("faveicon")
        or ""
    ).strip()
    if raw.startswith("[[") and raw.endswith("]]"):
        raw = raw[2:-2].split("|", 1)[0].strip()
    return raw


def cover_art(meta: dict | None, alt: str = "") -> str:
    """Jacket picture only. Empty if cover: is missing or the file is not on the shelf."""
    name = cover_name(meta)
    if not name:
        return ""
    found = media_src(name)
    if found is None:
        return ""
    src, fname = found
    label = (alt or "").strip() or fname
    return (
        f'<img class="pic jacket-art" src="{html.escape(src, True)}" '
        f'alt="{html.escape(label, True)}">'
    )


def jacket_block(meta: dict | None) -> str:
    """Cover on the page. Art if cover: resolves; else cloth + title.

    cover_fit: landscape | portrait. Name plaque sits under the art.
    Art links to the image for a bigger look (hover CSS zooms too).
    """
    meta = meta or {}
    title = str(meta.get("title") or "").strip()
    name_file = cover_name(meta)
    art = cover_art(meta, title)
    if not title and not art and not name_file:
        return ""
    hue = hue_name(meta)
    classes = ["jacket"]
    if art:
        classes.append("has-cover")
    if hue:
        classes.append(f"hue-{hue}")
    fit = str(meta.get("cover_fit") or meta.get("jacket_fit") or "").strip().lower()
    if fit in ("landscape", "wide", "horizontal"):
        classes.append("cover-landscape")
    label = html.escape(title or "untitled")
    if art:
        found = media_src(name_file) if name_file else None
        href = found[0] if found else ""
        if href:
            art = (
                f'<a class="jacket-zoom" href="{html.escape(href, True)}" '
                f'title="open cover">'
                f"{art}</a>"
            )
    return (
        f'<figure class="{" ".join(classes)}">'
        f"{art}"
        f'<figcaption class="name">{label}</figcaption>'
        f"</figure>"
    )


def parse_fm(text: str) -> tuple[dict, str]:
    raw = note_text(text)
    if not raw.startswith("---\n"):
        return {}, raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return {}, raw
    meta: dict = {}
    for line in raw[4:end].split("\n"):
        if ":" not in line or line.startswith(" "):
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, raw[end + 5 :]


def load_marks_map(text: str) -> dict[str, dict[str, str]]:
    """Optional ~hosts/_marks.yaml. Builtins still stamp with no file."""
    out: dict[str, dict[str, str]] = {}
    current = ""
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  ") and ":" in line and current:
            k, v = line.strip().split(":", 1)
            k = k.strip().lower()
            v = v.strip().strip('"').strip("'")
            if k in ("alias", "aliases"):
                k = "also"
            if k in ("label", "ink", "also") and v != "":
                out.setdefault(current, {})[k] = v
            continue
        if line[0] not in " \t" and ":" in line:
            k, v = line.split(":", 1)
            current = k.strip().lower()
            if not current:
                continue
            out.setdefault(current, {})
            rest = v.strip().strip('"').strip("'")
            if rest:
                out[current]["label"] = rest
    return out


def marks_registry() -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """id -> {label, ink}, plus alias -> id. Builtins plus ~hosts/_marks.yaml."""
    defs: dict[str, dict[str, str]] = {k: dict(v) for k, v in MARK_BUILTINS.items()}
    aliases = dict(MARK_ALIASES)
    extra: dict[str, dict[str, str]] = {}
    if MARKS_FILE.is_file():
        try:
            extra = load_marks_map(MARKS_FILE.read_text(encoding="utf-8"))
        except OSError:
            extra = {}
    for name, meta in extra.items():
        slug = (name or "").strip().lower()
        if not slug:
            continue
        ink = str(meta.get("ink") or "").strip().lower()
        if ink not in MARK_INK:
            ink = defs.get(slug, {}).get("ink") or "dim"
        label = str(meta.get("label") or "").strip() or slug.upper()
        defs[slug] = {"label": label, "ink": ink}
        also = str(meta.get("also") or "").replace(",", " ")
        for word in also.split():
            w = word.strip().lower().strip(".")
            if w:
                aliases[w] = slug
    for slug in defs:
        aliases.setdefault(slug, slug)
    return defs, aliases


def parse_mark_words(meta: dict | None) -> list[str]:
    if not meta:
        return []
    raw = ""
    for key, val in meta.items():
        if str(key).strip().lower() in ("mark", "marks"):
            raw = str(val or "")
            break
    words: list[str] = []
    seen: set[str] = set()
    for part in raw.replace(";", ",").split(","):
        w = part.strip().lower()
        if not w or w in seen:
            continue
        seen.add(w)
        words.append(w)
    return words


def resolve_mark(
    word: str,
    defs: dict[str, dict[str, str]],
    aliases: dict[str, str],
) -> dict[str, str] | None:
    w = (word or "").strip().lower()
    if not w:
        return None
    canon = mouth_canon(w)
    slug = aliases.get(w) or aliases.get(canon) or (w if w in defs else "")
    if not slug or slug not in defs:
        return None
    spec = defs[slug]
    return {"id": slug, "label": spec["label"], "ink": spec["ink"]}


def rewrite_tool_slots(body: str) -> str:
    """{{tool:codelook}} -> {{codelook}} so YAML {{word}} can stay local."""
    return TOOL_SLOT_RE.sub(lambda m: "{{" + m.group(1) + "}}", body or "")


def read_md_meta(p: Path) -> dict:
    if not p.is_file() or p.suffix.lower() not in (".md", SKY_EXT):  # SKYSHARED: a .sky page has the same header
        return {}
    try:
        text = p.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return {}
    return parse_fm(text)[0]


def hue_name(meta: dict) -> str:
    raw = str(meta.get("color", "")).strip().lower()
    if raw in COLORS:
        return raw
    for name in COLORS:
        if name in raw.split():
            return name
    return ""


def accent_for(rel: str, meta: dict) -> str:
    blob = (rel + " " + str(meta.get("color", ""))).lower()
    for name, hexv in COLORS.items():
        if name in blob:
            return hexv
    return "#6e6254"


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


def iter_md_tables(body: str):
    """Yield (table_index, start_line, end_line_exclusive, lines) for pipe tables."""
    lines = (body or "").replace("\r\n", "\n").split("\n")
    fence = False
    i = 0
    n = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            fence = not fence
            i += 1
            continue
        if fence:
            i += 1
            continue
        if line.lstrip().startswith("|"):
            start = i
            chunk: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                chunk.append(lines[i])
                i += 1
            yield n, start, i, chunk
            n += 1
            continue
        i += 1


def serialize_md_table(rows: list[list[str]], aligns: list[str] | None = None) -> str:
    """Plain pipe Markdown from a cell grid."""
    if not rows:
        return ""
    width = max((len(r) for r in rows), default=0)
    if not width:
        return ""
    aligns = list(aligns or [])
    while len(aligns) < width:
        aligns.append("left")
    aligns = aligns[:width]

    def cell(s: str) -> str:
        return (s or "").replace("\n", " ").replace("|", "\\|").strip()

    def pad(row: list[str]) -> list[str]:
        row = list(row)
        if len(row) < width:
            row = row + [""] * (width - len(row))
        return row[:width]

    out: list[str] = []
    head = pad(rows[0])
    out.append("| " + " | ".join(cell(c) for c in head) + " |")
    sep = []
    for al in aligns:
        if al == "center":
            sep.append(":---:")
        elif al == "right":
            sep.append("---:")
        else:
            sep.append("---")
    out.append("| " + " | ".join(sep) + " |")
    for row in rows[1:]:
        out.append("| " + " | ".join(cell(c) for c in pad(row)) + " |")
    return "\n".join(out)


def replace_nth_md_table(body: str, index: int, table_md: str) -> tuple[str, bool]:
    lines = (body or "").replace("\r\n", "\n").split("\n")
    for n, start, end, _chunk in iter_md_tables(body):
        if n != index:
            continue
        fresh = (table_md or "").replace("\r\n", "\n").strip("\n").split("\n")
        if not fresh or not any(ln.lstrip().startswith("|") for ln in fresh):
            return body, False
        # keep only pipe lines
        fresh = [ln for ln in fresh if ln.lstrip().startswith("|")]
        new_lines = lines[:start] + fresh + lines[end:]
        return "\n".join(new_lines), True
    return body, False


def table_put(pocket_raw: str, index, table_md: str) -> tuple[int, dict | None, str]:
    try:
        n = int(index)
    except (TypeError, ValueError):
        return 400, None, "no such table"
    if n < 0:
        return 400, None, "no such table"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _table_put(pocket_raw, n, table_md)


def _table_put(pocket_raw: str, index: int, table_md: str) -> tuple[int, dict | None, str]:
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
        new_body, ok = replace_nth_md_table(body, index, table_md)
        if not ok:
            return 404, None, "no such table"
        out = head + new_body
        if not out.endswith("\n"):
            out += "\n"
        try:
            dest.write_text(out, encoding="utf-8")
        except OSError:
            return 500, None, "could not write note"
    return 200, {"ok": True, "i": index}, ""


def walk_host_notes(root: Path, *, chips: bool = True):
    """Yield .md (and guest .chip) under a host, skipping stash folders."""
    if not root.is_dir():
        return
    pats = ("*.md", "*.chip") if chips else ("*.md",)
    for pat in pats:
        for p in root.rglob(pat):
            try:
                rel_parts = p.relative_to(root).parts
            except ValueError:
                continue
            if any(part in SKIP or stash_name(part) for part in rel_parts):
                continue
            yield p


def iter_notes() -> list[Path]:
    root = active_vault()
    if not root.is_dir():
        return []
    out: list[Path] = []
    hide = {INDEX_NAME, INDEX_LEGACY, PAPER_NAME, START_NAME, RECENT_NAME, ROAM_NAME, "readme.md"}
    if is_lobby():
        for p in root.iterdir():
            if not p.is_file() or p.suffix.lower() != ".md":
                continue
            if p.name in SKIP or stash_name(p.name):
                continue
            if p.name.lower() in hide:
                continue
            out.append(p)
        return out
    for p in walk_host_notes(root):
        if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME, "readme.md"}:  # README_IN_FOLDER: letters are not notes
            continue
        out.append(p)
    return out


def iter_hash_notes() -> list[Path]:
    """Notes whose #hashes count, including hall papers (index.md).

    go.codes trunks/branches are papers, not named files. iter_notes hides those.
    """
    root = active_vault()
    if not root.is_dir():
        return []
    hide = {INDEX_NAME, INDEX_LEGACY, START_NAME, RECENT_NAME, ROAM_NAME, "readme.md"}
    out: list[Path] = []
    if is_lobby():
        for p in root.iterdir():
            if not p.is_file() or p.suffix.lower() != ".md":
                continue
            if p.name in SKIP or stash_name(p.name):
                continue
            if p.name.lower() in hide:
                continue
            out.append(p)
        return out
    for p in walk_host_notes(root):
        if p.name.lower() in hide:
            continue
        out.append(p)
    return out


def split_tags(raw: str) -> list[str]:
    s = str(raw).strip().strip("[]")
    tags = []
    for part in re.split(r",\s*", s):
        part = part.strip().strip("#").strip()
        if part:
            tags.append(part)
    return tags


def _meta_str_list(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        out = []
        for x in raw:
            s = str(x or "").strip()
            if s:
                out.append(s)
        return out
    s = str(raw or "").strip()
    if not s:
        return []
    s = s.strip("[]")
    return [p.strip().strip("'").strip('"') for p in s.split(",") if p.strip()]


def notes_with_entity(target: Path | None) -> list[dict]:
    """Pages whose ^EN- cites (body or title) resolve to this slip. Same walk as notes_with_chip."""
    if target is None:
        return []
    try:
        want = target.resolve()
    except OSError:
        return []
    hits: list[dict] = []
    seen: set[str] = set()
    cidx = _cite_index()
    hosts = [lobby_host()] + list(discover_hosts().values())
    for host in hosts:
        if host is None or is_codes_host(host):
            continue
        with using_host(host):
            for p in _cite_hash_notes(cidx):
                facts = _cite_facts(p, _cite_stamp(cidx, p))
                if not facts.get("ok"):
                    continue
                words = en_cites_in(str(facts.get("body") or "") + "\n" + str(facts.get("mtitle") or ""))
                if not words:
                    continue
                ok = False
                for w in words:
                    dest = en_resolve(w)
                    try:
                        if dest is not None and dest.resolve() == want:
                            ok = True
                            break
                    except OSError:
                        continue
                if not ok:
                    continue
                pocket = _cite_pocket(host, p)
                if not pocket or pocket in seen:
                    continue
                seen.add(pocket)
                hits.append(
                    {
                        "pocket": pocket,
                        "title": facts.get("mtitle") or pocket_title(pocket) or p.stem,
                        "href": href_from_pocket(pocket)
                        if host.name
                        else page_href(p.relative_to(active_vault()).as_posix()),
                        "crate": file_crate(p),
                    }
                )
    return hits


def wiki_target(raw: str) -> str:
    """Stem for wiki lookup. Colon and [RP] fold to the same hyphen stem as the file."""
    t = raw.strip().replace("\\", "/")
    t = t.split("/")[-1].strip().lower()
    if t.endswith(_rd.SUFFIX):  # ROSEDOC parity: [[water.rosedoc]] / (water.rosedoc) name the page water
        t = t[: -len(_rd.SUFFIX)]
    t = t.replace(":", "-")
    t = re.sub(r"\s*\[([^\]]+)\]", r"-\1", t)
    t = re.sub(r"-{2,}", "-", t).strip("-")
    return t


def hall_wiki_hits(needle: str) -> list[Path]:
    """Rooms wiki may name: the folder, or the title on that folder's paper/shell.

    Stem `index` / `_index` / `_shell` stays off — that would hit every hall.
    """
    if not needle or needle in {"index", "_index", "_shell"}:
        return []
    root = active_vault()
    if not root.is_dir() or is_lobby():
        return []
    hits: list[Path] = []
    seen: set[str] = set()

    def consider(hall: Path) -> None:
        names = {wiki_target(hall.name)}
        dest: Path | None = None
        for fname in (PAPER_NAME, INDEX_NAME, INDEX_LEGACY):
            f = hall / fname
            if not f.is_file():
                continue
            if dest is None:
                dest = f
            title = str(read_md_meta(f).get("title") or "").strip()
            if title:
                names.add(wiki_target(title))
        if hall == root:
            host = active_host()
            if host:
                names.add(wiki_target(host))
        if needle not in names:
            return
        dest = dest or hall
        try:
            key = str(dest.resolve())
        except OSError:
            key = str(dest)
        if key in seen:
            return
        seen.add(key)
        hits.append(dest)

    consider(root)
    for p in root.rglob("*"):
        if not p.is_dir():
            continue
        if p.name.lower().endswith(_rd.SUFFIX):  # ROSEDOC parity: a package is a page, not a hall
            continue
        try:
            parts = p.relative_to(root).parts
        except ValueError:
            continue
        if any(part in SKIP or stash_name(part) for part in parts):
            continue
        consider(p)
    return hits


def wiki_hit_label(p: Path) -> str:
    if p.is_dir():
        return p.name
    if is_rosedoc_page(p):  # ROSEDOC: label a package by its folder stem
        return p.parent.name[: -len(_rd.SUFFIX)]
    if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
        return str(read_md_meta(p).get("title") or "").strip() or p.parent.name
    return p.stem


def wiki_hit_rel(p: Path) -> str:
    if is_rosedoc_page(p):  # ROSEDOC: link the package, not its file.md
        try:
            return p.parent.relative_to(active_vault()).as_posix()
        except ValueError:
            return p.parent.name
    if p.is_file() and p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
        try:
            if p.parent.resolve() == active_vault().resolve():
                return ""
        except OSError:
            pass
        try:
            return p.parent.relative_to(active_vault()).as_posix()
        except ValueError:
            return p.parent.name
    rel = p.relative_to(active_vault()).as_posix()
    if p.is_file() and rel.lower().endswith(".md"):
        return rel[:-3]
    return rel.strip("/")


def hit_list(paths: list[Path]) -> str:
    if not paths:
        return "<p>none.</p>"
    items = []
    for p in sorted(paths, key=lambda x: x.as_posix().lower()):
        rel = wiki_hit_rel(p)
        label = wiki_hit_label(p)
        shown = rel or (active_host() or p.name)
        items.append(
            f'<li><a href="{html.escape(page_href(rel), True)}">{html.escape(label)}</a>'
            f'<span class="hit-path">{html.escape(shown)}</span></li>'
        )
    return "<ul class='dir hits'>" + "".join(items) + "</ul>"


def notes_with_tag(slug: str) -> list[Path]:
    needle = tag_slug(slug)
    if not needle:
        return []
    hits: list[Path] = []
    for p in iter_hash_notes():
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        meta, body = parse_fm(text)
        tags = {
            tag_slug(t)
            for k, v in meta.items()
            if k.lower() in ("tags", "tag")
            for t in split_tags(str(v))
        }
        tags.update(tag_slug(m.group(1)) for m in TAG_RE.finditer(body))
        for blob in (
            str(meta.get("line") or ""),
            str(meta.get("title") or ""),
        ):
            tags.update(tag_slug(m.group(1)) for m in TAG_RE.finditer(blob))
        tags.discard("")
        if needle in tags:
            hits.append(p)
    return hits


def _pocket_same(a: str, b: str) -> bool:
    x = pocket_canon(str(a or "").replace("\\", "/").strip()).strip("/")  # OIX_PREFIX
    y = pocket_canon(str(b or "").replace("\\", "/").strip()).strip("/")
    if not x or not y:
        return False
    return x.lower() == y.lower()


def hashes_on_pocket(pocket: str) -> list[str]:
    """#words printed on this note: YAML tags: and body hashes. Not Charlie pins."""
    if not pocket:
        return []
    with using_pocket(pocket) as host:
        if host is None and str(pocket).strip("/") not in ("", "/"):
            return []
        target = resolve_vault_page(pocket)
        if target is None:
            return []
        if target.is_dir():
            paper = target / PAPER_NAME
            note = target / START_NAME if is_lobby() else None
            if paper.is_file():
                target = paper
            elif note is not None and note.is_file():
                target = note
            else:
                return []
        if not target.is_file() or target.suffix.lower() != ".md":
            return []
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        meta, body = parse_fm(text)
        out: list[str] = []
        seen: set[str] = set()
        for k, v in meta.items():
            if k.lower() not in ("tags", "tag"):
                continue
            for t in split_tags(str(v)):
                s = tag_slug(t)
                if s and s not in seen:
                    seen.add(s)
                    out.append(s)
        for m in TAG_RE.finditer(body):
            s = tag_slug(m.group(1))
            if s and s not in seen:
                seen.add(s)
                out.append(s)
        for blob in (
            str(meta.get("line") or ""),
            str(meta.get("title") or ""),
        ):
            for m in TAG_RE.finditer(blob):
                s = tag_slug(m.group(1))
                if s and s not in seen:
                    seen.add(s)
                    out.append(s)
        return out


def hashes_for_word(slug: str) -> list[dict]:
    """Body #hashes and YAML tags: across every host, same word as Charlie lookup."""
    needle = tag_slug(slug)
    if not needle:
        return []
    hits: list[dict] = []
    seen: set[str] = set()
    hosts = [lobby_host()] + list(discover_hosts().values())
    for host in hosts:
        with using_host(host):
            for p in notes_with_tag(needle):
                pocket = pocket_key(p)
                if not pocket or pocket in seen:
                    continue
                seen.add(pocket)
                meta = read_md_meta(p)
                rel = p.relative_to(active_vault()).as_posix()
                code = note_chip_code(meta, rel, p)
                kind = str(meta.get("kind") or "").strip().lower()
                # a word page on go.lookup.tags is not a hash of itself
                if str(getattr(host, "name", "") or "").strip().lower() == TAGS_HOST_SLUG:
                    own = tag_slug(str(meta.get("tag") or "")) or (
                        tag_slug(p.stem) if kind == "tag" else ""
                    )
                    if own == needle:
                        continue
                on_codes = is_codes_host(host)
                if code and (on_codes or kind in ("code", "chip", "chipcode")):
                    title = code
                    href = chip_code_href(code)
                else:
                    title = pocket_title(pocket) or p.stem
                    href = (
                        href_from_pocket(pocket)
                        if host.name
                        else page_href(rel)
                    )
                hits.append(
                    {
                        "pocket": pocket,
                        "title": title,
                        "href": href,
                        "crate": file_crate(p),
                        "kind": (
                            "code"
                            if code and (on_codes or kind in ("code", "chip", "chipcode"))
                            else "hash"
                        ),
                    }
                )
    return hits


def _mint_code_node(path: Path, code: str, title: str) -> None:
    minted = False
    if not path.exists():
        crate = mint_crate_id()
        body = (
            "---\n"
            "crate: " + crate + "\n"
            "title: " + yaml_scalar(title) + "\n"
            "kind: code\n"
            "code: " + code + "\n"
            # ENV-STAMP-FIX 20261009: was environment: codes (coat from host shell / kind fallback)
            "---\n\n"
            "# {{code}}\n"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        write_note(path, body)
        minted = True
    _codes_tps_created(path, code, minted=minted)


def ensure_code_chain(raw: str) -> Path | None:
    """Mint go.codes as GROUP / NUMBER / trunk / branch, leaf as a .md.

    Open trunk (* / T* / bare BAG.B###): mint only the bag hall; if a real trunk
    already holds the rest, mint/fill that concrete chain instead. Never create
    a * / T* folder, and never mint B### directly under the bag.
    """
    cbp = cb_parse(raw)  # CODEBAY: EV and hand banks are boxes on lookup.codebay
    if cbp is None:
        return None
    if not cbp["glass"]:
        return cb_mint_chain(cbp)
    parsed = chip_code_parse(cbp["code"])
    if parsed is None:
        return None
    if parsed.get("trunk_open"):
        filled = chip_code_fill_wild(parsed["code"])
        filled_p = chip_code_parse(filled)
        if filled_p is not None and not filled_p.get("trunk_open"):
            return ensure_code_chain(filled)
        bag_code = parsed["group"] + "-" + parsed["number"]
        return ensure_code_chain(bag_code)
    root = codes_host_root()
    if root is None or not root.is_dir():
        return None
    bins = parsed["bins"]
    with LBR_LOCK:
        cur = root
        dest: Path | None = None
        for i, seg in enumerate(bins):
            if chip_code_is_trunk_wild(seg):
                break
            node = chip_code_at_bins(bins[: i + 1])
            last = i == len(bins) - 1
            as_file = last and chip_code_is_line(seg) and len(parsed["segs"]) > 0
            if i == 0:
                title = parsed["group"]
            else:
                title = node  # CABINET_CITES: full code at every depth (OT-001.T01)
            if as_file:
                dest = cur / (seg + ".md")
                reserved = {n.lower() for n in RESERVED_NOTES}
                if dest.name.lower() in reserved:
                    return None
                _mint_code_node(dest, node, title)
            else:
                cur = cur / seg
                dest = cur / PAPER_NAME
                _mint_code_node(dest, node, title)
        return dest


def compost_yard_path() -> Path:
    return Path(os.environ.get("GLASS_COMPOST_YARD_DB") or str(COMPOST_YARD_DEFAULT))


def compost_bench_path() -> Path:
    return Path(os.environ.get("GLASS_COMPOST_BENCH_DB") or str(COMPOST_BENCH_DEFAULT))


def _compost_ro(path: Path) -> sqlite3.Connection | None:
    """Read-only handle. Chip cites are compost stamps; crate tags live in yard."""
    if not path.is_file():
        return None
    key = str(path.resolve())
    with _COMPOST_LOCK:
        con = _COMPOST_CONS.get(key)
        if con is None:
            con = sqlite3.connect(
                f"file:{path.as_posix()}?mode=ro",
                uri=True,
                check_same_thread=False,
            )
            con.row_factory = sqlite3.Row
            _COMPOST_CONS[key] = con
        return con


def _json_slugs(raw, *, skip_energy: bool = True) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        vals = list(raw)
    else:
        s = str(raw).strip()
        if not s or s in ("[]", "null"):
            return []
        try:
            vals = json.loads(s)
        except Exception:
            return []
        if not isinstance(vals, list):
            return []
    out: list[str] = []
    seen: set[str] = set()
    for v in vals:
        word = tag_slug(str(v or ""))
        if not word:
            continue
        if skip_energy and word.startswith("energy-"):
            continue
        if word in seen:
            continue
        seen.add(word)
        out.append(word)
    return out


def _compost_zip(code: str) -> dict | None:
    parsed = chip_code_parse(code)
    if parsed is None:
        return None
    try:
        serial = int(parsed["number"])
    except ValueError:
        return None
    trunk = branch = leaf = None
    for seg in parsed["segs"]:
        m = re.fullmatch(r"T(\d+)", seg, re.I)
        if m:
            trunk = int(m.group(1))
            continue
        m = re.fullmatch(r"B(\d+)", seg, re.I)
        if m:
            branch = int(m.group(1))
            continue
        m = re.fullmatch(r"L(\d+)", seg, re.I)
        if m:
            leaf = int(m.group(1))
    return {
        "group": parsed["group"],
        "serial": serial,
        "log": f"{parsed['group']}-{serial:03d}",
        "trunk": trunk,
        "branch": branch,
        "leaf": leaf,
        "code": parsed["code"],
    }


def _compost_unix(raw) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        t = float(raw)
    except (TypeError, ValueError):
        return None
    if t > 1e12:
        t = t / 1000.0
    at = int(t)
    return at if at > 0 else None


def _msg_create_unix(y: sqlite3.Connection, face_id: str, seq: int) -> int | None:
    try:
        row = y.execute(
            "SELECT create_time FROM messages WHERE face_id=? AND seq=?",
            (face_id, seq),
        ).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    return _compost_unix(row["create_time"])


def _local_day(at: int | None) -> str:
    d = _local_stamp(at)
    if d is None:
        return ""
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"


def _compost_span_label(
    y: sqlite3.Connection | None,
    face,
    face_id: str,
    start_seq: int | None = None,
    end_seq: int | None = None,
) -> str:
    """First-to-last sitting on this ZIP. Local clock, same as TPS."""
    first = last = None
    if y is not None:
        try:
            if start_seq is None:
                row = y.execute(
                    """
                    SELECT MIN(create_time) a, MAX(create_time) b
                    FROM messages WHERE face_id=?
                    """,
                    (face_id,),
                ).fetchone()
            else:
                en = end_seq if end_seq is not None else start_seq
                row = y.execute(
                    """
                    SELECT MIN(create_time) a, MAX(create_time) b
                    FROM messages WHERE face_id=? AND seq BETWEEN ? AND ?
                    """,
                    (face_id, start_seq, en),
                ).fetchone()
        except sqlite3.Error:
            row = None
        if row is not None:
            try:
                lo = row["a"]
                hi = row["b"]
            except (KeyError, IndexError, TypeError):
                lo = row[0] if len(row) else None
                hi = row[1] if len(row) > 1 else None
            first = _compost_unix(lo)
            last = _compost_unix(hi)
    a = _local_day(first)
    b = _local_day(last)
    sa = _local_stamp(first)
    sb = _local_stamp(last)
    ca = tps_clock(sa) if sa is not None else ""
    cb = tps_clock(sb) if sb is not None else ""
    if a and b and a != b:
        left = (a + " " + ca).strip()
        right = (b + " " + cb).strip()
        return left + " - " + right
    day = a or b
    if day and ca and cb and ca != cb:
        return day + " · " + ca + " - " + cb
    if day and (ca or cb):
        return day + " · " + (ca or cb)
    if day:
        return day
    if face is not None:
        try:
            day = str(face["create_date_utc"] or "").strip()
        except (KeyError, IndexError):
            day = ""
        if day:
            return day[:10]
        try:
            return _local_day(_compost_unix(face["create_time"]))
        except (KeyError, IndexError):
            return ""
    return ""


def _compost_when_unix(code: str) -> int | None:
    """Yard create_time for this ZIP: the message, or the first beat of the trunk/log."""
    z = _compost_zip(code)
    if z is None:
        return None
    y = _compost_ro(compost_yard_path())
    if y is None:
        return None
    try:
        face = _compost_face(y, z["group"], z["serial"])
    except sqlite3.Error:
        return None
    if face is None:
        return None
    face_id = str(face["face_id"])
    seq = z["branch"]
    if seq is not None:
        return _msg_create_unix(y, face_id, seq)
    if z["trunk"] is not None:
        b = _compost_ro(compost_bench_path())
        max_seq = int(face["msg_count"] or 0) - 1
        if max_seq < 0:
            max_seq = 0
        trunks = _bench_trunks(b, face_id, max_seq) if b is not None else []
        start = 0
        for t in trunks:
            if t.get("trunk_n") == z["trunk"]:
                start = int(t.get("start_seq") or 0)
                break
        return _msg_create_unix(y, face_id, start)
    at = _msg_create_unix(y, face_id, 0)
    if at:
        return at
    try:
        row = y.execute(
            "SELECT create_time FROM faces WHERE face_id=?",
            (face_id,),
        ).fetchone()
    except sqlite3.Error:
        row = None
    if row is None:
        return None
    keys = row.keys() if hasattr(row, "keys") else []
    if "create_time" not in keys:
        return None
    return _compost_unix(row["create_time"])


def _compost_message_text(code: str) -> str:
    """Yard message body at B, or the bench leaf slice at L. Empty above branch."""
    z = _compost_zip(code)
    if z is None or z.get("branch") is None:
        return ""
    y = _compost_ro(compost_yard_path())
    if y is None:
        return ""
    try:
        face = _compost_face(y, z["group"], z["serial"])
    except sqlite3.Error:
        return ""
    if face is None:
        return ""
    face_id = str(face["face_id"])
    seq = int(z["branch"])
    try:
        row = y.execute(
            "SELECT text FROM messages WHERE face_id=? AND seq=?",
            (face_id, seq),
        ).fetchone()
    except sqlite3.Error:
        return ""
    if row is None:
        return ""
    text = str(row["text"] or "")
    leaf_n = z.get("leaf")
    if leaf_n is not None:
        b = _compost_ro(compost_bench_path())
        lf = None
        if b is not None:
            try:
                lf = b.execute(
                    """
                    SELECT start_off, end_off FROM msg_leaves
                    WHERE face_id=? AND seq=? AND leaf_n=?
                    """,
                    (face_id, seq, int(leaf_n)),
                ).fetchone()
            except sqlite3.Error:
                lf = None
        if lf is not None:
            try:
                a = int(lf["start_off"] or 0)
                c = int(lf["end_off"] or 0)
            except (TypeError, ValueError):
                a = c = 0
            if c > a:
                text = text[a:c]
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def settle_compost_message(html: str) -> str:
    """Drop the cited log printout below the bureau card, before look-through."""
    if not html:
        return html
    m = COMPOST_MSG_CHUNK.search(html)
    if not m:
        return html
    extra = m.group(0)
    html = html[: m.start()] + html[m.end() :]
    look = re.search(r'<div class="look-wrap"', html)
    if look:
        return html[: look.start()] + extra + html[look.start() :]
    return html + extra


def wear_compost_message(inner: str, meta: dict | None, rel: str = "") -> str:
    extra = compost_message_html(meta, rel)
    if not extra:
        return inner
    m = re.search(r"(?i)</h1>", inner or "")
    if m:
        return inner[: m.end()] + extra + inner[m.end() :]
    return extra + (inner or "")


def _bench_trunks(b: sqlite3.Connection, face_id: str, max_seq: int) -> list[dict]:
    try:
        cuts = list(
            b.execute(
                """
                SELECT start_seq, title, note, tags_json
                FROM hand_cuts WHERE face_id=? ORDER BY start_seq ASC
                """,
                (face_id,),
            )
        )
    except sqlite3.Error:
        return []
    starts = [int(c["start_seq"]) for c in cuts]
    if not starts or starts[0] != 0:
        starts = [0] + [s for s in starts if s != 0]
    meta = {int(c["start_seq"]): c for c in cuts}
    out: list[dict] = []
    for i, st in enumerate(starts):
        en = (starts[i + 1] - 1) if i + 1 < len(starts) else max_seq
        if en < st:
            en = st
        m = meta.get(st)
        out.append(
            {
                "trunk_n": i + 1,
                "start_seq": st,
                "end_seq": en,
                "title": str((m["title"] if m else "") or "").strip(),
                "note": str((m["note"] if m else "") or "").strip(),
                "tags": _json_slugs(m["tags_json"] if m else None),
            }
        )
    return out


def _bench_scenes(b: sqlite3.Connection | None, face_id: str) -> list[dict]:
    """Accepted Agent Eyes trunks. Proposed stays in compost until ori'el accepts."""
    if b is None:
        return []
    try:
        rows = list(
            b.execute(
                """
                SELECT start_seq, end_seq, title, shot, intensity, shift_note, status
                FROM scene_scenes WHERE face_id=? ORDER BY start_seq ASC
                """,
                (face_id,),
            )
        )
    except sqlite3.Error:
        return []
    out: list[dict] = []
    for r in rows:
        if str(r["status"] or "proposed").strip().lower() != "accepted":
            continue
        try:
            start = int(r["start_seq"] or 0)
            end = int(r["end_seq"] or start)
        except (TypeError, ValueError):
            continue
        out.append(
            {
                "start_seq": start,
                "end_seq": end if end >= start else start,
                "title": str(r["title"] or "").strip(),
                "shot": str(r["shot"] or "").strip(),
                "intensity": str(r["intensity"] or "").strip(),
                "shift": str(r["shift_note"] or "").strip(),
            }
        )
    return out


def _bench_log_shot(b: sqlite3.Connection | None, face_id: str) -> dict | None:
    if b is None:
        return None
    try:
        row = b.execute(
            """
            SELECT shot, intensity, status FROM scene_logs WHERE face_id=?
            """,
            (face_id,),
        ).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    if str(row["status"] or "proposed").strip().lower() != "accepted":
        return None
    shot = str(row["shot"] or "").strip()
    if not shot:
        return None
    return {
        "shot": shot,
        "intensity": str(row["intensity"] or "").strip(),
    }


def _log_display_title(
    b: sqlite3.Connection | None, face, face_id: str, fallback: str
) -> str:
    """Prefer the name ori'el typed (working_title) over the glass ingest title."""
    work = ""
    if b is not None:
        try:
            row = b.execute(
                "SELECT working_title FROM log_marks WHERE face_id=?",
                (face_id,),
            ).fetchone()
        except sqlite3.Error:
            row = None
        if row is not None:
            work = str(row["working_title"] or "").strip()
    if not work:
        try:
            if face is not None and hasattr(face, "keys") and "working_title" in face.keys():
                work = str(face["working_title"] or "").strip()
        except (KeyError, IndexError):
            work = ""
    orig = ""
    try:
        if face is not None:
            orig = str(face["title"] or "").strip()
    except (KeyError, IndexError):
        orig = ""
    return work or orig or (fallback or "")


def _scene_at(scenes: list[dict], start_seq: int) -> dict | None:
    for sc in scenes:
        if sc["start_seq"] == start_seq:
            return sc
    for sc in scenes:
        if sc["start_seq"] <= start_seq <= sc["end_seq"]:
            return sc
    return None


def _hand_secondary(trunk: dict | None, scene: dict | None) -> str:
    if not trunk:
        return ""
    head = str(trunk.get("title") or "").strip()
    note = str(trunk.get("note") or "").strip()
    scene_title = str((scene or {}).get("title") or "").strip().lower()
    if head and scene_title and head.lower() == scene_title:
        head = ""
    bits = [p for p in (head, note) if p]
    return " — ".join(bits)


def compost_look_block(rel: str, meta: dict | None) -> str:
    """Headlines, cuts, and tags from compost/yard on this ZIP. Does not mint pages."""
    meta = meta or {}
    kind = str(meta.get("kind") or "").strip().lower()
    code = cb_page_code(rel, meta)  # CODEBAY
    if not code:
        if on_codes_host():
            return (
                '<div class="compostlook taglook-empty">'
                "open a cite to see compost work at that chip</div>"
            )
        return ""
    cbp = cb_parse(code)
    if cbp is not None and not cbp["glass"]:
        return cb_hand_lead(rel, code)  # hand bank: lead from its child boxes, never compost
    if kind and kind not in ("code", "chip", "chipcode"):
        if not on_codes_host():
            return ""
        group_only = chip_code_group(code) == code or chip_code_parse(code) is None
        if group_only and kind == "bay":
            return (
                '<div class="compostlook taglook-empty">'
                "open a log chip to pull compost headlines</div>"
            )
    z = _compost_zip(code)
    if z is None:
        return (
            '<div class="compostlook taglook-empty">'
            "not a glass ZIP</div>"
        )
    y = _compost_ro(compost_yard_path())
    b = _compost_ro(compost_bench_path())
    if y is None and b is None:
        return cb_hand_lead(rel, code)  # CODEBAY_PLAIN: no glass on OIX -> list the boxes inside
    face = None
    if y is not None:
        try:
            face = _compost_face(y, z["group"], z["serial"])
        except sqlite3.Error:
            face = None
    if face is None:
        return (
            '<div class="compostlook taglook-empty">'
            "no yard face for "
            + html.escape(z["log"])
            + "</div>"
        )
    face_id = str(face["face_id"])
    max_seq = int(face["msg_count"] or 0) - 1
    if max_seq < 0:
        max_seq = 0
    trunks = _bench_trunks(b, face_id, max_seq) if b is not None else []
    scenes = _bench_scenes(b, face_id)
    log_shot = _bench_log_shot(b, face_id)
    seq = z["branch"]
    leaf_n = z["leaf"]
    trunk = None
    if seq is not None and trunks:
        for t in trunks:
            if t["start_seq"] <= seq <= t["end_seq"]:
                trunk = t
                break
    if trunk is None and z["trunk"] is not None and trunks:
        for t in trunks:
            if t["trunk_n"] == z["trunk"]:
                trunk = t
                break

    yard_tags: list[str] = []
    bench_tags: list[str] = []
    face_refs: list[str] = []
    face_energy: list[str] = []
    title = ""
    note = ""
    shot = ""
    shift = ""
    intensity = ""
    hand = ""
    kicker = ""
    kids: list[dict] = []

    if leaf_n is not None and seq is not None:
        kicker = "leaf"
        if b is not None:
            try:
                lf = b.execute(
                    """
                    SELECT title, note, tags_json FROM msg_leaves
                    WHERE face_id=? AND seq=? AND leaf_n=?
                    """,
                    (face_id, seq, leaf_n),
                ).fetchone()
            except sqlite3.Error:
                lf = None
            if lf:
                title = str(lf["title"] or "").strip()
                note = str(lf["note"] or "").strip()
                bench_tags = _json_slugs(lf["tags_json"])
        if y is not None:
            try:
                yl = y.execute(
                    """
                    SELECT tags_json FROM leaves
                    WHERE face_id=? AND ix=? AND parent_chip=?
                    """,
                    (face_id, leaf_n, f"{face_id}.{seq}"),
                ).fetchone()
            except sqlite3.Error:
                yl = None
            if yl:
                yard_tags = _json_slugs(yl["tags_json"])
    elif seq is not None:
        kicker = "branch"
        if trunk:
            title = trunk.get("title") or ""
            note = trunk.get("note") or ""
            bench_tags = list(trunk.get("tags") or [])
        if b is not None:
            try:
                mt = b.execute(
                    "SELECT tags_json FROM msg_tags WHERE face_id=? AND seq=?",
                    (face_id, seq),
                ).fetchone()
            except sqlite3.Error:
                mt = None
            if mt:
                for t in _json_slugs(mt["tags_json"]):
                    if t not in bench_tags:
                        bench_tags.append(t)
        if y is not None:
            try:
                ym = y.execute(
                    "SELECT tags_json FROM messages WHERE face_id=? AND seq=?",
                    (face_id, seq),
                ).fetchone()
            except sqlite3.Error:
                ym = None
            if ym:
                yard_tags = _json_slugs(ym["tags_json"])
    elif trunk is not None:
        kicker = "trunk"
        title = trunk.get("title") or ""
        note = trunk.get("note") or ""
        bench_tags = list(trunk.get("tags") or [])
        scene = _scene_at(scenes, trunk["start_seq"])
        if scene:
            title = scene.get("title") or title
            shot = scene.get("shot") or ""
            shift = scene.get("shift") or ""
            intensity = scene.get("intensity") or ""
            hand = _hand_secondary(trunk, scene)
            note = ""
        if y is not None:
            try:
                for row in y.execute(
                    """
                    SELECT seq, tags_json FROM messages
                    WHERE face_id=? AND seq BETWEEN ? AND ?
                    ORDER BY seq
                    """,
                    (face_id, trunk["start_seq"], trunk["end_seq"]),
                ):
                    for t in _json_slugs(row["tags_json"]):
                        if t not in yard_tags:
                            yard_tags.append(t)
            except sqlite3.Error:
                pass
    else:
        kicker = "log"
        title = _log_display_title(b, face, face_id, str(z["log"]))
        if log_shot:
            shot = log_shot.get("shot") or ""
            intensity = log_shot.get("intensity") or ""
        face_refs = _json_slugs(face["tags_json"], skip_energy=False)
        energy = None
        if hasattr(face, "keys") and "energy_json" in face.keys():
            energy = face["energy_json"]
        for t in _json_slugs(energy, skip_energy=False):
            if t not in face_energy:
                face_energy.append(t)
        if scenes:
            for i, sc in enumerate(scenes):
                tn = i + 1
                cut = None
                for t in trunks:
                    if t["start_seq"] == sc["start_seq"]:
                        cut = t
                        break
                kids.append(
                    {
                        "lab": f"T{tn:02d} · " + (sc.get("title") or f"T{tn:02d}"),
                        "href": chip_code_href(f"{z['log']}.T{tn:02d}"),
                        "shot": sc.get("shot") or "",
                        "intensity": sc.get("intensity") or "",
                        "hand": _hand_secondary(cut, sc),
                    }
                )
                if cut:
                    for tag in cut.get("tags") or []:
                        if tag not in bench_tags:
                            bench_tags.append(tag)
        else:
            for t in trunks:
                head = t.get("title") or f"T{t['trunk_n']:02d}"
                kids.append(
                    {
                        "lab": f"T{t['trunk_n']:02d} · " + head,
                        "href": chip_code_href(f"{z['log']}.T{t['trunk_n']:02d}"),
                        "note": t.get("note") or "",
                    }
                )
                for tag in t.get("tags") or []:
                    if tag not in bench_tags:
                        bench_tags.append(tag)

    when = ""
    if kicker in ("leaf", "branch") and seq is not None:
        when = _compost_span_label(y, face, face_id, seq, seq)
    elif kicker == "trunk" and trunk is not None:
        when = _compost_span_label(
            y, face, face_id, trunk["start_seq"], trunk["end_seq"]
        )
    elif kicker == "log":
        when = _compost_span_label(y, face, face_id)

    yard_only = [t for t in yard_tags if t not in bench_tags]
    stamp_tags = list(bench_tags)
    if kicker != "log":
        for t in yard_tags:
            if t not in stamp_tags:
                stamp_tags.append(t)
    _stamp_code_hashes(rel, stamp_tags)
    paper = _codes_note_from_rel(rel)
    if paper is not None:
        _codes_tps_created(paper, z["code"], minted=False)
        chip_ids: list[str] = []
        if kicker in ("leaf", "branch") and seq is not None:
            chip_ids = _compost_chip_ids(y, face_id, seq, seq)
        elif kicker == "trunk" and trunk is not None:
            chip_ids = _compost_chip_ids(
                y, face_id, trunk["start_seq"], trunk["end_seq"]
            )
        _codes_into_cabinets(
            paper,
            z["code"],
            refs=face_refs if kicker == "log" else [],
            energy=face_energy if kicker == "log" else [],
            title=title,
            chip_ids=chip_ids,
        )
    has = bool(title or note or shot or shift or when or bench_tags or yard_tags or kids)
    if not has:
        return (
            '<div class="compostlook taglook-empty">'
            "no compost headlines or tags at "
            + html.escape(z["code"])
            + " yet</div>"
        )
    bits = [
        '<div class="compostlook"><p class="compostlook-head">',
        html.escape(kicker),
        " · ^",
        html.escape(z["code"]),
        "</p>",
    ]
    if when:
        bits.append('<p class="compost-when">' + html.escape(when) + "</p>")
    if intensity:
        bits.append(
            '<p class="compost-intensity">' + html.escape(intensity) + "</p>"
        )
    if title:
        bits.append('<p class="compost-title">' + html.escape(title) + "</p>")
    if shot:
        bits.append('<p class="compost-shot">' + html.escape(shot) + "</p>")
    if shift:
        bits.append('<p class="compost-shift">' + html.escape(shift) + "</p>")
    if note:
        bits.append('<p class="compost-note">' + html.escape(note) + "</p>")
    if hand:
        bits.append('<p class="compost-hand">' + html.escape(hand) + "</p>")
    bits.append(_compost_tag_row(bench_tags, "compost-tags"))
    if kicker != "log" and yard_only:
        bits.append(_compost_tag_row(yard_only, "compost-tags yard"))
    if kids:
        bits.append('<ul class="compost-kids">')
        for kid in kids[:24]:
            if not isinstance(kid, dict):
                continue
            bits.append("<li>")
            lab = str(kid.get("lab") or "").strip()
            href = str(kid.get("href") or "").strip()
            if lab:
                if href:
                    bits.append(
                        '<a class="kid-lab" href="'
                        + html.escape(href, True)
                        + '">'
                        + html.escape(lab)
                        + "</a>"
                    )
                else:
                    bits.append('<span class="kid-lab">' + html.escape(lab) + "</span>")
            kid_int = str(kid.get("intensity") or "").strip()
            if kid_int:
                bits.append(
                    '<span class="kid-intensity">' + html.escape(kid_int) + "</span>"
                )
            kid_shot = str(kid.get("shot") or "").strip()
            if kid_shot:
                bits.append(
                    '<span class="kid-shot">' + html.escape(kid_shot) + "</span>"
                )
            kid_note = str(kid.get("note") or "").strip()
            if kid_note:
                bits.append(
                    '<span class="kid-note">' + html.escape(kid_note) + "</span>"
                )
            kid_hand = str(kid.get("hand") or "").strip()
            if kid_hand:
                bits.append(
                    '<span class="kid-hand">' + html.escape(kid_hand) + "</span>"
                )
            bits.append("</li>")
        bits.append("</ul>")
    bits.append("</div>")
    return "".join(bits)


def iter_mtime_notes() -> list[Path]:
    """Notes and canvases across the lobby and every host, newest mtime first."""
    out: list[Path] = []
    seen: set[str] = set()
    hosts = [lobby_host()] + list(discover_hosts().values())
    for host in hosts:
        if host is None or not host.root.is_dir():
            continue
        root = host.root
        lobby = not str(getattr(host, "name", "") or "").strip()
        walk = root.iterdir() if lobby else root.rglob("*")
        for p in walk:
            if not p.is_file() or p.suffix.lower() not in {".md", ".canvas", ".chip"}:
                continue
            if p.name.lower() == RECENT_NAME:
                continue
            try:
                parts = p.relative_to(root).parts
            except ValueError:
                continue
            if any(part in SKIP or stash_name(part) for part in parts):
                continue
            seen_key = ""
            try:
                seen_key = str(p.resolve())
            except OSError:
                seen_key = str(p)
            if seen_key in seen:
                continue
            seen.add(seen_key)
            out.append(p)
    return out


def expand_injectors(body: str, folder: Path, crumb_rel: str | None) -> tuple[str, bool]:
    hit = False

    def repl(m: re.Match[str]) -> str:
        nonlocal hit
        hit = True
        land = (m.group(1) or "here").strip()
        fields = parse_injector_fields(m.group(2) or "")
        return injector_form_html(land, fields, folder, crumb_rel)

    return INJECTOR_RE.sub(repl, body), hit


def fm_inline(s: str) -> str:
    held: list[str] = []

    def hold(bit: str) -> str:
        held.append(bit)
        return f"\x00@{len(held) - 1}@\x00"

    s = re.sub(
        r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
        lambda m: hold(
            f'<a class="wiki" href="{html.escape(wiki_href(m.group(1)), True)}">'
            f"{html.escape(m.group(2) or m.group(1))}</a>"
        ),
        s,
    )
    s = TAG_RE.sub(lambda m: hold(tag_chip(m.group(1))), s)
    s = CITE_CRATE_RE.sub(lambda m: hold(crate_cite_chip(m.group(1))), s)
    s = CB_CITE_RE.sub(lambda m: hold(cb_cite_chip(m.group(1))), s)  # CODEBAY: EN/EV/OT/MAL/bare codes
    s = html.escape(s)
    return re.sub(r"\x00@(\d+)@\x00", lambda m: held[int(m.group(1))], s)


def fm_row(k: str, v: str) -> str:
    if k.lower() in ("tags", "tag"):
        chips = "".join(tag_chip(t) for t in split_tags(str(v)))
        dd = chips or html.escape(str(v))
    else:
        dd = fm_inline(str(v))
    return f"<div><dt>{html.escape(k)}</dt><dd>{dd}</dd></div>"


def is_vault_root(folder: Path) -> bool:
    try:
        return folder.resolve() == active_vault().resolve()
    except OSError:
        return False


def folder_images(folder: Path) -> list[Path]:
    """Image files in this folder only. Same hide rules as notes. No recurse."""
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        if p.name in SKIP or stash_name(p.name):
            continue
        if p.suffix.lower() in IMAGE_EXT:
            out.append(p)
    return out


def slides_block(folder: Path) -> str:
    pics = folder_images(folder)
    if not pics:
        return "<p>no pictures here.</p>"

    def src_for(p: Path) -> str:
        return img_href(p.relative_to(active_vault()).as_posix())

    n = len(pics)
    first = pics[0]
    first_src = src_for(first)
    first_name = first.name
    rail = []
    for i, p in enumerate(pics):
        src = src_for(p)
        on = " on" if i == 0 else ""
        rail.append(
            f'<li><button type="button" class="slides-thumb{on}" data-i="{i}" '
            f'data-src="{html.escape(src, True)}" data-name="{html.escape(p.name, True)}">'
            f'<img src="{html.escape(src, True)}" alt="" loading="lazy"></button></li>'
        )
    nav = ""
    if n > 1:
        nav = (
            '<p class="slides-nav">'
            '<button type="button" class="slides-prev">prev</button>'
            '<button type="button" class="slides-next">next</button>'
            "</p>"
        )
    rail_html = (
        f'<ol class="slides-rail{" one" if n < 2 else ""}">{"".join(rail)}</ol>'
    )
    return (
        f'<div class="slides" data-slides tabindex="0">'
        f'<figure class="slides-frame">'
        f'<img class="pic slides-pic" src="{html.escape(first_src, True)}" '
        f'alt="{html.escape(first_name, True)}">'
        f'<figcaption class="slides-meta">'
        f'<span class="slides-cap">{html.escape(first_name)}</span>'
        f'<span class="slides-n">1 / {n}</span>'
        f"</figcaption></figure>"
        f"{nav}{rail_html}</div>"
    )


def file_list(
    folder: Path,
    kind: str = "files",
    extra: str = "",
    here: str = "",
    tally: dict[str, dict[str, int]] | None = None,
    sort: str = "",  # FILES_DATE_SORT: "" | "date" (mtime newest first)
) -> str:
    items = []
    face_up = extra != "spines"
    here_n = (here or "").replace("\\", "/").strip("/").lower()
    kids = list(visible_kids(folder))
    sort_n = (sort or "").strip().lower()
    if sort_n in ("date", "mtime", "newest", "new"):  # FILES_DATE_SORT
        def _mtime(p: Path) -> float:
            try:
                return p.stat().st_mtime
            except OSError:
                return 0.0
        # Newest first; folders still lead within the same kind filter.
        kids.sort(key=lambda p: (0 if p.is_dir() else 1, -_mtime(p), p.name.lower()))
    for p in kids:
        if kind == "files" and p.is_dir():
            continue
        if kind == "dirs" and not p.is_dir():
            continue
        mark = "/" if p.is_dir() else ""
        classes: list[str] = []
        art = ""
        _rd_pkg = p.parent if p.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(p.parent) else None  # ROSEDOC_WIRE
        try:
            rel = (_rd_pkg or p).relative_to(active_vault()).as_posix()
        except ValueError:
            rel = p.name
        if here_n and rel.replace("\\", "/").strip("/").lower() == here_n:
            classes.append("on")
        if p.is_dir():
            label = p.name
        else:
            meta = read_md_meta(p)
            label = md_list_label(p)
            hue = hue_name(meta)
            if hue:
                classes.append(f"hue-{hue}")
            if p.suffix.lower() == ".chip":
                classes.append("is-chip-guest")
            elif is_html_guest_path(p):
                classes.append("is-html-guest")
            elif is_text_guest_path(p):
                classes.append("is-text-guest")
            if face_up and not is_text_guest_path(p) and not is_html_guest_path(p):
                art = cover_art(meta, label)
                if art:
                    classes.append("has-cover")
                fit = str(meta.get("cover_fit") or meta.get("jacket_fit") or "").strip().lower()
                if fit in ("landscape", "wide", "horizontal"):
                    classes.append("cover-landscape")
        cls_attr = f' class="{html.escape(" ".join(classes), True)}"' if classes else ""
        badge = "" if p.is_dir() else _tag_use_badge(_rd_pkg.name[: -len(_rd.SUFFIX)] if _rd_pkg else p.stem, tally)
        items.append(
            f'<li><a{cls_attr} href="{html.escape(kid_href(p), True)}">'
            f"{art}"
            f'<span class="name">{html.escape(label)}{mark}</span>'
            f"{badge}</a></li>"
        )
    if not items:
        if kind == "files":
            return "<p>no notes here.</p>"
        if kind == "dirs":
            return "<p>no folders here.</p>"
        return "<p>empty.</p>"
    ul = "dir" + (f" {extra}" if extra else "")
    return f"<ul class='{html.escape(ul, True)}'>" + "".join(items) + "</ul>"


def dir_tree_flat(folder: Path, here_n: str) -> str:
    """All notes under this folder as one flat list (no nested halls)."""
    hide = {n.lower() for n in RESERVED_NOTES}
    items: list[str] = []
    if not folder.is_dir():
        return ""
    for p in sorted(folder.rglob("*"), key=lambda x: x.as_posix().lower()):
        if not p.is_file() or p.suffix.lower() not in {".md", ".chip", SKY_EXT}:
            continue
        parts = p.relative_to(folder).parts
        if any(part in SKIP or stash_name(part) for part in parts):
            continue
        if p.name.lower() in hide:
            continue
        classes: list[str] = []
        if _dirtree_on(p, here_n):
            classes.append("on")
        label = md_list_label(p)
        cls_attr = f' class="{html.escape(" ".join(classes), True)}"' if classes else ""
        items.append(
            f'<li><a{cls_attr} href="{html.escape(kid_href(p), True)}">'
            f'<span class="name">{html.escape(label)}</span></a></li>'
        )
    if not items:
        return ""
    return "<ul class='dir dirtree is-flat'>" + "".join(items) + "</ul>"


def dir_tree_list(
    folder: Path, here_n: str, depth: int, max_depth: int, mode: str = "all"
) -> str:
    """Nested {{dir}} from this folder. depth 1 is the first listed generation."""
    mode = (mode or "all").strip().lower()
    if mode not in ("all", "folders", "files", "flat"):
        mode = "all"
    kids = visible_kids(folder)
    if mode == "folders":
        kids = [p for p in kids if p.is_dir()]
    elif mode == "files":
        kids = [p for p in kids if p.is_file()]
    if not kids:
        return ""
    items: list[str] = []
    for p in kids:
        mark = "/" if p.is_dir() else ""
        classes: list[str] = []
        if _dirtree_on(p, here_n):
            classes.append("on")
        if p.is_dir():
            classes.append("is-dir")
            # CB_PATH_TRUTH: codebay folders are chain segments (EN / THE / EDITOR), not box titles
            label = p.name if on_codes_host() else crumb_back_name(p)
        else:
            label = md_list_label(p)
        cls_attr = f' class="{html.escape(" ".join(classes), True)}"' if classes else ""
        head = (
            f'<a{cls_attr} href="{html.escape(kid_href(p), True)}">'
            f'<span class="name">{html.escape(label)}{mark}</span></a>'
        )
        nested = ""
        if mode != "files" and p.is_dir() and depth < max_depth:
            nested = dir_tree_list(p, here_n, depth + 1, max_depth, mode=mode)
        if nested:
            items.append(f"<li>{head}{nested}</li>")
        else:
            items.append(f"<li>{head}</li>")
    if not items:
        return ""
    ul = "dir dirtree" if depth == 1 else "dir"
    if mode == "folders" and depth == 1:
        ul += " is-folders"
    elif mode == "files" and depth == 1:
        ul += " is-files"
    return f"<ul class='{html.escape(ul, True)}'>" + "".join(items) + "</ul>"


def dir_tree(
    folder: Path, here: str = "", depth: int = DIRTREE_DEPTH, mode: str = "all"
) -> str:
    """Notes and subfolders from this page's folder, nested up to `depth` levels.

    mode: all | folders | files | flat
    """
    mode = (mode or "all").strip().lower()
    if mode not in ("all", "folders", "files", "flat"):
        mode = "all"
    if mode == "flat":
        tree = dir_tree_flat(folder, _dirtree_here(here))
        if not tree:
            return "<p>empty.</p>"
        return tree
    try:
        n = int(depth)
    except (TypeError, ValueError):
        n = DIRTREE_DEPTH
    if n < 1:
        n = 1
    if n > 8:
        n = 8
    tree = dir_tree_list(folder, _dirtree_here(here), 1, n, mode=mode)
    if not tree:
        return "<p>empty.</p>"
    return tree


def file_tree_list(folder: Path, here_n: str, depth: int, max_depth: int) -> str:
    """Nested halls from a fixed root. Folders twist open; the open path stays open."""
    kids = visible_kids(folder)
    if not kids:
        return ""
    items: list[str] = []
    for p in kids:
        mark = "/" if p.is_dir() else ""
        classes: list[str] = []
        on = _dirtree_on(p, here_n)
        if on:
            classes.append("on")
        if p.is_dir():
            classes.append("is-dir")
            # CB_PATH_TRUTH: codebay folders are chain segments (EN / THE / EDITOR), not box titles
            label = p.name if on_codes_host() else crumb_back_name(p)
        else:
            label = md_list_label(p)
        cls_attr = f' class="{html.escape(" ".join(classes), True)}"' if classes else ""
        head = (
            f'<a{cls_attr} href="{html.escape(kid_href(p), True)}">'
            f'<span class="name">{html.escape(label)}{mark}</span></a>'
        )
        nested = ""
        if p.is_dir() and depth < max_depth:
            nested = file_tree_list(p, here_n, depth + 1, max_depth)
        li_cls = f' class="{html.escape(" ".join(classes), True)}"' if classes else ""
        if nested:
            opened = " open" if on else ""
            items.append(
                f"<li{li_cls}><details{opened}><summary>{head}</summary>"
                f"{nested}</details></li>"
            )
        else:
            items.append(f"<li{li_cls}>{head}</li>")
    if not items:
        return ""
    ul = "dir tree" if depth == 1 else "dir"
    return f"<ul class='{html.escape(ul, True)}'>" + "".join(items) + "</ul>"


def file_tree(folder: Path, here: str = "", depth: int = TREE_DEPTH) -> str:
    """File tree rooted at this folder (the dress shell when the token is on `_shell.md`)."""
    try:
        n = int(depth)
    except (TypeError, ValueError):
        n = TREE_DEPTH
    if n < 1:
        n = 1
    if n > 12:
        n = 12
    tree = file_tree_list(folder, _dirtree_here(here), 1, n)
    if not tree:
        return "<p>empty.</p>"
    return tree


def tray_accent_style(mouth: str) -> str:
    bar, text = TRAY_ACCENT.get(mouth, ("#8a6a3a", "#e8c98a"))
    return f"--q-accent:{bar};--q-accent-text:{text}"


def tray_rail_rows(folder: Path) -> list[tuple[str, str, str, Path, dict]]:
    """Filed cards in a tray, sorted class -> title -> file (rail + flip order)."""
    rows: list[tuple[str, str, str, Path, dict]] = []
    for p in visible_kids(folder):
        if not p.is_file() or p.suffix.lower() != ".md":
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        meta, _body = parse_fm(text)
        if not is_card_note(meta):
            continue
        klass = str(meta.get("class") or "").strip()
        title = str(meta.get("title") or p.stem).strip() or p.stem
        rows.append((klass.lower(), title.lower(), p.name.lower(), p, meta))
    rows.sort(key=lambda r: (r[0] == "", r[0], r[1], r[2]))
    return rows


def paint_tray_boxes() -> str:
    """go.trays front: every tray as a wood box - name, count, newest card peek."""
    boxes: list[str] = []
    for mouth in TRAY_MOUTHS:
        folder = TRAYS_HOST / mouth
        if not folder.is_dir():
            continue
        rows = tray_rail_rows(folder)
        classes = sorted({r[0] for r in rows if r[0]})

        def _at(row: tuple) -> int:
            raw = str((row[4] or {}).get("tps") or "").strip()
            try:
                return int(float(raw))
            except ValueError:
                try:
                    return int(row[3].stat().st_mtime)
                except OSError:
                    return 0

        newest = sorted(rows, key=lambda r: (-_at(r), r[1]))[:4]
        peeks: list[str] = []
        for _k, _t, _n, p, meta in newest:
            klass = str(meta.get("class") or "").strip()
            title = str(meta.get("title") or p.stem).strip() or p.stem
            strip = css_hex(card_strip_color(meta))
            style = f' style="--card-strip:{strip}"' if strip else ""
            peeks.append(
                f'<a class="tray-peek" href="{html.escape(_tray_card_href(p), True)}"{style}>'
                f'<span class="tray-peek-class">{html.escape(klass or "card")}</span>'
                f'<span class="tray-peek-title">{html.escape(title)}</span>'
                "</a>"
            )
        if not peeks:
            peeks.append('<span class="tray-peek is-empty">empty tray</span>')
        deck = tray_shell_line(folder)
        if not deck:
            deck = str(read_md_meta(folder / INDEX_NAME).get("deck") or "").strip()
        href = html.escape(f"/?h=trays&p={mouth}", True)
        n = len(rows)
        count = f"{n} card" + ("" if n == 1 else "s")
        kinds = f"{len(classes)} class" + ("" if len(classes) == 1 else "es")
        boxes.append(
            f'<article class="tray-box" data-mouth="{html.escape(mouth, True)}" style="{tray_accent_style(mouth)}">'
            f'<a class="tray-box-plate" href="{href}">'
            f'<span class="tray-box-name">{html.escape(mouth)}</span>'
            f'<span class="tray-box-count">{html.escape(count)}</span>'
            "</a>"
            + (f'<p class="tray-box-deck">{html.escape(deck)}</p>' if deck else "")
            + f'<div class="tray-box-well">{"".join(peeks)}</div>'
            f'<a class="tray-box-foot" href="{href}">'
            f'<span class="tray-box-kinds">{html.escape(kinds)}</span>'
            '<span class="tray-box-open">open tray &rarr;</span>'
            "</a>"
            "</article>"
        )
    if not boxes:
        return ""
    return '<div class="tray-boxes">' + "".join(boxes) + "</div>"


def _tray_class_id(label: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (label or "").lower()).strip("-") or "loose"
    slug = "tray-class-" + base
    n = 2
    while slug in used:
        slug = f"tray-class-{base}-{n}"
        n += 1
    used.add(slug)
    return slug


def paint_tray_wall(folder: Path) -> str:
    """Tray page: the sorted wall of faces, grouped by class, with jump chips."""
    mouth = tray_folder_mouth(folder)
    hide = {n.lower() for n in RESERVED_NOTES}
    rows: list[tuple[str, str, str, dict, str]] = []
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
        if is_blotter_note(meta):
            return ""  # hunt slips: let face_list lay the tray out the old way
        painted = paint_face(p, meta, body)
        if not painted:
            continue
        deck = face_deck_key(meta)
        title = str(meta.get("title") or p.stem).strip() or p.stem
        if p.suffix.lower() == ".chip":
            title = str(chip_peek(p).get("name") or "").strip() or title
        rows.append((deck.lower(), title.lower(), p.name.lower(), meta, painted))
    rows.sort(key=lambda r: (r[0] == "", r[0], r[1], r[2]))
    groups: list[tuple[str, list[str]]] = []
    for _d, _t, _n, meta, painted in rows:
        deck = face_deck_key(meta)
        if not groups or groups[-1][0] != deck:
            groups.append((deck, []))
        groups[-1][1].append(painted)
    used: set[str] = set()
    chips: list[str] = []
    secs: list[str] = []
    for deck, faces in groups:
        label = deck or "loose"
        sid = _tray_class_id(label, used)
        label_e = html.escape(label)
        chips.append(
            f'<a class="tray-jump-chip" href="#{sid}">{label_e}'
            f'<span class="tray-jump-n">{len(faces)}</span></a>'
        )
        cls = "face-deck" if deck else "face-deck is-loose"
        data = f' data-class="{html.escape(deck, True)}"' if deck else ""
        secs.append(
            f'<section class="{cls}" id="{sid}"{data} style="--n:{len(faces)}">'
            f'<h2 class="face-deck-label">{label_e}<span class="face-deck-n">{len(faces)}</span></h2>'
            + "".join(faces)
            + "</section>"
        )
    n = len(rows)
    count = f"{n} card" + ("" if n == 1 else "s")
    kinds = f"{len(groups)} class" + ("" if len(groups) == 1 else "es")
    mouth_e = html.escape(mouth)
    line = tray_shell_line(folder)
    head = (
        f'<header class="tray-wall-head">'
        f'<nav class="tray-wall-crumbs" aria-label="tray path">'
        f'<a class="tray-wall-up" href="/?h=trays">{html.escape(TRAY_TITLE)}</a>'
        f'<span class="tray-wall-sep" aria-hidden="true">/</span>'
        f'<span class="tray-wall-name">{mouth_e}</span>'
        f"</nav>"
        f'<span class="tray-wall-count">{html.escape(count)} &middot; {html.escape(kinds)}</span>'
        f'<span class="tray-view-toggle" role="group" aria-label="view">'
        f'<label for="tray-view-grid" title="square card faces">cards</label>'
        f'<label for="tray-view-list" title="one line per card">list</label>'
        f"</span>"
        + (f'<p class="tray-wall-line">{html.escape(line)}</p>' if line else "")
        + "</header>"
    )
    if not rows:
        body = '<p class="tray-wall-empty">no cards in this tray yet.</p>'
    else:
        body = (
            '<nav class="tray-jump" aria-label="classes">' + "".join(chips) + "</nav>"
            '<div class="faces tray-faces">' + "".join(secs) + "</div>"
        )
    return (
        f'<div class="tray-wall" data-mouth="{mouth_e}" style="{tray_accent_style(mouth)}">'
        '<input class="tray-view-in" type="radio" name="tray-view" id="tray-view-grid" checked>'
        '<input class="tray-view-in" type="radio" name="tray-view" id="tray-view-list">'
        + head
        + body
        + "</div>"
    )


def paint_tray_rail(
    folder: Path,
    current: Path | None,
    rows: list[tuple[str, str, str, Path, dict]] | None = None,
) -> str:
    """Quiet index of sibling cards, grouped under class headings."""
    cur = None
    try:
        cur = current.resolve() if current is not None else None
    except OSError:
        cur = current
    if rows is None:
        rows = tray_rail_rows(folder)
    if not rows:
        return '<p class="tray-rail-empty">.</p>'
    bits: list[str] = ['<nav class="tray-index" aria-label="tray">']
    group: str | None = None
    for _k, _t, _n, p, meta in rows:
        klass_g = str(meta.get("class") or "").strip()
        if group is None or klass_g.lower() != group:
            group = klass_g.lower()
            bits.append(
                f'<span class="tray-index-group">{html.escape(klass_g or "loose")}</span>'
            )
        here = False
        if cur is not None:
            try:
                here = p.resolve() == cur
            except OSError:
                here = p == current
        door = door_for_path(p)
        href = str((door or {}).get("href") or "").strip() or kid_href(p)
        klass = str(meta.get("class") or "").strip()
        title = str(meta.get("title") or p.stem).strip() or p.stem
        strip = css_hex(card_strip_color(meta)) if is_card_note(meta) else ""
        style = f' style="--card-strip:{strip}"' if strip else ""
        cls = "tray-index-item is-here" if here else "tray-index-item"
        bits.append(
            f'<a class="{cls}" href="{html.escape(href, True)}"{style}>'
            f'<span class="tray-index-class">{html.escape(klass or "Â·")}</span>'
            f'<span class="tray-index-title">{html.escape(title)}</span>'
            f"</a>"
        )
    bits.append("</nav>")
    return "".join(bits)


def paint_tray_hinterland(meta: dict | None, current: Path | None = None) -> str:
    """Connected refs on the open tray stage: pages row, then card minis row."""
    meta = meta or {}
    cur_crate = norm_crate(str(meta.get("crate") or ""))
    crates = lore_edge_crates(meta)
    # Cabinet attach stamps the open page onto the *other* card; include reverse hits.
    for c in lore_reverse_edge_crates(cur_crate):
        if c not in crates:
            crates.append(c)
    if not crates:
        return ""
    cur_key = ""
    if current is not None:
        try:
            cur_key = str(current.resolve())
        except OSError:
            cur_key = ""

    def _where_for(p: Path, door: dict | None) -> str:
        host = str((door or {}).get("host") or (door or {}).get("h") or "").strip()
        rel = ""
        try:
            parts = list(p.parts)
            if "~hosts" in parts:
                i = parts.index("~hosts")
                host = host or (parts[i + 1] if i + 1 < len(parts) else "")
                rest = parts[i + 2 :] if i + 2 <= len(parts) else []
                if rest:
                    rel = "/".join(rest[:-1]) if len(rest) > 1 else ""
        except Exception:
            pass
        room = str((door or {}).get("room") or (door or {}).get("title") or "").strip()
        bits = [b for b in (host, rel or room) if b]
        return " / ".join(bits) if bits else (host or "elsewhere")

    pages: list[str] = []
    cards: list[str] = []
    for c in crates:
        if len(pages) + len(cards) >= 10:
            break
        if c == cur_crate:
            continue
        p = find_file_by_crate(c)
        if p is not None and p.is_file():
            try:
                if cur_key and str(p.resolve()) == cur_key:
                    continue
            except OSError:
                pass
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            m, body = parse_fm(text) if text else ({}, "")
            door = door_for_path(p)
            if is_card_note(m):
                face = paint_face(p, m, body)
                if face:
                    strip = css_hex(card_strip_color(m)) or ""
                    if "tray-mini" not in face:
                        face = face.replace('class="face"', 'class="face tray-mini"', 1)
                        face = face.replace("class='face'", "class='face tray-mini'", 1)
                    where = _where_for(p, door if isinstance(door, dict) else None)
                    style = f' style="--card-strip:{strip}"' if strip else ""
                    cards.append(
                        f'<div class="tray-mini-wrap"{style}>'
                        f'<span class="tray-mini-where">{html.escape(where)}</span>'
                        + face
                        + "</div>"
                    )
                    continue
            href = str((door or {}).get("href") or "").strip() or kid_href(p)
            title = str((m or {}).get("title") or (door or {}).get("title") or p.stem).strip()
            where = _where_for(p, door if isinstance(door, dict) else None)
            pages.append(
                f'<a class="tray-slip" href="{html.escape(href, True)}">'
                f'<span class="tray-slip-where">{html.escape(where)}</span>'
                f'<span class="tray-slip-title">{html.escape(title or c)}</span>'
                f"</a>"
            )
            continue
        door = door_for_crate(c)
        if door is None:
            continue
        href = html.escape(str(door.get("href") or ""), True)
        title = html.escape(str(door.get("title") or c))
        where = html.escape(str(door.get("host") or door.get("h") or "elsewhere"))
        pages.append(
            f'<a class="tray-slip" href="{href}">'
            f'<span class="tray-slip-where">{where}</span>'
            f'<span class="tray-slip-title">{title}</span>'
            f"</a>"
        )
    if not pages and not cards:
        return ""
    chunks = ['<aside class="tray-connected" aria-label="Also referenced on">']
    if pages:
        chunks.append('<div class="tray-connected-row is-pages">')
        chunks.append('<span class="tray-hinter-label">Also on pages</span>')
        chunks.append('<div class="tray-connected-list">' + "".join(pages) + "</div>")
        chunks.append("</div>")
    if cards:
        chunks.append('<div class="tray-connected-row is-cards">')
        chunks.append('<span class="tray-hinter-label">Also on cards</span>')
        chunks.append('<div class="tray-connected-list">' + "".join(cards) + "</div>")
        chunks.append("</div>")
    chunks.append("</aside>")
    return "".join(chunks)


def print_md_link(label: str, dest: str, base: Path | None = None) -> str:
    """Classic [label](dest). http(s) leaves the pocket; a file walks like {{link:}}."""
    raw = (dest or "").strip()
    lab = (label or "").strip() or None
    if not raw:
        return '<span class="pic-miss">[no link]</span>'
    if raw.startswith("#") or raw.lower().startswith(("javascript:", "data:", "vbscript:")):
        return '<span class="pic-miss">[bad link]</span>'
    outside = outlink_html(raw, lab or "")
    if outside:
        return outside
    path = raw.split("#", 1)[0].split("?", 1)[0].strip()
    path = unquote(path).replace("\\", "/").strip()
    if not path or "://" in path:
        return '<span class="pic-miss">[bad link]</span>'
    parts = [p for p in path.split("/") if p != ""]
    if any(p == ".." for p in parts):
        return '<span class="pic-miss">[bad link]</span>'
    low = path.lower()
    if low.startswith(("mailto:", "tel:")):
        return '<span class="pic-miss">[bad link]</span>'
    if GO_PREFIX.match(path) or path.startswith("/"):
        return print_pocket_link(path, lab)
    if re.fullmatch(r"(?:crate\.)?[A-Fa-f0-9]{16}", path, re.I):
        return print_crate_link(path, lab)
    if low.startswith("./"):
        path = path[2:]
    if base is not None and base.is_dir() and not path.startswith("/"):
        leaf = path
        seat = (base / leaf)
        if not seat.is_file() and not leaf.lower().endswith((".md", ".chip", "/")):
            for ext in (".md", ".chip"):
                if (base / (leaf + ext)).is_file():
                    leaf = leaf + ext
                    seat = base / leaf
                    break
        if seat.is_file():
            try:
                rel = seat.resolve().relative_to(active_vault().resolve()).as_posix()
            except (ValueError, OSError):
                rel = ""
            if rel:
                return print_pocket_link(format_pocket(active_host(), rel), lab)
        if seat.is_dir():
            try:
                rel = seat.resolve().relative_to(active_vault().resolve()).as_posix()
            except (ValueError, OSError):
                rel = ""
            if rel:
                return print_pocket_link(format_pocket(active_host(), rel), lab)
    return (
        f'<a class="wiki" href="{html.escape(wiki_href(path), True)}">'
        f"{html.escape(lab or path)}</a>"
    )


def print_pocket_link(raw: str, label: str | None = None) -> str:
    """Wiki door to a go.*/roam.* pocket path (or lobby /rel)."""
    s = (raw or "").strip().replace(chr(92), "/")
    if not s:
        return '<span class="pic-miss">[no link]</span>'
    low = s.lower()
    if "://" in s or low.startswith(
        ("javascript:", "data:", "vbscript:", "file:")
    ):
        return '<span class="pic-miss">[bad link]</span>'
    parts = [p for p in s.split("/") if p != ""]
    if any(p == ".." for p in parts):
        return '<span class="pic-miss">[bad link]</span>'
    if not (GO_PREFIX.match(s) or s.startswith("/")):
        return '<span class="pic-miss">[bad link]</span>'
    name, rel = split_pocket(s)
    if name:
        host = get_host(name)
        if host is None:
            return (
                f'<span class="pic-miss">[no host: {html.escape(name)}]</span>'
            )
        with using_host(host):
            href = page_href(rel)
    else:
        href = href_from_pocket(s)
    shown = (label or "").strip()
    if not shown:
        if rel:
            leaf = rel.rstrip("/").rsplit("/", 1)[-1]
            if leaf.lower().endswith(".md"):
                leaf = leaf[:-3]
            shown = leaf or name or "start"
        else:
            shown = name or "start"
    return (
        f'<a class="wiki pocket-link" href="{html.escape(href, True)}">'
        f"{html.escape(shown)}</a>"
    )


def print_link_token(
    kind: str, target: str, label: str | None = None
) -> str:
    """{{link:}} / {{crate:}} — crate hex stays crate; else pocket path."""
    raw = (target or "").strip()
    lab = (label or "").strip() or None
    kind_l = (kind or "link").strip().lower()
    looks_crate = bool(
        re.fullmatch(r"(?:crate\.)?[A-Fa-f0-9]{16}", raw, re.I)
    )
    if kind_l == "crate" or looks_crate:
        return print_crate_link(raw, lab)
    if kind_l != "link":
        return '<span class="pic-miss">[bad link]</span>'
    return print_pocket_link(raw, lab)


def flip_sibs(folder: Path, rel: str) -> tuple[Path | None, Path | None]:
    """The note before and the note after this one, in the order the lists show."""
    here = (rel or "").replace("\\", "/").strip("/")
    if not here.lower().endswith(".md"):
        return None, None
    seat = safe_rel(here)
    room = seat.parent if (seat is not None and seat.is_file()) else folder
    notes = [p for p in visible_kids(room) if not p.is_dir()]
    at = -1
    for i, p in enumerate(notes):
        try:
            r = p.relative_to(active_vault()).as_posix()
        except ValueError:
            r = p.name
        if r.replace("\\", "/").strip("/").lower() == here.lower():
            at = i
            break
    if at < 0:
        return None, None
    back = notes[at - 1] if at > 0 else None
    on = notes[at + 1] if at + 1 < len(notes) else None
    return back, on


def flip_link(p: Path | None, way: str) -> str:
    """One step along the shelf. A dead end still prints, so a layout keeps its shape."""
    if p is None:
        return f'<span class="flip {way} none"><span class="way">{way}</span></span>'
    meta = read_md_meta(p)
    name = str(meta.get("title", "")).strip() or p.stem
    return (
        f'<a class="flip {way}" href="{html.escape(kid_href(p), True)}">'
        f'<span class="way">{way}</span>'
        f'<span class="name">{html.escape(name)}</span></a>'
    )


def folder_from_rel(rel: str | None, fallback: Path) -> Path:
    """Folder for 'here' lists: note parent, or the folder path itself."""
    here = (rel or "").replace("\\", "/").strip("/")
    if not here:
        return fallback
    seat = safe_rel(here)
    if seat is None:
        return fallback
    if seat.is_file():
        return seat.parent
    if seat.is_dir():
        return seat
    return fallback



# BIBLE_NAV 20261023: {{biblenav}} - host folders grouped by their section:, live from disk.
def _bible_folder_meta(p: Path) -> dict:
    """section:/order: from the folder's room letter (README.md), else its _shell.md."""
    for f in (p / SKY_LETTER, p / "README.md", shell_path(p)):  # SKYSHARED: README.sky first
        if f.is_file():
            m = read_md_meta(f) or {}
            if m.get("section") or m.get("neighborhood"):
                return m
    return {}


def _bible_docs(folder: Path) -> list:
    out = []
    for p in folder.rglob("*.rosedoc"):
        if not p.is_dir() or any(x.startswith("_") for x in p.relative_to(folder).parts):
            continue
        title, order = p.name[:-8], 0
        y = p / "rosedoc.yaml"
        if y.exists():
            for ln in y.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.startswith("title:"):
                    title = ln[6:].strip().strip('"') or title
                elif ln.startswith("order:"):
                    try:
                        order = int(ln[6:].strip())
                    except ValueError:
                        pass
        out.append((order, title.lower(), title, p))
    return sorted(out, key=lambda r: (r[0], r[1]))


def bible_nav(root: Path, here_rel: str = "") -> str:
    groups: dict = {}
    for p in root.iterdir():
        if not p.is_dir() or p.name.startswith(("_", ".")) or p.name.endswith(".rosedoc"):
            continue
        m = _bible_folder_meta(p)
        sec = str(m.get("section") or m.get("neighborhood") or "").strip()
        try:
            order = int(m.get("order") or 0)
        except (TypeError, ValueError):
            order = 0
        groups.setdefault(sec, []).append((order, p.name.lower(), p))
    books = [(s, sorted(groups[s])) for s in sorted(k for k in groups if k)]
    if "" in groups:
        books.append(("unsorted", sorted(groups[""])))
    here = here_rel.split("/")
    h = ['<nav class="biblenav">']
    for book, rows in books:
        h.append(f'<div class="bn-book"><div class="bn-bk">{html.escape(book)}</div>')
        for i, (_o, _k, folder) in enumerate(rows, 1):
            n = folder.name
            docs = _bible_docs(folder)
            on = " is-here" if n in here else ""
            h.append(f'<div class="bn-ch{on}"><a href="{html.escape(kid_href(folder), True)}"><span class="bn-v">{i}</span>{html.escape(n)}<span class="bn-n">{len(docs) or "\u00b7"}</span></a>')
            if docs:
                h.append('<ul class="bn-docs">' + "".join(f'<li><a href="{html.escape(kid_href(d[3]), True)}">{html.escape(d[2])}</a></li>' for d in docs) + "</ul>")
            h.append("</div>")
        h.append("</div>")
    h.append("</nav>")
    return "".join(h)


def fill_slots(
    body: str,
    folder: Path,
    auto: bool = True,
    crumb_rel: str | None = None,
    meta: dict | None = None,
) -> str:
    rel = (
        crumb_rel
        if crumb_rel is not None
        else ("" if is_vault_root(folder) else folder.relative_to(active_vault()).as_posix())
    )
    # When worn as a shell, folder is the shell root — so {{doors}} keeps
    # listing the room's root houses even deep inside. {{files}} / {{faces}}
    # follow the open hall, not the parent shell folder.
    here_folder = folder_from_rel(rel, folder)
    body = body.replace("<p>" + EDIT_TOKEN + "</p>", "").replace(EDIT_TOKEN, "").replace("<p>{{/editable}}</p>", "").replace("{{/editable}}", "")  # OIX_EDITABLE
    body = rewrite_tool_slots(body)
    body, had_inject = expand_injectors(body, here_folder, rel)
    had = had_inject
    # CARDS_PHASE2_PERF: listings are only built when the body wears their slot
    # (they used to be painted on every fill, including each card face).
    _lazy: dict = {}

    def _tally():
        if "tally" not in _lazy:
            _lazy["tally"] = (
                charlie_word_use_tally() if active_host() == TAGS_HOST_SLUG else None
            )
        return _lazy["tally"]

    def _lz(key: str) -> str:
        if key not in _lazy:
            if key == "doors":
                _lazy[key] = door_cards(folder, here=rel, mode="cards")
            elif key == "notes":
                _lazy[key] = file_list(here_folder, "files", extra="files", here=rel, tally=_tally())
            elif key == "spines":
                _lazy[key] = file_list(here_folder, "files", extra="spines", here=rel, tally=_tally())
            else:
                _lazy[key] = file_list(here_folder, "all", here=rel, tally=_tally())
        return _lazy[key]

    if any(t in body for t in ("{{doors:cards}}", "{{worlds:cards}}", "{{doors}}", "{{worlds}}")):
        _lz("doors")
    doors_chips = None
    roam_doors = None
    if "{{files}}" in body:
        _lz("notes")
    if "{{spines}}" in body:
        _lz("spines")
    if "{{dir}}" in body or "{{list}}" in body:
        _lz("listing")
    if "{{doors:roam}}" in body or "{{roam}}" in body:
        roam_doors = door_cards(folder, here=rel, mode="cards", scope="roam")
        body = body.replace("{{doors:roam}}", roam_doors).replace("{{roam}}", roam_doors)
        had = True
    if "{{doors:chips}}" in body or "{{worlds:chips}}" in body:
        doors_chips = door_cards(folder, here=rel, mode="chips")
        body = body.replace("{{doors:chips}}", doors_chips).replace(
            "{{worlds:chips}}", doors_chips
        )
        had = True
    if "{{doors:cards}}" in body or "{{worlds:cards}}" in body:
        doors = _lz("doors")
        body = body.replace("{{doors:cards}}", doors).replace("{{worlds:cards}}", doors)
        had = True
    if "{{doors}}" in body or "{{worlds}}" in body:
        doors = _lz("doors")
        body = body.replace("{{doors}}", doors).replace("{{worlds}}", doors)
        had = True
    if "{{files:date}}" in body:  # FILES_DATE_SORT
        notes_date = file_list(
            here_folder, "files", extra="files", here=rel, tally=_tally(), sort="date"
        )
        body = body.replace("{{files:date}}", notes_date)
        had = True
    if "{{files}}" in body:
        body = body.replace("{{files}}", _lz("notes"))
        had = True
    if "{{spines}}" in body:
        body = body.replace("{{spines}}", _lz("spines"))
        had = True
    if "{{tagsearch}}" in body:
        body = body.replace("{{tagsearch}}", tag_search_form())
        had = True
    if "{{taglook}}" in body:
        body = body.replace("{{taglook}}", tag_look_block(rel, meta))
        had = True
    if any(k in body for k in ("{{metalook}}", "{{metasearch}}", "{{cratelook}}", "{{cratesearch}}")):
        # GO_LOOKUP doors: go.lookup.meta / go.lookup.crate front ends
        body = lookup_fill_tokens(body)
        had = True
    if "{{codesearch}}" in body:
        body = body.replace("{{codesearch}}", code_search_form())
        had = True
    if "{{biblenav}}" in body:  # BIBLE_NAV
        body = body.replace("{{biblenav}}", bible_nav(folder, rel))
        had = True
    if "{{huntsearch}}" in body:
        body = body.replace("{{huntsearch}}", hunt_search_form("detective"))
        had = True
    if "{{huntlook}}" in body:
        body = body.replace("{{huntlook}}", hunt_look_block("detective"))
        had = True
    if "{{blotsearch}}" in body:
        body = body.replace("{{blotsearch}}", hunt_search_form("librarian"))
        had = True
    if "{{blotlook}}" in body:
        body = body.replace("{{blotlook}}", hunt_look_block("librarian"))
        had = True
    if "{{devsearch}}" in body:
        body = body.replace("{{devsearch}}", hunt_search_form("developer"))
        had = True
    if "{{devlook}}" in body:
        body = body.replace("{{devlook}}", hunt_look_block("developer"))
        had = True
    if "{{erasearch}}" in body or "{{eventsearch}}" in body:
        form = era_search_form()
        body = body.replace("{{erasearch}}", form).replace("{{eventsearch}}", form)
        had = True
    if "{{eralook}}" in body or "{{eventlook}}" in body:
        look = era_look_block(rel, meta)
        body = body.replace("{{eralook}}", look).replace("{{eventlook}}", look)
        had = True
    if "{{peoplesearch}}" in body or "{{kvensearch}}" in body:
        form = people_search_form()
        body = body.replace("{{peoplesearch}}", form).replace("{{kvensearch}}", form)
        had = True
    if "{{peoplelook}}" in body or "{{kvenlook}}" in body:
        look = people_look_block(rel, meta)
        body = body.replace("{{peoplelook}}", look).replace("{{kvenlook}}", look)
        had = True
    if "{{loresearch}}" in body or "{{cardsearch}}" in body:
        form = lore_search_form()
        body = body.replace("{{loresearch}}", form).replace("{{cardsearch}}", form)
        had = True
    if "{{lorelook}}" in body or "{{cardlook}}" in body:
        look = lore_look_block()
        body = body.replace("{{lorelook}}", look).replace("{{cardlook}}", look)
        had = True
    if "{{trayfaces}}" in body:  # CARDS_PHASE2: go.trays front - one box per tray
        body = body.replace("{{trayfaces}}", paint_tray_boxes())
        had = True
    if "{{codelook}}" in body:
        body = body.replace("{{codelook}}", code_look_placeholder(rel, meta))
        had = True
    if "{{compost}}" in body:
        body = body.replace("{{compost}}", compost_look_block(rel, meta))
        had = True
    if "{{codebanks}}" in body:  # CODEBAY: bank registry + banks on disk
        body = body.replace("{{codebanks}}", cb_banks_block())
        had = True
    if "{{codebank}}" in body:  # CODEBAY: one bank's boxes (bank: in front matter), e.g. vens = EN
        body = body.replace("{{codebank}}", cb_bank_block(str((meta or {}).get("bank") or "")))
        had = True
    if RECENT_SLOT_RE.search(body):
        def _recent_slot(m: re.Match[str]) -> str:
            return recent_block(m.group(1))

        body = RECENT_SLOT_RE.sub(_recent_slot, body)
        had = True
    if "{{shelf}}" in body:
        body = body.replace("{{shelf}}", page_card_shelf(rel, meta))
        had = True
    if "{{navbar:files}}" in body or "{{nav:files}}" in body or "{{navfiles}}" in body:
        # Shell root (folder), not open hall — same anchor as {{doors}} so the strip
        # stays populated in leaf subfolders. here=rel still marks .on.
        navf = navbar_files(folder, here=rel)
        body = (
            body.replace("{{navbar:files}}", navf)
            .replace("{{nav:files}}", navf)
            .replace("{{navfiles}}", navf)
        )
        had = True
    if "{{navbar}}" in body or "{{nav}}" in body:
        nav = navbar_links(folder, here=rel)
        body = body.replace("{{navbar}}", nav).replace("{{nav}}", nav)
        had = True
    if "{{dir}}" in body or "{{list}}" in body:
        listing = _lz("listing")
        body = body.replace("{{dir}}", listing).replace("{{list}}", listing)
        had = True
    if DIRTREE_MODE_RE.search(body):
        def _dirtree_mode_slot(m: re.Match[str]) -> str:
            mode = (m.group(1) or "all").strip().lower()
            return dir_tree(here_folder, here=rel, mode=mode)

        body = DIRTREE_MODE_RE.sub(_dirtree_mode_slot, body)
        had = True
    if "{{navbar:dirtree}}" in body or "{{nav:dirtree}}" in body:
        # Shell-root folders tree — same anchor as {{navbar}} / {{navbar:files}}.
        nav_tree = (
            '<nav class="pg-navbar pg-navbar-tree">'
            + dir_tree(folder, here=rel, mode="folders")
            + "</nav>"
        )
        body = body.replace("{{navbar:dirtree}}", nav_tree).replace(
            "{{nav:dirtree}}", nav_tree
        )
        had = True
    if TREE_SLOT_RE.search(body):
        rooted = file_tree(folder, here=rel)
        body = TREE_SLOT_RE.sub(rooted, body)
        had = True
    if "{{images}}" in body or "{{slides}}" in body:
        show = slides_block(folder)
        body = body.replace("{{images}}", show).replace("{{slides}}", show)
        had = True
    if "{{cover}}" in body or "{{jacket}}" in body:
        jacket = jacket_block(meta)
        body = body.replace("{{cover}}", jacket).replace("{{jacket}}", jacket)
    if "{{prev}}" in body or "{{next}}" in body or "{{flip}}" in body:
        back_p, on_p = flip_sibs(folder, rel)
        back = flip_link(back_p, "prev")
        on = flip_link(on_p, "next")
        body = body.replace("{{prev}}", back).replace("{{next}}", on)
        body = body.replace("{{flip}}", f'<nav class="flipper">{back}{on}</nav>')
    if META_SLOT_RE.search(body):
        def _meta_slot(m: re.Match[str]) -> str:
            return meta_slot_html(folder, crumb_rel, m.group(1))

        body = META_SLOT_RE.sub(_meta_slot, body)
    if CABINET_FIELD_RE.search(body):
        def _cabinet_field(m: re.Match[str]) -> str:
            return catalog_field_token(folder, crumb_rel, m.group(1), m.group(2))

        body = CABINET_FIELD_RE.sub(_cabinet_field, body)
    if CHIP_FIELD_RE.search(body):
        def _chip_field(m: re.Match[str]) -> str:
            return catalog_chip_token(folder, crumb_rel, m.group(1), m.group(2))

        body = CHIP_FIELD_RE.sub(_chip_field, body)
    if "{{edges}}" in body:
        body = body.replace("{{edges}}", paint_lore_edges(meta or {}))
    if "{{headers}}" in body:
        body = body.replace("{{headers}}", headers_block(meta or {}))
    need_faces = "{{faces}}" in body or "{{cards}}" in body
    need_faces_created = (  # FACES_CREATED_SORT
        "{{faces:created}}" in body or "{{cards:created}}" in body
    )
    if need_faces or need_faces_created:
        had = True
    if meta and on_codes_host() and str(meta.get("kind") or "").strip().lower() == "code":
        _pc = cb_page_code(rel, {})  # CB_PATH_TRUTH: {{code}} shows the box's real chain
        if _pc:
            meta = {**meta, "code": _pc}
    body = fill_fields(body, meta)
    if need_faces_created:
        faces_created = face_list(here_folder, sort="created")
        body = body.replace("{{faces:created}}", faces_created).replace(
            "{{cards:created}}", faces_created
        )
    if need_faces:
        faces = face_list(here_folder)
        body = body.replace("{{faces}}", faces).replace("{{cards}}", faces)
    if FACE_CRATE_RE.search(body):
        ref_shelf = blotter_shelf_spec(here_folder)  # DEV_SHELF_FULLNOTES
        ref_compact = bool(ref_shelf and ref_shelf.ref_compact)
        body = FACE_CRATE_RE.sub(
            lambda m: print_crate_face(m.group(1), compact=ref_compact), body
        )
    if LINK_CRATE_RE.search(body):
        body = LINK_CRATE_RE.sub(
            lambda m: print_link_token(m.group(1), m.group(2), m.group(3) or ""),  # POCKET_LINK_GO_HOST
            body,
        )
    body = place_crumb(body, rel, folder, meta)
    if auto and not had:
        # AUTO_LIST_FIX: a shell with no slot tokens (e.g. a bare roam _shell.md) never set doors/listing
        # FALLBACK_DIR: no slots -> what {{dir}} renders (folder listing); only the lobby home keeps its doors
        body = body + "\n" + (_lz("doors") if is_lobby() else _lz("listing"))
    return body


def meta_codeword(meta: dict | None) -> str:
    """Canonical key is codeword:; also accept password:/lock:/code:."""
    if not meta:
        return ""
    for key in CODEWORD_KEYS:
        raw = str(meta.get(key) or "").strip()
        if raw:
            return raw
    return ""


def find_codeword_lock(target: Path | None) -> tuple[str, str] | None:
    """Nearest `_shell.md` with a codeword, walking up from the page/folder.

    Child rooms inherit a parent lock unless they set their own codeword.
    Returns (shell_rel, codeword) where shell_rel is vault-relative ('' = host root).
    """
    if target is None:
        return None
    try:
        vault = active_vault().resolve()
        cur = target.resolve()
        if cur.is_file():
            cur = cur.parent
    except OSError:
        return None
    while True:
        loaded = load_index(cur)
        if loaded:
            cw = meta_codeword(loaded[0])
            if cw:
                try:
                    rel = "" if is_vault_root(cur) else cur.relative_to(vault).as_posix()
                except ValueError:
                    rel = ""
                return rel, cw
        if is_vault_root(cur):
            return None
        parent = cur.parent
        if parent == cur:
            return None
        try:
            parent.relative_to(vault)
        except ValueError:
            return None
        cur = parent


def cw_token(host: str, shell_rel: str, codeword: str) -> str:
    """Session flag: hash of host + locking shell path + codeword (no plaintext cookie)."""
    host_s = (host or "").strip().lower()
    path_s = (shell_rel or "").replace("\\", "/").strip("/")
    cw = (codeword or "").strip()
    raw = f"{host_s}|{path_s}|{cw}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def codeword_gate_body(*, wrong: bool = False, action: str = "") -> str:
    """Cute minimal lock form — wears the room coat via .go-shell vars; nothing secret in HTML."""
    hint = (
        '<p class="cw-gate-hint">hmm, not that one — try again?</p>'
        if wrong
        else '<p class="cw-gate-hint">a soft gate. ask whoever keeps this room.</p>'
    )
    act = html.escape(action or "", True)
    # Class-only markup so environment CSS (ineffable, mausoleum, …) can dress the gate.
    return f"""<style>
.cw-gate {{
  max-width: 22rem;
  margin: 2.5rem auto;
  padding: 1.25rem 1.4rem;
  border: 1px solid var(--line, rgba(128,128,128,.35));
  border-radius: 10px;
  background: color-mix(in srgb, var(--steel, var(--stone, var(--paper, #1a1a1a))) 88%, transparent);
  color: var(--ink, var(--text, inherit));
  font-family: inherit;
  box-shadow: inset 0 1px 0 color-mix(in srgb, var(--ink, #fff) 8%, transparent);
}}
.cw-gate-msg {{ margin: 0 0 .85rem; font-size: 1.15rem; letter-spacing: 0.04em; }}
.cw-gate-form {{ display: flex; flex-direction: column; gap: .65rem; }}
.cw-gate-form label {{ display: flex; flex-direction: column; gap: .3rem; font-size: .9rem; color: var(--mute, inherit); }}
.cw-gate-form input[type="password"] {{
  font: inherit;
  padding: .45rem .6rem;
  color: inherit;
  background: color-mix(in srgb, var(--void, var(--bg, #000)) 55%, transparent);
  border: 1px solid var(--line, rgba(128,128,128,.4));
  border-radius: 6px;
}}
.cw-gate-form button {{
  align-self: flex-start;
  font: inherit;
  padding: .35rem 1rem;
  border-radius: 999px;
  cursor: pointer;
  color: inherit;
  background: color-mix(in srgb, var(--seal, var(--accent, var(--brass, #c8a050))) 22%, transparent);
  border: 1px solid var(--line, rgba(128,128,128,.45));
}}
.cw-gate-form button:hover {{
  background: color-mix(in srgb, var(--seal, var(--accent, var(--brass, #c8a050))) 38%, transparent);
}}
.cw-gate-hint {{ margin: .85rem 0 0; font-size: .85rem; color: var(--mute, inherit); opacity: .9; }}
</style>
<section class="cw-gate">
  <p class="cw-gate-msg">this room is locked</p>
  <form method="post" action="{act}" class="cw-gate-form">
    <input type="hidden" name="cw_unlock" value="1">
    <label>
      <span>code word</span>
      <input type="password" name="codeword" autocomplete="off" autofocus>
    </label>
    <button type="submit">enter</button>
  </form>
  {hint}
</section>
"""


def place_hole(shell_html: str, inner: str, hole: re.Pattern[str]) -> str:
    if not hole.search(shell_html):
        return shell_html
    return hole.sub(lambda _m: inner, shell_html, count=1)


def sight_stage(here: Path) -> None:
    """Mint a crate on every vault page on stage (.md / .canvas / guest .chip). Shell and paper stay distinct."""
    seen: set[str] = set()

    def one(p: Path | None) -> None:
        if p is None or not p.is_file():
            return
        try:
            key = str(p.resolve())
        except OSError:
            key = str(p)
        if key in seen:
            return
        seen.add(key)
        ensure_crate(p)

    if here.is_file():
        one(here)
        folder = here.parent
    else:
        folder = here
        one(shell_path(folder))
        one(folder / PAPER_NAME)
        one(lobby_start(folder))
    found = find_shell(folder)
    if found:
        one(shell_path(found[0]))
    if here.is_file() and here.suffix.lower() == ".md" and not on_codes_host():
        try:
            text = here.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        meta, body = parse_fm(text)


def uses_of(name: str, current: Path | None = None) -> tuple[list[Path], list[Path]]:
    exact, _nearby, linked = lookup_wiki(name)
    here = None
    if current is not None:
        try:
            here = current.resolve()
        except OSError:
            here = current
    if here is not None:
        exact = [p for p in exact if p.resolve() != here and not is_sky_twin(p, here)]  # SKYSHARED: x.md beside x.sky is the same page
        linked = [p for p in linked if p.resolve() != here]
    return exact, linked


def uses_block(name: str, current: Path | None = None, empty: bool = False) -> str:
    others, linked = uses_of(name, current)
    bits = []
    if others:
        bits.append("<h2>also this name</h2>" + hit_list(others))
    if linked:
        bits.append(
            f"<h2>uses of [[{html.escape(name)}]]</h2>" + hit_list(linked)
        )
    if not bits:
        if not empty:
            return ""
        bits.append("<p>no other bags of this word yet.</p>")
    return (
        "<details class='uses'>"
        "<summary>uses</summary>"
        + "".join(bits)
        + "</details>"
    )


def fill_uses(body: str, name: str, current: Path) -> str:
    has_slot = "{{uses}}" in body or "{{bags}}" in body
    block = uses_block(name, current, empty=has_slot)
    if has_slot:
        body = body.replace("{{uses}}", block).replace("{{bags}}", block)
    elif block:
        body = body + "\n" + block
    rel = current.relative_to(active_vault()).as_posix()
    here = current.parent if current.is_file() else current
    return place_crumb(body, rel, here)


def crumb_part_label(part: str) -> str:
    low = part.lower()
    if low.endswith(".md"):
        return part[:-3]
    if low.endswith(".chip"):
        return part[:-5]
    return part


def folder_crumbs(rel: str) -> str:
    home = f'<a href="{html.escape(page_href(""), True)}">home</a>'
    if not rel:
        return home
    parts = Path(rel.replace("\\", "/")).parts
    rest = "/".join(
        f'<a href="{html.escape(page_href("/".join(parts[: i + 1])), True)}">'
        f"{html.escape(crumb_part_label(part))}</a>"
        for i, part in enumerate(parts)
    )
    return home + "/" + rest


def crumb_folder(rel: str, folder: Path | None = None) -> Path:
    if folder is not None:
        return folder
    if not rel:
        return active_vault()
    target = active_vault() / rel.replace("\\", "/")
    if target.suffix.lower() == ".md" or target.is_file():
        return target.parent
    return target


def crumb_join(parts: tuple[str, ...], start: int = 0) -> str:
    return "/".join(
        f'<a href="{html.escape(page_href("/".join(parts[: i + 1])), True)}">'
        f"{html.escape(crumb_part_label(part))}</a>"
        for i, part in enumerate(parts)
        if i >= start
    )


def crumb_back_name(folder: Path) -> str:
    """Parent label for a backlink: paper title, then shell title, then the folder name."""
    for loaded in (load_paper(folder), load_index(folder)):
        if not loaded:
            continue
        title = str(loaded[0].get("title", "")).strip()
        if title:
            return title
    if is_vault_root(folder):
        return "home"
    return folder.name


def crumb_back(rel: str) -> str:
    parts = Path(rel.replace("\\", "/")).parts if rel else ()
    if not parts:
        return ""
    parent_rel = "/".join(parts[:-1])
    folder = active_vault() if not parent_rel else (active_vault() / parent_rel)
    href = page_href("") if not parent_rel else page_href(parent_rel)
    return f'<a class="crumbback" href="{html.escape(href, True)}">{html.escape(crumb_back_name(folder))}</a>'


def home_link(rel: str, folder: Path | None = None) -> str:
    """Door to the nearest `_shell.md` walking up. Vault root if none."""
    here = crumb_folder(rel, folder)
    dest = nearest_index_folder(here) or active_vault()
    if is_vault_root(dest):
        href = page_href("")
    else:
        try:
            href = page_href(dest.relative_to(active_vault()).as_posix())
        except ValueError:
            href = page_href("")
    return (
        f'<a class="home" href="{html.escape(href, True)}">'
        f"{html.escape(crumb_back_name(dest))}</a>"
    )


def place_crumb(
    body: str,
    rel: str,
    folder: Path | None = None,
    meta: dict | None = None,
) -> str:
    nav = f'<nav class="crumb">{folder_crumbs(rel)}</nav>'
    if "{{crumb}}" in body or "{{bread}}" in body:
        body = body.replace("{{crumb}}", nav).replace("{{bread}}", nav)
    if "{{shellcrumb}}" in body:
        body = body.replace(
            "{{shellcrumb}}",
            f'<nav class="shellcrumb">{shell_crumbs(rel, folder, meta)}</nav>',
        )
    if "{{crumbback}}" in body:
        body = body.replace("{{crumbback}}", crumb_back(rel))
    if "{{home}}" in body or "{{root}}" in body:
        door = home_link(rel, folder)
        body = body.replace("{{home}}", door).replace("{{root}}", door)
    return body


def _hosts_path_hint(path: Path, root: Path, prefix: str) -> str:
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        return prefix.rstrip("/") + "/" + rel
    except (ValueError, OSError):
        return prefix.rstrip("/") + "/" + path.name


def host_is_exterior(host: Host) -> bool:
    try:
        host.root.resolve().relative_to(HOSTS_ROOT.resolve())
        return False
    except (ValueError, OSError):
        return True


def hosts_list_entries() -> list[dict]:
    out: list[dict] = []
    pins = host_pin_map()
    shows = host_show_map()
    for slug, host in sorted(discover_hosts().items(), key=lambda kv: kv[0].lower()):
        shell = shell_path(host.root)
        meta = read_md_meta(shell) if shell.is_file() else {}
        title = str(meta.get("title") or host.title or slug).strip() or slug
        section = str(meta.get("section") or meta.get("neighborhood") or "").strip()
        out.append({
            "slug": slug,
            "title": title,
            "section": section,
            "kind": host.kind or "go",
            "scheme": host_scheme_of(host),
            "source": str(host.root) if ((host.kind or "go") == "roam" or host_is_exterior(host)) else "",
            "environment": host.environment or "",
            "show": bool(shows.get(slug, True)),
            "pin": pins.get(slug),
        })
    return out


def hosts_get(host_raw: str = "") -> tuple[int, dict | None, str]:
    hosts = hosts_list_entries()
    empty = {
        "house": "HOSTS",
        "hosts": hosts,
        "host": "",
        "shell_headers": "",
        "shell_markdown": "",
        "letter_body": "",
        "letter_html": "",
        "letter_path": "",
        "shell_path": "",
    }
    if not hosts:
        return 200, empty, ""
    raw = (host_raw or "").strip()
    if raw:
        want = host_slug(raw)
        if not want:
            return 400, None, "bad host"
        if want not in {h["slug"] for h in hosts}:
            return 400, None, "no such host"
    else:
        go_slugs = [
            h["slug"] for h in hosts if (h.get("kind") or "go") != "roam"
        ]
        want = go_slugs[0] if go_slugs else hosts[0]["slug"]
    found_map = discover_hosts()
    host = found_map.get(want)
    if host is None:
        return 400, None, "no such host"
    shell_file = shell_path(host.root)
    shell_headers, shell_markdown = "", ""
    if shell_file.is_file():
        try:
            text = shell_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return 500, None, "could not read shell"
        shell_headers, shell_markdown = split_note(text)
    letter_dest = readme_dest_for_folder(host.root)
    if letter_dest is None:
        resolved = readme_resolve(host.root)
        if resolved is not None:
            letter_dest = resolved[1]
    letter_body = ""
    if letter_dest is not None and letter_dest.is_file():
        try:
            letter_body = letter_dest.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return 500, None, "could not read letter"
    meta, src = parse_fm(letter_body or "")
    if letter_dest is not None and is_sky_path(letter_dest):  # SKYSHARED: a README.sky letter is Sky
        src, letter_body = SKY_MARK + src, SKY_MARK + (letter_body or "")
    letter_html = md_lite(src if meta else (letter_body or ""), host.root)
    if letter_dest is not None:
        letter_path = _hosts_path_hint(letter_dest, HOSTS_ROOT, "~hosts")  # README_IN_FOLDER
    else:
        letter_path = "~hosts/" + want + "/README.md"  # README_IN_FOLDER
    if host.kind == "roam" or host_is_exterior(host):
        shell_hint = str(host.root)
    else:
        shell_hint = _hosts_path_hint(shell_file, HOSTS_ROOT, "~hosts")
    pin_n = host_pin_map().get(want)
    show_b = host_is_shown(want)
    obj = {
        "house": "HOSTS",
        "hosts": hosts,
        "host": want,
        "kind": host.kind or "go",
        "title": str(host.title or "").strip() or want,
        "source": str(host.root) if ((host.kind or "go") == "roam" or host_is_exterior(host)) else "",
        "environment": host.environment or "",
        "show": show_b,
        "pin": pin_n,
        "shell_headers": shell_headers,
        "shell_markdown": shell_markdown,
        "letter_body": letter_body,
        "letter_html": letter_html,
        "letter_path": letter_path,
        "shell_path": shell_hint,
    }
    return 200, obj, ""


def hosts_yaml_update(
    slug: str,
    *,
    show=None,
    pin="__omit__",
    set_keys: dict | None = None,
    drop_block: bool = False,
) -> tuple[bool, str]:
    """Safely edit ~hosts/_hosts.yaml show:/pin: under a top-level slug block.

    show=True removes show: (default on). show=False writes show: false.
    pin="__omit__" leaves pin alone; pin=None removes pin:; pin=int writes pin: N.
    set_keys writes or removes extra keys (kind/source/title/environment).
    drop_block removes the whole slug: block (disconnect roam; does not delete the folder).
    Creates the slug: block at end if missing (unless drop_block). Preserves comments/other keys.
    """
    s = host_slug(slug)
    if not s:
        return False, "bad host"
    HOSTS_ROOT.mkdir(parents=True, exist_ok=True)
    path = HOSTS_FILE
    try:
        raw = path.read_text(encoding="utf-8") if path.is_file() else ""
    except OSError:
        return False, "could not read _hosts.yaml"
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = raw.split("\n")

    start = -1
    for i, line in enumerate(lines):
        if not line or line[0] in " \t":
            continue
        if line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key = line.split(":", 1)[0].strip()
        if host_slug(key) == s or key.strip().lower() == s:
            start = i
            break
    if start < 0:
        if drop_block:
            return False, "no yaml block"
        while lines and lines[-1] == "":
            lines.pop()
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(s + ":")
        start = len(lines) - 1

    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if not line.strip():
            continue
        if line[0] not in " \t" and not line.lstrip().startswith("#") and ":" in line:
            end = j
            break

    if drop_block:
        new_lines = lines[:start] + lines[end:]
        while new_lines and new_lines[-1] == "":
            new_lines.pop()
        out = "\n".join(new_lines)
        if out and not out.endswith("\n"):
            out += "\n"
        try:
            path.write_text(out, encoding="utf-8")
        except OSError:
            return False, "could not write _hosts.yaml"
        return True, ""

    def is_key_line(line: str, keys: tuple[str, ...]) -> bool:
        if not line.startswith("  "):
            return False
        stripped = line.lstrip()
        if stripped.startswith("#") or ":" not in stripped:
            return False
        k = stripped.split(":", 1)[0].strip().lower()
        return k in keys

    body = lines[start + 1 : end]
    if show is not None:
        body = [ln for ln in body if not is_key_line(ln, ("show", "active", "visible"))]
        if show is False:
            body.insert(0, "  show: false")
    if pin != "__omit__":
        body = [ln for ln in body if not is_key_line(ln, ("pin",))]
        if pin is not None:
            try:
                n = int(pin)
            except (TypeError, ValueError):
                return False, "bad pin"
            body.insert(0, "  pin: " + str(n))
    if set_keys:
        wanted: dict = {}
        for key, val in set_keys.items():
            kn = str(key or "").strip().lower()
            if kn:
                wanted[kn] = val
        prefer = ("kind", "source", "title", "environment")
        for kn in wanted:
            body = [ln for ln in body if not is_key_line(ln, (kn,))]
        for kn in reversed(prefer):
            if kn not in wanted:
                continue
            val = wanted[kn]
            if val is None:
                continue
            body.insert(0, "  " + kn + ": " + str(val))
        for kn, val in wanted.items():
            if kn in prefer or val is None:
                continue
            body.append("  " + kn + ": " + str(val))

    new_lines = lines[: start + 1] + body + lines[end:]
    out = "\n".join(new_lines)
    if not out.endswith("\n"):
        out += "\n"
    try:
        path.write_text(out, encoding="utf-8")
    except OSError:
        return False, "could not write _hosts.yaml"
    return True, ""


def hosts_put(data: dict) -> tuple[int, dict | None, str]:
    if not isinstance(data, dict):
        return 400, None, "bad body"
    slug = host_slug(str(data.get("host") or ""))
    if not slug:
        return 400, None, "bad host"
    host = discover_hosts().get(slug)
    if host is None:
        return 400, None, "no such host"
    what = str(data.get("what") or "shell").strip().lower() or "shell"
    if what in ("meta", "yaml"):
        show_arg = None
        pin_arg = "__omit__"
        if "show" in data:
            raw_show = data.get("show")
            if isinstance(raw_show, bool):
                show_arg = raw_show
            else:
                parsed = _parse_show_flag(str(raw_show))
                if parsed is None:
                    return 400, None, "bad show"
                show_arg = parsed
        if "pin" in data:
            raw_pin = data.get("pin")
            if raw_pin is None or raw_pin is False:
                pin_arg = None
            elif isinstance(raw_pin, bool) and raw_pin is True:
                pins_now = host_pin_map()
                pin_arg = (max(pins_now.values()) + 1) if pins_now else 1
            else:
                try:
                    pin_arg = int(raw_pin)
                except (TypeError, ValueError):
                    return 400, None, "bad pin"
        if show_arg is None and pin_arg == "__omit__":
            return 400, None, "need show or pin"
        with LBR_LOCK:
            ok, err = hosts_yaml_update(slug, show=show_arg, pin=pin_arg)
        if not ok:
            return 500, None, err or "yaml update failed"
        return hosts_get(slug)
    if what in ("disconnect", "unhook"):
        if (host.kind or "go") != "roam":
            return 400, None, "not a roam host"
        with LBR_LOCK:
            ok, err = hosts_yaml_update(slug, drop_block=True)
        if not ok:
            return 500, None, err or "disconnect failed"
        return hosts_get("")
    if what in ("roam", "source"):
        if (host.kind or "go") != "roam":
            return 400, None, "not a roam host"
        keys: dict = {"kind": "roam"}
        touched = False
        if "source" in data or "path" in data or "folder" in data:
            source_raw = str(
                data.get("source") or data.get("path") or data.get("folder") or ""
            )
            root = roam_source_path(source_raw)
            if root is None:
                return 400, None, "need a source folder"
            keys["source"] = yaml_source_scalar(str(root))
            touched = True
        if "title" in data:
            title = str(data.get("title") or "").strip()
            keys["title"] = yaml_scalar(title) if title else yaml_scalar(slug)
            touched = True
        env_raw = None
        if "environment" in data:
            env_raw = data.get("environment")
        elif "env" in data:
            env_raw = data.get("env")
        elif "coat" in data:
            env_raw = data.get("coat")
        if env_raw is not None:
            env = env_name(str(env_raw or "")) or ""
            keys["environment"] = env if env else None
            touched = True
        if not touched:
            return 400, None, "need source, title, or environment"
        with LBR_LOCK:
            ok, err = hosts_yaml_update(slug, set_keys=keys)
        if not ok:
            return 500, None, err or "yaml update failed"
        return hosts_get(slug)
    if what == "letter":
        body = str(data.get("body") if data.get("body") is not None else "")
        body = body.replace("\r\n", "\n").replace("\r", "\n")
        if len(body) > README_MAX:
            return 413, None, "room letter too long"
        dest = readme_dest_for_folder(host.root)
        if dest is None:
            return 400, None, "no letter path"
        with LBR_LOCK:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(body, encoding="utf-8")
        return hosts_get(slug)
    if what != "shell":
        return 400, None, "bad what"
    headers = str(data.get("headers") if data.get("headers") is not None else "")
    headers = headers.replace("\r\n", "\n").replace("\r", "\n")
    shell = shell_path(host.root)
    with LBR_LOCK:
        try:
            old = shell.read_text(encoding="utf-8") if shell.is_file() else ""
        except OSError:
            old = ""
        _old_h, old_body = split_note(old)
        if data.get("markdown") is None:
            markdown = old_body
        else:
            markdown = str(data.get("markdown") or "")
        markdown = markdown.replace("\r\n", "\n").replace("\r", "\n")
        if len(headers) + len(markdown) > README_MAX:
            return 413, None, "shell too long"
        live = file_crate(shell) if shell.is_file() else ""
        if not live:
            live = str(parse_fm(old)[0].get("crate") or "").strip()
        text = join_note(headers, markdown)
        if live:
            text = force_crate_line(text, live)
        shell.parent.mkdir(parents=True, exist_ok=True)
        write_note(shell, text)
        mint = not live
    if mint:
        ensure_crate(shell)
    return hosts_get(slug)


def hosts_create(title_raw: str = "", slug_raw: str = "", template_raw: str = "") -> tuple[int, dict | None, str]:
    """Mint a new go.* host under ~hosts with shell + room letter."""
    title = (title_raw or "").strip()
    raw_slug = (slug_raw or "").strip()
    if not raw_slug and title:
        rough = re.sub(r"[^A-Za-z0-9_-]+", "-", title.lower()).strip("-_")
        raw_slug = rough
    slug = host_slug(raw_slug)
    if not slug:
        return 400, None, "need a go name (letters, numbers, dot, - _)"
    if slug in RESERVED_HOST_SLUGS:
        return 400, None, "reserved host name"
    if discover_hosts().get(slug) is not None:
        return 409, None, POCKET_SCHEME + "." + slug + " already exists"
    root = (HOSTS_ROOT / slug).resolve()
    try:
        root.relative_to(HOSTS_ROOT.resolve())
    except ValueError:
        return 400, None, "bad host path"
    if root.exists():
        return 409, None, POCKET_SCHEME + "." + slug + " already exists"
    if not title:
        title = slug
    crate = mint_crate_id()
    index_text = (
        "---\n"
        "crate: " + crate + "\n"
        "title: " + yaml_scalar(title) + "\n"
        "---\n\n"
        "{{.mast}}" + title + "\n\n"
        "{{doors}}\n"
    )
    with LBR_LOCK:
        try:
            root.mkdir(parents=True, exist_ok=False)
            (root / INDEX_NAME).write_text(index_text, encoding="utf-8")
        except FileExistsError:
            return 409, None, POCKET_SCHEME + "." + slug + " already exists"
        except OSError:
            return 500, None, "could not create host"
    try:
        mint_zone_room_letter(root, title=title, env=slug)
    except Exception:
        pass
    tid = (template_raw or "").strip().lower()
    if tid in TEMPLATE_IDS:
        templates_apply(POCKET_SCHEME + "." + slug, tid, mode="new", env_raw=slug, title_raw=title)
    return hosts_get(slug)


def _search_low(text: str) -> str:
    """Lowercase that keeps string positions aligned with the original."""
    low = text.lower()
    if len(low) == len(text):
        return low
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


def _search_plain(body: str) -> str:
    s = _SEARCH_COMMENT_RE.sub(" ", body or "")
    s = _SEARCH_DIRECTIVE_RE.sub(" ", s)
    s = _SEARCH_FENCE_RE.sub(" ", s)
    s = _SEARCH_WIKI_RE.sub(lambda m: (m.group(2) or m.group(1) or ""), s)
    s = _SEARCH_MDLINK_RE.sub(lambda m: m.group(1) or "", s)
    s = _SEARCH_TAG_RE.sub(" ", s)
    s = _SEARCH_MARK_RE.sub("", s)
    s = _SEARCH_EMPH_RE.sub("", s)
    s = html.unescape(s)
    return _SEARCH_WS_RE.sub(" ", s).strip()


def _search_hosts() -> list[Host]:
    """Searchable hosts in discover order, one per root (first wins)."""
    try:
        hosts_root = HOSTS_ROOT.resolve()
    except OSError:
        return []
    out: list[Host] = []
    seen: set[str] = set()
    try:
        shown = host_show_map()
    except Exception:
        shown = {}
    for host in discover_hosts().values():
        name = str(host.name or "").strip().lower()
        if not name or str(host.kind or "go").strip().lower() != "go":
            continue
        if name in CODES_HOST_SLUGS or name in CODES_LEGACY_SLUGS:
            continue
        if not SEARCH_INCLUDE_UNSHOWN_HOSTS and shown.get(name) is False:
            continue
        try:
            root = host.root.resolve()
            if not root.is_dir():
                continue
            root.relative_to(hosts_root)
        except (OSError, ValueError):
            continue
        if root == hosts_root:
            continue
        try:
            if is_codes_host(host):
                continue
        except Exception:
            continue
        key = str(root).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(host)
    return out


def _search_read_row(host: Host, root: Path, path_s: str) -> dict | None:
    p = Path(path_s)
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    meta, body = parse_fm(text)
    try:
        rel_file = p.relative_to(root).as_posix()
    except ValueError:
        return None
    name_low = p.name.lower()
    folder_rel = p.parent.relative_to(root).as_posix() if p.parent != root else ""
    if folder_rel == ".":
        folder_rel = ""
    is_folder_page = name_low in _SEARCH_FOLDER_NAMES
    rd_pkg = name_low in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(p.parent)  # ROSEDOC_SEARCH: the package is the page
    if rd_pkg:
        rel = p.parent.relative_to(root).as_posix()
        folder_rel = p.parent.parent.relative_to(root).as_posix() if p.parent.parent != root else ""
        title = (str(_rd.read_marker(p.parent).get("title") or "").strip()
                 or str(meta.get("title") or "").strip() or p.parent.name[: -len(_rd.SUFFIX)])
    elif is_folder_page:
        rel = folder_rel
        title = str(meta.get("title") or "").strip() or (p.parent.name if rel else (host.title or host.name))
    else:
        rel = rel_file[:-3] if rel_file.lower().endswith(".md") else rel_file
        title = str(meta.get("title") or "").strip() or p.stem
    address = format_pocket(host.name, rel).rstrip("/") if rel else format_pocket(host.name)
    href = "/?h=" + quote(host.name)
    if rel:
        href += "&p=" + quote(rel, safe="/")
    meta_bits = []
    for k, v in meta.items():
        kl = str(k).strip().lower()
        if kl in CODEWORD_KEYS or kl == "crate":
            continue
        vs = str(v or "").strip()
        if vs:
            meta_bits.append(vs)
    plain = _search_plain(body)
    codeword = meta_codeword(meta) if name_low in _SEARCH_SHELL_NAMES else ""
    return {
        "host": host.name,
        "host_title": host.title or host.name,
        "rel": rel,
        "folder": folder_rel,
        "file_is_shell": name_low in _SEARCH_SHELL_NAMES,
        "title": title,
        "title_low": _search_low(title),
        "address": address,
        "addr_low": address.lower(),
        "href": href,
        "crate": norm_crate(str(meta.get("crate") or "")) or (norm_crate(rosedoc_crate(p.parent)) if rd_pkg else ""),  # ROSEDOC parity
        "meta_low": _search_low(" \u00b7 ".join(meta_bits)),
        "body": plain,
        "body_low": _search_low(plain),
        "hidden": note_list_hidden(meta),
        "codeword": codeword,
        "where": "",
        "rd": str(p.parent) if rd_pkg else "",
    }


# ROSEDOC_SEARCH 20261015: extra search rows for a rosedoc package's other parts, all
# pointing at the package page and saying where the hit was. Cached on the parts' stamps.
_RD_SEARCH_PARTS = (_rd.MARKER, _rd.NOTES, _rd.CU, _rd.META)


def _rd_search_stamp(folder: Path) -> tuple:
    out = []
    for part in _RD_SEARCH_PARTS:
        try:
            st = (folder / part).stat()
            out.append((part, st.st_mtime_ns, st.st_size))
        except OSError:
            out.append((part, 0, 0))
    return tuple(out)


def _rd_flat_values(obj, skip: set[str]) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in skip:
                continue
            out.extend(_rd_flat_values(v, skip))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_rd_flat_values(v, skip))
    elif obj is not None and not isinstance(obj, bool):
        s = str(obj).strip()
        if s:
            out.append(s)
    return out


def _rd_search_rows(base: dict) -> list[dict]:
    folder = Path(base["rd"])

    def row(where: str, text: str, note_id: str = "", note_title: str = "") -> dict:
        r = dict(base)
        plain = " ".join((text or "").split())
        r.update({"where": where, "body": plain, "body_low": _search_low(plain), "meta_low": "", "rd": "",
                  "note_id": note_id, "note_title": note_title})
        return r

    rows: list[dict] = []
    for n in _rd.read_notes(folder):
        t = str(n.get("title") or "").strip()
        bits = [t, str(n.get("classification") or "").strip(), str(n.get("body") or "").strip()]
        nid = str(n.get("note_id") or "")
        rows.append(row("note: " + (t or nid), " · ".join(b for b in bits if b), nid, t or nid))
    words = [str(t.get("id") or t.get("leaf") or "").strip() for t in (_rd.read_cu(folder).get("thoughts") or []) if isinstance(t, dict)]
    words = [w for w in words if w]
    if words:
        rows.append(row("cu", ", ".join(words)))
    skip = {"house", "pocket", "crate", "type", "id", "at"}
    for house, sec in _rd.read_meta(folder).items():
        vals = _rd_flat_values(sec, skip)
        if vals:
            rows.append(row("meta: " + str(house), " · ".join(vals)))
    mt = str(_rd.read_marker(folder).get("title") or "").strip()
    if mt and _search_low(mt) != base["title_low"]:
        rows.append(row("title", mt))
    return [r for r in rows if r["body"]]


def _search_lock_for(row: dict, locks: dict) -> tuple[str, str] | None:
    """Nearest codeword shell walking up from the note's folder (like find_codeword_lock)."""
    host = row["host"]
    folder = row["folder"]
    while True:
        cw = locks.get((host, folder))
        if cw:
            return folder, cw
        if not folder:
            return None
        folder = folder.rsplit("/", 1)[0] if "/" in folder else ""


def _search_terms(q: str) -> list[str]:
    terms: list[str] = []
    for m in _SEARCH_TERM_RE.finditer(q or ""):
        t = _SEARCH_WS_RE.sub(" ", (m.group(1) if m.group(1) is not None else m.group(2)) or "").strip()
        t = t.strip('"').strip()
        if t:
            tl = _search_low(t)
            if tl not in terms:
                terms.append(tl)
    return terms[:12]


def _search_marks(low: str, terms: list[str], lo: int = 0, hi: int | None = None) -> list[list[int]]:
    hi = len(low) if hi is None else hi
    spans: list[list[int]] = []
    for t in terms:
        start = lo
        while True:
            i = low.find(t, start, hi)
            if i < 0:
                break
            spans.append([i, len(t)])
            start = i + max(1, len(t))
            if len(spans) > 60:
                break
    spans.sort()
    merged: list[list[int]] = []
    for s, n in spans:
        if merged and s <= merged[-1][0] + merged[-1][1]:
            end = max(merged[-1][0] + merged[-1][1], s + n)
            merged[-1][1] = end - merged[-1][0]
        else:
            merged.append([s, n])
    return merged


def _search_snippet(row: dict, terms: list[str], width: int = 160) -> tuple[str, list[list[int]]]:
    body = row["body"]
    low = row["body_low"]
    if not body:
        return "", []
    first = -1
    for t in terms:
        i = low.find(t)
        if i >= 0 and (first < 0 or i < first):
            first = i
    if first < 0:
        start = 0
    else:
        start = max(0, first - width // 3)
        if start <= 24:
            start = 0
        else:
            sp = body.rfind(" ", start - 24, start)
            start = sp + 1 if sp >= 0 else start
    end = min(len(body), start + width)
    if end < len(body):
        sp = body.find(" ", end, min(len(body), end + 20))
        end = sp if sp >= 0 else end
    lead = "\u2026" if start > 0 else ""
    tail = "\u2026" if end < len(body) else ""
    marks = [[s - start + len(lead), n] for s, n in _search_marks(low, terms, start, end)]
    return lead + body[start:end] + tail, marks


def search_run(q: str, limit: int = 20, unlocked: set[str] | None = None) -> dict:
    t0 = time.perf_counter()
    terms = _search_terms(q)
    limit = max(1, min(100, int(limit or 20)))
    if not terms:
        return {"q": q, "terms": [], "items": [], "total": 0, "ms": 0.0}
    idx = _search_index_ready()
    locks = idx.get("locks") or {}
    unlocked = unlocked or set()
    whole = " ".join(terms)
    lock_memo: dict[tuple[str, str], bool] = {}
    scored: list[tuple] = []
    for row in idx.get("rows") or []:
        if row["hidden"]:
            continue
        tl = row["title_low"]
        al = row["addr_low"]
        ml = row["meta_low"]
        bl = row["body_low"]
        worst = 0
        hits = 0
        ok = True
        for t in terms:
            if t in tl:
                tier = 2
            elif t in al:
                tier = 3
            elif t in ml:
                tier = 4
            elif t in bl:
                tier = 5
            else:
                ok = False
                break
            worst = max(worst, tier)
            hits += bl.count(t) if len(t) > 1 else 0
        if not ok:
            continue
        if tl == whole:
            worst = 0
        elif tl.startswith(whole):
            worst = 1
        lk = (row["host"], row["folder"])
        locked = lock_memo.get(lk)
        if locked is None:
            lock = _search_lock_for(row, locks)
            locked = bool(lock) and cw_token(row["host"], lock[0], lock[1]) not in unlocked
            lock_memo[lk] = locked
        if locked:
            continue
        scored.append((worst, -min(hits, 999), len(tl), al, row))
    scored.sort(key=lambda x: x[:4])
    # ROSEDOC_SEARCH_SUBS 20261015: one result per page; matching rosedoc notes ride under it
    # as sub-results, other rosedoc part hits (cu, meta) become an "also in" line.
    groups: dict[str, dict] = {}
    order: list[str] = []
    for worst, _h, _n, _a, row in scored:
        g = groups.get(row["href"])
        if g is None:
            g = groups[row["href"]] = {"main": None, "worst": worst, "notes": [], "also": []}
            order.append(row["href"])
        if row.get("note_id"):
            g["notes"].append(row)
        elif g["main"] is None:
            g["main"] = row
        elif row.get("where") and row["where"] not in g["also"]:
            g["also"].append(row["where"])
    items: list[dict] = []
    total = len(order)
    for href in order[:limit]:
        g = groups[href]
        worst = g["worst"]
        row = g["main"]
        only_notes = row is None
        if only_notes:
            row = g["notes"][0]
        subs = []
        for nr in g["notes"][:25]:
            s_snip, s_marks = _search_snippet(nr, terms, 120)
            subs.append({
                "title": nr.get("note_title") or "",
                "title_marks": _search_marks(_search_low(nr.get("note_title") or ""), terms),
                "note_id": nr["note_id"],
                "href": href + "&note=" + quote(nr["note_id"]) + "#" + quote(nr["note_id"]),
                "snippet": s_snip,
                "marks": s_marks,
            })
        if only_notes:
            snip, marks = "", []
        else:
            snip, marks = _search_snippet(row, terms)
        items.append(
            {
                "title": row["title"],
                "title_marks": _search_marks(row["title_low"], terms),
                "address": row["address"],
                "href": row["href"],
                "host": row["host"],
                "host_title": row["host_title"],
                "crate": row["crate"],
                "snippet": snip,
                "marks": marks,
                "tier": worst,
                "where": "" if only_notes else (row.get("where") or ""),
                "subs": subs,
                "also": g["also"],
            }
        )
    ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {"q": q, "terms": terms, "items": items, "total": total, "ms": ms}
