"""OIX component: cu. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def tag_href(slug: str) -> str:
    crate = norm_crate(str(slug or "").lstrip("#"))
    if crate:
        return crate_href(crate)
    word = tag_slug(slug)
    if not word:
        return "/?h=" + TAGS_HOST_SLUG
    return "/?h=" + TAGS_HOST_SLUG + "&p=" + quote(word + _rd.SUFFIX, safe="/")


def bag_crate(target: Path) -> str:
    """Page crate. Paper first on a folder â€” tagging hangs on the fill."""
    if _rd.is_rosedoc(target):  # ROSEDOC_WIRE: the package is its page
        target = target / _rd.PAGE
    if target.is_dir():
        start = lobby_start(target)
        if start is not None:
            return file_crate(start)
        for name in (PAPER_NAME, INDEX_NAME, INDEX_LEGACY):
            c = file_crate(target / name)
            if c:
                return c
        return ""
    return file_crate(target)


def tags_legacy_dest(query: str) -> str:
    """Same query with the old tag host swapped for TAGS_HOST_SLUG; '' when nothing to swap."""
    from urllib.parse import parse_qsl, urlencode

    if "code.tags" not in (query or "").lower():
        return ""
    hit = False
    out: list[tuple[str, str]] = []
    for k, v in parse_qsl(query or "", keep_blank_values=True):
        low = v.strip().lower()
        if k == "h" and low in TAGS_HOST_LEGACY:
            v = TAGS_HOST_SLUG
            hit = True
        elif k == "p" and re.match(r"^(?:oix|go)\.code\.tags(?:/|$)", low):
            v = POCKET_SCHEME + "." + TAGS_HOST_SLUG + strip_native_prefix(v.strip())[len("code.tags"):]
            hit = True
        out.append((k, v))
    return ("/?" + urlencode(out, safe="/", quote_via=quote)) if hit else ""


def catalog_onto_bag(mouth: str, target: Path, onto: str = "") -> tuple[Path | None, Path, str, str]:
    """dest, anchor, pocket, crate. onto=shell uses the nearest _index bag."""
    mouth = mouth_canon(mouth)
    want = (onto or "page").strip().lower()
    if want in {"shell", "room", "index"}:
        folder = nearest_index_folder(target)
        if folder is not None:
            dest = shelf_file(mouth, folder)
            return dest, folder, pocket_key(folder), bag_crate(folder)
    dest = shelf_file(mouth, target)
    anchor = shelf_anchor(mouth, target)
    return dest, anchor, pocket_key(anchor), bag_crate(anchor)


def era_tag_page(
    era_path: Path, page_crate: str, pocket: str, note: str, at: int
) -> dict | None:
    era_rec = era_record(era_path)
    if era_rec is None:
        return None
    era = str(era_rec.get("crate") or "")
    page_crate = norm_crate(page_crate)
    pocket = (pocket or "").strip()
    if not era or not page_crate:
        return None
    rows = era_sits_load()
    for row in rows:
        if norm_crate(str(row.get("era") or "")) != era:
            continue
        if norm_crate(str(row.get("crate") or "")) != page_crate:
            continue
        if note:
            row["note"] = note
        if pocket:
            row["pocket"] = pocket
        era_sits_save(rows)
        return era_sit_view(row)
    sid = "sit-" + str(at) + "-" + page_crate[-6:]
    row = {
        "id": sid,
        "era": era,
        "crate": page_crate,
        "pocket": pocket,
        "at": at,
        "note": (note or "").strip(),
    }
    rows.append(row)
    era_sits_save(rows)
    return era_sit_view(row)


def tag_slug(raw: str) -> str:
    """The word is the tag. ROSE and rose are the same bag-label."""
    s = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    s = s.lstrip("#").strip()
    s = re.sub(r"\s+", "-", s)
    s = s.lower()
    s = re.sub(r"[^a-z0-9_/-]+", "", s)
    s = re.sub(r"-{2,}", "-", s).strip("-/")
    if not s or not re.match(r"[a-z0-9]", s):
        return ""
    return s


def charlie_split(raw: str) -> list[str]:
    """Comma fans a box into words."""
    out: list[str] = []
    seen: set[str] = set()
    for part in str(raw or "").split(","):
        slug = tag_slug(part)
        if slug and slug not in seen:
            seen.add(slug)
            out.append(slug)
    return out


def charlie_thread_id(frm: str, rel: str, to: str) -> str:
    return f"{frm}*{rel}>{to}"


def charlie_weave(obj: dict, frm_raw: str, rel_raw: str, to_raw: str) -> list[str]:
    """One box â†’ pins. Two or three â†’ threads. Commas fan. Bare from+to is is."""
    froms = charlie_split(frm_raw)
    rels = charlie_split(rel_raw)
    tos = charlie_split(to_raw)
    filled = sum(1 for col in (froms, rels, tos) if col)
    now = int(time.time())
    if filled == 0:
        return []
    if filled == 1:
        words = froms or rels or tos
        thoughts = list(obj.get("thoughts") or [])
        have = {str(t.get("id") or "") for t in thoughts}
        batch: list[dict] = []
        for slug in words:
            if slug in have:
                continue
            batch.append(
                {
                    "id": slug,
                    "at": now,
                    "leaf": slug,
                }
            )
            have.add(slug)
        obj["thoughts"] = batch + thoughts
        return [t["id"] for t in batch]
    threads = list(obj.get("threads") or [])
    have = {str(t.get("id") or "") for t in threads}
    batch = []
    for frm in froms or [""]:
        for rel in rels or [""]:
            for to in tos or [""]:
                use_rel = rel or ("is" if frm and to else "")
                if not frm and not use_rel and not to:
                    continue
                tid = charlie_thread_id(frm, use_rel, to)
                if tid in have:
                    continue
                batch.append(
                    {
                        "id": tid,
                        "at": now,
                        "from": frm,
                        "rel": use_rel,
                        "to": to,
                    }
                )
                have.add(tid)
    obj["threads"] = batch + threads
    return [t["id"] for t in batch]


def charlie_normalize(obj: dict) -> dict:
    seen: set[str] = set()
    out: list[dict] = []
    for t in obj.get("thoughts") or []:
        if not isinstance(t, dict):
            continue
        slug = tag_slug(str(t.get("leaf") or t.get("id") or ""))
        if not slug or slug in seen:
            continue
        seen.add(slug)
        item = dict(t)
        item["id"] = slug
        item["leaf"] = slug
        item.pop("also", None)
        out.append(item)
    obj["thoughts"] = out
    tseen: set[str] = set()
    tout: list[dict] = []
    for t in obj.get("threads") or []:
        if not isinstance(t, dict):
            continue
        frm = tag_slug(str(t.get("from") or ""))
        rel = tag_slug(str(t.get("rel") or ""))
        to = tag_slug(str(t.get("to") or ""))
        if not frm and not rel and not to:
            continue
        tid = str(t.get("id") or "").strip() or charlie_thread_id(frm, rel, to)
        if tid in tseen:
            continue
        tseen.add(tid)
        item = dict(t)
        item["id"] = tid
        item["from"] = frm
        item["rel"] = rel
        item["to"] = to
        tout.append(item)
    obj["threads"] = tout
    return obj


def _cu_vocab_sig() -> tuple:
    rows = []
    if CHARLIE_ROOT.is_dir():
        for path in CHARLIE_ROOT.rglob("*.yaml"):
            if path.name.startswith("_"):
                continue
            try:
                st = path.stat()
            except OSError:
                continue
            rows.append((str(path), st.st_mtime_ns, st.st_size))
    rows.sort()
    return tuple(rows)


def cu_vocab() -> dict:
    """{"from": [[word, uses, at], ...], "rel": [...], "to": [...]} for the CU suggest menu.

    rel is its own bank (connectors). from and to share the tag words (pins, from, to),
    each ranked by uses in that slot first, then uses anywhere, then recency.
    """
    sig = _cu_vocab_sig()
    if _CU_VOCAB_CACHE["sig"] == sig and _CU_VOCAB_CACHE["data"] is not None:
        return _CU_VOCAB_CACHE["data"]
    slot = {"from": {}, "rel": {}, "to": {}, "pin": {}}
    seen_at: dict[str, int] = {}
    rel_at: dict[str, int] = {}

    def bump(bank: dict, word: str, at: int, last: dict) -> None:
        if not word:
            return
        bank[word] = bank.get(word, 0) + 1
        if at > last.get(word, 0):
            last[word] = at

    for path_s, _m, _z in sig:
        try:
            obj = charlie_normalize(blot_read(Path(path_s), "", "CHARLIE"))
        except Exception:
            continue
        for t in obj.get("thoughts") or []:
            try:
                at = int(t.get("at") or 0)
            except (TypeError, ValueError):
                at = 0
            bump(slot["pin"], str(t.get("id") or ""), at, seen_at)
        for th in obj.get("threads") or []:
            try:
                at = int(th.get("at") or 0)
            except (TypeError, ValueError):
                at = 0
            bump(slot["from"], str(th.get("from") or ""), at, seen_at)
            bump(slot["to"], str(th.get("to") or ""), at, seen_at)
            bump(slot["rel"], str(th.get("rel") or ""), at, rel_at)
    words = set(slot["from"]) | set(slot["to"]) | set(slot["pin"])
    total = {w: slot["from"].get(w, 0) + slot["to"].get(w, 0) + slot["pin"].get(w, 0) for w in words}

    def ranked(own: dict) -> list:
        lst = sorted(words, key=lambda w: (-own.get(w, 0), -total[w], -seen_at.get(w, 0), w))
        return [[w, total[w], seen_at.get(w, 0)] for w in lst]

    rels = sorted(slot["rel"], key=lambda w: (-slot["rel"][w], -rel_at.get(w, 0), w))
    data = {
        "from": ranked(slot["from"]),
        "rel": [[w, slot["rel"][w], rel_at.get(w, 0)] for w in rels],
        "to": ranked(slot["to"]),
    }
    _CU_VOCAB_CACHE["sig"] = sig
    _CU_VOCAB_CACHE["data"] = data
    return data


def charlie_weave_map() -> dict[str, dict[str, list[dict]]]:
    """Inverted Charlie lookup â€” Dewey by_tag / Charlie by_aven, by_relativity, by_insect.

    pin  â€” one-box tags
    from â€” left of a thread (aven)
    rel  â€” middle connector (relativity)
    to   â€” right of a thread (insect)
    bags â€” union, for the pin 'also' count
    """
    out: dict[str, dict[str, list[dict]]] = {
        "pin": {},
        "from": {},
        "rel": {},
        "to": {},
        "bags": {},
    }
    if not CHARLIE_ROOT.is_dir():
        return out
    try:
        root = CHARLIE_ROOT.resolve()
    except OSError:
        return out

    def wear_bag(slug: str, bag: dict) -> None:
        if not slug:
            return
        lst = out["bags"].setdefault(slug, [])
        if any(b.get("pocket") == bag.get("pocket") for b in lst):
            return
        lst.append(bag)

    def wear_thread(role: str, slug: str, hit: dict, bag: dict) -> None:
        if not slug:
            return
        out[role].setdefault(slug, []).append(hit)
        wear_bag(slug, bag)

    for path in list(root.rglob("*.yaml")) + rosedoc_cu_sections():  # ROSEDOC_WIRE: + cu-tags.yaml
        if not isinstance(path, RosedocSection):
            try:
                path.relative_to(root)
            except ValueError:
                continue
        obj = blot_read(path, "", "CHARLIE")
        charlie_normalize(obj)
        pocket = pocket_canon(str(obj.get("pocket") or "").strip())  # OIX_PREFIX
        if not pocket or pocket == "/":
            continue
        crate = str(obj.get("crate") or "").strip()
        title = onto_name(pocket)
        href = "/"
        with using_pocket(pocket) as host:
            if host is not None:
                title = pocket_title(pocket) or title
                href = href_from_pocket(pocket)
                target = resolve_vault_page(pocket)
                if target is not None:
                    crate = bag_crate(target) or crate
        bag = {"pocket": pocket, "title": title, "href": href, "crate": crate}
        for t in obj.get("thoughts") or []:
            slug = str(t.get("id") or "")
            if slug:
                out["pin"].setdefault(slug, []).append(dict(bag))
                wear_bag(slug, bag)
        for th in obj.get("threads") or []:
            frm = str(th.get("from") or "")
            rel = str(th.get("rel") or "")
            to = str(th.get("to") or "")
            hit = {
                "pocket": pocket,
                "title": title,
                "href": href,
                "crate": crate,
                "from": frm,
                "rel": rel,
                "to": to,
            }
            wear_thread("from", frm, hit, bag)
            wear_thread("rel", rel, hit, bag)
            wear_thread("to", to, hit, bag)
    return out


def charlie_bags_index() -> dict[str, list[dict]]:
    return charlie_weave_map().get("bags") or {}


def _hash_slugs_from_note(meta: dict, body: str) -> list[str]:
    """YAML tags: / tag: plus #hashes in body, title, and line. Unique, ordered."""
    out: list[str] = []
    seen: set[str] = set()
    for k, v in (meta or {}).items():
        if k.lower() not in ("tags", "tag"):
            continue
        for t in split_tags(str(v)):
            s = tag_slug(t)
            if s and s not in seen:
                seen.add(s)
                out.append(s)
    for blob in (
        body or "",
        str((meta or {}).get("line") or ""),
        str((meta or {}).get("title") or ""),
    ):
        for m in TAG_RE.finditer(str(blob)):
            s = tag_slug(m.group(1))
            if s and s not in seen:
                seen.add(s)
                out.append(s)
    return out


def charlie_word_use_tally() -> dict[str, dict[str, int]]:
    """Per-word use counts across look-through metrics: pin, hash, out, in, rel.

    Hash unique-pockets match hashes_for_word. Word pages on go.tags are skipped
    for hashes so a minted hang-tag is not a use of itself.
    """
    rows: dict[str, dict[str, int]] = {}

    def bump(slug: str, key: str, n: int = 1) -> None:
        if not slug or n < 1:
            return
        row = rows.get(slug)
        if row is None:
            row = {"pin": 0, "hash": 0, "from": 0, "to": 0, "rel": 0, "n": 0}
            rows[slug] = row
        row[key] = row.get(key, 0) + n
        row["n"] = row.get("n", 0) + n

    catalog = charlie_weave_map()
    for role in ("pin", "from", "rel", "to"):
        for slug, hits in (catalog.get(role) or {}).items():
            bump(str(slug or ""), role, len(hits))

    hosts = [lobby_host()] + list(discover_hosts().values())
    seen: dict[str, set[str]] = {}
    for host in hosts:
        if host is None:
            continue
        if str(getattr(host, "name", "") or "").strip().lower() == TAGS_HOST_SLUG:
            continue
        with using_host(host):
            for p in iter_hash_notes():
                pocket = pocket_key(p)
                if not pocket:
                    continue
                try:
                    text = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                meta, body = parse_fm(text)
                for slug in _hash_slugs_from_note(meta, body):
                    pockets = seen.setdefault(slug, set())
                    if pocket in pockets:
                        continue
                    pockets.add(pocket)
                    bump(slug, "hash")
    return rows


def charlie_decorate(obj: dict, current_pocket: str) -> dict:
    charlie_normalize(obj)
    bags = charlie_bags_index()
    here = pocket_canon((current_pocket or "").strip()) or "/"  # OIX_PREFIX
    for t in obj.get("thoughts") or []:
        slug = str(t.get("id") or "")
        others = [b for b in bags.get(slug, []) if pocket_canon(str(b.get("pocket") or "")) != here]
        t["also"] = others
    obj["hashes"] = [{"id": s, "leaf": s} for s in hashes_on_pocket(here)]
    return obj


def _charlie_word_link(word: str, cls: str = "") -> str:
    slug = tag_slug(word)
    if not slug:
        return '<span class="cork-gap">·</span>'
    klass = ' class="' + html.escape(cls, True) + '"' if cls else ""
    href = tag_page_href(slug)
    return (
        f'<a{klass} href="{html.escape(href, True)}">'
        f"{html.escape(slug)}</a>"
    )


def _tagbay_meta(pocket: str, crate: str = "", off: bool = False) -> str:
    bits = []
    if crate:
        href = crate_href(crate)
        bits.append(
            f'<a class="tagbay-crate-id" href="{html.escape(href, True)}">'
            f"{html.escape(crate)}</a>"
        )
    elif off:
        bits.append('<em class="tagbay-off">off ledger</em>')
    if pocket:
        bits.append(
            f'<span class="hit-path" title="{html.escape(pocket, True)}">'
            f"{html.escape(pocket)}</span>"
        )
    if not bits:
        return ""
    return '<span class="tagbay-meta">' + "".join(bits) + "</span>"


def _tagbay_note(href: str, title: str) -> str:
    return (
        f'<a class="tagbay-note" href="{html.escape(href, True)}">'
        f"{html.escape(title)}</a>"
    )


def _tagbay_fold_lis(items: list[str], fold_at: int = 8) -> str:
    """Join <li>â€¦</li> rows; tuck the overflow under a show-more."""
    if fold_at <= 0 or len(items) <= fold_at:
        return "".join(items)
    head = "".join(items[:fold_at])
    rest_n = len(items) - fold_at
    rest = "".join(items[fold_at:])
    return (
        head
        + '<li class="tagbay-fold">'
        + '<details class="tagbay-more">'
        + f"<summary>show {rest_n} more</summary>"
        + f"<ul>{rest}</ul>"
        + "</details></li>"
    )


def _tagbay_chest(label: str, inner: str, n: int, focus: bool = False, layout: str = "") -> str:
    cls = "tagbay-chest" + (" is-focus" if focus else "")
    bay = (label or "").strip().lower()
    if bay in ("as from", "as to", "as connector"):
        cls += " is-thread-rail"
    extra = (layout or "").strip()
    if extra:
        cls += " " + extra
    shown = _TAGBAY_CHEST_TITLE.get(bay, label)
    return (
        f'<section class="{cls}" data-bay="{html.escape(label, True)}">'
        '<header class="tagbay-chest-head">'
        f"<h2>{html.escape(shown)}</h2>"
        f'<span class="tagbay-n">{n:02d}</span>'
        "</header>"
        f"<ul>{inner}</ul>"
        "</section>"
    )


def _tagbay_article(slug: str, inner: str, role: str = "") -> str:
    shown = slug or "tag"
    role = (role or "").strip().lower()
    if role == "pin":
        role = "tag"
    kicker = "CU lookup"
    if role in ("tag", "hash"):
        kicker = "CU lookup · " + role
    mark = (
        '<span class="tagbay-hash">#</span>'
        if role != "tag"
        else ""
    )
    skin = f" is-as-{role}" if role in ("tag", "hash") else ""
    return (
        f'<article class="tagbay{skin}">'
        '<header class="tagbay-mast">'
        '<p class="tagbay-sys">'
        f"<span>oix:cu</span> {html.escape(kicker)}"
        "</p>"
        f"<h1>{mark}{html.escape(shown)}"
        '<span class="tagbay-cursor" aria-hidden="true"></span></h1>'
        "</header>"
        f"{inner}"
        "</article>"
    )


def _tagbay_body(slug: str, here: str = "", role: str = "", compact: bool = False) -> str:
    slug = tag_slug(slug)
    role = (role or "").strip().lower()
    if role == "pin":
        role = "tag"
    if role not in ("tag", "hash"):
        role = ""
    catalog = charlie_weave_map()
    pins = catalog["pin"].get(slug, []) if slug else []
    as_from = catalog["from"].get(slug, []) if slug else []
    as_rel = catalog["rel"].get(slug, []) if slug else []
    as_to = catalog["to"].get(slug, []) if slug else []
    hashes = hashes_for_word(slug) if slug else []
    code_hits = [h for h in hashes if str(h.get("kind") or "") == "code"]
    hash_hits = [h for h in hashes if str(h.get("kind") or "") != "code"]
    if (
        not pins
        and not as_from
        and not as_rel
        and not as_to
        and not hash_hits
        and not code_hits
    ):
        return _tagbay_article(
            slug,
            '<p class="tagbay-void">CU has not woven this word yet.</p>',
            role,
        )
    # as-pin / as-hash = citation refs (keep together).
    # Charlie threads = position-dependent bins, separate sheet.
    cite_chests: list[tuple[str, str, int]] = []
    thread_chests: list[tuple[str, str, int]] = []
    for label, hits, stance in (
        ("as from", as_from, "from"),
        ("as connector", as_rel, "rel"),
        ("as to", as_to, "to"),
    ):
        if hits:
            thread_chests.append(
                (
                    label,
                    _charlie_chain_items(hits, here, stance=stance, compact=compact),
                    len(hits),
                )
            )
    if pins:
        cite_chests.append(
            (
                "as pin",
                _tagbay_page_hits(pins, off_if_empty=True, here=here, compact=compact),
                len(pins),
            )
        )
    if hash_hits:
        cite_chests.append(
            (
                "as hash",
                _tagbay_page_hits(hash_hits, here=here, compact=compact),
                len(hash_hits),
            )
        )
    want = {"tag": "as pin", "hash": "as hash"}.get(role, "")
    parts: list[str] = []
    if cite_chests:
        cite_html = "".join(
            _tagbay_chest(label, inner, n, focus=(want == label))
            for label, inner, n in cite_chests
        )
        parts.append(f'<div class="tagbay-cites">{cite_html}</div>')
    if code_hits:
        parts.append(
            '<div class="tagbay-codes">'
            + _tagbay_chest(
                "as code",
                _tagbay_page_hits(code_hits, here=here, compact=compact),
                len(code_hits),
            )
            + "</div>"
        )
    if thread_chests:
        thread_html = "".join(
            _tagbay_chest(label, inner, n, focus=False)
            for label, inner, n in thread_chests
        )
        parts.append(f'<div class="tagbay-threads">{thread_html}</div>')
    return _tagbay_article(slug, "".join(parts), role)


def charlie_tag_fragment(slug: str, here: str = "", role: str = "") -> bytes:
    return _tagbay_body(slug, here, role).encode("utf-8")


def charlie_tag_page(slug: str, role: str = "") -> bytes:
    slug = tag_slug(slug)
    mark = "#" if (role or "").strip().lower() != "tag" else ""
    return sheet_page(
        f"{mark}{slug}",
        _tagbay_body(slug, role=role),
        "#1a1204",
        "is-tagbay",
        "oix:cu",
        extra_css=["/tagbay.css"],
        kind="charlie",
    )


def _charlie_chain_items(
    hits: list[dict], here: str = "", stance: str = "from", compact: bool = False
) -> str:
    """Connector bins first; source pages stay quiet citations under the chips."""
    stance = (stance or "from").strip().lower()
    if stance not in ("from", "to", "rel"):
        stance = "from"

    # rel -> pocket -> {meta, tos, froms, pairs}
    bins: dict[str, dict[str, dict]] = {}
    for t in hits:
        if not isinstance(t, dict):
            continue
        pocket = str(t.get("pocket") or "").lstrip("/")
        if not pocket:
            continue
        rel = str(t.get("rel") or "").strip() or "—"
        frm = str(t.get("from") or "").strip()
        to = str(t.get("to") or "").strip()
        by_page = bins.setdefault(rel, {})
        page = by_page.get(pocket)
        if page is None:
            page = {
                "pocket": pocket,
                "title": str(t.get("title") or pocket),
                "href": str(
                    t.get("href") or href_from_pocket(str(t.get("pocket") or ""))
                ),
                "crate": str(t.get("crate") or "").strip(),
                "tos": [],
                "froms": [],
                "pairs": [],
            }
            by_page[pocket] = page
        if to and to not in page["tos"]:
            page["tos"].append(to)
        if frm and frm not in page["froms"]:
            page["froms"].append(frm)
        pair = (frm, to)
        if pair not in page["pairs"]:
            page["pairs"].append(pair)

    def page_sort_key(page: dict) -> tuple:
        pocket = str(page.get("pocket") or "")
        here_rank = 0 if here and _pocket_same(pocket, here) else 1
        return (here_rank, str(page.get("title") or pocket).lower(), pocket.lower())

    def object_bits(by_page: dict) -> list[str]:
        bits: list[str] = []
        seen_w: set[str] = set()
        for page in sorted(by_page.values(), key=page_sort_key):
            if stance == "from":
                bag = page["tos"]
            elif stance == "to":
                bag = page["froms"]
            else:
                bag = []
                for frm, to in page["pairs"]:
                    if frm:
                        bag.append(frm)
                    if to:
                        bag.append(to)
            for w in bag:
                slug = tag_slug(str(w or ""))
                if slug and slug not in seen_w:
                    seen_w.add(slug)
                    bits.append(_charlie_word_link(slug))
        return bits

    items: list[str] = []
    for rel, by_page in sorted(bins.items(), key=lambda kv: kv[0].lower()):
        claim_bits = object_bits(by_page)
        if compact:
            page_links: list[str] = []
            seen_href: set[str] = set()
            for page in sorted(by_page.values(), key=page_sort_key):
                href = str(page.get("href") or "")
                title = str(page.get("title") or page.get("pocket") or "")
                if not title or href in seen_href:
                    continue
                seen_href.add(href)
                shop = _pocket_shop(str(page.get("pocket") or ""))
                tip = str(page.get("crate") or "") or shop
                page_links.append(
                    f'<a class="thread-page" href="{html.escape(href, True)}"'
                    f' title="{html.escape(tip, True)}">'
                    f"{html.escape(title)}</a>"
                )
            if stance == "to":
                who = ", ".join(claim_bits)
                claim_html = (
                    f'<span class="thread-verb">{_charlie_word_link(rel, "cork-rel")}</span>'
                    + (f' <span class="thread-objects">{who}</span>' if who else "")
                )
                stance_cls = "is-in"
            elif stance == "rel":
                pair_src: dict[tuple[str, str], list[str]] = {}
                pair_order: list[tuple[str, str, str, str]] = []
                seen_pair_href: dict[tuple[str, str], set[str]] = {}
                for page in sorted(by_page.values(), key=page_sort_key):
                    href = str(page.get("href") or "")
                    title = str(page.get("title") or page.get("pocket") or "")
                    if not title:
                        continue
                    shop = _pocket_shop(str(page.get("pocket") or ""))
                    tip = str(page.get("crate") or "") or shop
                    link = (
                        f'<a class="thread-page" href="{html.escape(href, True)}"'
                        f' title="{html.escape(tip, True)}">'
                        f"{html.escape(title)}</a>"
                    )
                    for frm, to in page["pairs"]:
                        a, b = tag_slug(frm), tag_slug(to)
                        if not a and not b:
                            continue
                        key = (a, b)
                        if key not in pair_src:
                            pair_src[key] = []
                            seen_pair_href[key] = set()
                            pair_order.append((a, b, frm, to))
                        if href in seen_pair_href[key]:
                            continue
                        seen_pair_href[key].add(href)
                        pair_src[key].append(link)
                for a, b, frm, to in pair_order:
                    left = _charlie_word_link(frm) if a else ""
                    right = _charlie_word_link(to) if b else ""
                    claim_html = (
                        f'<span class="thread-pair">{left}'
                        f'<span class="thread-pair-sep"> to </span>'
                        f"{right}</span>"
                    )
                    src_links = pair_src.get((a, b), [])
                    sources = ""
                    if src_links:
                        sources = (
                            '<p class="thread-sources">'
                            '<span class="thread-sources-lab">sources:</span>'
                            f'<span class="thread-pages">{"".join(src_links)}</span>'
                            "</p>"
                        )
                    items.append(
                        '<li class="tagbay-hit thread-rail-item thread-sentence is-rel">'
                        f'<p class="thread-claim">{claim_html}</p>'
                        f"{sources}"
                        "</li>"
                    )
                continue
            else:
                objs = ", ".join(claim_bits)
                claim_html = (
                    f'<span class="thread-verb">{_charlie_word_link(rel, "cork-rel")}</span>'
                    + (f' <span class="thread-objects">{objs}</span>' if objs else "")
                )
                stance_cls = "is-out"
            sources = ""
            if page_links:
                sources = (
                    '<p class="thread-sources">'
                    '<span class="thread-sources-lab">sources:</span>'
                    f'<span class="thread-pages">{"".join(page_links)}</span>'
                    "</p>"
                )
            if not claim_bits and not page_links:
                continue
            items.append(
                f'<li class="tagbay-hit thread-rail-item thread-sentence {stance_cls}">'
                f'<p class="thread-claim">{claim_html}</p>'
                f"{sources}"
                "</li>"
            )
            continue

        page_blocks: list[str] = []
        n_words = 0
        for page in sorted(by_page.values(), key=page_sort_key):
            if stance == "from":
                words = page["tos"]
                chips = "".join(
                    f'<li class="charlie-bin-word">{_charlie_word_link(w)}</li>'
                    for w in words
                )
            elif stance == "to":
                words = page["froms"]
                chips = "".join(
                    f'<li class="charlie-bin-word">{_charlie_word_link(w)}</li>'
                    for w in words
                )
            else:
                words = page["pairs"]
                chips = "".join(
                    '<li class="charlie-bin-word charlie-bin-pair">'
                    + _charlie_word_link(frm)
                    + ' <span class="charlie-sep charlie-sep-soft">to</span> '
                    + _charlie_word_link(to)
                    + "</li>"
                    for frm, to in page["pairs"]
                    if frm or to
                )
            if not chips:
                continue
            n_words += len(words)
            here_cls = (
                " is-here"
                if here and _pocket_same(str(page.get("pocket") or ""), here)
                else ""
            )
            crate = str(page.get("crate") or "").strip()
            pocket = str(page.get("pocket") or "").strip()
            cite_meta = _tagbay_meta(pocket, crate, off=False)
            cite = (
                f'<p class="charlie-bin-cite{here_cls}">'
                f'{_tagbay_note(page["href"], page["title"])}'
                f"{cite_meta}"
                "</p>"
            )
            page_blocks.append(
                f'<div class="charlie-bin-page{here_cls}">'
                f'<ul class="charlie-bin-words">{chips}</ul>'
                f"{cite}"
                "</div>"
            )
        if not page_blocks:
            continue
        claim_line = ""
        if claim_bits:
            claim_line = (
                '<p class="thread-claim">'
                f'<span class="thread-verb">{_charlie_word_link(rel, "cork-rel")}</span>'
                ' <span class="thread-sep" aria-hidden="true">→</span> '
                f'<span class="thread-objects">{" ".join(claim_bits)}</span>'
                "</p>"
            )
        items.append(
            '<li class="tagbay-hit tagbay-relbin thread-rail-item">'
            '<div class="charlie-bin">'
            f'<h3 class="charlie-bin-rel">{_charlie_word_link(rel, "cork-rel")}</h3>'
            f"{claim_line}"
            f'<div class="charlie-bin-pages">{"".join(page_blocks)}</div>'
            "</div>"
            "</li>"
        )
    return _tagbay_fold_lis(items)


def _tagbay_page_hits(
    hits: list[dict], off_if_empty: bool = False, here: str = "", compact: bool = False
) -> str:
    items = []
    for b in hits:
        pocket = str(b.get("pocket") or "").lstrip("/")
        title = str(b.get("title") or pocket)
        crate = str(b.get("crate") or "").strip()
        href = str(b.get("href") or href_from_pocket(str(b.get("pocket") or "")))
        here_cls = " is-here" if here and _pocket_same(pocket, here) else ""
        if compact:
            shop = _pocket_shop(pocket)
            tip = crate or pocket
            where = (
                f'<span class="tagbay-where">{html.escape(shop)}</span>' if shop else ""
            )
            items.append(
                f'<li class="tagbay-hit tagbay-hit-compact{here_cls}">'
                f'<a class="tagbay-note" href="{html.escape(href, True)}"'
                f' title="{html.escape(tip, True)}">{html.escape(title)}</a>'
                f"{where}"
                "</li>"
            )
            continue
        items.append(
            f'<li class="tagbay-hit{here_cls}">'
            '<div class="tagbay-hit-main">'
            f"{_tagbay_note(href, title)}"
            "</div>"
            f"{_tagbay_meta(pocket, crate, off=off_if_empty and not crate)}"
            "</li>"
        )
    return _tagbay_fold_lis(items)


def tag_chip(name: str) -> str:
    """#slug in the paper; bare slug on the face (hash is the wire, not the label)."""
    slug = name.strip().lstrip("#")
    return (
        f'<a class="tag" href="{html.escape(tag_href(slug), True)}" '
        f'data-tag="{html.escape(slug, True)}" title="#{html.escape(slug, True)}">'
        f"{html.escape(slug)}</a>"
    )


def tags_host_root() -> Path | None:
    host = get_host(TAGS_HOST_SLUG)
    return host.root if host is not None else None


def ensure_tag_page(slug: str) -> Path | None:
    """On-touch mint: one markdown page per word under go.lookup.tags. Word node = crate."""
    word = tag_slug(slug)
    if not word:
        return None
    root = tags_host_root()
    if root is None or not root.is_dir():
        return None
    if "/" in word or "\\" in word:
        word = word.replace("/", "-").replace("\\", "-")
    # ROSEDOC_WIRE: a tag page is a rosedoc package (minted on first use, or made by hand)
    folder = root / (word + _rd.SUFFIX)
    if _rd.is_rosedoc(folder):
        return folder / _rd.PAGE
    if folder.exists():
        return None
    nl = "\n"
    body = (
        "# {{title}}" + nl + nl
        + "_insights on this word live here. Cabinets wear on this crate._" + nl
    )
    with LBR_LOCK:
        if _rd.is_rosedoc(folder):
            return folder / _rd.PAGE
        try:
            _rd.mint(root, word, word, mint_crate_id(), "")
            _rd.atomic_write(
                folder / _rd.PAGE,
                _rd.join_fm({"title": word, "kind": "tag", "tag": word}, body),
            )
        except OSError:
            return None
    return folder / _rd.PAGE


def tag_page_href(slug: str) -> str:
    word = tag_slug(slug)
    if not word:
        return "/?h=" + TAGS_HOST_SLUG
    ensure_tag_page(word)
    return "/?h=" + TAGS_HOST_SLUG + "&p=" + quote(word + _rd.SUFFIX, safe="/")


def tag_search_form() -> str:
    return (
        "<form class=\"tag-search\" method=\"get\" action=\"/\">"
        + "<input type=\"hidden\" name=\"h\" value=\"" + TAGS_HOST_SLUG + "\">"
        + "<input type=\"search\" name=\"touch\" placeholder=\"find or open a word\" "
        + "autocomplete=\"off\" spellcheck=\"false\">"
        + "<button type=\"submit\">open</button>"
        + "</form>"
    )


def _compost_tag_chip(slug: str) -> str:
    ensure_tag_page(slug)
    return tag_chip(slug)


def _compost_tag_row(slugs: list[str], klass: str = "compost-tags") -> str:
    chips = [_compost_tag_chip(s) for s in slugs if s]
    if not chips:
        return ""
    return '<p class="' + klass + '">' + " ".join(chips) + "</p>"


def tag_look_block(rel: str, meta: dict | None) -> str:
    """Look-through for a tag page: Charlie/tagbay body for this word."""
    meta = meta or {}
    kind = str(meta.get("kind") or "").strip().lower()
    word = str(meta.get("tag") or "").strip()
    if not word:
        here = (rel or "").replace("\\", "/").strip("/")
        if here.lower().endswith(".md") and kind == "tag":
            word = Path(here).stem
    word = tag_slug(word)
    if not word:
        if active_host() == TAGS_HOST_SLUG:
            return "<div class=\"taglook taglook-empty\">open a word to see what touches it</div>"
        return ""
    if kind and kind not in ("tag", "hash"):
        return ""
    role = kind if kind in ("tag", "hash") else "tag"
    try:
        here_pocket = ""
        if rel:
            try:
                here_pocket = pocket_key(active_vault() / rel)
            except Exception:
                here_pocket = ""
        inner = _tagbay_body(word, here=here_pocket, role=role, compact=True)
    except Exception:
        inner = ""
    try:  # ROSEDOC_WIRE: tag backlinks from the rosedoc index
        here_rd = rosedoc_page_of(active_vault() / rel) if rel else None
        inner += rosedoc_backlinks_html(word, here_rd)
    except Exception:
        pass
    if not inner:
        return "<div class=\"taglook taglook-empty\">nothing edged to this word yet</div>"
    return "<div class=\"taglook\">" + inner + "</div>"


def tag_page(slug: str) -> bytes:
    """Legacy ?t= entry — redirect into the tags pocket word page."""
    dest = tag_page_href(slug)
    esc = html.escape(dest, True)
    return (
        f"<!doctype html><meta http-equiv=\"refresh\" content=\"0;url={esc}\">"
        f"<a href=\"{esc}\">{POCKET_SCHEME}.{TAGS_HOST_SLUG}</a>"
    ).encode("utf-8")


def _tag_use_badge(stem: str, tally: dict[str, dict[str, int]] | None) -> str:
    if not tally:
        return ""
    slug = tag_slug(stem)
    if not slug:
        return ""
    row = tally.get(slug) or {}
    n = int(row.get("n") or 0)
    if n < 1:
        return ""
    bits: list[str] = []
    for key, lab in (
        ("pin", "pin"),
        ("hash", "hash"),
        ("from", "out"),
        ("to", "in"),
        ("rel", "rel"),
    ):
        k = int(row.get(key) or 0)
        if k:
            bits.append(f"{k} {lab}")
    tip = " · ".join(bits) if bits else f"{n} uses"
    return (
        f'<span class="tag-n" title="{html.escape(tip, True)}">'
        f"{n}</span>"
    )


def tags_view_toggle_html(cur: str, plain_href: str, emp_href: str, floating: bool = False) -> str:
    def one(k: str, href: str) -> str:
        on = ' aria-current="true"' if k == cur else ""
        return f'<a class="tags-view-opt" data-tags-view="{k}" href="{html.escape(href, True)}"{on}>{k}</a>'

    # TAGS_TOGGLE 20261010: the Emporium copy is docked inside the host page (.go-shell main)
    cls = "tags-view-toggle" + (" is-docked" if floating else "")
    return (
        f'<nav class="{cls}" aria-label="tag page view">'
        + one("plain", plain_href)
        + '<span class="tags-view-dot"> \u00b7 </span>'
        + one("emporium", emp_href)
        + "</nav>"
        + TAGS_VIEW_JS
    )


def _tags_pocket_bank(pocket: str) -> str:
    try:
        host, _rel = split_pocket(pocket)
    except Exception:
        return ""
    host = (host or "").strip().lower()
    return host if host in BLOTTER_BANKS else ""


def _tags_word_of(path: Path, meta: dict | None = None) -> str:
    meta = meta if meta is not None else read_md_meta(path)
    if path.name.lower() in (_rd.PAGE, ROSE_SKY) and path.parent.name.lower().endswith(_rd.SUFFIX):  # ROSEDOC_WIRE
        return tag_slug(str(meta.get("tag") or "")) or tag_slug(path.parent.name[: -len(_rd.SUFFIX)])
    return tag_slug(str(meta.get("tag") or "")) or tag_slug(path.stem)


def _tags_section(body: list[str], toggle: str, tail: str) -> str:
    slug = TAGS_HOST_SLUG
    head = [
        '<section class="golook golook-tags tags-plain" aria-label="tag lookup">',
        _LOOKUP_STYLE,
        '<div class="tags-plain-top"><p class="golook-crumb">'
        + _lookup_a("/?h=" + slug, POCKET_SCHEME + "." + slug)
        + tail
        + "</p>"
        + toggle
        + "</div>",
        '<div class="tags-plain-search">' + tag_search_form() + "</div>",
    ]
    return "\n".join(head + body + ["</section>"])


def _tags_rows(rows: list[str]) -> str:
    return '<ol class="golook-rows">' + "".join(rows) + "</ol>"


def tags_plain_word_body(target: Path, unlocked: set[str] | None = None) -> tuple[str, list[str]]:
    """Plain word page: (title, body parts)."""
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        text = ""
    meta, src = parse_fm(text)
    word = _tags_word_of(target, meta)
    crate = norm_crate(str(meta.get("crate") or ""))
    allow = _lookup_gate(unlocked)
    catalog = charlie_weave_map()
    pins = catalog["pin"].get(word, []) if word else []
    as_from = catalog["from"].get(word, []) if word else []
    as_rel = catalog["rel"].get(word, []) if word else []
    as_to = catalog["to"].get(word, []) if word else []
    hashes = hashes_for_word(word) if word else []

    # pages that use the word (pin / hash / code / thread), cabinet notes split off
    pages: dict[str, dict] = {}
    notes: dict[str, dict] = {}

    def wear(hit: dict, how: str) -> None:
        pocket = str(hit.get("pocket") or "").lstrip("/")
        if not pocket:
            return
        href = str(hit.get("href") or href_from_pocket(pocket))
        bank = _tags_pocket_bank(pocket)
        bag = notes if bank else pages
        row = bag.get(pocket)
        if row is None:
            row = {
                "pocket": pocket,
                "title": str(hit.get("title") or pocket),
                "href": href,
                "how": [],
                "bank": bank,
            }
            bag[pocket] = row
        if how not in row["how"]:
            row["how"].append(how)

    for h in pins:
        wear(h, "pin")
    for h in hashes:
        wear(h, "code" if str(h.get("kind") or "") == "code" else "hash")
    for h in as_from + as_rel + as_to:
        wear(h, "thread")

    # blotter notes edged to the word page's crate (same finder as crate lookup)
    edged = _lookup_blotter(crate, allow) if crate else []

    tl: list[tuple[str, str, str]] = []
    for h in as_from + as_rel + as_to:
        t = tuple(str(h.get(x) or "").strip() for x in ("from", "rel", "to"))
        if (t[0] or t[2]) and t not in tl:
            tl.append(t)

    # related: thread partners + words pinned on the same pages
    rel_n: dict[str, int] = {}
    for a, r, b in tl:
        for w in (a, b):
            w = tag_slug(w)
            if w and w != word:
                rel_n[w] = rel_n.get(w, 0) + 1
    pin_pockets = {str(h.get("pocket") or "").lstrip("/") for h in pins}
    if pin_pockets:
        for w, hits in catalog["pin"].items():
            if w == word:
                continue
            n = sum(1 for h in hits if str(h.get("pocket") or "").lstrip("/") in pin_pockets)
            if n:
                rel_n[w] = rel_n.get(w, 0) + n
    related = sorted(rel_n.items(), key=lambda kv: (-kv[1], kv[0]))

    # lore cards edged to this word (same query as the Emporium shelf)
    cards: list[str] = []
    seen_c: set[str] = set()
    try:
        crates = page_lore_crates(target) or ([crate] if crate else [])
    except Exception:
        crates = [crate] if crate else []
    for mouth in ("librarian", "detective", "charlie", "tps", "developer"):
        spec = CATALOG.get(mouth)
        if not spec:
            continue
        for want in crates:
            for card in lore_cards_for(mouth, want):
                key = str(card.get("crate") or "") or f"{mouth}:{card.get('file')}"
                if key in seen_c:
                    continue
                seen_c.add(key)
                side = " \u00b7 ".join(str(x) for x in (card.get("class"), card.get("house")) if x)
                cards.append(
                    '<li class="golook-row">'
                    + _lookup_a(str(card.get("href") or ""), str(card.get("title") or card.get("file")), "golook-key")
                    + f'<span class="golook-n">{"born" if card.get("born") else "edge"}</span>'
                    + f'<span class="golook-wide">{html.escape(side)}'
                    + (f' <span class="golook-sub">{html.escape(str(card.get("line")))}</span>' if card.get("line") else "")
                    + "</span></li>"
                )

    # cabinet notes: hashed/threaded notes on the blotter hosts + crate-edged ones
    note_rows: list[dict] = []
    seen_n: set[str] = set()
    for n in edged:
        if n["href"] in seen_n:
            continue
        seen_n.add(n["href"])
        note_rows.append({**n, "how": ["edge"]})
    for row in sorted(notes.values(), key=lambda r: r["title"].lower()):
        if row["href"] in seen_n:
            continue
        seen_n.add(row["href"])
        pk = None
        with using_pocket(row["pocket"]) as host:
            path = resolve_vault_page(row["pocket"]) if host is not None else None
            if path is not None and path.is_file():
                pk = blotter_peek_data(path, row["bank"])
        note_rows.append(
            {
                "bank": row["bank"],
                "title": row["title"],
                "href": row["href"],
                "address": row["pocket"],
                "born": True,
                "peek": pk,
                "how": row["how"],
            }
        )

    out: list[str] = []
    out.append('<h1 class="golook-title">' + html.escape(word or target.stem) + "</h1>")
    counts = [
        (len(pages), "page"),
        (len(tl), "thread"),
        (len(note_rows), "note"),
        (len(cards), "card"),
        (len(related), "related word"),
    ]
    sub = " \u00b7 ".join(f"{n} {lab}{'' if n == 1 else 's'}" for n, lab in counts)
    out.append(
        '<p class="golook-sub tags-plain-counts">'
        + (html.escape(crate) + " \u00b7 " if crate else "")
        + html.escape(sub)
        + "</p>"
    )

    # the word page's own insight text
    lines = [ln for ln in (src or "").replace("\r\n", "\n").split("\n")]
    while lines and (not lines[0].strip() or lines[0].strip() in ("# {{title}}", "# " + (word or ""))):
        lines.pop(0)
    insight_src = "\n".join(lines).strip()
    if insight_src:
        try:
            insight = fill_slots(md_lite(insight_src, target.parent), target.parent, auto=False, crumb_rel=target.name, meta=meta)
        except Exception:
            insight = "<p>" + html.escape(insight_src) + "</p>"
        out.append("<h2>insight</h2>")
        out.append('<div class="tags-plain-insight">' + insight + "</div>")

    # catalog chips for the word page: the same {{meta}} drop the Emporium wears
    try:
        cat_html = fill_slots("{{meta}}", target.parent, auto=False, crumb_rel=target.name, meta=meta)
    except Exception:
        cat_html = ""
    if cat_html and 'class="chip' in cat_html:
        out.append("<h2>catalog</h2>")
        out.append('<div class="tags-plain-meta">' + cat_html + "</div>")

    out.append("<h2>pages</h2>")
    if pages:
        rows = []
        for row in sorted(pages.values(), key=lambda r: (r["title"].lower(), r["pocket"].lower())):
            rows.append(
                '<li class="golook-row">'
                + _lookup_a(row["href"], row["title"], "golook-key")
                + f'<span class="golook-n">{html.escape("/".join(row["how"]))}</span>'
                + f'<span class="golook-addr golook-wide">{html.escape(row["pocket"])}</span></li>'
            )
        out.append(_tags_rows(rows))
    else:
        out.append('<p class="golook-empty">no page uses this word yet.</p>')

    if tl:
        out.append("<h2>threads" + crate_bins_toggle_html() + "</h2>")
        out.append(crate_bins_html(tl, href_fn=tag_page_href))

    if related:
        out.append("<h2>related words</h2>")
        out.append(
            '<p class="tags-plain-related crate-bin-chips">'
            + "".join(
                '<a class="crate-bin-chip" href="' + html.escape(tag_page_href(w), True) + '">'
                + html.escape(w)
                + f'<span class="crate-bin-n"> {n}</span></a>'
                for w, n in related
            )
            + "</p>"
        )

    if note_rows:
        out.append("<h2>cabinet notes</h2>")
        out.append('<ol class="golook-rows">')
        for i, n in enumerate(note_rows):
            pk = n.get("peek")
            tid = f"peek-tag-{i}"
            link = _lookup_a(n["href"], n["title"], "golook-key") if n["href"] else html.escape(n["title"])
            if pk and n["href"]:
                link = link.replace("<a ", f'<a data-peek="{tid}" ', 1)
            how = "/".join(n.get("how") or [])
            out.append(
                '<li class="golook-row">'
                + link
                + (blotter_peek_template(tid, pk) if pk and n["href"] else "")
                + f'<span class="golook-n">{html.escape(terminal_shown(n["bank"]))}</span>'
                + f'<span class="golook-addr golook-wide">{html.escape(n["address"])}'
                + (f' \u00b7 {html.escape(how)}' if how else "")
                + "</span></li>"
            )
        out.append("</ol>")
        if any(n.get("peek") and n["href"] for n in note_rows):
            out.append(BLOTTER_PEEK_JS)

    if cards:
        out.append("<h2>cards \u00b7 lore</h2>")
        out.append(_tags_rows(cards))
    try:  # ROSEDOC_WIRE: tag backlinks from the rosedoc index
        bl = rosedoc_backlinks_html(word or "", rosedoc_page_of(target))
        if bl:
            out.append(bl)
    except Exception:
        pass
    return word or target.stem, out


def tags_plain_index_body() -> list[str]:
    """Plain tags home: every word page A-Z with a count of pages that use it."""
    root = tags_host_root()
    words: list[tuple[str, str]] = []
    if root is not None and root.is_dir():
        hide = {n.lower() for n in RESERVED_NOTES}
        for p in sorted(root.glob("*" + _rd.SUFFIX)):  # ROSEDOC_WIRE: tag pages are rosedocs
            if not _rd.is_rosedoc(p) or p.name.startswith("_") or stash_name(p.name):
                continue
            w = _tags_word_of(p / _rd.PAGE)
            if w and all(w != x for x, _ in words):
                words.append((w, p.name))
    # same use tally as the Emporium rail badges (pin + hash + thread out/in/rel)
    try:
        tally = charlie_word_use_tally() or {}
    except Exception:
        tally = {}
    out: list[str] = []
    out.append('<h1 class="golook-title">tags</h1>')

    def count(w: str) -> int:
        return int((tally.get(w) or {}).get("n") or 0)

    def tip(w: str) -> str:
        row = tally.get(w) or {}
        bits = [f"{int(row.get(k) or 0)} {lab}" for k, lab in (("pin", "pin"), ("hash", "hash"), ("from", "out"), ("to", "in"), ("rel", "rel")) if int(row.get(k) or 0)]
        return " \u00b7 ".join(bits)

    rows = [(w, f, count(w)) for w, f in words]
    total = sum(1 for _w, _f, n in rows if n)
    out.append(
        '<p class="golook-sub tags-plain-counts">'
        + html.escape(f"{len(rows)} words \u00b7 {total} in use \u00b7 counts = uses (pin, hash, thread)")
        + "</p>"
    )
    letters: dict[str, list[str]] = {}
    for w, fname, n in sorted(rows, key=lambda r: r[0].lower()):
        lead = w[:1].lower()
        lead = lead if lead.isalpha() else "#"
        href = "/?h=" + TAGS_HOST_SLUG + "&p=" + quote(fname, safe="/")
        letters.setdefault(lead, []).append(
            f'<a class="crate-bin-chip{"" if n else " is-zero"}" href="{html.escape(href, True)}" title="{html.escape(tip(w), True)}">'
            + html.escape(w)
            + f'<span class="crate-bin-n"> {n}</span></a>'
        )
    if letters:
        out.append("<h2>words a\u2013z</h2>")
        out.append('<ol class="golook-rows golook-kv">')
        for lead in sorted(letters):
            out.append(
                f'<li class="golook-row"><span class="golook-key">{html.escape(lead)}</span>'
                + '<span class="crate-bin-chips">' + "".join(letters[lead]) + "</span></li>"
            )
        out.append("</ol>")
    else:
        out.append('<p class="golook-empty">no word pages yet.</p>')
    return out


def tags_plain_page(target: Path | None, toggle: str, unlocked: set[str] | None = None) -> bytes:
    if target is not None and target.is_file():
        title, body = tags_plain_word_body(target, unlocked)
        tail = '<span class="golook-dot"> / </span>' + html.escape(title)
        bar_rel = target.parent.name if target.name.lower() in (_rd.PAGE, ROSE_SKY) else target.name  # ROSEDOC_WIRE
    else:
        title, body = "tags", tags_plain_index_body()
        tail = ""
        bar_rel = ""
    return page(
        title,
        _tags_section(body, toggle, tail),
        "#6e6254",
        "lookup",
        POCKET_SCHEME + "." + TAGS_HOST_SLUG + ("/" + bar_rel if bar_rel else ""),
        librarian=False,
        body_class="golook-page tags-plain-page",
        chrome="tags \u00b7 " + title if title != "tags" else "tags",
    )
