from __future__ import annotations

# ROSEDOC_WIRE 20261015: rosedoc packages (X.rosedoc/) wired into OIX. Rosedoc-only, no dual-read.
# The page is X.rosedoc/file.md. Crate lives in rosedoc.yaml. Cabinet sidecars for a rosedoc page are
# virtual: io/ab/dx/tps text is a section of meta.yaml, charlie (CU) text is cu-tags.yaml.
import rosedoc as _rd

_RD_HOUSE = {"librarian": "io", "detective": "ab", "developer": "dx", "tps": "tps", "charlie": "cu"}
_RD_SEC_HEAD = re.compile(r"^([a-z]+):\s*$")


def rosedoc_page_of(p: Path) -> Path | None:
    """The rosedoc folder for a path inside it (or the folder itself). None otherwise."""
    try:
        return _rd.rosedoc_of(p)
    except Exception:
        return None


def _rd_meta_sections(folder: Path) -> dict[str, str]:
    try:
        text = (folder / _rd.META).read_text(encoding="utf-8")
    except OSError:
        return {}
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _RD_SEC_HEAD.match(line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None and (line.startswith("  ") or not line.strip()):
            out[cur].append(line[2:] if line.startswith("  ") else "")
    return {k: "\n".join(v).strip("\n") + "\n" for k, v in out.items()}


def _rd_meta_write(folder: Path, secs: dict[str, str]) -> None:
    order = [h for h in _rd.HOUSES if h in secs] + sorted(k for k in secs if k not in _rd.HOUSES)
    parts = []
    for h in order:
        body = secs[h].replace("\r\n", "\n").strip("\n")
        parts.append(h + ":\n" + "\n".join(("  " + l) if l else "" for l in body.split("\n")))
    _rd.atomic_write(folder / _rd.META, "\n".join(parts))


class RosedocSection(type(Path())):
    """A cabinet sidecar that lives inside a rosedoc package. Same Path API the cabinets use."""

    def __new__(cls, folder: Path, house: str):
        name = _rd.CU if house == "cu" else _rd.META + "#" + house
        self = super().__new__(cls, str(Path(folder) / name))
        self._rd_folder = Path(folder)
        self._rd_house = house
        return self

    def __init__(self, folder: Path, house: str):
        try:
            super().__init__(str(Path(folder) / (_rd.CU if house == "cu" else _rd.META + "#" + house)))
        except TypeError:
            pass

    def with_segments(self, *segs):
        return Path(*segs)

    @property
    def parent(self):
        return self._rd_folder

    def _real(self) -> Path:
        return self._rd_folder / (_rd.CU if self._rd_house == "cu" else _rd.META)

    def read_text(self, encoding=None, errors=None, newline=None):
        if self._rd_house == "cu":
            return self._real().read_text(encoding="utf-8")
        secs = _rd_meta_sections(self._rd_folder)
        if self._rd_house not in secs:
            raise FileNotFoundError(str(self))
        return secs[self._rd_house]

    def read_bytes(self):
        return self.read_text().encode("utf-8")

    def write_text(self, data, encoding=None, errors=None, newline=None):
        with _rd.lock_for(self._rd_folder):
            if self._rd_house == "cu":
                _rd.atomic_write(self._real(), data)
            else:
                secs = _rd_meta_sections(self._rd_folder)
                secs[self._rd_house] = data
                _rd_meta_write(self._rd_folder, secs)
        rosedoc_index_bump()
        return len(data)

    def is_file(self, *a, **k):
        try:
            if self._rd_house == "cu":
                return self._real().is_file() and bool(self._real().read_text(encoding="utf-8").strip())
            return self._rd_house in _rd_meta_sections(self._rd_folder)
        except OSError:
            return False

    def exists(self, *a, **k):
        return self.is_file()

    def is_dir(self, *a, **k):
        return False

    def stat(self, *a, **k):
        if not self.is_file():
            raise FileNotFoundError(str(self))
        return self._real().stat()

    def unlink(self, missing_ok=False):
        with _rd.lock_for(self._rd_folder):
            if not self.is_file():
                if missing_ok:
                    return
                raise FileNotFoundError(str(self))
            if self._rd_house == "cu":
                _rd.atomic_write(self._real(), "")
            else:
                secs = _rd_meta_sections(self._rd_folder)
                secs.pop(self._rd_house, None)
                _rd_meta_write(self._rd_folder, secs)
        rosedoc_index_bump()

    def resolve(self, strict=False):
        return self


def rosedoc_shelf(kind: str, target: Path) -> Path | None:
    folder = rosedoc_page_of(target)
    if folder is None:
        return None
    house = _RD_HOUSE.get(kind)
    return RosedocSection(folder, house) if house else None


def rosedoc_crate(folder: Path) -> str:
    return str(_rd.read_marker(folder).get("crate") or "").strip()


def rosedoc_ensure_crate(folder: Path) -> str:
    with _rd.lock_for(folder):
        mk = _rd.read_marker(folder)
        have = str(mk.get("crate") or "").strip()
        if have:
            return have
        mk["crate"] = mint_crate_id()
        _rd.atomic_write(folder / _rd.MARKER, _rd.dump_yaml(mk))
        return mk["crate"]


# ---------- ROSEDOC_WIRE milestone 3: the rosedoc index, notes, backlinks ----------

_BANK_HOUSE = {"detective": "ab", "librarian": "io", "developer": "dx"}
_RD_IDX: dict = {"idx": None, "at": 0.0}
_RD_IDX_LOCK = threading.Lock()


def rosedoc_index_bump() -> None:
    _RD_IDX["at"] = 0.0


def rosedoc_roots() -> list[Path]:
    out: list[Path] = []
    for host in discover_hosts().values():
        if host.kind == "roam" or host_is_exterior(host):
            continue
        try:
            if host.root.is_dir() and host.root not in out:
                out.append(host.root)
        except OSError:
            continue
    return out


def rosedoc_index() -> dict:
    """The disposable rosedoc index (rosedoc.build_index), re-stamped at most once a second."""
    with _RD_IDX_LOCK:
        idx = _RD_IDX["idx"]
        if idx is not None and time.monotonic() - _RD_IDX["at"] < 1.0:
            return idx
        idx = _rd.build_index(rosedoc_roots(), idx)
        _RD_IDX["idx"] = idx
        _RD_IDX["at"] = time.monotonic()
        return idx


def _rd_where(folder: Path) -> tuple[str, str]:
    """(pocket, href) for a rosedoc folder, in its own host."""
    host = host_for_path(folder)
    with using_host(host):
        pocket = pocket_key(folder)
        try:
            rel = folder.relative_to(active_vault()).as_posix()
        except ValueError:
            rel = folder.name
        return pocket, page_href(rel)


def rosedoc_note_record(folder: Path, note: dict, bank: str) -> dict:
    pocket, href = _rd_where(folder)
    nid = str(note.get("note_id") or "")
    body = str(note.get("body") or "").strip()
    try:
        at = int(note.get("date") or 0)
    except (TypeError, ValueError):
        at = 0
    return {
        "title": str(note.get("title") or nid),
        "href": href + "#" + nid,
        "rel": "",
        "crate": nid,
        "note_id": nid,
        "source_crate": rosedoc_crate(folder),
        "from": pocket,
        "mindset": str(note.get("classification") or "").strip(),
        "at": at,
        "when": tps_when(at) if at else "",
        "body": body,
        "snippet": " ".join(ln for ln in body.splitlines() if ln.strip())[:180],
    }


def rosedoc_note_peek(rec: dict, bank: str) -> dict:
    text = peek_clean_text(str(rec.get("body") or ""))
    if len(text) > PEEK_BODY_MAX:
        text = text[:PEEK_BODY_MAX].rsplit(" ", 1)[0].rstrip(" ,.;:") + "\u2026"
    fields = [(k, str(rec.get(k) or "").strip()) for k in ("mindset", "from")]
    return {
        "title": str(rec.get("title") or ""),
        "cabinet": terminal_shown(bank),
        "when": str(rec.get("when") or ""),
        "fields": [(k, v) for k, v in fields if v and len(v) <= PEEK_FIELD_MAX],
        "text": text,
    }


def rosedoc_notes_for(bank: str, crate: str = "", q: str = "") -> list[tuple[Path, dict, dict]]:
    """(folder, note, record) for one house: on the rosedoc with this crate, or matching q."""
    house = _BANK_HOUSE.get(bank)
    if not house:
        return []
    want = norm_crate(crate) if crate else ""
    needle = (q or "").strip().lower()
    out = []
    for key, d in rosedoc_index()["docs"].items():
        if want and norm_crate(d.get("crate") or "") != want:
            continue
        if not any(n.get("house") == house for n in d.get("notes") or []):
            continue
        folder = Path(key)
        for n in _rd.read_notes(folder):
            if n.get("house") != house:
                continue
            rec = rosedoc_note_record(folder, n, bank)
            if needle:
                blob = " ".join([rec["title"], rec["mindset"], rec["from"], rec["body"]]).lower()
                if needle not in blob:
                    continue
            out.append((folder, n, rec))
    return out


def rosedoc_find_note(note_id: str):
    """(folder, notes, i) for a note id, or None."""
    nid = (note_id or "").strip()
    for key, d in rosedoc_index()["docs"].items():
        if any(n.get("note_id") == nid for n in d.get("notes") or []):
            folder = Path(key)
            notes = _rd.read_notes(folder)
            for i, n in enumerate(notes):
                if n.get("note_id") == nid:
                    return folder, notes, i
    return None


def rosedoc_cu_sections() -> list[Path]:
    return [RosedocSection(Path(k), "cu") for k in rosedoc_index()["docs"]]


def rosedoc_backlinks_html(word: str, here: Path | None = None) -> str:
    """Tag backlinks, from the rosedoc index only: rosedocs whose page, CU tags or notes use #word."""
    word = tag_slug(word)
    if not word:
        return ""
    idx = rosedoc_index()
    skip = str(here) if here is not None else ""
    rows = []
    for key in sorted(idx["by_tag"].get(word) or [], key=lambda k: (idx["docs"][k]["title"] or "").lower()):
        if key == skip:
            continue
        pocket, href = _rd_where(Path(key))
        rows.append(
            '<li class="golook-row">'
            + _lookup_a(href, idx["docs"][key]["title"] or Path(key).name, "golook-key")
            + f'<span class="golook-addr golook-wide">{html.escape(pocket)}</span></li>'
        )
    if not rows:
        return ""
    return '<h2>backlinks</h2><ol class="golook-rows">' + "".join(rows) + "</ol>"


# ---------- ROSEDOC_WIRE milestone 4: minting content pages as rosedocs ----------

def is_rosedoc_page(p: Path) -> bool:
    return p.name.lower() in (_rd.PAGE, ROSE_SKY) and _rd.is_rosedoc(p.parent)


def page_name(p: Path) -> str:
    """ROSEDOC parity: the name a page answers to. <slug>.rosedoc/file.md -> slug; x.md -> x."""
    if is_rosedoc_page(p):
        return p.parent.name[: -len(_rd.SUFFIX)]
    if p.name.lower().endswith(_rd.SUFFIX):
        return p.name[: -len(_rd.SUFFIX)]
    return p.stem


def rosedoc_free_stem(folder: Path, stem: str, mine: Path | None = None) -> str:
    """stem, or stem-2.. when a page or package by that name is already in the folder (mine excepted)."""
    names = set()
    try:
        names = {x.name.lower() for x in folder.iterdir() if mine is None or x.resolve() != mine.resolve()}
    except OSError:
        pass
    for i in range(1, 80):
        cand = stem if i == 1 else f"{stem}-{i}"
        if (cand + ".md").lower() not in names and (cand + _rd.SUFFIX).lower() not in names \
                and (cand + ".sky").lower() not in names:  # SKYSHARED: x.sky is a page by that name too
            return cand
    return ""


def rosedoc_mint_page(parent: Path, stem: str, title: str, crate: str, page_text: str,
                      page_file: str | None = None) -> Path:
    """New content page: <stem>.rosedoc/ with rosedoc.yaml (crate stamp) and file.md. Other parts lazily.
    page_text is the whole file.md (front matter + body); a crate: line in it is dropped.
    SKYSHARED: page_file="file.sky" mints a Sky page in the package instead."""
    folder = parent / (stem + _rd.SUFFIX)
    folder.mkdir(parents=False, exist_ok=False)
    with _rd.lock_for(folder):
        _rd.atomic_write(folder / _rd.MARKER, _rd.dump_yaml(
            {"rosedoc": _rd.FORMAT, "crate": crate, "title": title, "created": int(time.time())}))
        _rd.atomic_write(folder / (page_file or _rd.PAGE), drop_fm_key(page_text, "crate")[0])
    rosedoc_index_bump()
    crate_index_bump()
    return folder


def rosedoc_rename(folder: Path, new_stem: str, new_title: str) -> Path:
    """Rename a package: one folder move, title in rosedoc.yaml (and file.md when it used the old one)."""
    dest = folder.parent / (new_stem + _rd.SUFFIX)
    with _rd.lock_for(folder):
        mk = _rd.read_marker(folder)
        old_title = str(mk.get("title") or "")
        mk["title"] = new_title
        _rd.atomic_write(folder / _rd.MARKER, _rd.dump_yaml(mk))
        page = folder / _rd.PAGE
        try:
            text = page.read_text(encoding="utf-8")
            live = str(parse_fm(text)[0].get("title") or "").strip()
            if not live or live == old_title or live == folder.name[: -len(_rd.SUFFIX)]:
                _rd.atomic_write(page, patch_fm_keys(text, {"title": yaml_scalar(new_title)}))
        except OSError:
            pass
        if dest.resolve() != folder.resolve():
            if folder.name.lower() == dest.name.lower():
                mid = folder.parent / (dest.name + ".__renaming__")
                folder.replace(mid)
                mid.replace(dest)
            else:
                folder.replace(dest)
    rosedoc_index_bump()
    crate_index_bump()
    return dest


def rosedoc_slug(title: str) -> str:
    """The folder rule: ascii-fold, lowercase, drop apostrophes/punctuation, spaces -> hyphens, collapse, trim."""
    import unicodedata
    t = unicodedata.normalize("NFKD", str(title or "")).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"['\u2019`]", "", t)
    t = re.sub(r"[^a-z0-9\s-]+", " ", t)
    t = re.sub(r"[\s-]+", "-", t).strip("-")
    return t
