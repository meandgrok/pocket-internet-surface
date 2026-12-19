"""OIX component: routes_http. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def blank_home_qs(qs: dict) -> bool:
    for k in qs:
        if k == "_cb":
            continue
        return False
    return True


def tps_filters_from_qs(qs: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    f = unquote((qs.get("f") or [""])[0]).strip().lower()
    v = unquote((qs.get("v") or [""])[0]).strip()
    if f in TPS_FILTER_KEYS and v:
        out[f] = v
    for k in TPS_FILTER_KEYS:
        val = unquote((qs.get(k) or [""])[0]).strip()
        if val:
            out[k] = val
    return out


def tps_qs_is_report(qs: dict) -> bool:
    mouth = unquote((qs.get("m") or [""])[0]).strip().lower()
    if mouth != "tps":
        return False
    if "f" in qs:
        return True
    return any(k in qs for k in TPS_FILTER_KEYS)


def catalog_from_qs(qs: dict) -> tuple[str, str, str, str]:
    mouth = mouth_canon(unquote((qs.get("m") or ["librarian"])[0]).strip().lower() or "librarian")
    label = unquote((qs.get("f") or [""])[0]).strip()
    value = unquote((qs.get("v") or [""])[0]).strip()
    binning = unquote((qs.get("bin") or [""])[0]).strip().lower()
    return mouth, label, value, binning


def catalog_qs_is_report(qs: dict) -> bool:
    mouth, label, value, _binning = catalog_from_qs(qs)
    if mouth not in ("librarian", "detective", "tps", "developer"):
        return False
    return bool(label or value)


def crate_id_from_qs(qs: dict) -> str:
    raw = unquote((qs.get("k") or qs.get("crate") or [""])[0])
    return norm_crate(raw)


def crate_qs_is_report(qs: dict) -> bool:
    return bool(crate_id_from_qs(qs))


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self) -> None:
        # CARDS_PHASE2_PERF: GET/HEAD share one memo; writes (POST etc.) stay unmemoized.
        tok = _REQ_MEMO.set(None)
        try:
            super().handle_one_request()
        finally:
            _REQ_MEMO.reset(tok)

    def parse_request(self) -> bool:
        ok = super().parse_request()
        if ok and str(getattr(self, "command", "") or "").upper() in ("GET", "HEAD"):
            _REQ_MEMO.set({})
        return ok

    def log_message(self, fmt: str, *args) -> None:
        print("[pocket-go]", args[0] if args else fmt)

    def send_html(
        self,
        blob: bytes,
        code: int = 200,
        *,
        set_cookies: list[str] | None = None,
    ) -> None:
        # TAGS_PLAIN 20261009: Emporium tag pages get the small plain/emporium toggle
        tog = getattr(self, "_tags_toggle", "")
        if tog and code == 200:
            self._tags_toggle = ""
            # TAGS_TOGGLE 20261010: first thing inside the host page's <main>, in a
            # zero-height dock, so it rides the shell content and never the chrome.
            mark = b'<main id="browserWindow">'
            at = blob.find(mark)
            if at != -1:
                at += len(mark)
                blob = blob[:at] + b'<div class="tags-view-dock">' + tog.encode("utf-8") + b"</div>" + blob[at:]
            else:
                end = blob.lower().rfind(b"</body>")
                if end != -1:
                    blob = blob[:end] + tog.encode("utf-8") + blob[end:]
            set_cookies = list(set_cookies or []) + list(getattr(self, "_tags_cookies", []) or [])
            self._tags_cookies = []
        desk = getattr(self, "_cb_desk", "")
        if desk and code == 200:
            self._cb_desk = ""
            blob = cb_desk_inject(blob, desk.encode("utf-8"))
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for raw in set_cookies or []:
            if raw:
                self.send_header("Set-Cookie", raw)
        self.end_headers()
        self.wfile.write(blob)

    def cw_unlocked_tokens(self) -> set[str]:
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", "") or "")
        except Exception:
            return set()
        morsel = jar.get(CW_COOKIE)
        if not morsel:
            return set()
        return {t for t in str(morsel.value or "").split(".") if t and t.isalnum()}

    def cw_cookie_header(self, tokens: set[str], *, clear: bool = False) -> str:
        if clear or not tokens:
            return f"{CW_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
        # stable order, cap length
        joined = ".".join(sorted(tokens)[-24:])
        return (
            f"{CW_COOKIE}={joined}; Path=/; Max-Age={CW_COOKIE_MAX_AGE}; "
            "HttpOnly; SameSite=Lax"
        )

    def send_redirect(self, location: str, *, set_cookies: list[str] | None = None) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        for raw in set_cookies or []:
            if raw:
                self.send_header("Set-Cookie", raw)
        self.end_headers()

    def maybe_send_codeword_gate(self, target: Path, rel: str) -> bool:
        """If this place is locked and cookie lacks the unlock, send gate HTML. True = gated."""
        lock = find_codeword_lock(target)
        if not lock:
            return False
        shell_rel, codeword = lock
        host = active_host()
        token = cw_token(host, shell_rel, codeword)
        if token in self.cw_unlocked_tokens():
            return False
        title = "locked"
        self.send_html(
            codeword_gate_page(
                title=title, rel=rel, wrong=False, here=target, shell_rel=shell_rel
            )
        )
        return True

    def remember_desk(self) -> None:
        href = desk_href_from_url(self.path)
        if href:
            last_save(href)

    def send_bytes(self, blob: bytes, ctype: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(blob)

    def send_style(self, path: str) -> None:
        name = unquote(path[len("/styles/") :])
        name = name.replace("\\", "/").lstrip("/")
        if ".." in name.split("/"):
            self.send_error(404)
            return
        # local font files: /styles/fonts/Name.ttf
        if name.lower().startswith("fonts/"):
            font_name = name.split("/", 1)[1]
            if "/" in font_name or "\\" in font_name:
                self.send_error(404)
                return
            ext = Path(font_name).suffix.lower()
            mime = {
                ".ttf": "font/ttf",
                ".otf": "font/otf",
                ".woff": "font/woff",
                ".woff2": "font/woff2",
            }.get(ext)
            if not mime:
                self.send_error(404)
                return
            target = (STYLES / "fonts" / font_name).resolve()
            try:
                target.relative_to((STYLES / "fonts").resolve())
            except ValueError:
                self.send_error(404)
                return
            if not target.is_file():
                self.send_error(404)
                return
            self.send_bytes(target.read_bytes(), mime)
            return
        if "/" in name or "\\" in name or not name.lower().endswith(".css"):
            self.send_error(404)
            return
        stem = env_name(name)
        if not stem:
            self.send_error(404)
            return
        target = (STYLES / f"{stem}.css").resolve()
        try:
            target.relative_to(STYLES.resolve())
        except ValueError:
            self.send_error(404)
            return
        if not target.is_file():
            self.send_error(404)
            return
        self.send_bytes(target.read_bytes(), "text/css; charset=utf-8")

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path == "/api/health":
            payload = {
                "ok": True,
                "sku": SKU,
                "service": "pocket-go",
                "port": PORT,
                "start": str(HOSTS_ROOT / START_NAME),
                "hosts": sorted(discover_hosts().keys()),
            }
            self.send_bytes(
                json.dumps(payload).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return

        if u.path == "/api/cu/vocab":  # CU_SUGGEST 20261010
            self.send_bytes(
                json.dumps(cu_vocab()).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/codelook":
            qs = parse_qs(u.query)
            host_name, rel = parse_request_pocket(qs)
            code_q = unquote((qs.get("code") or [""])[0]).strip()
            host = get_host(host_name) if host_name else None
            if host is None and not host_name:
                host = codes_host()
            if host is None:
                self.send_bytes(
                    b'<div class="codelook taglook-empty">unknown host</div>',
                    "text/html; charset=utf-8",
                    404,
                )
                return
            with using_host(host):
                target = safe_rel(rel) if rel else None
                meta: dict = {}
                if target is not None and target.is_file():
                    try:
                        raw = target.read_text(encoding="utf-8", errors="replace")
                        meta, _body = parse_fm(raw)
                    except OSError:
                        meta = {}
                elif target is not None and target.is_dir():
                    shell = shell_path(target)
                    if shell.is_file():
                        try:
                            raw = shell.read_text(encoding="utf-8", errors="replace")
                            meta, _body = parse_fm(raw)
                        except OSError:
                            meta = {}
                gate_target = target if target is not None else active_vault()
                lock = find_codeword_lock(gate_target)
                if lock:
                    shell_rel, codeword = lock
                    token = cw_token(active_host(), shell_rel, codeword)
                    if token not in self.cw_unlocked_tokens():
                        self.send_bytes(
                            b'<div class="codelook taglook-empty">locked</div>',
                            "text/html; charset=utf-8",
                            403,
                        )
                        return
                if code_q:
                    meta = dict(meta or {})
                    meta["code"] = code_q
                    if not str(meta.get("kind") or "").strip():
                        meta["kind"] = "code"
                html_out = code_look_block(rel or "", meta)
                if not html_out:
                    html_out = (
                        '<div class="codelook taglook-empty">'
                        "nothing has cited this address yet</div>"
                    )
                self.send_bytes(
                    html_out.encode("utf-8"),
                    "text/html; charset=utf-8",
                )
            return

        if u.path == "/api/peoplelook":
            # PEOPLE_CITES_DEFER: the oix.lookup.vens "cited on" block, fetched
            # after first paint (mirrors /api/codelook). Read-only.
            qs = parse_qs(u.query)
            host_name, rel = parse_request_pocket(qs)
            host = get_host(host_name) if host_name else people_host()
            if host is None or host.name != PEOPLE_HOST_SLUG:
                self.send_bytes(
                    b'<div class="peoplelook taglook-empty">unknown host</div>',
                    "text/html; charset=utf-8",
                    404,
                )
                return
            with using_host(host):
                target = safe_rel(rel) if rel else None
                meta: dict = {}
                if target is not None and target.is_file():
                    try:
                        raw = target.read_text(encoding="utf-8", errors="replace")
                        meta, _body = parse_fm(raw)
                    except OSError:
                        meta = {}
                gate_target = target if target is not None else active_vault()
                lock = find_codeword_lock(gate_target)
                if lock:
                    shell_rel, codeword = lock
                    token = cw_token(active_host(), shell_rel, codeword)
                    if token not in self.cw_unlocked_tokens():
                        self.send_bytes(
                            b'<div class="peoplelook taglook-empty">locked</div>',
                            "text/html; charset=utf-8",
                            403,
                        )
                        return
                html_out = people_look_block(rel or "", meta)
                if not html_out:
                    html_out = '<div class="peoplelook taglook-empty">not cited yet</div>'
                self.send_bytes(
                    html_out.encode("utf-8"),
                    "text/html; charset=utf-8",
                )
            return

        if u.path == "/api/been":
            self.send_bytes(
                json.dumps({"been": been_load()}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/jumps":
            disk, jumps = jumps_load()
            self.send_bytes(
                json.dumps({"jumps": jumps, "disk": disk}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/last":
            self.send_bytes(
                json.dumps({"href": last_load()}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/hosts":
            qs = parse_qs(u.query)
            host = unquote((qs.get("host") or qs.get("h") or [""])[0])
            code, obj, err = hosts_get(host)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/search":
            # GO_SEARCH: read-only pocket-wide search (no desk memory, no writes).
            qs = parse_qs(u.query)
            q = (qs.get("q") or qs.get("find") or [""])[0]
            try:
                lim = int((qs.get("limit") or ["20"])[0] or 20)
            except (TypeError, ValueError):
                lim = 20
            try:
                obj = search_run(q, lim, self.cw_unlocked_tokens())
                code = 200
            except Exception as exc:  # never take the bar down with a search bug
                obj, code = {"error": str(exc)[:200], "items": [], "total": 0}, 500
            self.send_bytes(
                json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/crates/search":
            qs = parse_qs(u.query)
            q = unquote((qs.get("q") or qs.get("query") or [""])[0])
            mode = unquote((qs.get("mode") or ["all"])[0])
            lim_raw = (qs.get("limit") or qs.get("n") or ["40"])[0]
            try:
                lim = int(lim_raw or 40)
            except (TypeError, ValueError):
                lim = 40
            code, obj, err = crates_search(q, lim, mode)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/templates":
            self.send_bytes(
                json.dumps({"templates": templates_list()}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/help":
            qs = parse_qs(u.query)
            page = unquote((qs.get("page") or qs.get("p") or [""])[0])
            code, obj, err = help_get(page)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path in ("/api/readme", "/api/rules"):
            qs = parse_qs(u.query)
            pocket = unquote((qs.get("p") or [""])[0])
            code, obj, err = readme_get(pocket)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path in ("/api/librarian/lore", "/api/detective/lore", "/api/agent/lore", "/api/charlie/lore", "/api/tps/lore", "/api/developer/lore"):
            mouth = u.path.split("/")[2]
            code, obj, err = catalog_lore_list(mouth)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path in ("/api/librarian/suggest", "/api/detective/suggest", "/api/agent/suggest", "/api/charlie/suggest", "/api/developer/suggest"):
            mouth = u.path.split("/")[2]
            self.send_bytes(
                json.dumps(suggest_get(mouth)).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/tps/suggest":
            self.send_bytes(
                json.dumps({"titles": tps_suggest_load()}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/cards/lore":
            qs = parse_qs(u.query)
            faces_raw = (qs.get("faces") or qs.get("face") or ["0"])[0]
            faces = str(faces_raw).strip().lower() in ("1", "true", "yes", "on")
            code, obj, err = cards_lore_list(faces=faces)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/cards/search":
            qs = parse_qs(u.query)
            q = unquote((qs.get("q") or qs.get("lore") or qs.get("query") or [""])[0])
            hits = lore_search_notes(q)
            self.send_bytes(
                json.dumps({"q": q, "hits": hits, "n": len(hits)}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/cards":
            qs = parse_qs(u.query)
            pocket = unquote((qs.get("p") or [""])[0])
            code, obj, err = cards_shelf_get(pocket)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/tps":
            qs = parse_qs(u.query)
            pocket = unquote((qs.get("p") or [""])[0])
            code, obj, err = shelf_get("tps", pocket)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path in CATALOG_API:
            qs = parse_qs(u.query)
            pocket = unquote((qs.get("p") or [""])[0])
            code, obj, err = shelf_get(CATALOG_API[u.path], pocket)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path in SHELF_API:
            qs = parse_qs(u.query)
            pocket = unquote((qs.get("p") or [""])[0])
            code, obj, err = shelf_get(SHELF_API[u.path], pocket)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path.startswith("/i/"):
            raw = unquote(u.path[len("/i/") :]).strip("/")
            mats_hit = find_mats_img(raw)
            if mats_hit is not None:
                ctype = IMAGE_TYPE.get(mats_hit.suffix.lower(), "application/octet-stream")
                self.send_bytes(mats_hit.read_bytes(), ctype)
                return
            name, path = split_pocket(raw)
            img_host = get_host(name)
            if img_host is None:
                self.send_error(404)
                return
            with using_host(img_host):
                target = safe_rel(path)
                if (
                    target is None
                    or not target.is_file()
                    or target.suffix.lower() not in IMAGE_EXT
                ):
                    self.send_error(404)
                    return
                ctype = IMAGE_TYPE.get(target.suffix.lower(), "application/octet-stream")
                self.send_bytes(target.read_bytes(), ctype)
            return
        if u.path.startswith("/h/"):
            raw = unquote(u.path[len("/h/") :]).strip("/")
            name, path = split_pocket(raw)
            html_host = get_host(name)
            if html_host is None:
                self.send_error(404)
                return
            with using_host(html_host):
                target = safe_rel(path)
                suf = target.suffix.lower() if target is not None else ""
                if (
                    target is None
                    or not target.is_file()
                    or suf not in HTML_ASSET_TYPE
                ):
                    self.send_error(404)
                    return
                if self.maybe_send_codeword_gate(target, path):
                    return
                try:
                    n = target.stat().st_size
                except OSError:
                    self.send_error(404)
                    return
                if n > HTML_ASSET_MAX:
                    self.send_error(413)
                    return
                ctype = HTML_ASSET_TYPE[suf]
                blob = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(blob)
            return
        if u.path in STATIC:
            ctype, file = STATIC[u.path]
            if not file.is_file():
                self.send_error(404)
                return
            self.send_bytes(file.read_bytes(), ctype)
            return
        if u.path.startswith("/styles/"):
            self.send_style(u.path)
            return
        qs = parse_qs(u.query)
        if u.path == "/" and "find" in qs:
            # GO_SEARCH: `/?find=` virtual results page. Skips remember_desk,
            # sight_stage, crate minting and code chains on purpose.
            self.send_bytes(find_page(qs["find"][0], self.cw_unlocked_tokens()), "text/html; charset=utf-8")
            return
        if u.path == "/" and blank_home_qs(qs) and take_launch_restore():
            dest = last_load()
            if dest and dest != "/":
                self.send_response(302)
                self.send_header("Location", dest)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        legacy_tags = tags_legacy_dest(u.query) if u.path == "/" else ""
        if legacy_tags:
            # TAGS_RENAME: go.code.tags -> go.lookup.tags, same params
            self.send_response(302)
            self.send_header("Location", legacy_tags)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if u.path == "/" and lookup_slug(qs):
            # GO_LOOKUP: built-in go.lookup.meta / go.lookup.crate. Skips remember_desk,
            # sight_stage, crate minting and code chains on purpose (read-only).
            slug = lookup_slug(qs)
            arg = lambda k: (qs.get(k) or [""])[0]  # noqa: E731
            door = get_host(slug)
            if door is not None and str(door.kind or "go").strip().lower() == "go":
                # GO_LOOKUP doors: a real ~hosts/<slug>/_shell.md wears the page through
                # {{metalook}} / {{cratelook}}. Report params ride a ContextVar and are kept
                # out of serve_vault's qs so its crate/catalog report redirects cannot loop.
                state = {
                    "slug": slug,
                    "f": arg("f"),
                    "v": arg("v"),
                    "c": arg("c") or arg("k") or arg("crate"),
                    "unlocked": self.cw_unlocked_tokens(),
                }
                keep = {k: vs for k, vs in qs.items() if k in ("p", "cw", "codeword")}
                keep["h"] = [slug]
                _door_name, door_rel = parse_request_pocket(keep)
                look_tok = _LOOKUP_Q.set(state)
                try:
                    with using_host(door):
                        self.serve_vault(keep, door_rel)
                finally:
                    _LOOKUP_Q.reset(look_tok)
                return
            if slug == LOOKUP_META_SLUG:
                blob = lookup_meta_page(arg("f"), arg("v"), self.cw_unlocked_tokens())
            else:
                blob = lookup_crate_page(arg("c") or arg("k") or arg("crate"), self.cw_unlocked_tokens())
            self.send_bytes(blob, "text/html; charset=utf-8")
            return
        if "sidecar" in qs:
            house = (qs.get("sidecar") or [""])[0].strip().lower()
            house = mouth_canon(house) if house in MOUTH_CANON else house
            if house not in SIDECAR_HOUSES:
                self.send_error(404)
                return
            self.send_html(sidecar_page(house))
            return
        if "card" in qs:
            self.send_html(card_pop_page(qs))
            return
        if crate_qs_is_report(qs):
            if "bay" in qs:
                self.send_html(crate_report_fragment(qs))
                return
            if "h" not in qs and "p" not in qs:
                # GO_LOOKUP: the crate report is the go.lookup.crate page now
                self.send_response(302)
                self.send_header("Location", lookup_crate_href(crate_id_from_qs(qs)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        if "c" in qs or "t" in qs:
            word = (qs.get("c") or qs.get("t") or [""])[0]
            crate = norm_crate(word)
            if crate:
                dest = ("/?k=" + quote(crate) + "&bay=1") if "bay" in qs else crate_href(crate)
                self.send_response(302)
                self.send_header("Location", dest)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            # Hash/tag wiki jumps -> go.tags/{word} (not Charlie report).
            if "h" not in qs and "p" not in qs:
                dest = tag_page_href(word)
                self.send_response(302)
                self.send_header("Location", dest)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        if tps_qs_is_report(qs):
            if "bay" in qs:
                self.send_html(tps_report_fragment(qs))
                return
            if "h" not in qs and "p" not in qs:
                self.send_html(tps_report_page(qs))
                return
        if catalog_qs_is_report(qs):
            mouth, label, value, binning = catalog_from_qs(qs)
            if "bay" in qs:
                self.send_html(catalog_field_fragment(mouth, label, value, binning))
                return
            if "h" not in qs and "p" not in qs:
                if mouth in LOOKUP_MOUTHS:
                    # GO_LOOKUP: meta reports are the go.lookup.meta page now
                    self.send_response(302)
                    self.send_header("Location", lookup_meta_href(label, value))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                self.send_html(catalog_field_page(mouth, label, value, binning))
                return
        host_name, rel = parse_request_pocket(qs)
        host = get_host(host_name)
        if host is None:
            self.send_html(missing_host_page(host_name), 404)
            return
        with using_host(host):
            hunt_tok = None
            lore_tok = None
            era_tok = None
            people_tok = None
            if host.name == "detective":
                q = unquote((qs.get("hunt") or qs.get("q") or [""])[0]).strip()
                hunt_tok = _HUNT_Q.set(q)
            elif host.name == "librarian":
                q = unquote((qs.get("blot") or qs.get("q") or [""])[0]).strip()
                hunt_tok = _HUNT_Q.set(q)
            elif host.name == "developer":
                q = unquote((qs.get("grep") or qs.get("q") or [""])[0]).strip()
                hunt_tok = _HUNT_Q.set(q)
            if host.name == "era" or host.name == EVENT_HOST_SLUG:
                eq = unquote(
                    (qs.get("event") or qs.get("era") or qs.get("q") or [""])[0]
                ).strip()
                era_tok = _ERA_Q.set(eq)
            defer_tok = None
            if host.name == PEOPLE_HOST_SLUG:
                pq = unquote(
                    (qs.get("people") or qs.get("kven") or qs.get("person") or qs.get("q") or [""])[0]
                ).strip()
                people_tok = _PEOPLE_Q.set(pq)
                defer_tok = _PEOPLE_DEFER.set(True)
            lq = unquote((qs.get("lore") or [""])[0]).strip()
            if lq:
                lore_tok = _LORE_Q.set(lq)
            try:
                self.serve_vault(qs, rel)
            finally:
                if hunt_tok is not None:
                    _HUNT_Q.reset(hunt_tok)
                if era_tok is not None:
                    _ERA_Q.reset(era_tok)
                if people_tok is not None:
                    _PEOPLE_Q.reset(people_tok)
                if defer_tok is not None:
                    _PEOPLE_DEFER.reset(defer_tok)
                if lore_tok is not None:
                    _LORE_Q.reset(lore_tok)

    def serve_codebay_view(self, qs: dict, rel_n: str) -> bool:
        """CODEBAY_PLAIN 20261011: True when the plain view was sent. Bureau falls through,
        with its toggle docked into the host page by send_html (self._tags_toggle)."""
        q_view = str((qs.get("view") or [""])[0]).strip().lower()
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", "") or "")
        except Exception:
            pass
        morsel = jar.get(CB_VIEW_COOKIE)
        c_view = str(morsel.value if morsel else "").strip().lower()
        view = q_view if q_view in CB_VIEWS else (c_view if c_view in CB_VIEWS else "bureau")
        cookies: list[str] = []
        if q_view in CB_VIEWS and q_view != c_view:
            cookies.append(f"{CB_VIEW_COOKIE}={q_view}; Path=/; Max-Age=31536000; SameSite=Lax")
        rel_n = (rel_n or "").strip("/")
        base = "/?h=" + quote(active_host() or codes_host_slug()) + ("&p=" + quote(rel_n, safe="/") if rel_n else "")
        plain_href = base + "&view=plain"
        bureau_href = base + "&view=bureau"
        if view == "plain":
            toggle = cb_view_toggle_html("plain", plain_href, bureau_href)
            self.send_html(cb_plain_page(rel_n, toggle), set_cookies=cookies)
            return True
        self._tags_toggle = cb_view_toggle_html("bureau", plain_href, bureau_href, docked=True)
        self._tags_cookies = cookies
        paper = cb_box_paper(rel_n) if rel_n else None
        self._cb_desk = cb_desk_html(rel_n, paper) if paper is not None else ""
        return False

    def serve_codebay_missing(self, rel_n: str) -> bool:
        """CODEBAY 20261011: a box address with nothing on disk shows a start-it door.

        Viewing never mints; the door's click (&touch=) mints the chain of index.md boxes.
        """
        rel_n = (rel_n or "").strip("/")
        if not rel_n:
            return False
        root = active_vault()
        here = root / rel_n
        try:
            if here.exists() or (root / (rel_n + ".md")).exists():
                return False
        except OSError:
            return False
        code = cb_page_code(rel_n, {})
        if not code or cb_parse(code) is None:
            return False
        # the nearest box that does exist dresses the door (bureau shell, tree, coat)
        anc = here.parent
        while anc != root and not anc.is_dir():
            anc = anc.parent
        try:
            anc.relative_to(root)
        except ValueError:
            anc = root
        inner = (
            '<div class="cb-missing-paper"><h1>^' + html.escape(code) + "</h1>"
            + "<p>This box is empty: nothing is on disk at <code>"
            + html.escape(POCKET_SCHEME + "." + active_host() + "/" + rel_n) + "</code> yet.</p>"
            + '<p><a class="chipcode cbcode is-missing" href="' + html.escape(cb_touch_href(code), True)
            + '">start ^' + html.escape(code) + "</a> makes an index.md box at every level.</p></div>"
        )
        meta = {"code": code, "kind": "code", "title": "^" + code}
        wrapped, shell_meta = wrap_in_shell(anc, inner, rel_n, meta)
        env = (shell_meta or {}).get("environment") or "codes"
        self.send_html(
            page(
                "^" + code,
                wrapped,
                accent_for(rel_n, meta),
                folder_crumbs(rel_n),
                pocket_bar(rel_n, True),
                env,
                None,
                here=anc,
                vault=pocket_key(anc),
                body_class="cb-missing-page",
                mark="oix:go",
            )
        )
        return True

    def serve_tags_view(self, qs: dict, rel_n: str) -> bool:
        """TAGS_PLAIN 20261009: True when the plain view was sent.

        Emporium (default) falls through to the normal render; the toggle is
        slipped into that page's HTML by send_html via self._tags_toggle.
        """
        is_word = rel_n.lower().endswith(_rd.SUFFIX) and "/" not in rel_n  # ROSEDOC_WIRE
        if rel_n and not is_word:
            return False
        if is_word and rel_n.lower() in {n.lower() for n in RESERVED_NOTES}:
            return False
        q_view = str((qs.get("view") or [""])[0]).strip().lower()
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", "") or "")
        except Exception:
            pass
        morsel = jar.get(TAGS_VIEW_COOKIE)
        c_view = str(morsel.value if morsel else "").strip().lower()
        view = q_view if q_view in TAGS_VIEWS else (c_view if c_view in TAGS_VIEWS else "emporium")
        cookies: list[str] = []
        if q_view in TAGS_VIEWS and q_view != c_view:
            cookies.append(f"{TAGS_VIEW_COOKIE}={q_view}; Path=/; Max-Age=31536000; SameSite=Lax")
        base = "/?h=" + TAGS_HOST_SLUG + ("&p=" + quote(rel_n, safe="/") if is_word else "")
        plain_href = base + "&view=plain"
        emp_href = base + "&view=emporium"
        if view == "plain":
            target = active_vault() / rel_n / _rd.PAGE if is_word else None  # ROSEDOC_WIRE
            if target is not None and not target.is_file():
                return False
            toggle = tags_view_toggle_html("plain", plain_href, emp_href)
            self.send_html(tags_plain_page(target, toggle, self.cw_unlocked_tokens()), set_cookies=cookies)
            return True
        self._tags_toggle = tags_view_toggle_html("emporium", plain_href, emp_href, floating=True)
        self._tags_cookies = cookies
        return False

    def serve_vault(self, qs: dict, rel: str) -> None:
        self._tags_toggle = ""  # TAGS_PLAIN 20261009
        self._tags_cookies = []
        # Soft clear: /?h=…&p=…&cw=clear drops unlock cookie for this browser.
        cw_q = str((qs.get("cw") or qs.get("codeword") or [""])[0]).strip().lower()
        if cw_q in ("clear", "lock", "reset", "forget"):
            loc = page_href(rel)
            # rebuild without cw=
            pairs = [(k, v) for k, vs in qs.items() for v in vs if k not in ("cw", "codeword")]
            # page_href already encodes host+path; just redirect clean
            self.send_redirect(loc, set_cookies=[self.cw_cookie_header(set(), clear=True)])
            return
        if active_host() == DICT_HOST_SLUG:  # DICTIONARY: &touch=word mints a blank word page
            touch = (qs.get("touch") or [""])[0].strip()
            if touch:
                dest = ensure_dict_page(touch)
                self.send_response(302)
                self.send_header(
                    "Location", dict_page_href(touch) if dest is not None else "/?h=" + DICT_HOST_SLUG
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        if active_host() == PEOPLE_HOST_SLUG and not (qs.get("touch") or [""])[0].strip():
            # CODEBAY 20261011: vens is a window onto the EN bank. Old slip addresses that
            # are not on disk go to the EN box (dash/dot nest: MIS-777 -> EN/MIS/777).
            rel_v = (rel or "").replace(chr(92), "/").strip("/")
            if rel_v.lower().endswith(".md") and "/" not in rel_v and rel_v.lower() not in (
                "index.md", "_shell.md"
            ) and not (active_vault() / rel_v).is_file():
                code = cb_norm("EN-" + rel_v[:-3])
                if code:
                    self.send_response(302)
                    self.send_header("Location", cb_href(code))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
        if active_host() == PEOPLE_HOST_SLUG:  # EN_CITES: &touch=entity mints a blank entity slip
            touch = (qs.get("touch") or [""])[0].strip()
            if touch:
                dest = ensure_en_page(touch)
                root = people_root()
                loc = "/?h=" + quote(PEOPLE_HOST_SLUG)
                if dest is not None and root is not None:
                    try:
                        loc = people_note_href(dest.relative_to(root).as_posix())
                    except ValueError:
                        pass
                self.send_response(302)
                self.send_header("Location", loc)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
        if active_host() == TAGS_HOST_SLUG:
            touch = (qs.get("touch") or [""])[0].strip()
            if touch:
                dest = ensure_tag_page(touch)
                if dest is not None:
                    self.send_response(302)
                    self.send_header("Location", tag_page_href(touch))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
            rel_n = (rel or "").replace(chr(92), "/").strip("/")
            # ROSEDOC_WIRE: word pages are <word>.rosedoc; an old <word>.md link mints and redirects
            if rel_n.lower().endswith(".md") and "/" not in rel_n and rel_n.lower() not in {n.lower() for n in RESERVED_NOTES}:
                if ensure_tag_page(Path(rel_n).stem) is not None:
                    self.send_response(302)
                    self.send_header("Location", tag_page_href(Path(rel_n).stem))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
            if rel_n.lower().endswith(_rd.SUFFIX) and "/" not in rel_n:
                if not _rd.is_rosedoc(active_vault() / rel_n):
                    ensure_tag_page(rel_n[: -len(_rd.SUFFIX)])
            # TAGS_PLAIN 20261009: plain / emporium view (word pages + the tags home)
            if self.serve_tags_view(qs, rel_n):
                return
        if on_codes_host():
            touch = (qs.get("touch") or [""])[0].strip()
            if touch:
                dest = ensure_code_chain(touch)
                if dest is not None:
                    self.send_response(302)
                    self.send_header("Location", cb_href(cb_norm(touch) or touch))  # CODEBAY
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
            rel_n = (rel or "").replace(chr(92), "/").strip("/")
            code = chip_code_from_rel(rel_n)
            if self.serve_codebay_view(qs, rel_n):  # CODEBAY_PLAIN
                return
            if self.serve_codebay_missing(rel_n):
                return
            if code and code_is_held(code):
                want, _is_dir = chip_code_rel(code)  # CODEBAY: no visit mint
                got = rel_n.replace("\\", "/").strip("/")
                if want and got != want:
                    self.send_response(302)
                    self.send_header("Location", chip_code_href(code))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
        if "q" in qs and "hunt" not in qs and "lore" not in qs and "era" not in qs:
            q = qs["q"][0]
            exact, nearby, linked = lookup_wiki(q)
            if len(exact) == 1:
                hit = exact[0]
                rel_hit = wiki_hit_rel(hit)
                self.send_response(302)
                self.send_header("Location", page_href(rel_hit))
                self.end_headers()
                return
            self.send_html(wiki_page(q, exact, nearby, linked))
            self.remember_desk()
            return
        if crate_qs_is_report(qs):
            self.send_response(302)
            self.send_header("Location", lookup_crate_href(crate_id_from_qs(qs)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if tps_qs_is_report(qs):
            self.send_html(tps_report_page(qs))
            return
        if catalog_qs_is_report(qs):
            mouth, label, value, binning = catalog_from_qs(qs)
            if mouth in LOOKUP_MOUTHS:
                self.send_response(302)
                self.send_header("Location", lookup_meta_href(label, value))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self.send_html(catalog_field_page(mouth, label, value, binning))
            return
        if "t" in qs:
            self.send_html(tag_page(qs["t"][0]))
            return
        if not rel:
            start = active_vault() / START_NAME
            if is_lobby() and start.is_file():
                target = start
            else:
                root = active_vault()
                if self.maybe_send_codeword_gate(root, ""):
                    return
                self.send_html(self.index())
                self.remember_desk()
                return
        else:
            target = safe_rel(rel)
            rel_l = rel.lower()
            # SKYSHARED lookup: x.md asked for with x.sky beside it -> x.sky; a bare name tries x.sky, then
            # x.rosedoc, then the old .md / .chip tries below (pages with only .md / rosedoc: as before)
            _twin = page_twin(target)
            if _twin is not None and _twin is not target:
                target, rel = _twin, rel[:-3] + SKY_EXT
            elif (target is None or not target.exists()) and not rel_l.endswith((".md", ".chip", SKY_EXT)):
                for _ext in (SKY_EXT, _rd.SUFFIX):
                    _alt = safe_rel(rel + _ext)
                    if _alt is not None and _alt.exists() and (_ext == SKY_EXT or _rd.is_rosedoc(_alt)):
                        target, rel = _alt, rel + _ext
                        break
            if (target is None or not target.exists()) and not rel_l.endswith(".md"):
                alt = safe_rel(rel + ".md")
                if alt is not None and alt.exists():
                    target = alt
                    rel = rel + ".md"
            if (target is None or not target.exists()) and not rel_l.endswith((".md", ".chip")):
                alt = safe_rel(rel + ".chip")
                if alt is not None and alt.exists():
                    target = alt
                    rel = rel + ".chip"
        if target is None or not target.exists():
            self.send_html(page("missing", "<p>gone.</p>", "#6e6254", rel, pocket_bar(rel), librarian=False), 404)
            return
        _rd_folder = rosedoc_page_of(target)  # ROSEDOC_WIRE: the package renders as its page
        if _rd_folder is not None:
            target = rosedoc_paper(_rd_folder)  # SKYSHARED: file.sky, else file.md
            rel = _rd_folder.relative_to(active_vault()).as_posix()
        if target.is_file() and target.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME, SKY_SHELL, SKY_PAPER}:
            parent = target.parent
            if self.maybe_send_codeword_gate(parent, "" if is_vault_root(parent) else parent.relative_to(active_vault()).as_posix()):
                return
            self.send_html(self.index() if is_vault_root(parent) else self.listing(parent))
            self.remember_desk()
            return
        if target.is_dir():
            if self.maybe_send_codeword_gate(target, rel):
                return
            self.send_html(self.listing(target))
            self.remember_desk()
            return
        if target.suffix.lower() in {".md", ".chip", SKY_EXT}:  # SKYSHARED: .sky pages too
            is_chip = target.suffix.lower() == ".chip"
            if self.maybe_send_codeword_gate(target, rel):
                return
            sight_stage(target)
            if not target.is_file():
                self.send_html(page("gone", "<p>this chip is not cited in the pocket anymore.</p>", "#6e6254", rel, pocket_bar(rel), librarian=False), 404)
                return
            meta, body = read_page_fm(target)  # SKYSHARED: a .sky body comes back marked as Sky
            accent = accent_for(rel, meta)
            body, ed_raws = ed_blocks_mark(body) if not is_chip else (body, [])  # OIX_EDBLOCKS
            inner = fill_slots(
                md_lite(body, target.parent), target.parent, auto=False, crumb_rel=rel, meta=meta
            )
            inner = wear_compost_message(inner, meta, rel)
            inner = ed_blocks_wear(inner, ed_raws, rel)
            if _rd_folder is not None and qs.get("note"):  # ROSEDOC_SEARCH_SUBS: search opened a note
                inner = rosedoc_note_open_html(_rd_folder, unquote(qs["note"][0])) + inner
            inner = fill_uses(inner, page_name(target), target)  # ROSEDOC parity
            if str(meta.get("kind") or "").strip().lower() in {b.kind for b in BLOTTER_BANKS.values()}:
                rec = hunt_record(target)
                if rec:
                    inner = wrap_hunt_open_page(inner, rec)
            # Picture-led Obsidian notes (banner:/cover:) still show art when the
            # shell has no {{cover}} slot â€” common under ~hosts/terminals/AB.
            if (
                not is_chip
                and cover_name(meta)
                and "{{cover}}" not in body
                and "{{jacket}}" not in body
                and "jacket-art" not in inner
                and 'class="jacket"' not in inner
            ):
                lead = jacket_block(meta)
                if lead:
                    inner = lead + inner
            wrapped, shell_meta = wrap_in_shell(target.parent, inner, rel, meta)
            env = dress_environment(target, meta, shell_meta)
            extras = None
            if shell_meta:
                extras = ["/index.css"] if (SYS / "index.css").is_file() else None
            crumb = folder_crumbs(rel)
            card = False if is_chip else is_card_note(meta)
            if card:
                # ENV-STAMP-FIX 20261009: cards no longer carry environment: lorecard, so a host
                # shell coat would win; keep cards on lorecard unless the card names one.
                env = env_name(str(meta.get("environment") or "")) or "lorecard"
            strip = css_hex(card_strip_color(meta)) if card else ""
            if card:
                wrapped = stamp_lorecard_strip(wrapped, meta)
                wrapped = wrap_tray_room(wrapped, target, meta)
            tray_room = card and tray_mouth_of(target)
            body_class = "is-lorecard" if card else ""
            if is_chip:
                body_class = (body_class + " is-chip-guest").strip()
            if tray_room:
                body_class = (body_class + " is-tray-room").strip()
            mark = "oix:card" if card else "oix:go"
            if is_lobby() and target.name.lower() == START_NAME:
                body_class = (body_class + " is-start").strip()
                mark = "oix:start"
            elif is_lobby() and target.name.lower() == RECENT_NAME:
                body_class = (body_class + " is-recent").strip()
                mark = "oix:recent"
            elif is_lobby() and target.name.lower() == ROAM_NAME:
                body_class = (body_class + " is-start is-roam").strip()
                mark = "oix:roam"
            title = str(meta.get("title") or target.stem)
            if is_chip:
                title = str(chip_peek(target).get("name") or "").strip() or title
            self.send_html(
                page(
                    title,
                    wrapped,
                    strip or accent,
                    crumb,
                    pocket_bar(rel),
                    env,
                    extras,
                    here=target.parent,
                    vault=pocket_key(target),
                    chrome=card_chrome(meta) if card else None,
                    strip=strip or None,
                    body_class=body_class,
                    mark=mark,
                    stamps=page_marks_html(meta),
                )
            )
            self.remember_desk()
            return
        if is_html_guest_path(target):
            if self.maybe_send_codeword_gate(target, rel):
                return
            sight_stage(target)
            inner = html_guest_inner(rel, target.name)
            wrapped, shell_meta = wrap_in_shell(target.parent, inner, rel, {})
            env = dress_environment(target, {}, shell_meta)
            extras = None
            if shell_meta:
                extras = ["/index.css"] if (SYS / "index.css").is_file() else None
            crumb = folder_crumbs(rel)
            self.send_html(
                page(
                    target.name,
                    wrapped,
                    accent_for(rel, {}),
                    crumb,
                    pocket_bar(rel),
                    env,
                    extras,
                    here=target.parent,
                    vault=pocket_key(target),
                    body_class="is-chip-guest is-html-guest",
                    mark="oix:go",
                )
            )
            self.remember_desk()
            return
        if is_text_guest_path(target):
            if self.maybe_send_codeword_gate(target, rel):
                return
            sight_stage(target)
            inner = text_guest_inner(target)
            wrapped, shell_meta = wrap_in_shell(target.parent, inner, rel, {})
            env = dress_environment(target, {}, shell_meta)
            extras = None
            if shell_meta:
                extras = ["/index.css"] if (SYS / "index.css").is_file() else None
            crumb = folder_crumbs(rel)
            self.send_html(
                page(
                    target.name,
                    wrapped,
                    accent_for(rel, {}),
                    crumb,
                    pocket_bar(rel),
                    env,
                    extras,
                    here=target.parent,
                    vault=pocket_key(target),
                    body_class="is-chip-guest is-text-guest",
                    mark="oix:go",
                )
            )
            self.remember_desk()
            return
        if target.suffix.lower() == ".canvas":
            if self.maybe_send_codeword_gate(target, rel):
                return
            sight_stage(target)
            self.send_html(canvas_page(target, rel))
            self.remember_desk()
            return
        self.send_html(page("no", "<p>not a note.</p>", "#6e6254", rel, pocket_bar(rel), librarian=False), 415)

    def read_json_body(self, default=None):
        try:
            n = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            n = 0
        if n < 0 or n > 200_000:
            return None, 413
        raw = self.rfile.read(n) if n else b""
        if not raw:
            return default if default is not None else {}, 200
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, 400
        return data, 200

    def send_blot(self, code: int, obj: dict | None, err: str) -> None:
        if obj is None:
            self.send_bytes(
                json.dumps({"error": err}).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        self.send_bytes(
            json.dumps(obj).encode("utf-8"),
            "application/json; charset=utf-8",
            code,
        )

    def do_POST(self) -> None:
        cite_index_bump()  # CITE_CACHE: a write may follow; re-check stamps next lookup
        u = urlparse(self.path)
        if u.path == "/api/mats/img":
            try:
                n = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                n = 0
            if n <= 0 or n > 8 * 1024 * 1024:
                self.send_bytes(
                    json.dumps({"ok": False, "error": "that picture is empty or too large"}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    413 if n > 8 * 1024 * 1024 else 400,
                )
                return
            data = self.rfile.read(n)
            name = unquote(self.headers.get("X-Img-Name") or "image.png")
            src = unquote(self.headers.get("X-Img-From") or "")
            obj = save_mats_img(name, data, src)
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                200 if obj.get("ok") else 400,
            )
            return
        if u.path == "/api/page/block":  # OIX_EDBLOCKS 20261015
            data, status = self.read_json_body({})
            if status != 200 or not isinstance(data, dict):
                self.send_blot(status if status != 200 else 400, None, "bad body")
                return
            st, obj, err = page_block_save(str(data.get("h") or ""), str(data.get("p") or ""),
                                           str(data.get("v") or ""), data.get("i"), str(data.get("body") or ""))
            self.send_blot(st, obj, err)
            return
        if u.path == "/api/page/body":  # OIX_EDITABLE 20261014
            data, status = self.read_json_body({})
            if status != 200 or not isinstance(data, dict):
                self.send_blot(status if status != 200 else 400, None, "bad body")
                return
            st, obj, err = page_body_save(str(data.get("h") or ""), str(data.get("p") or ""),
                                          str(data.get("v") or ""), str(data.get("body") or ""))
            self.send_blot(st, obj, err)
            return
        # Soft codeword unlock — form POST back to the pocket URL (not /api).
        if u.path in ("/", ""):
            qs = parse_qs(u.query)
            try:
                n = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                n = 0
            if 0 < n <= 8_000:
                raw = self.rfile.read(n)
                ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                form: dict = {}
                if ctype in ("", "application/x-www-form-urlencoded"):
                    try:
                        form = parse_qs(raw.decode("utf-8", errors="replace"))
                    except Exception:
                        form = {}
                if form.get("cw_unlock") or "codeword" in form:
                    host_name, rel = parse_request_pocket(qs)
                    host = get_host(host_name)
                    if host is None:
                        self.send_html(missing_host_page(host_name), 404)
                        return
                    guess = unquote((form.get("codeword") or form.get("password") or form.get("lock") or form.get("code") or [""])[0]).strip()
                    with using_host(host):
                        if not rel:
                            target = active_vault()
                        else:
                            target = safe_rel(rel)
                            if target is None:
                                self.send_html(
                                    page("missing", "<p>gone.</p>", "#6e6254", rel, pocket_bar(rel), librarian=False),
                                    404,
                                )
                                return
                            if target.is_file() and target.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                                target = target.parent
                        lock = find_codeword_lock(target)
                        if not lock:
                            self.send_redirect(page_href(rel, is_dir=target.is_dir() if target else False))
                            return
                        shell_rel, codeword = lock
                        if guess == codeword:
                            tokens = self.cw_unlocked_tokens()
                            tokens.add(cw_token(active_host(), shell_rel, codeword))
                            loc = page_href(
                                rel,
                                is_dir=bool(target and target.is_dir()),
                            )
                            self.send_redirect(
                                loc,
                                set_cookies=[self.cw_cookie_header(tokens)],
                            )
                            return
                        self.send_html(
                            codeword_gate_page(
                                title="locked",
                                rel=rel,
                                wrong=True,
                                here=target,
                                shell_rel=shell_rel,
                            )
                        )
                        return
        if u.path == "/api/insert":
            ctype = (self.headers.get("Content-Type") or "").lower()
            if "json" in ctype:
                data, status = self.read_json_body({})
            else:
                try:
                    n = int(self.headers.get("Content-Length", "0") or 0)
                except ValueError:
                    n = 0
                if n < 0 or n > 200_000:
                    self.send_error(413)
                    return
                raw = self.rfile.read(n).decode("utf-8", "replace") if n else ""
                parsed = parse_qs(raw)
                data = {}
                fields = {}
                for k, vs in parsed.items():
                    v = vs[-1] if vs else ""
                    if k.startswith("f_"):
                        fields[k[2:]] = v
                    else:
                        data[k] = v
                data["fields"] = fields
                status = 200
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = insert_post(data)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/rom-launch":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            result = launch_rom(str(data.get("id") or data.get("rom") or ""))
            self.send_bytes(
                json.dumps(result).encode("utf-8"),
                "application/json; charset=utf-8",
                200 if result.get("ok") else 400,
            )
            return
        if u.path == "/api/templates/apply":
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                data = {}
            if not isinstance(data, dict):
                data = {}
            code, obj, err = templates_apply(
                str(data.get("pocket") or data.get("p") or ""),
                str(data.get("template") or data.get("id") or ""),
                str(data.get("mode") or "overwrite"),
                str(data.get("env") or data.get("environment") or ""),
                str(data.get("title") or ""),
            )
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/hosts":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            title = str(data.get("title") or data.get("name") or "").strip()
            slug = str(data.get("slug") or data.get("host") or data.get("go") or "").strip()
            kind = str(data.get("kind") or "go").strip().lower()
            if kind == "roam":
                code, obj, err = hosts_roam_connect(
                    slug,
                    str(data.get("source") or data.get("path") or data.get("folder") or ""),
                    title,
                    str(data.get("environment") or data.get("env") or ""),
                )
            else:
                code, obj, err = hosts_create(title, slug, str(data.get("template") or data.get("layout") or ""))
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path in ("/api/readme", "/api/rules"):
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            what = str(data.get("what") or "").strip().lower()
            if what == "rename":
                code, obj, err = readme_note_rename(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                    str(data.get("which") or data.get("kind") or ""),
                )
            elif what == "folder":
                code, obj, err = readme_folder_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                )
            elif what in ("folder-rename", "rename-folder", "rename_folder"):
                code, obj, err = readme_folder_rename(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                )
            elif what == "shell":
                code, obj, err = readme_shell_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                )
            elif what in ("letter", "readme"):
                code, obj, err = readme_letter_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                )
            else:
                code, obj, err = readme_note_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or data.get("name") or data.get("leaf") or ""),
                )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/cards/lore/faces":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            items = data.get("crates") or data.get("cards") or data.get("items") or []
            if not isinstance(items, list):
                items = []
            code, obj, err = cards_lore_faces(items)
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/cards/lore/attach":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = cards_lore_attach(
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("card") or ""),
                str(data.get("mouth") or data.get("house") or ""),
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/cards/lore/new":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = cards_lore_new(
                str(data.get("mouth") or data.get("tray") or data.get("house") or ""),
                str(data.get("class") or ""),
                str(data.get("title") or ""),
                str(data.get("line") or ""),
                str(data.get("time") if data.get("time") is not None else data.get("tps") or ""),
                str(data.get("maker") or ""),
                str(data.get("pocket") or ""),
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/cards/lore/sync":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            attach_list = data.get("attach") or data.get("add") or []
            detach_list = data.get("detach") or data.get("remove") or []
            if not isinstance(attach_list, list):
                attach_list = []
            if not isinstance(detach_list, list):
                detach_list = []
            code, obj, err = cards_lore_sync(
                str(data.get("pocket") or ""),
                attach_list,
                detach_list,
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in (
            "/api/librarian/lore/attach",
            "/api/detective/lore/attach",
            "/api/agent/lore/attach",
            "/api/charlie/lore/attach",
            "/api/tps/lore/attach",
            "/api/developer/lore/attach",
        ):
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            mouth = u.path.split("/")[2]
            code, obj, err = catalog_lore_attach(
                mouth,
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("card") or ""),
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in ("/api/librarian/lore", "/api/detective/lore", "/api/agent/lore", "/api/charlie/lore", "/api/tps/lore", "/api/developer/lore"):
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            mouth = u.path.split("/")[2]
            code, obj, err = catalog_lore_add(
                mouth,
                str(data.get("pocket") or ""),
                str(data.get("class") or ""),
                str(data.get("title") or ""),
                str(data.get("line") or ""),
                str(data.get("time") if data.get("time") is not None else data.get("tps") or ""),
                str(data.get("onto") or ""),
                str(data.get("maker") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/tps":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = tps_stamp_add(
                str(data.get("pocket") or ""),
                str(data.get("title") or data.get("label") or ""),
                str(
                    data.get("time")
                    if data.get("time") is not None
                    else data.get("at")
                    if data.get("at") is not None
                    else data.get("value")
                    or ""
                ),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in BLOTTER_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            bank = BLOTTER_API[u.path]
            crate = str(data.get("crate") or data.get("slip") or "")
            if crate.strip():
                code, obj, err = hunt_save(
                    str(data.get("pocket") or ""),
                    crate,
                    str(data.get("title") or ""),
                    str(data.get("body") or data.get("thought") or ""),
                    str(data.get("mindset") or data.get("mind") or ""),
                    bank,
                )
            else:
                code, obj, err = hunt_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or ""),
                    str(data.get("body") or data.get("thought") or ""),
                    str(data.get("mindset") or data.get("mind") or ""),
                    bank,
                )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/tps/era" or u.path == "/api/tps/event":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            crate = str(data.get("crate") or data.get("slip") or "")
            sit = str(
                data.get("perspective")
                or data.get("sit")
                or data.get("era")
                or ""
            )
            code = str(data.get("code") or data.get("event") or "")
            if crate.strip():
                code_n, obj, err = era_save(
                    str(data.get("pocket") or ""),
                    crate,
                    str(data.get("title") or ""),
                    str(data.get("body") or data.get("thought") or ""),
                    sit,
                    code,
                )
            else:
                code_n, obj, err = era_add(
                    str(data.get("pocket") or ""),
                    str(data.get("title") or ""),
                    str(data.get("body") or data.get("thought") or ""),
                    sit,
                    code,
                )
            self.send_blot(code_n, obj, err)
            return
        if u.path in CATALOG_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = catalog_field_add(
                CATALOG_API[u.path],
                str(data.get("pocket") or ""),
                str(data.get("type") or ""),
                str(data.get("label") or ""),
                data.get("value"),
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in SHELF_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = shelf_add(
                SHELF_API[u.path],
                str(data.get("pocket") or ""),
                str(data.get("leaf") or ""),
                str(data.get("from") or ""),
                str(data.get("rel") or ""),
                str(data.get("to") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/crate":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = crate_issue(str(data.get("pocket") or ""))
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/bullet":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            idx = data.get("i") if data.get("i") is not None else data.get("index")
            code, obj, err = bullet_toggle(str(data.get("pocket") or ""), idx)
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/table":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            idx = data.get("i") if data.get("i") is not None else data.get("index")
            code, obj, err = table_put(
                str(data.get("pocket") or ""),
                idx,
                str(data.get("markdown") or data.get("table") or data.get("md") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/last":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            href = ""
            if isinstance(data, dict):
                href = str(data.get("href") or "")
            elif isinstance(data, str):
                href = data
            saved = last_save(href)
            self.send_bytes(
                json.dumps({"href": saved}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path == "/api/jumps":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            saved = jumps_save(data)
            self.send_bytes(
                json.dumps({"jumps": saved, "disk": True}).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        if u.path != "/api/been":
            self.send_error(404)
            return
        data, status = self.read_json_body([])
        if status != 200:
            self.send_error(status)
            return
        have = been_load()
        incoming = been_clean(data)
        merged = been_clean(have + incoming)
        saved = been_save(merged)
        self.send_bytes(
            json.dumps({"been": saved}).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def do_PUT(self) -> None:
        cite_index_bump()  # CITE_CACHE: a write may follow; re-check stamps next lookup
        u = urlparse(self.path)
        if u.path in BLOTTER_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            bank = BLOTTER_API[u.path]
            code, obj, err = hunt_save(
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("slip") or ""),
                str(data.get("title") or ""),
                str(data.get("body") or data.get("thought") or ""),
                str(data.get("mindset") or data.get("mind") or ""),
                bank,
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/tps/era" or u.path == "/api/tps/event":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            sit = str(
                data.get("perspective")
                or data.get("sit")
                or data.get("era")
                or ""
            )
            code = str(data.get("code") or data.get("event") or "")
            code_n, obj, err = era_save(
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("slip") or ""),
                str(data.get("title") or ""),
                str(data.get("body") or data.get("thought") or ""),
                sit,
                code,
            )
            self.send_blot(code_n, obj, err)
            return
        if u.path == "/api/hosts":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = hosts_put(data)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path == "/api/help":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            page = str(data.get("page") or data.get("slug") or "").strip()
            body = str(data.get("body") or "")
            code, obj, err = help_put(page, body)
            if obj is None:
                self.send_bytes(
                    json.dumps({"error": err}).encode("utf-8"),
                    "application/json; charset=utf-8",
                    code,
                )
                return
            self.send_bytes(
                json.dumps(obj).encode("utf-8"),
                "application/json; charset=utf-8",
                code,
            )
            return
        if u.path in ("/api/readme", "/api/rules"):
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            what = str(data.get("what") or data.get("face") or "room").strip().lower()
            if what == "coat":
                css_body = data.get("css")
                if css_body is None:
                    css_body = data.get("body")
                if css_body is None:
                    css_body = data.get("leaf") or ""
                code, obj, err = readme_coat_put(
                    str(data.get("pocket") or ""),
                    str(css_body),
                    str(data.get("which") or data.get("source") or ""),
                )
            elif what == "page":
                md = data.get("markdown")
                if md is None:
                    md = data.get("body")
                if md is None:
                    md = data.get("leaf") or ""
                code, obj, err = readme_page_put(
                    str(data.get("pocket") or ""),
                    str(data.get("headers") if data.get("headers") is not None else ""),
                    str(md),
                    str(data.get("which") or data.get("kind") or ""),
                )
            else:
                code, obj, err = readme_put(
                    str(data.get("pocket") or ""),
                    str(data.get("body") if data.get("body") is not None else data.get("leaf") or ""),
                )
            self.send_blot(code, obj, err)
            return
        if u.path in ("/api/librarian/lore", "/api/detective/lore", "/api/agent/lore", "/api/charlie/lore", "/api/tps/lore", "/api/developer/lore"):
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            mouth = u.path.split("/")[2]
            code, obj, err = catalog_lore_update(
                mouth,
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("card") or ""),
                str(data.get("class") or ""),
                str(data.get("title") or ""),
                str(data.get("line") or ""),
                str(data.get("time") if data.get("time") is not None else data.get("tps") or ""),
                str(data.get("maker") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in CATALOG_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            idx = data.get("index") if data.get("index") is not None else data.get("i")
            code, obj, err = catalog_field_update(
                CATALOG_API[u.path],
                str(data.get("pocket") or ""),
                idx,
                str(data.get("type") or ""),
                str(data.get("label") or ""),
                data.get("value"),
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path not in SHELF_API:
            self.send_error(404)
            return
        data, status = self.read_json_body({})
        if status != 200:
            self.send_error(status)
            return
        if not isinstance(data, dict):
            self.send_error(400)
            return
        code, obj, err = shelf_update(
            SHELF_API[u.path],
            str(data.get("pocket") or ""),
            str(data.get("id") or ""),
            str(data.get("leaf") or ""),
        )
        self.send_blot(code, obj, err)

    def do_DELETE(self) -> None:
        cite_index_bump()  # CITE_CACHE: a write may follow; re-check stamps next lookup
        u = urlparse(self.path)
        if u.path in BLOTTER_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            bank = BLOTTER_API[u.path]
            code, obj, err = hunt_drop(
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("slip") or ""),
                bank,
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/tps/era" or u.path == "/api/tps/event":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = era_drop(
                str(data.get("pocket") or ""),
                str(data.get("crate") or data.get("slip") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path == "/api/tps":
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            code, obj, err = tps_stamp_delete(
                str(data.get("pocket") or ""),
                str(data.get("id") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path in CATALOG_API:
            data, status = self.read_json_body({})
            if status != 200:
                self.send_error(status)
                return
            if not isinstance(data, dict):
                self.send_error(400)
                return
            idx = data.get("index") if data.get("index") is not None else data.get("i")
            code, obj, err = catalog_field_delete(
                CATALOG_API[u.path],
                str(data.get("pocket") or ""),
                idx,
                str(data.get("onto") or ""),
            )
            self.send_blot(code, obj, err)
            return
        if u.path not in SHELF_API:
            self.send_error(404)
            return
        data, status = self.read_json_body({})
        if status != 200:
            self.send_error(status)
            return
        if not isinstance(data, dict):
            self.send_error(400)
            return
        code, obj, err = shelf_delete(
            SHELF_API[u.path],
            str(data.get("pocket") or ""),
            str(data.get("id") or ""),
            str(data.get("what") or ""),
        )
        self.send_blot(code, obj, err)

    def index(self) -> bytes:
        return render_folder(active_vault())

    def listing(self, folder: Path) -> bytes:
        return render_folder(folder)
