"""OIX component: cabinets. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def terminal_shown(name: str) -> str:
    """Display name for a cabinet id / house word; unknown words pass through."""
    key = (name or "").strip().lower()
    return TERMINAL_LABEL.get(key, name)


def mouth_canon(raw: str) -> str:
    """Cabinet mouth. agent/agt → detective. The lookout host go.agent is not a mouth."""
    s = (raw or "").strip().lower()
    return MOUTH_CANON.get(s, s)


def card_pop_href(crate: str) -> str:
    c = norm_crate(crate)
    return "/?card=" + quote(c) if c else "/"


def rom_recipe(rid: str) -> dict | None:
    rid = rom_id_ok(rid)
    if not rid or not ROM_LAUNCHES.is_file():
        return None
    try:
        data = json.loads(ROM_LAUNCHES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    rec = (data.get("recipes") or {}).get(rid)
    if not isinstance(rec, dict):
        return None
    return rec


def shelf_rel(root: Path, rel: Path) -> Path | None:
    dest = (root / rel).resolve() if not active_host() else (root / active_host() / rel).resolve()
    try:
        dest.relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    return dest


def blot_dump(obj: dict) -> str:
    lines = [
        "house: " + yaml_scalar(str(obj.get("house") or "LIBRARIAN")),
        "pocket: " + yaml_scalar(str(obj.get("pocket") or "/")),
    ]
    crate = str(obj.get("crate") or "").strip()
    if crate:
        lines.append("crate: " + yaml_scalar(crate))
    try:
        nxt = int(obj.get("next") or 1)
    except (TypeError, ValueError):
        nxt = 1
    if nxt < 1:
        nxt = 1
    lines.append("next: " + str(nxt))
    thoughts = obj.get("thoughts") or []
    if not isinstance(thoughts, list) or not thoughts:
        lines.append("thoughts: []")
    else:
        lines.append("thoughts:")
        for t in thoughts:
            if not isinstance(t, dict):
                continue
            leaf = str(t.get("leaf") or "").replace("\r\n", "\n").replace("\r", "\n")
            if leaf.endswith("\n"):
                leaf = leaf[:-1]
            try:
                at = int(t.get("at") or 0)
            except (TypeError, ValueError):
                at = 0
            lines.append("  - id: " + yaml_scalar(str(t.get("id") or "")))
            lines.append("    at: " + str(at))
            lines.append("    leaf: |")
            if not leaf:
                lines.append("      ")
            else:
                for line in leaf.split("\n"):
                    lines.append("      " + line)
            if str(obj.get("house") or "").upper() == "CHARLIE":
                continue  # CU_NO_BINS 20261015: a CU thought is just its word (id/at/leaf)
            lines.append("    tags: " + yaml_str_list([str(x) for x in (t.get("tags") or [])]))
            lines.append(
                "    namespaces: " + yaml_str_list([str(x) for x in (t.get("namespaces") or [])])
            )
            lines.append("    times: " + yaml_str_list([str(x) for x in (t.get("times") or [])]))
            lines.append("    cites: " + yaml_str_list([str(x) for x in (t.get("cites") or [])]))
    threads = obj.get("threads") or []
    if isinstance(threads, list) and threads:
        lines.append("threads:")
        for t in threads:
            if not isinstance(t, dict):
                continue
            try:
                at = int(t.get("at") or 0)
            except (TypeError, ValueError):
                at = 0
            lines.append("  - id: " + yaml_scalar(str(t.get("id") or "")))
            lines.append("    at: " + str(at))
            lines.append("    from: " + yaml_scalar(str(t.get("from") or "")))
            lines.append("    rel: " + yaml_scalar(str(t.get("rel") or "")))
            lines.append("    to: " + yaml_scalar(str(t.get("to") or "")))
    return "\n".join(lines) + "\n"


def blot_load(text: str) -> dict:
    empty = empty_blot("/")
    if not (text or "").strip():
        return empty
    house = "LIBRARIAN"
    pocket = "/"
    crate = ""
    nxt = 1
    thoughts: list[dict] = []
    threads: list[dict] = []
    section = "thoughts"
    cur: dict | None = None
    in_leaf = False
    leaf_lines: list[str] = []

    def finish_leaf() -> None:
        nonlocal in_leaf, leaf_lines, cur
        if cur is not None and in_leaf:
            leaf = "\n".join(leaf_lines)
            if leaf.endswith("\n"):
                leaf = leaf[:-1]
            marks = parse_sigils(leaf)
            cur["leaf"] = leaf
            cur["tags"] = marks["tags"]
            cur["namespaces"] = marks["namespaces"]
            cur["times"] = marks["times"]
            cur["cites"] = marks["cites"]
        in_leaf = False
        leaf_lines = []

    def finish_item() -> None:
        nonlocal cur
        finish_leaf()
        if cur is None:
            return
        if section == "threads":
            threads.append(cur)
        else:
            thoughts.append(cur)
        cur = None

    def new_thought() -> dict:
        return {
            "id": "",
            "at": 0,
            "leaf": "",
            "tags": [],
            "namespaces": [],
            "times": [],
            "cites": [],
        }

    def new_thread() -> dict:
        return {"id": "", "at": 0, "from": "", "rel": "", "to": ""}

    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if in_leaf:
            if raw_line.startswith("      "):
                leaf_lines.append(raw_line[6:])
                continue
            if raw_line.strip() == "":
                leaf_lines.append("")
                continue
            finish_leaf()
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not raw_line.startswith((" ", "\t")) and ":" in stripped:
            finish_item()
            key, val = stripped.split(":", 1)
            key = key.strip()
            val = val.strip()
            if key == "house":
                house = val.strip('"').strip("'") or house
            elif key == "pocket":
                pocket = val.strip('"').strip("'") or "/"
            elif key == "crate":
                crate = val.strip('"').strip("'")
            elif key == "next":
                try:
                    nxt = int(val)
                except ValueError:
                    nxt = 1
            elif key == "thoughts":
                section = "thoughts"
            elif key == "threads":
                section = "threads"
            continue
        if raw_line.startswith("  - "):
            finish_item()
            cur = new_thread() if section == "threads" else new_thought()
            rest = raw_line[4:]
            if ":" in rest:
                k, v = rest.split(":", 1)
                if k.strip() == "id":
                    cur["id"] = v.strip().strip('"').strip("'")
            continue
        if cur is None or ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key == "id":
            cur["id"] = val
        elif key == "at":
            try:
                cur["at"] = int(val)
            except ValueError:
                cur["at"] = 0
        elif section == "threads":
            if key == "from":
                cur["from"] = val
            elif key == "rel":
                cur["rel"] = val
            elif key == "to":
                cur["to"] = val
        elif key == "leaf":
            if val == "|" or val.startswith("|"):
                in_leaf = True
                leaf_lines = []
            else:
                cur["leaf"] = val
                marks = parse_sigils(cur["leaf"])
                cur.update(marks)
        elif key == "tags":
            cur["tags"] = parse_flow_list(val)
        elif key == "namespaces":
            cur["namespaces"] = parse_flow_list(val)
        elif key == "times":
            cur["times"] = parse_flow_list(val)
        elif key == "cites":
            cur["cites"] = parse_flow_list(val)
    finish_item()
    if nxt < 1:
        nxt = 1
    return {
        "house": house or "LIBRARIAN",
        "pocket": pocket or "/",
        "crate": crate,
        "next": nxt,
        "thoughts": thoughts,
        "threads": threads,
    }


def empty_blot(pocket: str, house: str = "LIBRARIAN") -> dict:
    return {
        "house": house or "LIBRARIAN",
        "pocket": pocket or "/",
        "crate": "",
        "next": 1,
        "thoughts": [],
        "threads": [],
    }


def shelf_file(kind: str, target: Path) -> Path | None:
    spec = SHELF_KIND.get(mouth_canon(kind) if kind else kind)
    if not spec:
        return None
    if spec["scope"] == "page":  # ROSEDOC_WIRE
        rd = rosedoc_shelf(mouth_canon(kind) if kind else kind, target)
        if rd is not None:
            return rd
    try:
        root = spec["root"].resolve()
        vault = active_vault().resolve()
        page = target.resolve()
    except OSError:
        return None
    if spec["scope"] == "index":
        folder = nearest_index_folder(page)
        if folder is None:
            return None
        page = folder
    if is_vault_root(page):
        rel = Path("_index.yaml")
    elif page.is_dir():
        try:
            rel = page.relative_to(vault) / "_index.yaml"
        except ValueError:
            return None
    elif page.suffix.lower() == ".md":
        try:
            rel = page.relative_to(vault).with_suffix(".yaml")
        except ValueError:
            return None
    elif page.suffix.lower() in {".canvas", ".chip"}:
        # Keep full name so sibling foo.md / foo.canvas / foo.chip do not share one yaml.
        try:
            rel = Path(str(page.relative_to(vault)) + ".yaml")
        except ValueError:
            return None
    else:
        return None
    if ".." in rel.parts:
        return None
    return shelf_rel(root, rel)


def _shelf_retarget_pocket(kind: str, yaml_path: Path, pocket: str) -> None:
    """Refresh pocket: inside a cabinet sidecar after its page was renamed."""
    spec = SHELF_KIND.get(kind) or {}
    house = str(spec.get("house") or kind).upper()
    if kind == "tps":
        obj = tps_read(yaml_path, pocket)
        obj["pocket"] = pocket
        tps_write(yaml_path, obj)
        return
    obj = blot_read(yaml_path, pocket, house)
    obj["pocket"] = pocket
    blot_write(yaml_path, obj)


def folder_clay_files(target: Path) -> list[tuple[str, Path]]:
    """Which vault notes the page face can edit.

    Named note: the note itself, plus the nearest `_shell` if you are
    still inside that shell's zone (so BIOS can open shell from deep pages).

    Guest `.chip` / plain text (`.py`, `.txt`, …): never a note clay.
    Only the ancestor `_shell.md`. BIOS Keep / Rename / page face stay
    off the guest paper.

    Folder (or index/_shell): this folder's paper, then local shell if it
    exists; else the ancestor zone shell. Paper stays this folder — never an
    ancestor's paper. The paper file may not exist yet; Keep writes it.
    """
    if target.is_file() and is_guest_paper_path(target):
        out: list[tuple[str, Path]] = []
        zone = nearest_index_folder(target) or target.parent
        shell = shell_path(zone)
        if shell.is_file():
            out.append(("shell", shell))
        return out
    if target.is_file() and target.suffix.lower() == ".md":
        name = target.name.lower()
        if name not in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
            out: list[tuple[str, Path]] = [("note", target)]
            try:
                here = target.resolve()
            except OSError:
                here = target
            zone = nearest_index_folder(target)
            if zone is not None:
                shell = shell_path(zone)
                try:
                    ok = shell.is_file() and shell.resolve() != here
                except OSError:
                    ok = shell.is_file()
                if ok:
                    out.append(("shell", shell))
            return out
        target = target.parent
    if not target.is_dir():
        return []
    out = []
    start = lobby_start(target)
    if start is not None:
        out.append(("note", start))
        return out
    out.append(("paper", target / PAPER_NAME))
    shell = shell_path(target)
    if shell.is_file():
        out.append(("shell", shell))
    else:
        zone = nearest_index_folder(target)
        if zone is not None:
            try:
                same = zone.resolve() == target.resolve()
            except OSError:
                same = zone == target
            if not same:
                zshell = shell_path(zone)
                if zshell.is_file():
                    out.append(("shell", zshell))
    return out


def clay_payload(
    path: Path, kind: str, *, here_folder: Path | None = None
) -> dict | None:
    headers, markdown, crate = "", "", ""
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError:
            text = ""
        headers, markdown = split_note(text)
        crate = file_crate(path)
    try:
        here = path if path.is_file() else path.parent
        pocket = pocket_key(here)
    except OSError:
        pocket = pocket_key(path.parent)
    dir_rel = ""
    shell_here = True
    try:
        vault = active_vault().resolve()
        parent = path.parent.resolve() if path.is_file() else path.resolve()
        try:
            dir_rel = "" if is_vault_root(parent) else parent.relative_to(vault).as_posix()
        except ValueError:
            dir_rel = ""
        if kind == "shell" and here_folder is not None:
            try:
                shell_here = parent == here_folder.resolve()
            except OSError:
                shell_here = False
    except OSError:
        pass
    return {
        "kind": kind,
        "pocket": pocket,
        "crate": crate,
        "headers": headers,
        "markdown": markdown,
        "file": path.name,
        "dir": dir_rel,
        "here": shell_here,
    }


def clay_folder(target: Path) -> Path | None:
    """The folder a launched note lands in: this hall, or the parent of this note."""
    if target.is_file():
        return target.parent
    if target.is_dir():
        return target
    return None


def blot_read(path: Path, pocket: str, house: str = "LIBRARIAN") -> dict:
    empty = empty_blot(pocket, house)
    if not path.is_file():
        return empty
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return empty
    obj = blot_load(text)
    obj["house"] = house
    obj["pocket"] = pocket or obj.get("pocket") or "/"
    try:
        nxt = int(obj.get("next") or 1)
    except (TypeError, ValueError):
        nxt = 1
    obj["next"] = max(1, nxt)
    thoughts = obj.get("thoughts") or []
    obj["thoughts"] = [t for t in thoughts if isinstance(t, dict)]
    threads = obj.get("threads") or []
    obj["threads"] = [t for t in threads if isinstance(t, dict)]
    return obj


def blot_write(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(blot_dump(obj), encoding="utf-8")


def catalog_dump(obj: dict) -> str:
    lines = [
        "house: " + yaml_scalar(str(obj.get("house") or "LIBRARIAN")),
        "pocket: " + yaml_scalar(str(obj.get("pocket") or "/")),
    ]
    crate = str(obj.get("crate") or "").strip()
    if crate:
        lines.append("crate: " + yaml_scalar(crate))
    fields = obj.get("fields") or []
    if not isinstance(fields, list) or not fields:
        lines.append("fields: []")
        return "\n".join(lines) + "\n"
    lines.append("fields:")
    for f in fields:
        if not isinstance(f, dict):
            continue
        kind = str(f.get("type") or "input").strip().lower()
        if kind not in FIELD_TYPES:
            kind = "input"
        lines.append("  - type: " + kind)
        lines.append("    label: " + yaml_scalar(str(f.get("label") or "")))
        val = f.get("value")
        if kind == "bool":
            lines.append("    value: " + ("true" if val in (True, "true", "1", 1) else "false"))
        elif kind == "time":
            try:
                lines.append("    value: " + str(int(val)))
            except (TypeError, ValueError):
                lines.append("    value: " + yaml_scalar(str(val or "")))
        else:
            lines.append("    value: " + yaml_scalar("" if val is None else str(val)))
    return "\n".join(lines) + "\n"


def empty_catalog(pocket: str, house: str = "LIBRARIAN") -> dict:
    return {
        "house": house or "LIBRARIAN",
        "pocket": pocket or "/",
        "crate": "",
        "fields": [],
        "lore": [],
    }


def catalog_load(text: str, house: str = "LIBRARIAN") -> dict:
    empty = empty_catalog("/", house)
    if not (text or "").strip():
        return empty
    pocket = "/"
    crate = ""
    fields: list[dict] = []
    cur: dict | None = None
    in_fields = False

    def finish() -> None:
        nonlocal cur
        if cur is not None:
            fields.append(cur)
            cur = None

    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("thoughts:"):
            in_fields = False
            finish()
            continue
        if stripped.startswith("fields:"):
            in_fields = True
            finish()
            continue
        if raw_line.startswith("  - "):
            if not in_fields:
                continue
            finish()
            finish()
            cur = {"type": "input", "label": "", "value": ""}
            rest = raw_line[4:]
            if ":" in rest:
                k, v = rest.split(":", 1)
                if k.strip() == "type":
                    t = v.strip().strip('"').strip("'").lower()
                    cur["type"] = t if t in FIELD_TYPES else "input"
            continue
        if ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = val.strip()
        if cur is None:
            if key == "house":
                house = val.strip('"').strip("'") or house
            elif key == "pocket":
                pocket = val.strip('"').strip("'") or "/"
            elif key == "crate":
                crate = val.strip('"').strip("'")
            continue
        if key == "type":
            t = val.strip('"').strip("'").lower()
            cur["type"] = t if t in FIELD_TYPES else "input"
        elif key == "label":
            cur["label"] = val.strip('"').strip("'")
        elif key == "value":
            kind = str(cur.get("type") or "input")
            raw = val.strip('"').strip("'")
            if kind == "bool":
                cur["value"] = raw.lower() in ("true", "1", "yes")
            elif kind == "time":
                try:
                    cur["value"] = int(raw)
                except ValueError:
                    cur["value"] = raw
            else:
                cur["value"] = raw
    finish()
    return {
        "house": house or "LIBRARIAN",
        "pocket": pocket or "/",
        "crate": crate,
        "fields": fields,
        "lore": [],
    }


def catalog_read(path: Path, pocket: str, house: str = "LIBRARIAN") -> dict:
    empty = empty_catalog(pocket, house)
    if not path.is_file():
        return empty
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return empty
    obj = catalog_load(text, house)
    obj["house"] = house or "LIBRARIAN"
    obj["pocket"] = pocket or obj.get("pocket") or "/"
    return obj


def catalog_write(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(catalog_dump(obj), encoding="utf-8")


def suggest_empty() -> dict[str, list[str]]:
    return {k: [] for k in (*FIELD_TYPES, "class")}


def suggest_load(path: Path | None = None) -> dict[str, list[str]]:
    out = suggest_empty()
    dest = path if path is not None else CATALOG["librarian"]["suggest"]
    if not dest.is_file():
        return out
    try:
        text = dest.read_text(encoding="utf-8")
    except OSError:
        return out
    cur = ""
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line and not line.startswith("-"):
            key, rest = line.split(":", 1)
            key = key.strip().lower()
            if key not in out:
                continue
            cur = key
            rest = rest.strip()
            if rest and rest != "[]":
                out[key] = parse_flow_list(rest)
            continue
        if line.startswith("-") and cur:
            word = line[1:].strip().strip('"').strip("'")
            if word and word not in out[cur]:
                out[cur].append(word)
    return out


def suggest_dump(obj: dict[str, list[str]]) -> str:
    lines = []
    for key in (*FIELD_TYPES, "class"):
        lines.append(key + ": " + yaml_str_list(obj.get(key) or []))
    return "\n".join(lines) + "\n"


def suggest_remember(mouth: str, kind: str, word: str) -> None:
    spec = CATALOG.get(mouth)
    kind = (kind or "").strip().lower()
    word = (word or "").strip()
    if not spec or kind not in (*FIELD_TYPES, "class") or not word:
        return
    dest = spec["suggest"]
    bank = suggest_load(dest)
    if word not in bank[kind]:
        bank[kind].append(word)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(suggest_dump(bank), encoding="utf-8")


def tps_norm_grain(raw) -> str:
    g = str(raw or "").strip().lower()
    return g if g in TPS_GRAINS else "clock"


def tps_anchor(year: int, month: int = 1, day: int = 1, hour: int = 0, minute: int = 0) -> int:
    return int(datetime(int(year), int(month), int(day), int(hour), int(minute)).timestamp())


def parse_tps_time(raw: str) -> tuple[int, str] | None:
    s = (raw or "").strip()
    if not s:
        return None
    if re.fullmatch(r"-?\d+", s):
        n = int(s)
        if 1000 <= n <= 2999:
            return tps_anchor(n), "year"
        return n, "clock"
    iso = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
        grain = "clock" if ("T" in iso or ":" in s) else "day"
        return int(dt.timestamp()), grain
    except ValueError:
        pass
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", s)
    if m:
        try:
            return tps_anchor(int(m.group(1)), int(m.group(2))), "month"
        except ValueError:
            return None
    cleaned = re.sub(r"^[Â©à¸‰]\s*", "", s)
    jam = re.fullmatch(
        r"(?i)(\d{4})\s*(january|february|febuary|march|april|may|june|july|august|september|october|november|december)",
        cleaned,
    )
    if jam:
        return tps_anchor(int(jam.group(1)), TPS_PARSE_MONTHS[jam.group(2).lower()]), "month"
    jam = re.fullmatch(
        r"(?i)(january|february|febuary|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})",
        cleaned,
    )
    if jam:
        return tps_anchor(int(jam.group(2)), TPS_PARSE_MONTHS[jam.group(1).lower()]), "month"
    dayish = re.fullmatch(
        r"(?i)(january|february|febuary|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})",
        cleaned,
    )
    if dayish:
        return (
            tps_anchor(int(dayish.group(3)), TPS_PARSE_MONTHS[dayish.group(1).lower()], int(dayish.group(2))),
            "day",
        )
    dayish = re.fullmatch(
        r"(?i)(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|febuary|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})",
        cleaned,
    )
    if dayish:
        return (
            tps_anchor(int(dayish.group(3)), TPS_PARSE_MONTHS[dayish.group(2).lower()], int(dayish.group(1))),
            "day",
        )
    dayish = re.fullmatch(
        r"(?i)(\d{4})\s+(jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|january|february|febuary|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?",
        cleaned,
    )
    if dayish:
        return (
            tps_anchor(int(dayish.group(1)), TPS_PARSE_MONTHS[dayish.group(2).lower()], int(dayish.group(3))),
            "day",
        )
    for fmt, grain in (
        ("%Y-%m-%d %H:%M:%S", "clock"),
        ("%Y-%m-%d %H:%M", "clock"),
        ("%Y-%m-%dT%H:%M:%S", "clock"),
        ("%Y-%m-%dT%H:%M", "clock"),
        ("%Y-%m-%d", "day"),
        ("%m/%d/%Y %H:%M", "clock"),
        ("%m/%d/%Y", "day"),
        ("%d/%m/%Y %H:%M", "clock"),
        ("%d/%m/%Y", "day"),
        ("%B %Y", "month"),
        ("%b %Y", "month"),
        ("%Y %B", "month"),
        ("%Y %b", "month"),
        ("%B %d %Y", "day"),
        ("%b %d %Y", "day"),
        ("%d %B %Y", "day"),
        ("%d %b %Y", "day"),
        ("%Y %B %d", "day"),
        ("%Y %b %d", "day"),
    ):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return int(dt.timestamp()), grain
        except ValueError:
            continue
    return None


def tps_ordinal(n: int) -> str:
    if 10 <= (n % 100) <= 20:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def tps_clock(stamp: datetime) -> str:
    hour = stamp.strftime("%I").lstrip("0") or "12"
    return hour + stamp.strftime(":%M").lower() + stamp.strftime("%p").lower()


def tps_hour(stamp: datetime) -> str:
    hour = stamp.strftime("%I").lstrip("0") or "12"
    return hour + stamp.strftime("%p").lower()


def tps_slices_of(at: int, grain: str = "clock") -> dict[str, str]:
    try:
        stamp = datetime.fromtimestamp(int(at))
    except (TypeError, ValueError, OSError):
        return {}
    grain = tps_norm_grain(grain)
    full = {
        "month": stamp.strftime("%B").lower(),
        "day": tps_ordinal(stamp.day),
        "year": str(stamp.year),
        "hour": tps_hour(stamp),
        "clock": tps_clock(stamp),
    }
    return {k: full[k] for k in TPS_GRAIN_SLICES[grain] if full.get(k)}


def tps_when(at: int, grain: str = "clock") -> str:
    try:
        stamp = datetime.fromtimestamp(int(at))
    except (TypeError, ValueError, OSError):
        return str(at)
    grain = tps_norm_grain(grain)
    if grain == "year":
        return str(stamp.year)
    if grain == "month":
        return stamp.strftime("%B %Y")
    if grain == "day":
        return stamp.strftime("%d %B %Y").lstrip("0")
    return stamp.strftime("%d %B %Y").lstrip("0") + ", " + tps_clock(stamp)


def tps_when_href(at: int, grain: str, slices: dict) -> str:
    grain = tps_norm_grain(grain)
    if grain == "clock":
        return tps_href("unix", str(at))
    filt = {}
    for kind in TPS_GRAIN_SLICES[grain]:
        word = str((slices or {}).get(kind) or "").strip()
        if word:
            filt[kind] = word
    return tps_href(filt) if filt else ""


def tps_title_slug(title: str) -> str:
    s = re.sub(r"\s+", "-", (title or "").strip().lower())
    s = re.sub(r"[^a-z0-9-]+", "", s).strip("-")
    return s[:48] or "date"


def tps_href(kind_or_filters=None, value: str = "", extra: dict | None = None, sort: str = "", order: str = "") -> str:
    if isinstance(kind_or_filters, dict):
        filt = dict(kind_or_filters)
    elif kind_or_filters:
        filt = {str(kind_or_filters): value}
    else:
        filt = {}
    if extra:
        for k, v in extra.items():
            if v:
                filt[k] = v
    parts = ["m=tps"]
    for k in TPS_FILTER_KEYS:
        val = str(filt.get(k) or "").strip()
        if val:
            parts.append(k + "=" + quote(val))
    sort = (sort or "").strip().lower()
    if sort in TPS_SORT_KEYS:
        parts.append("sort=" + quote(sort))
    order = (order or "").strip().lower()
    if order in ("asc", "desc"):
        parts.append("dir=" + quote(order))
    return "/?" + "&".join(parts)


def tps_stamp_matches(
    filters: dict[str, str], title: str, at: int, slices: dict, grain: str = "clock"
) -> bool:
    grain = tps_norm_grain(grain)
    for kind, raw in (filters or {}).items():
        want = norm_chip(raw)
        if not want:
            continue
        if kind == "title":
            word = title
        elif kind == "unix":
            if grain != "clock":
                return False
            word = str(at)
        elif kind == "hour":
            word = str(slices.get("hour") or "")
        elif kind == "clock":
            clock = str(slices.get("clock") or "")
            hour = str(slices.get("hour") or "")
            if ":" not in want:
                word = hour
            else:
                word = clock
        else:
            word = str(slices.get(kind) or "")
        if not word or norm_chip(word) != want:
            return False
    return True


def tps_page_env(target: Path | None) -> str:
    if target is None:
        return ""
    page = target if target.is_file() else None
    if page is not None:
        env = env_name(str(read_md_meta(page).get("environment") or ""))
        if env:
            return env
    folder = nearest_index_folder(target)
    if folder is None:
        return ""
    shell = shell_path(folder)
    if not shell.is_file():
        return ""
    return env_name(str(read_md_meta(shell).get("environment") or "")) or ""


def stamp_room_environment(room_dest: Path, env: str) -> None:
    """Write environment: into the room letter frontmatter (create FM if needed)."""
    env = env_name(env) or ""
    if not env or not room_dest:
        return
    try:
        if room_dest.is_file():
            text = room_dest.read_text(encoding="utf-8")
        else:
            text = ""
            room_dest.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    meta, body = parse_fm(text)
    cur = env_name(str(meta.get("environment") or "")) or ""
    if cur.lower() == env.lower():
        return
    meta["environment"] = env
    # rebuild simple yaml frontmatter
    keys = list(meta.keys())
    fm_lines = ["---"]
    for k in keys:
        v = meta.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, list):
            fm_lines.append(f"{k}:")
            for item in v:
                fm_lines.append(f"  - {item}")
        else:
            s = str(v).replace(chr(13), " ").replace(chr(10), " ").strip()
            fm_lines.append(f"{k}: {s}")
    fm_lines.append("---")
    new_text = chr(10).join(fm_lines) + chr(10) + (body or "").lstrip(chr(10))
    try:
        room_dest.write_text(new_text, encoding="utf-8")
    except OSError:
        return


def empty_tps(pocket: str) -> dict:
    return {
        "house": "TPS",
        "pocket": pocket or "/",
        "crate": "",
        "stamps": [],
        "slices": {
            "title": [],
            "month": [],
            "day": [],
            "year": [],
            "hour": [],
            "clock": [],
        },
        "titles": [],
    }


def tps_dump(obj: dict) -> str:
    lines = [
        "house: TPS",
        "pocket: " + yaml_scalar(str(obj.get("pocket") or "/")),
    ]
    crate = str(obj.get("crate") or "").strip()
    if crate:
        lines.append("crate: " + yaml_scalar(crate))
    stamps = obj.get("stamps") or []
    if not isinstance(stamps, list) or not stamps:
        lines.append("stamps: []")
        return "\n".join(lines) + "\n"
    lines.append("stamps:")
    for s in stamps:
        if not isinstance(s, dict):
            continue
        lines.append("  - id: " + yaml_scalar(str(s.get("id") or "")))
        lines.append("    title: " + yaml_scalar(str(s.get("title") or "")))
        try:
            lines.append("    at: " + str(int(s.get("at") or 0)))
        except (TypeError, ValueError):
            lines.append("    at: 0")
        grain = tps_norm_grain(s.get("grain"))
        if grain != "clock":
            lines.append("    grain: " + grain)
    return "\n".join(lines) + "\n"


def tps_stamp_apply(cur: dict, k: str, v: str) -> None:
    if k == "id":
        cur["id"] = v
    elif k == "title":
        cur["title"] = v
    elif k == "at":
        try:
            cur["at"] = int(v)
        except ValueError:
            cur["at"] = 0
    elif k == "grain":
        cur["grain"] = tps_norm_grain(v)


def tps_load(text: str, pocket: str) -> dict:
    obj = empty_tps(pocket)
    stamps: list[dict] = []
    cur: dict | None = None
    for raw_line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and ":" in stripped:
            if cur:
                stamps.append(cur)
            cur = {"id": "", "title": "", "at": 0, "grain": "clock"}
            rest = stripped[2:]
            if ":" in rest:
                k, v = rest.split(":", 1)
                tps_stamp_apply(cur, k.strip().lower(), v.strip().strip('"').strip("'"))
            continue
        if cur is not None and stripped.startswith(("id:", "title:", "at:", "grain:")):
            k, v = stripped.split(":", 1)
            tps_stamp_apply(cur, k.strip().lower(), v.strip().strip('"').strip("'"))
            continue
        if ":" in stripped and not stripped.startswith("-"):
            k, v = stripped.split(":", 1)
            k = k.strip().lower()
            v = v.strip().strip('"').strip("'")
            if k == "pocket" and v:
                obj["pocket"] = v
            elif k == "crate" and v:
                obj["crate"] = v
    if cur:
        stamps.append(cur)
    obj["stamps"] = [s for s in stamps if s.get("title") and s.get("at")]
    return obj


def tps_read(path: Path, pocket: str) -> dict:
    empty = empty_tps(pocket)
    if not path.is_file():
        return empty
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return empty
    obj = tps_load(text, pocket)
    obj["pocket"] = pocket or obj.get("pocket") or "/"
    return obj


def tps_write(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tps_dump(obj), encoding="utf-8")


def tps_stamp_quiet(target: Path, title: str, at: int, grain: str = "clock") -> None:
    """Write one TPS stamp. No lock. Skip if this title is already on the page."""
    title = (title or "").strip()
    try:
        at = int(at)
    except (TypeError, ValueError):
        return
    if not title or at <= 0:
        return
    page = target
    if page.is_file() and (
        is_shell_name(page.name) or page.name.lower() == PAPER_NAME
    ):
        page = page.parent
    dest = shelf_file("tps", page)
    if dest is None:
        return
    pocket = pocket_key(shelf_anchor("tps", page))
    crate = bag_crate(shelf_anchor("tps", page))
    obj = tps_read(dest, pocket)
    stamps = list(obj.get("stamps") or [])
    want = title.lower()
    for s in stamps:
        if isinstance(s, dict) and str(s.get("title") or "").strip().lower() == want:
            return
    stamp_id = tps_title_slug(title) + "-" + str(at)
    have = {str(s.get("id") or "") for s in stamps if isinstance(s, dict)}
    if stamp_id in have:
        stamp_id = stamp_id + "-" + str(len(stamps) + 1)
    stamps.append(
        {"id": stamp_id, "title": title, "at": at, "grain": tps_norm_grain(grain)}
    )
    obj["stamps"] = stamps
    if crate:
        obj["crate"] = crate
    obj["pocket"] = pocket
    tps_write(dest, obj)
    tps_suggest_remember(title)


def tps_stamp_view(raw: dict) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        at = int(raw.get("at") or 0)
    except (TypeError, ValueError):
        return None
    title = str(raw.get("title") or "").strip()
    if not title or not at:
        return None
    grain = tps_norm_grain(raw.get("grain"))
    slices = tps_slices_of(at, grain)
    when_href = tps_when_href(at, grain, slices)
    return {
        "id": str(raw.get("id") or ""),
        "title": title,
        "at": at,
        "grain": grain,
        "when": tps_when(at, grain),
        "title_href": tps_href("title", title),
        "unix_href": tps_href("unix", str(at)) if grain == "clock" else "",
        "when_href": when_href,
        "slices": slices,
        "slice_chips": [
            {"kind": k, "value": v, "href": tps_href(k, v)}
            for k, v in slices.items()
            if v
        ],
    }


def tps_decorate_stamps(stamps: list) -> list[dict]:
    out = []
    for s in stamps:
        item = tps_stamp_view(s)
        if item:
            out.append(item)
    out.sort(key=lambda s: int(s.get("at") or 0))
    return out


def tps_bucket_key(kind: str, word: str):
    w = (word or "").strip().lower()
    if kind == "month":
        try:
            return (0, TPS_MONTHS.index(w), w)
        except ValueError:
            return (1, 0, w)
    if kind == "day":
        m = re.match(r"(\d+)", w)
        return (0, int(m.group(1)) if m else 0, w)
    if kind == "year":
        try:
            return (0, int(w), w)
        except ValueError:
            return (1, 0, w)
    if kind == "clock":
        m = re.match(r"(\d+):(\d+)\s*(am|pm)$", w)
        if m:
            hour = int(m.group(1))
            minute = int(m.group(2))
            ap = m.group(3)
            if ap == "pm" and hour != 12:
                hour += 12
            if ap == "am" and hour == 12:
                hour = 0
            return (0, hour * 60 + minute, w)
        return (1, 0, w)
    if kind == "hour":
        m = re.match(r"(\d+)\s*(am|pm)$", w)
        if m:
            hour = int(m.group(1))
            ap = m.group(2)
            if ap == "pm" and hour != 12:
                hour += 12
            if ap == "am" and hour == 12:
                hour = 0
            return (0, hour, w)
        return (1, 0, w)
    return (0, 0, w)


def tps_gather_slices(stamps: list[dict]) -> dict[str, list[dict]]:
    buckets = {"title": {}, "month": {}, "day": {}, "year": {}, "hour": {}, "clock": {}}
    for s in stamps:
        title = str(s.get("title") or "").strip()
        if title:
            buckets["title"][title] = buckets["title"].get(title, 0) + 1
        slices = s.get("slices") or {}
        for kind in ("month", "day", "year", "hour", "clock"):
            word = str(slices.get(kind) or "").strip()
            if not word:
                continue
            buckets[kind][word] = buckets[kind].get(word, 0) + 1
    out = {}
    for kind, counts in buckets.items():
        rows = [
            {"value": word, "n": n, "href": tps_href(kind, word)}
            for word, n in counts.items()
        ]
        rows.sort(key=lambda r: tps_bucket_key(kind, str(r["value"])))
        out[kind] = rows
    return out


def tps_payload(dest: Path, pocket: str, crate: str) -> dict:
    obj = tps_read(dest, pocket)
    if crate:
        obj["crate"] = crate
    stamps = tps_decorate_stamps(obj.get("stamps") or [])
    obj["stamps"] = stamps
    obj["slices"] = tps_gather_slices(stamps)
    seen = []
    for s in stamps:
        t = str(s.get("title") or "").strip()
        if t and t not in seen:
            seen.append(t)
    obj["titles"] = seen
    obj["lore"] = lore_cards_for("tps", crate or str(obj.get("crate") or ""))
    obj["eras"] = eras_for_crate(crate or str(obj.get("crate") or ""))
    obj["era_names"] = era_name_list()
    return obj


def tps_suggest_path() -> Path:
    return TPS_ROOT / "_suggest.yaml"


def tps_suggest_load() -> list[str]:
    out = list(TPS_TITLES)
    dest = tps_suggest_path()
    if not dest.is_file():
        return out
    try:
        text = dest.read_text(encoding="utf-8")
    except OSError:
        return out
    seen = {t.lower() for t in out}
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip().lstrip("-").strip().strip('"').strip("'")
        if not line or line.endswith(":") or line.startswith("#"):
            continue
        if line.lower() in seen:
            continue
        seen.add(line.lower())
        out.append(line)
    return out


def tps_suggest_remember(title: str) -> None:
    title = (title or "").strip()
    if not title:
        return
    have = tps_suggest_load()
    if any(h.lower() == title.lower() for h in have):
        return
    have.append(title)
    dest = tps_suggest_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = ["titles:"]
    for t in have:
        lines.append("- " + yaml_scalar(t))
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def tps_stamp_add(pocket_raw: str, title: str, raw_time: str) -> tuple[int, dict | None, str]:
    title = (title or "").strip()
    if not title:
        return 400, None, "need a title"
    raw_time = (raw_time or "").strip()
    if not raw_time:
        return 400, None, "need a time"
    parsed = parse_tps_time(raw_time)
    if parsed is None:
        return 400, None, "could not read time"
    at, grain = parsed
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        target = resolve_vault_page(pocket_raw)
        if target is None:
            return 400, None, "not a vault page"
        dest = shelf_file("tps", target)
        if dest is None:
            return 400, None, "not a vault page"
        pocket = pocket_key(shelf_anchor("tps", target))
        crate = bag_crate(shelf_anchor("tps", target))
        with LBR_LOCK:
            obj = tps_read(dest, pocket)
            stamps = list(obj.get("stamps") or [])
            stamp_id = tps_title_slug(title) + "-" + str(at)
            have = {str(s.get("id") or "") for s in stamps if isinstance(s, dict)}
            if stamp_id in have:
                stamp_id = stamp_id + "-" + str(len(stamps) + 1)
            stamps.append({"id": stamp_id, "title": title, "at": at, "grain": grain})
            obj["stamps"] = stamps
            if crate:
                obj["crate"] = crate
            obj["pocket"] = pocket
            tps_write(dest, obj)
            tps_suggest_remember(title)
            out = tps_payload(dest, pocket, crate)
        return 200, out, ""


def tps_stamp_delete(pocket_raw: str, stamp_id: str) -> tuple[int, dict | None, str]:
    stamp_id = (stamp_id or "").strip()
    if not stamp_id:
        return 400, None, "need an id"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        target = resolve_vault_page(pocket_raw)
        if target is None:
            return 400, None, "not a vault page"
        dest = shelf_file("tps", target)
        if dest is None:
            return 400, None, "not a vault page"
        pocket = pocket_key(shelf_anchor("tps", target))
        crate = bag_crate(shelf_anchor("tps", target))
        with LBR_LOCK:
            obj = tps_read(dest, pocket)
            stamps = [
                s
                for s in (obj.get("stamps") or [])
                if isinstance(s, dict) and str(s.get("id") or "") != stamp_id
            ]
            obj["stamps"] = stamps
            if crate:
                obj["crate"] = crate
            tps_write(dest, obj)
            out = tps_payload(dest, pocket, crate)
        return 200, out, ""


def tps_hits(filters: dict[str, str] | None = None, kind: str = "", value: str = "") -> list[dict]:
    filt = dict(filters or {})
    kind = (kind or "").strip().lower()
    if kind in TPS_FILTER_KEYS and value:
        filt.setdefault(kind, value)
    if any(k not in TPS_FILTER_KEYS for k in filt):
        filt = {k: v for k, v in filt.items() if k in TPS_FILTER_KEYS}
    root = TPS_ROOT
    if not root.is_dir():
        return []
    try:
        base = root.resolve()
    except OSError:
        return []
    out: list[dict] = []
    for path in root.rglob("*.yaml"):
        try:
            path.resolve().relative_to(base)
        except ValueError:
            continue
        if path.name.lower() == "_suggest.yaml":
            continue
        obj = tps_read(path, "")
        pocket = str(obj.get("pocket") or "").strip()
        if not pocket:
            continue
        matched: list[dict] = []
        for raw in obj.get("stamps") or []:
            view = tps_stamp_view(raw)
            if not view:
                continue
            if filt and not tps_stamp_matches(
                filt, view["title"], view["at"], view["slices"], view["grain"]
            ):
                continue
            matched.append(
                {
                    "stamp_title": view["title"],
                    "when": view["when"],
                    "at": view["at"],
                    "grain": view["grain"],
                    "title_href": view["title_href"],
                    "unix_href": view["unix_href"],
                    "when_href": view["when_href"],
                    "slices": view["slices"],
                }
            )
        if not matched:
            continue
        with using_pocket(pocket) as host:
            if host is None:
                continue
            target = resolve_vault_page(pocket)
            crate = bag_crate(target) if target is not None else str(obj.get("crate") or "")
            env = tps_page_env(target)
            page_name = pocket_title(pocket)
            href = href_from_pocket(pocket)
            for s in matched:
                row = dict(s)
                row.update(
                    {
                        "pocket": pocket,
                        "page": page_name,
                        "href": href,
                        "crate": crate,
                        "environment": env,
                    }
                )
                out.append(row)
    return out


def lore_slug(title: str) -> str:
    s = re.sub(r"\s+", "_", (title or "").strip())
    s = re.sub(r"[^\w\-]", "", s)
    s = s.strip("_-") or "lore"
    return s[:80]


def lore_taken_ns(inbox: Path) -> set[int]:
    """Serial numbers already on disk in a tray (Title-LORE_<n>.md, plus -hex dupes)."""
    out: set[int] = set()
    try:
        names = [p.name for p in inbox.iterdir() if p.is_file()]
    except OSError:
        return out
    for name in names:
        m = LORE_N_RE.search(name)
        if m:
            try:
                out.add(int(m.group(1)))
            except ValueError:
                pass
    return out


def lore_next_n(mouth: str) -> int:
    """Next free LORE_<n> for a tray. Never reuses a number already on disk
    (newcard 20260926: detective had twin LORE_41/42 from a stale serial);
    advances past the highest file and keeps _serial.yaml in step."""
    spec = CATALOG[mouth]
    serial = spec["serial"]
    inbox = spec["inbox"]
    n = 1
    if serial.is_file():
        try:
            text = serial.read_text(encoding="utf-8")
        except OSError:
            text = ""
        for line in text.split("\n"):
            if line.strip().startswith("next:"):
                try:
                    n = int(line.split(":", 1)[1].strip())
                except ValueError:
                    n = 1
                break
    if n < 1:
        n = 1
    inbox.mkdir(parents=True, exist_ok=True)
    taken = lore_taken_ns(inbox)
    if taken:
        n = max(n, max(taken) + 1)
    serial.write_text("next: " + str(n + 1) + "\n", encoding="utf-8")
    return n


def lore_href(tray: str, filename: str) -> str:
    return "/?h=trays&p=" + quote(tray + "/" + filename, safe="/")


def lore_edges_field(meta: dict) -> list[str]:
    """Only the edges: YAML list — not source_crate / born-on."""
    out: list[str] = []
    seen: set[str] = set()
    raw = (meta or {}).get("edges")
    items = raw if isinstance(raw, list) else parse_flow_list(str(raw or ""))
    for x in items:
        c = norm_crate(str(x or ""))
        if c and c not in seen:
            out.append(c)
            seen.add(c)
    return out


def _lore_edge_rec(p: Path) -> tuple[str, tuple[str, ...]] | None:
    try:
        st = os.stat(p)
    except OSError:
        st = None
    key = str(p)
    if st is not None:
        hit = _LORE_EDGE_CACHE.get(key)
        if hit is not None and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
            return hit[2], hit[3]
    try:
        meta = read_md_meta(p)
    except Exception:
        return None
    other = norm_crate(str((meta or {}).get("crate") or ""))
    edges = tuple(lore_edge_crates(meta or {}))
    if st is not None:
        _LORE_EDGE_CACHE[key] = (st.st_mtime_ns, st.st_size, other, edges)
    return other, edges


def paint_lore_edges(meta: dict) -> str:
    crates = lore_edge_crates(meta)
    if not crates:
        return ""
    born = norm_crate(str(meta.get("source_crate") or ""))
    items: list[str] = []
    for c in crates:
        door = door_for_crate(c)
        mark = " is-born" if c == born else ""
        if door is None:
            items.append(
                "<li class=\"lore-edge"
                + mark
                + '"><code>'
                + html.escape(c)
                + "</code></li>"
            )
            continue
        items.append(
            "<li class=\"lore-edge"
            + mark
            + '"><a href="'
            + html.escape(str(door["href"]), True)
            + '">'
            + html.escape(str(door["title"]))
            + "</a><code>"
            + html.escape(c)
            + "</code></li>"
        )
    return '<ul class="lore-edges">' + "".join(items) + "</ul>"


def apply_lore_edges_fm(text: str, crates: list[str]) -> str:
    raw = note_text(text)
    line = "edges: " + yaml_str_list(crates)
    if not raw.startswith("---\n"):
        return "---\n" + line + "\n---\n\n" + raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return raw
    head = raw[4:end]
    rest = raw[end + 5 :]
    lines = head.split("\n")
    found = False
    new_lines: list[str] = []
    for row in lines:
        if row.startswith("edges:"):
            found = True
            new_lines.append(line)
        else:
            new_lines.append(row)
    if not found:
        inserted = False
        out: list[str] = []
        for row in new_lines:
            out.append(row)
            if row.startswith("source_crate:"):
                out.append(line)
                inserted = True
        if not inserted:
            out.insert(0, line)
        new_lines = out
    return "---\n" + "\n".join(new_lines) + "\n---\n" + rest


def find_lore_file(mouth: str, card_crate: str) -> Path | None:
    spec = CATALOG.get(mouth_canon(mouth))
    want = norm_crate(card_crate)
    if not spec or not want:
        return None
    inbox = spec["inbox"]
    if not inbox.is_dir():
        return None
    for p in inbox.glob("*.md"):
        if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
            continue
        if norm_crate(file_crate(p)) == want:
            return p
    return None


def lore_cards_for(mouth: str, crate: str) -> list[dict]:
    mouth = mouth_canon(mouth)
    spec = CATALOG.get(mouth)
    crate = norm_crate(crate) or (crate or "").strip()
    if not spec or not crate:
        return []
    inbox = spec["inbox"]
    if not inbox.is_dir():
        return []
    tray = spec["tray"]
    out: list[dict] = []
    for p in sorted(inbox.glob("*.md"), key=lambda x: x.name.lower()):
        if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
            continue
        meta = read_md_meta(p)
        own = norm_crate(str(meta.get("crate") or "")) or str(meta.get("crate") or "").strip()
        touches = lore_edge_crates(meta)
        if crate not in touches and own != crate:
            continue
        born = norm_crate(str(meta.get("source_crate") or ""))
        out.append(
            {
                "title": str(meta.get("title") or p.stem).strip() or p.stem,
                "class": str(meta.get("class") or "").strip(),
                "house": str(meta.get("house") or spec["house"]).strip(),
                "maker": card_maker(meta, house=str(meta.get("house") or spec["house"]).strip()),
                "tps": str(meta.get("tps") or "").strip(),
                "file": p.name,
                "href": lore_href(tray, p.name),
                "crate": str(meta.get("crate") or "").strip(),
                "line": str(meta.get("line") or "").strip(),
                "source_crate": born,
                "edges": touches,
                "born": born == crate,
            }
        )
    return out


def lore_house_label(house: str = "", mouth: str = "") -> str:
    h = mouth_canon((house or "").strip().lower())
    if h in ("librarian", "detective", "charlie", "tps", "developer"):
        return h
    m = mouth_canon((mouth or "").strip().lower())
    if m in LORE_HOUSES:
        return m
    spec = CATALOG.get(m)
    if spec:
        return str(spec.get("house") or m).strip().lower()
    return h


def is_lore_card(meta: dict | None) -> bool:
    if not meta:
        return False
    env = (env_name(str(meta.get("environment") or "")) or "").lower()
    if env == "lorecard":
        return True
    # ENV-STAMP-FIX 20261009: new cards carry kind: lorecard (no page environment)
    if str(meta.get("kind") or "").strip().lower() == "lorecard":
        return True
    klass = str(meta.get("class") or "").strip()
    house = lore_house_label(str(meta.get("house") or ""))
    return bool(klass and house in LORE_HOUSES)


def is_card_note(meta: dict | None) -> bool:
    """A filed card, not the trays home's own lorecard skin."""
    if not is_lore_card(meta):
        return False
    blob = (
        str((meta or {}).get("class") or "")
        + str((meta or {}).get("line") or "")
        + str((meta or {}).get("source_crate") or "")
    )
    return bool(blob.strip())


def card_chrome(meta: dict | None) -> str:
    """Window sense: deck/type, then the card's title."""
    meta = meta or {}
    klass = str(meta.get("class") or "").strip() or "quest card"
    title = str(meta.get("title") or "").strip()
    if not title:
        return klass
    if klass.lower() == title.lower():
        return title
    return f"{klass} Â· {title}"


def card_strip_color(meta: dict | None, *, hop: bool = True) -> str:
    """This card's strip:/color:, else the born-on room's skin accent, else house."""
    meta = meta or {}
    own = meta_strip_hex(meta)
    if own:
        return own
    got = env_strip(str(meta.get("environment") or ""))
    if got:
        return got
    if hop:
        src = find_file_by_crate(str(meta.get("source_crate") or ""))
        if src is not None:
            got = room_strip_for_page(src)
            if got:
                return got
    house = lore_house_label(str(meta.get("house") or ""))
    if house in HOUSE_STRIP:
        return HOUSE_STRIP[house]
    return "#c45c4a" if hop else ""


def stamp_lorecard_strip(inner: str, meta: dict | None) -> str:
    """Put --card-strip and house-* class on the .lorecard.

    Body look comes from house class (lorecard.css lookbook). Strip/edition hue
    still rides --card-strip. Missing house keeps neutral traveler cream.
    """
    if not is_lore_card(meta):
        return inner
    strip = css_hex(card_strip_color(meta))
    house = lore_house_label(str((meta or {}).get("house") or ""))
    house_cls = f"house-{house}" if house in LORE_HOUSES else ""
    if not strip and not house_cls:
        return inner

    # Class openings longest-first so has-back wins over bare lorecard.
    opens = (
        'class="lorecard has-back"',
        'class="lorecard"',
        "class='lorecard has-back'",
        "class='lorecard'",
    )
    for old in opens:
        if old not in inner:
            continue
        quote = '"' if old.startswith("class=\"") else "'"
        # Rebuild class list, append house if needed
        core = old[len("class=") + 1 : -1]  # inside quotes
        bits = core.split()
        if house_cls and house_cls not in bits:
            bits.append(house_cls)
        new_class = f"class={quote}{' '.join(bits)}{quote}"
        # Decide style bit
        style_bit = ""
        if strip and "--card-strip:" not in inner:
            style_bit = f' style="--card-strip:{strip}"'
        return inner.replace(old, new_class + style_bit, 1)
    return inner


def lore_facts(meta: dict | None, path: Path | None = None) -> dict:
    meta = meta or {}
    title = str(meta.get("title") or "").strip()
    if not title and path is not None:
        title = md_list_label(path)
    return {
        "class": str(meta.get("class") or "").strip(),
        "title": title,
        "house": lore_house_label(str(meta.get("house") or "")),
        "made": str(meta.get("made") or "").strip(),
        "line": str(meta.get("line") or "").strip(),
        "from": str(meta.get("from") or "").strip(),
        "from_href": str(meta.get("from_href") or "").strip(),
        "source_crate": norm_crate(str(meta.get("source_crate") or "")),
        "crate": norm_crate(str(meta.get("crate") or "")),
    }


def lore_facts_for_path(p: Path | None) -> dict | None:
    if p is None or not p.is_file():
        return None
    meta = read_md_meta(p)
    if not is_lore_card(meta):
        return None
    return lore_facts(meta, p)


def catalog_shell_of(mouth: str, target: Path, page_dest: Path) -> dict | None:
    """Nearest _index catalog, when it is a different yaml than this page."""
    folder = nearest_index_folder(target)
    if folder is None:
        return None
    dest = shelf_file(mouth, folder)
    if dest is None:
        return None
    try:
        if dest.resolve() == page_dest.resolve():
            return None
    except OSError:
        return None
    pocket = pocket_key(folder)
    crate = bag_crate(folder)
    obj = catalog_payload(mouth, dest, pocket, crate)
    obj["onto"] = "shell"
    obj["route"] = pocket_key(folder)
    return obj


def catalog_view(mouth: str, target: Path) -> dict | None:
    dest = shelf_file(mouth, target)
    if dest is None:
        return None
    anchor = shelf_anchor(mouth, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    obj = catalog_payload(mouth, dest, pocket, crate)
    folder = nearest_index_folder(target)
    obj["route"] = pocket_key(folder or target)
    if folder is not None:
        obj["shell_name"] = nearest_index_title(folder)
    shell = catalog_shell_of(mouth, target, dest)
    if shell is not None:
        obj["shell"] = shell
        obj["here"] = "page"
        return obj
    here_shell = False
    if folder is not None:
        shell_dest = shelf_file(mouth, folder)
        if dest is not None and shell_dest is not None:
            try:
                here_shell = dest.resolve() == shell_dest.resolve()
            except OSError:
                here_shell = False
    if here_shell:
        obj["here"] = "shell"
        obj["onto"] = "shell"
    else:
        obj["here"] = "page"
    return obj


def catalog_payload(mouth: str, dest: Path, pocket: str, crate: str) -> dict:
    mouth = mouth_canon(mouth)
    spec = CATALOG[mouth]
    obj = catalog_read(dest, pocket, spec["house"])
    if crate:
        obj["crate"] = crate
    obj["lore"] = lore_cards_for(mouth, crate or str(obj.get("crate") or ""))
    fields = []
    raw = obj.get("fields") or []
    for i, f in enumerate(raw):
        if not isinstance(f, dict):
            continue
        item = dict(f)
        label = str(item.get("label") or "").strip()
        item["i"] = i
        item["label_href"] = catalog_field_href(mouth, label)
        item["chips"] = [
            {"value": v, "href": value_door_href(mouth, label, v)}
            for v in chip_values(item)
        ]
        fields.append(item)
    obj["fields"] = fields
    if mouth == "detective":
        obj["hunts"] = hunts_for_crate(crate or str(obj.get("crate") or ""), bank="detective")
    elif mouth == "librarian":
        obj["hunts"] = hunts_for_crate(crate or str(obj.get("crate") or ""), bank="librarian")
    elif mouth == "developer":
        obj["hunts"] = hunts_for_crate(crate or str(obj.get("crate") or ""), bank="developer")
    return obj


def catalog_coerce_value(kind: str, value) -> tuple[int, object | None, str]:
    if kind == "bool":
        return 200, value in (True, "true", "1", 1, "yes", "on"), ""
    if kind == "time":
        tps = parse_librarian_time("" if value is None else str(value))
        if tps is None:
            return 400, None, "could not read time"
        return 200, tps, ""
    stored = "" if value is None else str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    if kind == "textbox" and len(str(stored)) > LEAF_MAX:
        return 413, None, "value too long"
    if kind == "input" and len(str(stored)) > 500:
        return 413, None, "value too long"
    return 200, stored, ""


def catalog_field_index(raw) -> int | None:
    try:
        i = int(raw)
    except (TypeError, ValueError):
        return None
    if i < 0:
        return None
    return i


def catalog_field_add(
    mouth: str, pocket_raw: str, kind: str, label: str, value, onto: str = ""
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such catalog"
    kind = (kind or "").strip().lower()
    label = (label or "").strip()
    if kind not in FIELD_TYPES:
        return 400, None, "no such type"
    if not label:
        return 400, None, "empty label"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_field_add(mouth, pocket_raw, kind, label, value, onto)


def _catalog_field_add(
    mouth: str, pocket_raw: str, kind: str, label: str, value, onto: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    code, stored, err = catalog_coerce_value(kind, value)
    if stored is None:
        return code, None, err
    with LBR_LOCK:
        obj = catalog_read(dest, pocket, spec["house"])
        fields = list(obj.get("fields") or [])
        fields.append({"type": kind, "label": label, "value": stored})
        obj["fields"] = fields
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        if crate:
            obj["crate"] = crate
        catalog_write(dest, obj)
        suggest_remember(mouth, kind, label)
        for zip_code in chip_codes_from_blob(str(stored or "")):
            ensure_code_chain(zip_code)
    obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    return 200, obj, ""


def catalog_field_update(
    mouth: str, pocket_raw: str, index: int, kind: str, label: str, value, onto: str = ""
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such catalog"
    kind = (kind or "").strip().lower()
    label = (label or "").strip()
    if kind not in FIELD_TYPES:
        return 400, None, "no such type"
    if not label:
        return 400, None, "empty label"
    if catalog_field_index(index) is None:
        return 400, None, "no such field"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_field_update(mouth, pocket_raw, int(index), kind, label, value, onto)


def _catalog_field_update(
    mouth: str, pocket_raw: str, index: int, kind: str, label: str, value, onto: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    code, stored, err = catalog_coerce_value(kind, value)
    if stored is None:
        return code, None, err
    with LBR_LOCK:
        obj = catalog_read(dest, pocket, spec["house"])
        fields = list(obj.get("fields") or [])
        if index >= len(fields):
            return 404, None, "no such field"
        fields[index] = {"type": kind, "label": label, "value": stored}
        obj["fields"] = fields
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        if crate:
            obj["crate"] = crate
        catalog_write(dest, obj)
        suggest_remember(mouth, kind, label)
        for zip_code in chip_codes_from_blob(str(stored or "")):
            ensure_code_chain(zip_code)
    obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    return 200, obj, ""


def catalog_field_delete(
    mouth: str, pocket_raw: str, index: int, onto: str = ""
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such catalog"
    if catalog_field_index(index) is None:
        return 400, None, "no such field"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_field_delete(mouth, pocket_raw, int(index), onto)


def _catalog_field_delete(
    mouth: str, pocket_raw: str, index: int, onto: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    with LBR_LOCK:
        obj = catalog_read(dest, pocket, spec["house"])
        fields = list(obj.get("fields") or [])
        if index >= len(fields):
            return 404, None, "no such field"
        fields.pop(index)
        obj["fields"] = fields
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        if crate:
            obj["crate"] = crate
        catalog_write(dest, obj)
    obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    return 200, obj, ""


def catalog_lore_add(
    mouth: str, pocket_raw: str, klass: str, title: str, line: str, when: str, onto: str = "", maker: str = ""
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such catalog"
    klass = (klass or "").strip()
    title = (title or "").strip()
    line = (line or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "empty title"
    if not line:
        return 400, None, "empty lore"
    if len(line) > LORE_LINE_MAX:
        return 413, None, "lore too long"
    tps = parse_librarian_time(when)
    if tps is None:
        return 400, None, "could not read time"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_lore_add(mouth, pocket_raw, klass, title, line, tps, onto, maker)


def lore_from_room(target: Path | None) -> str:
    """Geography the card carries: host plus nearest _index. No filename."""
    if target is None:
        return ""
    host = host_for_path(target)
    ctx = using_host(host) if host is not None else using_host(None)
    with ctx:
        try:
            here = target
            if here.is_file():
                here = here.parent
        except OSError:
            return ""
        room = nearest_index_folder(target)
        if room is not None:
            here = room
        key = pocket_key(here).replace("\\", "/").rstrip("/")
        return key


def era_sits_load() -> list[dict]:
    """Every TPS tagging of a named era. One row is one page, one time."""
    dest = ERA_SITS_FILE
    if not dest.is_file():
        return []
    try:
        text = dest.read_text(encoding="utf-8")
    except OSError:
        return []
    rows: list[dict] = []
    cur: dict | None = None
    in_sits = False
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "sits:" or stripped.startswith("sits:"):
            in_sits = True
            if stripped != "sits:" and stripped[5:].strip() in ("", "[]"):
                continue
            continue
        if not in_sits:
            continue
        if stripped.startswith("- ") and ":" in stripped:
            if cur:
                rows.append(cur)
            cur = {
                "id": "",
                "era": "",
                "crate": "",
                "pocket": "",
                "at": 0,
                "note": "",
            }
            rest = stripped[2:]
            if ":" in rest:
                k, v = rest.split(":", 1)
                era_sit_apply(cur, k.strip().lower(), v.strip().strip('"').strip("'"))
            continue
        if cur is not None and ":" in stripped:
            k, v = stripped.split(":", 1)
            era_sit_apply(cur, k.strip().lower(), v.strip().strip('"').strip("'"))
    if cur:
        rows.append(cur)
    out: list[dict] = []
    for row in rows:
        era = norm_crate(str(row.get("era") or ""))
        crate = norm_crate(str(row.get("crate") or ""))
        pocket = str(row.get("pocket") or "").strip()
        if not era or (not crate and not pocket):
            continue
        row["era"] = era
        row["crate"] = crate
        row["pocket"] = pocket
        try:
            row["at"] = int(row.get("at") or 0)
        except (TypeError, ValueError):
            row["at"] = 0
        out.append(row)
    return out


def era_sit_apply(cur: dict, k: str, v: str) -> None:
    if k == "id":
        cur["id"] = v
    elif k == "era":
        cur["era"] = v
    elif k in ("crate", "page", "source"):
        cur["crate"] = v
    elif k == "pocket":
        cur["pocket"] = v
    elif k == "at":
        try:
            cur["at"] = int(v)
        except ValueError:
            cur["at"] = 0
    elif k in ("note", "body", "sit"):
        cur["note"] = v


def era_sits_save(rows: list[dict]) -> None:
    lines = ["sits:"]
    if not rows:
        lines = ["sits: []"]
    else:
        for row in rows:
            if not isinstance(row, dict):
                continue
            era = norm_crate(str(row.get("era") or ""))
            crate = norm_crate(str(row.get("crate") or ""))
            pocket = str(row.get("pocket") or "").strip()
            if not era or (not crate and not pocket):
                continue
            try:
                at = int(row.get("at") or 0)
            except (TypeError, ValueError):
                at = 0
            sid = str(row.get("id") or "").strip() or ("sit-" + str(at or int(time.time())))
            lines.append("  - id: " + yaml_scalar(sid))
            lines.append("    era: " + yaml_scalar(era))
            if crate:
                lines.append("    crate: " + yaml_scalar(crate))
            if pocket:
                lines.append("    pocket: " + yaml_scalar(pocket))
            lines.append("    at: " + str(at))
            note = str(row.get("note") or "").strip()
            if note:
                lines.append("    note: " + yaml_scalar(note))
    ERA_SITS_FILE.parent.mkdir(parents=True, exist_ok=True)
    ERA_SITS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def era_sit_view(raw: dict) -> dict | None:
    if not isinstance(raw, dict):
        return None
    era = norm_crate(str(raw.get("era") or ""))
    crate = norm_crate(str(raw.get("crate") or ""))
    pocket = str(raw.get("pocket") or "").strip()
    if not era or (not crate and not pocket):
        return None
    try:
        at = int(raw.get("at") or 0)
    except (TypeError, ValueError):
        at = 0
    href = href_from_pocket(pocket) if pocket else (crate_href(crate) if crate else "")
    title = ""
    if pocket:
        try:
            with using_pocket(pocket) as host:
                if host is not None:
                    title = pocket_title(pocket)
        except Exception:
            title = ""
    title = title or pocket.split("/")[-1] or crate
    slices = tps_slices_of(at, "clock") if at else {}
    return {
        "id": str(raw.get("id") or ""),
        "era": era,
        "crate": crate,
        "pocket": pocket,
        "href": href,
        "title": title,
        "at": at,
        "when": tps_when(at) if at else "",
        "when_href": tps_when_href(at, "clock", slices) if at else "",
        "note": str(raw.get("note") or "").strip(),
    }


def events_root() -> Path | None:
    """Events live flat on go.code.event. Filename is the event code."""
    host = event_host()
    if host is None:
        return None
    return host.root


def on_events_pad(rel: str = "") -> bool:
    host = event_host()
    return host is not None and active_host() == host.name


def event_code_norm(raw: str) -> str:
    s = (raw or "").strip().upper().replace(" ", "").replace("_", "-")
    s = s.lstrip("^")
    if s.endswith(".MD"):
        s = s[:-3]
    s = s.split(".", 1)[0]
    return s if s and EVENT_CODE_RE.fullmatch(s) else ""


def event_code_from_path(path: Path, meta: dict | None = None) -> str:
    meta = meta or {}
    code = event_code_norm(str(meta.get("code") or meta.get("event") or ""))
    if code:
        return code
    return event_code_norm(path.stem)


def next_event_code(prefix: str = "EV") -> str:
    prefix = (prefix or "EV").strip().upper() or "EV"
    n = 0
    root = events_root()
    if root is not None and root.is_dir():
        for p in iter_era_notes():
            meta = read_md_meta(p)
            code = event_code_from_path(p, meta)
            if not code or not code.startswith(prefix + "-"):
                continue
            try:
                n = max(n, int(code.split("-", 1)[1]))
            except (TypeError, ValueError, IndexError):
                continue
    return prefix + "-" + str(n + 1).zfill(3)


def era_note_href(rel: str) -> str:
    slug = event_host_slug()
    path = (rel or "").replace("\\", "/").strip("/")
    if path.lower().startswith("events/"):
        path = path[7:]
    if not path:
        return "/?h=" + quote(slug)
    return "/?h=" + quote(slug) + "&p=" + quote(path, safe="/")


def iter_era_notes() -> list[Path]:
    """Named events live flat under go.code.event. Filename is the event code."""
    root = events_root()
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
        if kind not in ("event", "era"):
            continue
        out.append(p)
    out.sort(key=lambda p: p.name.lower())
    return out


def era_path_for_title(title: str) -> Path | None:
    fname = note_filename(title)
    want_stem = (Path(fname).stem.lower() if fname else "")
    want_title = (title or "").strip().lower()
    if not want_stem and not want_title:
        return None
    root = events_root()
    if fname and root is not None:
        dest = root / fname
        kind = str(read_md_meta(dest).get("kind") or "").strip().lower() if dest.is_file() else ""
        if dest.is_file() and kind in ("event", "era"):
            return dest
    for p in iter_era_notes():
        if want_stem and p.stem.lower() == want_stem:
            return p
        meta = read_md_meta(p)
        if want_title and str(meta.get("title") or "").strip().lower() == want_title:
            return p
    return None


def era_record(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        root = events_root()
        if root is None:
            return None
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
    sit = str(
        meta.get("perspective")
        or meta.get("sit")
        or meta.get("era")
        or ""
    ).strip()
    own = norm_crate(str(meta.get("crate") or ""))
    code = event_code_from_path(path, meta)
    return {
        "title": title,
        "code": code,
        "href": era_note_href(rel),
        "rel": rel,
        "crate": own,
        "perspective": sit,
        "at": at,
        "when": when,
        "body": hunt_thought_body(body or ""),
        "snippet": " ".join(
            ln
            for ln in (body or "").splitlines()
            if ln.strip() and ln.strip() != "# {{title}}"
        )[:180],
    }


def era_name_list() -> list[dict]:
    out: list[dict] = []
    for p in iter_era_notes():
        rec = era_record(p)
        if not rec:
            continue
        out.append(
            {
                "title": rec.get("title") or "",
                "code": rec.get("code") or "",
                "crate": rec.get("crate") or "",
                "perspective": rec.get("perspective") or "",
                "href": rec.get("href") or "",
            }
        )
    out.sort(key=lambda r: str(r.get("title") or "").lower())
    return out


def era_sits_for(era_crate: str) -> list[dict]:
    want = norm_crate(era_crate)
    if not want:
        return []
    hits: list[dict] = []
    for row in era_sits_load():
        if norm_crate(str(row.get("era") or "")) != want:
            continue
        view = era_sit_view(row)
        if view:
            hits.append(view)
    hits.sort(key=lambda h: int(h.get("at") or 0), reverse=True)
    return hits[:80]


def era_search_notes(q: str) -> list[dict]:
    needle = (q or "").strip().lower()
    if not needle:
        return [r for r in (era_record(p) for p in iter_era_notes()) if r]
    hits: list[dict] = []
    sits = era_sits_load()
    notes_by_era: dict[str, list[str]] = {}
    for row in sits:
        era = norm_crate(str(row.get("era") or ""))
        blob = " ".join(
            [
                str(row.get("pocket") or ""),
                str(row.get("note") or ""),
                str(row.get("crate") or ""),
            ]
        )
        notes_by_era.setdefault(era, []).append(blob)
    for p in iter_era_notes():
        rec = era_record(p)
        if rec is None:
            continue
        extra = " ".join(notes_by_era.get(str(rec.get("crate") or ""), []))
        blob = " ".join(
            [
                str(rec.get("title") or ""),
                str(rec.get("perspective") or ""),
                str(rec.get("body") or ""),
                extra,
            ]
        ).lower()
        if needle not in blob:
            continue
        hits.append(rec)
    hits.sort(key=lambda h: str(h.get("title") or "").lower())
    return hits[:40]


def era_path_for_code(code: str) -> Path | None:
    want = event_code_norm(code)
    if not want:
        return None
    root = events_root()
    if root is not None:
        dest = root / (want + ".md")
        if dest.is_file():
            return dest
    for p in iter_era_notes():
        if event_code_from_path(p, read_md_meta(p)) == want:
            return p
    return None


def era_search_form() -> str:
    q = html.escape(_ERA_Q.get() or "", True)
    slug = html.escape(event_host_slug(), True)
    return (
        '<form class="tag-search era-search" method="get" action="/">'
        + '<input type="hidden" name="h" value="'
        + slug
        + '">'
        + '<input type="search" name="event" value="'
        + q
        + '" placeholder="an event, a code" '
        + 'autocomplete="off" spellcheck="false">'
        + '<button type="submit">look</button>'
        + "</form>"
    )


def era_sit_li(sit: dict) -> str:
    href = html.escape(str(sit.get("href") or "#"), True)
    title = html.escape(str(sit.get("title") or sit.get("pocket") or "page"))
    when = str(sit.get("when") or "").strip()
    when_href = str(sit.get("when_href") or "").strip()
    note = str(sit.get("note") or "").strip()
    parts = [
        '<li class="era-sit-row">',
        '<a class="era-sit-page" href="',
        href,
        '">',
        title,
        "</a>",
    ]
    if when:
        if when_href:
            parts.extend(
                [
                    '<a class="era-sit-when" href="',
                    html.escape(when_href, True),
                    '">',
                    html.escape(when),
                    "</a>",
                ]
            )
        else:
            parts.append('<span class="era-sit-when">' + html.escape(when) + "</span>")
    if note:
        parts.append('<p class="era-sit-note">' + html.escape(note) + "</p>")
    parts.append("</li>")
    return "".join(parts)


def era_entry_html(rec: dict, sits: list[dict], n: int) -> str:
    href = html.escape(str(rec.get("href") or "#"), True)
    title = html.escape(str(rec.get("title") or "event"))
    code = str(rec.get("code") or "").strip()
    sit = str(rec.get("perspective") or "").strip()
    parts = [
        '<article class="era-entry era-slip era-slip-n',
        str((n % 3) + 1),
        '">',
        '<a class="era-slip-title" href="',
        href,
        '">',
        title,
        "</a>",
    ]
    if code:
        parts.append('<p class="era-code">' + html.escape(code) + "</p>")
    if sit:
        parts.append('<p class="era-sit">' + html.escape(sit) + "</p>")
    if sits:
        parts.append('<ul class="era-sits">')
        parts.extend(era_sit_li(s) for s in sits)
        parts.append("</ul>")
    else:
        parts.append(
            '<p class="era-sits-empty">not tagged on a TPS yet</p>'
        )
    parts.append("</article>")
    return "".join(parts)


def era_look_block(rel: str = "", meta: dict | None = None) -> str:
    """Printout: noted events, then each TPS tagging, linking back to the page."""
    if not on_events_pad(rel):
        return ""
    q = (_ERA_Q.get() or "").strip()
    meta = meta or {}
    here = (rel or "").replace("\\", "/").strip("/")
    here_path: Path | None = None
    root = events_root()
    leaf = here.split("/")[-1] if here else ""
    if root is not None and leaf and leaf.lower() not in {n.lower() for n in RESERVED_NOTES}:
        cand = root / leaf
        kind = str(read_md_meta(cand).get("kind") or "").strip().lower() if cand.is_file() else ""
        if cand.is_file() and kind in ("event", "era"):
            here_path = cand
    if q:
        recs = era_search_notes(q)
        mark = "on the line"
        if not recs:
            return (
                '<div class="eralook taglook-empty">'
                "nothing on this worldline matches "
                + html.escape(q)
                + "</div>"
            )
    elif here_path is not None:
        rec = era_record(here_path)
        sits = era_sits_for(str((rec or {}).get("crate") or ""))
        if not sits:
            return (
                '<div class="eralook taglook-empty">'
                "not tagged on a TPS yet"
                "</div>"
            )
        items = ["<li>" + era_sit_li(s) + "</li>" for s in sits]
        return (
            '<div class="eralook era-ledger">'
            '<div class="eralook-mark">tagged on TPS</div>'
            '<ul class="era-sits">'
            + "".join(items)
            + "</ul></div>"
        )
    else:
        recs = era_search_notes("")
        mark = "noted events"
        if not recs:
            return (
                '<div class="eralook taglook-empty">'
                "no events on the line yet. pin one from TPS."
                "</div>"
            )
    items: list[str] = []
    for i, rec in enumerate(recs):
        sits = era_sits_for(str(rec.get("crate") or ""))
        items.append("<li>" + era_entry_html(rec, sits, i) + "</li>")
    return (
        '<div class="eralook era-ledger">'
        '<div class="eralook-mark">'
        + html.escape(mark)
        + "</div>"
        "<ul>"
        + "".join(items)
        + "</ul></div>"
    )


def era_write_note(
    dest: Path,
    *,
    own: str,
    title: str,
    sit: str,
    body: str | None,
    code: str = "",
) -> None:
    old_body = ""
    old_meta: dict = {}
    if dest.is_file() and body is None:
        try:
            old_meta, old_body = parse_fm(dest.read_text(encoding="utf-8"))
        except OSError:
            old_body = ""
        old_body = hunt_thought_body(old_body or "")
    use_body = old_body if body is None else (body or "").strip()
    use_code = event_code_norm(code) or event_code_from_path(dest, old_meta)
    lines = [
        "---",
        "crate: " + own,
        "title: " + yaml_scalar(title),
        "kind: event",
    ]
    # ENV-STAMP-FIX 20261009: no new environment: stamp; keep one the note already carries.
    _old_env = env_name(str((old_meta or {}).get("environment") or "")) or ""
    if _old_env:
        lines.append("environment: " + _old_env)
    if use_code:
        lines.append("code: " + use_code)
    if sit:
        lines.append("perspective: " + yaml_scalar(sit))
    lines.extend(["---", "", "# {{title}}", ""])
    if use_body:
        lines.append(use_body)
        lines.append("")
    write_note(dest, "\n".join(lines))


def ensure_events_index() -> None:
    root = events_root()
    host = event_host()
    if root is None or host is None:
        return
    dest = root / PAPER_NAME
    if dest.is_file():
        return
    root.mkdir(parents=True, exist_ok=True)
    crate = mint_crate_id()
    write_note(
        dest,
        "\n".join(
            [
                "---",
                "crate: " + crate,
                "title: events",
                "environment: event",
                "kind: bay",
                "---",
                "",
                "# events",
                "",
                "{{eventsearch}}",
                "",
                "{{eventlook}}",
                "",
            ]
        ),
    )


def era_mint(title: str, sit: str, code: str = "") -> tuple[Path | None, str]:
    title = (title or "").strip()
    sit = (sit or "").replace("\r\n", " ").replace("\r", " ").strip()
    if not title:
        return None, "need an event"
    root = events_root()
    if root is None:
        return None, "no event host"
    use_code = event_code_norm(code) or next_event_code()
    ensure_events_index()
    dest = root / (use_code + ".md")
    if dest.exists():
        dest = era_unique_path(root, use_code + ".md")
        use_code = dest.stem.upper()
    own = mint_crate_id()
    era_write_note(dest, own=own, title=title, sit=sit, body="", code=use_code)
    pad = event_host()
    if pad is not None:
        with using_host(pad):
            tps_stamp_quiet(dest, "created", int(time.time()))
    return dest, ""


def era_unique_path(folder: Path, fname: str) -> Path:
    dest = folder / fname
    if not dest.exists():
        return dest
    stem = Path(fname).stem
    for i in range(2, 80):
        cand = folder / f"{stem}-{i}.md"
        if not cand.exists():
            return cand
    return folder / f"{stem}-{int(time.time())}.md"


def era_untag_page(era_crate: str, page_crate: str) -> bool:
    era = norm_crate(era_crate)
    page = norm_crate(page_crate)
    if not era or not page:
        return False
    rows = era_sits_load()
    keep = [
        row
        for row in rows
        if not (
            norm_crate(str(row.get("era") or "")) == era
            and norm_crate(str(row.get("crate") or "")) == page
        )
    ]
    if len(keep) == len(rows):
        return False
    era_sits_save(keep)
    return True


def era_add(
    pocket_raw: str, title: str, body: str, sit: str = "", code: str = ""
) -> tuple[int, dict | None, str]:
    """Find or mint a named event, then tag this TPS page onto it."""
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    sit = (sit or "").replace("\r\n", " ").replace("\r", " ").strip()
    want_code = event_code_norm(code)
    if len(body) > LEAF_MAX:
        return 413, None, "event too long"
    if len(title) > 120:
        title = title[:120].rstrip()
    if not title:
        title = (body.split("\n", 1)[0].strip() if body else "")[:80]
    if not title:
        return 400, None, "need an event"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        target = resolve_vault_page(pocket_raw)
        if target is None:
            return 400, None, "not a vault page"
        src_file = crate_file_for(target) or (target if target.is_file() else None)
        if src_file is None:
            return 400, None, "no crate on this page"
        source_crate = ensure_crate(src_file)
        if not source_crate:
            return 400, None, "no crate on this page"
        pocket = pocket_key(target)
        dest = era_path_for_code(want_code) if want_code else None
        if dest is None:
            dest = era_path_for_title(title)
        if dest is None:
            dest, err = era_mint(title, sit, want_code)
            if dest is None:
                return 400, None, err
        else:
            rec0 = era_record(dest)
            own = str((rec0 or {}).get("crate") or "")
            have = str((rec0 or {}).get("perspective") or "")
            shown = str((rec0 or {}).get("title") or title)
            have_code = str((rec0 or {}).get("code") or "")
            if own and (sit and sit != have or (want_code and want_code != have_code)):
                era_write_note(
                    dest,
                    own=own,
                    title=shown,
                    sit=sit or have,
                    body=None,
                    code=want_code or have_code,
                )
        at = int(time.time())
        era_tag_page(dest, source_crate, pocket, body, at)
        rec = era_record(dest)
        obj = era_blot(pocket_raw)
        obj["era"] = rec or {"title": title, "href": era_note_href(dest.name)}
        return 200, obj, ""


def era_blot(pocket_raw: str) -> dict:
    with using_pocket(pocket_raw) as host:
        target = resolve_vault_page(pocket_raw) if host is not None else None
        if host is None or target is None:
            return {"stamps": [], "slices": {}, "eras": [], "lore": []}
        dest = shelf_file("tps", target)
        pocket = pocket_key(shelf_anchor("tps", target) if dest is not None else target)
        crate = bag_crate(shelf_anchor("tps", target) if dest is not None else target)
        if dest is None:
            return {
                "stamps": [],
                "slices": {},
                "eras": eras_for_crate(crate),
                "era_names": era_name_list(),
                "lore": lore_cards_for("tps", crate),
                "pocket": pocket,
                "crate": crate,
            }
        return tps_payload(dest, pocket, crate)


def era_save(
    pocket_raw: str, crate: str, title: str, body: str, sit: str = "", code: str = ""
) -> tuple[int, dict | None, str]:
    title = (title or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    sit = (sit or "").replace("\r\n", " ").replace("\r", " ").strip()
    want_code = event_code_norm(code)
    if len(body) > LEAF_MAX:
        return 413, None, "event too long"
    if len(title) > 120:
        title = title[:120].rstrip()
    if not title:
        title = (body.split("\n", 1)[0].strip() if body else "")[:80]
    if not title:
        return 400, None, "need an event"
    dest = era_path_for_crate(crate)
    if dest is None:
        return 404, None, "no such event"
    rec = era_record(dest)
    if rec is None:
        return 404, None, "no such event"
    own = str(rec.get("crate") or crate)
    have_code = str(rec.get("code") or "")
    use_code = want_code or have_code or event_code_from_path(dest)
    era_write_note(dest, own=own, title=title, sit=sit, body=None, code=use_code)
    if use_code:
        want = dest.parent / (use_code + ".md")
        if want.resolve() != dest.resolve():
            fresh = era_unique_path(dest.parent, use_code + ".md")
            pad = event_host()
            if pad is not None:
                with using_host(pad):
                    for kind in ("tps", "librarian", "detective", "charlie", "developer"):
                        y = shelf_file(kind, dest)
                        z = shelf_file(kind, fresh)
                        if y is not None and y.is_file() and z is not None:
                            z.parent.mkdir(parents=True, exist_ok=True)
                            try:
                                y.replace(z)
                            except OSError:
                                pass
            try:
                dest.replace(fresh)
                dest = fresh
            except OSError:
                write_note(fresh, dest.read_text(encoding="utf-8"))
                try:
                    dest.unlink()
                except OSError:
                    pass
                dest = fresh
    with using_pocket(pocket_raw) as host:
        page_crate = ""
        pocket = ""
        if host is not None:
            target = resolve_vault_page(pocket_raw)
            if target is not None:
                src_file = crate_file_for(target) or (
                    target if target.is_file() else None
                )
                if src_file is not None:
                    page_crate = ensure_crate(src_file)
                pocket = pocket_key(target)
        if page_crate:
            era_tag_page(dest, page_crate, pocket, body, int(time.time()))
    rec = era_record(dest)
    obj = era_blot(pocket_raw)
    obj["era"] = rec or {"title": title}
    return 200, obj, ""


def era_drop(pocket_raw: str, crate: str) -> tuple[int, dict | None, str]:
    """Untag this page from the era. The era stays on the pad."""
    dest = era_path_for_crate(crate)
    if dest is None:
        return 404, None, "no such era"
    rec = era_record(dest)
    era = str((rec or {}).get("crate") or crate)
    page_crate = ""
    with using_pocket(pocket_raw) as host:
        if host is not None:
            target = resolve_vault_page(pocket_raw)
            if target is not None:
                page_crate = bag_crate(target)
    if not page_crate or not era_untag_page(era, page_crate):
        return 404, None, "not tagged"
    obj = era_blot(pocket_raw)
    return 200, obj, ""


def card_maker(meta: dict | None = None, house: str = "", mouth: str = "", maker: str = "") -> str:
    """Corner identity. Explicit maker wins; else the filing house."""
    explicit = (maker or "").strip() or str((meta or {}).get("maker") or "").strip()
    if explicit:
        return explicit
    return lore_maker_shown(
        house or str((meta or {}).get("house") or ""),
        mouth,
    )


def lore_card_md(
    *,
    crate: str,
    source_crate: str,
    title: str,
    klass: str,
    line: str,
    tps: int,
    from_label: str,
    house: str,
    maker: str = "",
    edges: list[str] | None = None,
) -> str:
    """Face in the body. Crate ids and room on the back. No path snapshots."""
    seen: set[str] = set()
    crates: list[str] = []
    born = norm_crate(source_crate)
    raw_list = list(edges) if edges is not None else ([source_crate] if source_crate else [])
    for raw in raw_list:
        c = norm_crate(raw)
        if c and c not in seen:
            seen.add(c)
            crates.append(c)
    if born:
        crates = [born] + [c for c in crates if c != born]
    return (
        "---\n"
        "crate: " + crate + "\n"
        "source_crate: " + source_crate + "\n"
        "edges: " + yaml_str_list(crates) + "\n"
        "title: " + yaml_scalar(title) + "\n"
        "class: " + yaml_scalar(klass) + "\n"
        "line: " + yaml_scalar(line) + "\n"
        "tps: " + str(tps) + "\n"
        "house: " + yaml_scalar(house) + "\n"
        "maker: " + yaml_scalar(card_maker(house=house, maker=maker)) + "\n"
        "from: " + yaml_scalar(from_label) + "\n"
        "kind: lorecard\n"  # ENV-STAMP-FIX 20261009: was environment: lorecard
        "---\n\n"
        + LORE_CARD_LAYOUT
    )


def lore_card_stamp_librarian(
    path: Path, mouth: str, klass: str, crate: str
) -> None:
    """File class / author / card type on the new card's Librarian sidecar.

    Ordinary catalog fields so the Librarian drawer shows them. Never overwrite
    a label that is already live.
    """
    spec = CATALOG.get(mouth) or CATALOG["librarian"]
    tray = spec.get("tray") or "librarian"
    pocket = POCKET_SCHEME + ".trays/" + tray + "/" + path.name
    author = LORE_LIBRARIAN_AUTHOR.get((mouth or "").strip().lower()) or (
        lore_maker_shown(str(spec.get("house") or mouth)) or "Librarian"
    )
    klass = (klass or "").strip()
    with using_pocket(pocket) as host:
        if host is None:
            return
        dest = shelf_file("librarian", path)
        if dest is None:
            return
        obj = catalog_read(dest, pocket, "LIBRARIAN")
        have = {
            norm_chip(str(f.get("label") or ""))
            for f in (obj.get("fields") or [])
            if isinstance(f, dict)
        }
        fields = list(obj.get("fields") or [])
        added = False
        for label, value in (
            ("class", "lore card"),
            ("author", author),
            ("card type", klass),
        ):
            if not value or norm_chip(label) in have:
                continue
            fields.append({"type": "input", "label": label, "value": value})
            have.add(norm_chip(label))
            added = True
            suggest_remember("librarian", "input", label)
        if not added and str(obj.get("crate") or "").strip() == (crate or "").strip():
            return
        obj["fields"] = fields
        obj["pocket"] = pocket
        obj["house"] = "LIBRARIAN"
        if crate:
            obj["crate"] = crate
        catalog_write(dest, obj)


def lore_cards_stamp_librarian_missing() -> None:
    """One-shot: stamp Librarian fields onto lore cards that do not have them yet."""
    with LBR_LOCK:
        for mouth, spec in CATALOG.items():
            inbox = spec.get("inbox")
            if inbox is None or not inbox.is_dir():
                continue
            for p in sorted(inbox.glob("*.md"), key=lambda x: x.name.lower()):
                if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                    continue
                meta = read_md_meta(p)
                if not is_lore_card(meta):
                    continue
                klass = str(meta.get("class") or "").strip()
                crate = str(meta.get("crate") or "").strip()
                lore_card_stamp_librarian(p, mouth, klass, crate)


def _lore_card_write(
    mouth: str,
    *,
    klass: str,
    title: str,
    line: str,
    tps: int,
    maker: str = "",
    source_crate: str = "",
    from_label: str = "",
) -> tuple[Path, str, str]:
    """Name, write and Librarian-stamp one lore card in its tray.

    Shared by page Add Lore (_catalog_lore_add) and deck New Card
    (cards_lore_new). Caller adds the TPS created stamp. Returns
    (path, filename, own crate).
    """
    spec = CATALOG[mouth]
    slug = lore_slug(title)
    inbox = spec["inbox"]
    maker = (maker or "").strip() or str(spec.get("made") or "").strip()
    with LBR_LOCK:
        n = lore_next_n(mouth)
        fname = f"{slug}-LORE_{n}.md"
        path = inbox / fname
        if path.exists():
            fname = f"{slug}-LORE_{n}-{os.urandom(2).hex()}.md"
            path = inbox / fname
        own = mint_crate_id()
        body = lore_card_md(
            crate=own,
            source_crate=source_crate,
            title=title,
            klass=klass,
            line=line,
            tps=tps,
            from_label=from_label,
            house=spec["house"],
            maker=maker,
        )
        inbox.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        lore_card_stamp_librarian(path, mouth, klass, own)
        suggest_remember(mouth, "class", klass)
    return path, fname, own


def cards_lore_new(
    mouth: str,
    klass: str,
    title: str,
    line: str,
    when: str,
    maker: str = "",
    pocket_raw: str = "",
    onto: str = "",
) -> tuple[int, dict | None, str]:
    """Deck New Card: a free-standing lore card in any tray, no page needed.

    Without a pocket: source_crate empty, edges [], from blank. With a pocket:
    from is that page's room and the card is attached through cards_lore_sync
    (same path as the deck Attach picker); the updated deck shelf comes back.
    """
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such tray"
    klass = (klass or "").strip()
    title = (title or "").strip()
    line = (line or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "empty title"
    if not line:
        return 400, None, "empty lore"
    if len(line) > LORE_LINE_MAX:
        return 413, None, "lore too long"
    tps = parse_librarian_time(when)
    if tps is None:
        return 400, None, "could not read time"
    pocket_raw = (pocket_raw or "").strip()
    from_label = ""
    if pocket_raw:
        # Check the page before minting, so a bad pocket never leaves a stray card.
        with using_pocket(pocket_raw) as host:
            if host is None:
                return 400, None, "no such host"
            target = resolve_vault_page(pocket_raw)
            if target is None:
                return 400, None, "not a vault page"
            from_label = lore_from_room(target)
    spec = CATALOG[mouth]
    tray = spec["tray"]
    maker = (maker or "").strip() or str(spec.get("made") or "").strip()
    path, fname, own = _lore_card_write(
        mouth,
        klass=klass,
        title=title,
        line=line,
        tps=tps,
        maker=maker,
        source_crate="",
        from_label=from_label,
    )
    tps_stamp_add(POCKET_SCHEME + ".trays/" + tray + "/" + fname, "created", str(tps))
    out: dict = {
        "crate": own,
        "title": title,
        "class": klass,
        "maker": maker,
        "file": fname,
        "mouth": mouth,
        "tray": tray,
        "house": spec["house"],
        "href": lore_href(tray, fname),
        "attached": False,
        "shelf": None,
    }
    if pocket_raw:
        code, shelf, err = cards_lore_sync(
            pocket_raw, [{"mouth": mouth, "crate": own}], [], onto
        )
        if code == 200 and shelf is not None:
            out["attached"] = bool(shelf.get("attached_n"))
            out["shelf"] = shelf
        else:
            out["attach_error"] = err or "attach failed"
    return 200, out, ""


def _catalog_lore_add(
    mouth: str, pocket_raw: str, klass: str, title: str, line: str, tps: int, onto: str = "", maker: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    if not crate:
        dest_md = crate_file_for(anchor)
        if dest_md is not None:
            crate = ensure_crate(dest_md)
    if not crate:
        return 400, None, "no crate on this page"
    from_label = lore_from_room(target)
    tray = spec["tray"]
    with LBR_LOCK:
        path, fname, own = _lore_card_write(
            mouth,
            klass=klass,
            title=title,
            line=line,
            tps=tps,
            maker=maker,
            source_crate=crate,
            from_label=from_label,
        )
        if spec.get("blot"):
            obj = blot_read(dest, pocket, spec["house"])
            if crate:
                obj["crate"] = crate
            if mouth == "charlie":
                charlie_normalize(obj)
                charlie_decorate(obj, pocket)
            obj["lore"] = lore_cards_for(mouth, crate)
        else:
            obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    tps_stamp_add(POCKET_SCHEME + ".trays/" + tray + "/" + fname, "created", str(tps))
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    obj["href"] = lore_href(tray, fname)
    obj["file"] = fname
    return 200, obj, ""


def lore_mouth_blot(
    mouth: str, dest: Path, pocket: str, crate: str, target: Path
) -> dict:
    spec = CATALOG[mouth]
    if spec.get("blot"):
        obj = blot_read(dest, pocket, spec["house"])
        if crate:
            obj["crate"] = crate
        if mouth == "charlie":
            charlie_normalize(obj)
            charlie_decorate(obj, pocket)
        obj["lore"] = lore_cards_for(mouth, crate)
    else:
        obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
        obj["route"] = pocket_key(nearest_index_folder(target) or target)
        return obj
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    return obj


def lore_card_amend_card_type(path: Path, mouth: str, klass: str) -> None:
    """Keep Librarian `card type` in step with the deck. Does not touch crate."""
    klass = (klass or "").strip()
    spec = CATALOG.get(mouth) or CATALOG["librarian"]
    tray = spec.get("tray") or "librarian"
    pocket = POCKET_SCHEME + ".trays/" + tray + "/" + path.name
    with using_pocket(pocket) as host:
        if host is None:
            return
        dest = shelf_file("librarian", path)
        if dest is None:
            return
        obj = catalog_read(dest, pocket, "LIBRARIAN")
        fields = list(obj.get("fields") or [])
        want = norm_chip("card type")
        found = False
        for f in fields:
            if not isinstance(f, dict):
                continue
            if norm_chip(str(f.get("label") or "")) != want:
                continue
            found = True
            if klass:
                f["value"] = klass
        if not found and klass:
            fields.append({"type": "input", "label": "card type", "value": klass})
        obj["fields"] = fields
        catalog_write(dest, obj)


def catalog_lore_update(
    mouth: str,
    pocket_raw: str,
    card_crate: str,
    klass: str,
    title: str,
    line: str,
    when: str,
    maker: str = "",
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    if mouth not in CATALOG:
        return 400, None, "no such catalog"
    card_crate = norm_crate(card_crate)
    if not card_crate:
        return 400, None, "need a lore crate"
    klass = (klass or "").strip()
    title = (title or "").strip()
    line = (line or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        return 400, None, "empty title"
    if not line:
        return 400, None, "empty lore"
    if len(line) > LORE_LINE_MAX:
        return 413, None, "lore too long"
    when = (when or "").strip()
    tps = None
    if when:
        tps = parse_librarian_time(when)
        if tps is None:
            return 400, None, "could not read time"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_lore_update(
            mouth, pocket_raw, card_crate, klass, title, line, tps, maker
        )


def _catalog_lore_update(
    mouth: str,
    pocket_raw: str,
    card_crate: str,
    klass: str,
    title: str,
    line: str,
    tps: int | None,
    maker: str = "",
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    path = find_lore_file(mouth, card_crate)
    if path is None or not path.is_file():
        return 404, None, "no such lore"
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = shelf_file(mouth, target)
    if dest is None:
        return 400, None, "not a vault page"
    anchor = shelf_anchor(mouth, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    with LBR_LOCK:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read lore"
        live = str(parse_fm(text)[0].get("crate") or "").strip()
        if live and norm_crate(live) != card_crate:
            return 400, None, "crate mismatch"
        who = card_maker(house=spec["house"], maker=maker)
        updates = {
            "title": yaml_scalar(title),
            "class": yaml_scalar(klass),
            "line": yaml_scalar(line),
            "maker": yaml_scalar(who),
        }
        if tps is not None:
            updates["tps"] = str(tps)
        out = patch_fm_keys(text, updates)
        if live:
            out = force_crate_line(out, live)
        if not out.endswith("\n"):
            out += "\n"
        try:
            path.write_text(out, encoding="utf-8")
        except OSError:
            return 500, None, "could not write lore"
        lore_card_amend_card_type(path, mouth, klass)
        suggest_remember(mouth, "class", klass)
        obj = lore_mouth_blot(mouth, dest, pocket, crate, target)
    obj["href"] = lore_href(spec["tray"], path.name)
    obj["file"] = path.name
    return 200, obj, ""


def catalog_lore_list(mouth: str) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    spec = CATALOG.get(mouth)
    if not spec:
        return 400, None, "no such catalog"
    inbox = spec["inbox"]
    tray = spec["tray"]
    cards: list[dict] = []
    if inbox.is_dir():
        for p in sorted(inbox.glob("*.md"), key=lambda x: x.name.lower()):
            if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                continue
            meta = read_md_meta(p)
            own = str(meta.get("crate") or "").strip()
            if not own:
                continue
            cards.append(
                {
                    "title": str(meta.get("title") or p.stem).strip() or p.stem,
                    "class": str(meta.get("class") or "").strip(),
                    "maker": card_maker(meta, house=str(meta.get("house") or spec["house"]).strip()),
                    "house": str(meta.get("house") or spec["house"]).strip(),
                    "line": str(meta.get("line") or "").strip(),
                    "tps": str(meta.get("tps") or "").strip(),
                    "file": p.name,
                    "href": lore_href(tray, p.name),
                    "crate": own,
                    "strip": css_hex(card_strip_color(meta)) or "",
                    "source_crate": norm_crate(str(meta.get("source_crate") or "")),
                    "edges": lore_edge_crates(meta),
                }
            )
    return 200, {"cards": cards, "house": spec["house"]}, ""


def catalog_lore_attach(
    mouth: str, pocket_raw: str, card_crate: str, onto: str = ""
) -> tuple[int, dict | None, str]:
    mouth = mouth_canon(mouth)
    spec = CATALOG.get(mouth)
    if not spec:
        return 400, None, "no such catalog"
    card_crate = norm_crate(card_crate)
    if not card_crate:
        return 400, None, "need a lore crate"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_lore_attach(mouth, pocket_raw, card_crate, onto)


def _catalog_lore_attach(
    mouth: str, pocket_raw: str, card_crate: str, onto: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    if not crate:
        dest_md = crate_file_for(anchor)
        if dest_md is not None:
            crate = ensure_crate(dest_md)
    if not crate:
        return 400, None, "no crate on this page"
    if crate == card_crate:
        return 400, None, "a card cannot touch itself"
    path = find_lore_file(mouth, card_crate)
    if path is None:
        return 404, None, "no such lore"
    with LBR_LOCK:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read lore"
        meta, _body = parse_fm(text)
        if norm_crate(str(meta.get("crate") or "")) != card_crate:
            return 404, None, "no such lore"
        edge_list = lore_edges_field(meta)
        already = crate in edge_list or norm_crate(str(meta.get("source_crate") or "")) == crate
        if not already:
            edge_list.append(crate)
            path.write_text(apply_lore_edges_fm(text, edge_list), encoding="utf-8")
        # If the open page is itself a lore card, stamp the attached card back onto it.
        try:
            page_text = target.read_text(encoding="utf-8")
        except OSError:
            page_text = ""
        page_meta, _page_body = parse_fm(page_text) if page_text else ({}, "")
        if is_card_note(page_meta) and card_crate:
            page_edges = lore_edge_crates(page_meta)
            if card_crate not in page_edges:
                page_edges.append(card_crate)
                try:
                    target.write_text(
                        apply_lore_edges_fm(page_text, page_edges), encoding="utf-8"
                    )
                except OSError:
                    pass
        if spec.get("blot"):
            obj = blot_read(dest, pocket, spec["house"])
            if crate:
                obj["crate"] = crate
            if mouth == "charlie":
                charlie_normalize(obj)
                charlie_decorate(obj, pocket)
            obj["lore"] = lore_cards_for(mouth, crate)
        else:
            obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    obj["href"] = lore_href(spec["tray"], path.name)
    obj["file"] = path.name
    obj["attached"] = not already
    return 200, obj, ""


def suggest_get(mouth: str = "librarian") -> dict:
    spec = CATALOG.get(mouth_canon(mouth)) or CATALOG["librarian"]
    return suggest_load(spec["suggest"])


def shelf_anchor(kind: str, target: Path) -> Path:
    spec = SHELF_KIND.get(kind) or SHELF_KIND["librarian"]
    if spec["scope"] == "index":
        folder = nearest_index_folder(target)
        return folder if folder is not None else target
    return target


def catalog_field_href(mouth: str, label: str, value: str = "", binning: str = "") -> str:
    if mouth_canon(mouth) in LOOKUP_MOUTHS:
        # GO_LOOKUP: meta field/value links open the built-in go.lookup.meta page
        return lookup_meta_href(label, value)
    parts = []
    host = active_host()
    if host:
        parts.append("h=" + quote(host))
    parts.append("m=" + quote(mouth))
    if label:
        parts.append("f=" + quote(label))
    if value:
        parts.append("v=" + quote(value))
    binning = (binning or "").strip().lower()
    if binning in ("host", "value"):
        parts.append("bin=" + quote(binning))
    return "/?" + "&".join(parts)


def catalog_bin_of(value: str, raw: str = "") -> str:
    raw = (raw or "").strip().lower()
    if raw in ("host", "value"):
        return raw
    return "host" if (value or "").strip() else "value"


def catalog_chip_hits(mouth: str, value: str) -> list[dict]:
    """Pages where any field chip equals this value. One bag per pocket+label."""
    if mouth == "tps":
        return tps_hits(kind="title", value=value) if value else tps_hits()
    mouth = mouth_canon(mouth)
    if mouth not in ("librarian", "detective", "developer"):
        return []
    spec = SHELF_KIND.get(mouth)
    if not spec:
        return []
    root = spec["root"]
    want_value = norm_chip(value)
    if not want_value or not root.is_dir():
        return []
    seen: set[str] = set()
    out: list[dict] = []
    try:
        base = root.resolve()
    except OSError:
        return []
    for path in root.rglob("*.yaml"):
        try:
            path.resolve().relative_to(base)
        except ValueError:
            continue
        if path.name.lower() == "_suggest.yaml":
            continue
        obj = catalog_read(path, "", CATALOG[mouth]["house"])
        pocket = str(obj.get("pocket") or "").strip()
        if not pocket:
            continue
        matched: dict[str, list[str]] = {}
        for f in obj.get("fields") or []:
            if not isinstance(f, dict):
                continue
            lab = str(f.get("label") or "").strip()
            if not lab:
                continue
            hits = [v for v in chip_values(f) if norm_chip(v) == want_value]
            if not hits:
                continue
            matched.setdefault(lab, []).extend(hits)
        if not matched:
            continue
        with using_pocket(pocket) as host:
            if host is None:
                continue
            target = resolve_vault_page(pocket)
            crate = bag_crate(target) if target is not None else str(obj.get("crate") or "")
            title = pocket_title(pocket)
            href = href_from_pocket(pocket)
        for lab, hit_vals in matched.items():
            key = pocket + "\0" + lab
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "pocket": pocket,
                    "title": title,
                    "href": href,
                    "crate": crate,
                    "label": lab,
                    "values": hit_vals,
                }
            )
    out.sort(
        key=lambda b: (
            str(b.get("label") or "").lower(),
            str(b.get("title") or b.get("pocket") or "").lower(),
        )
    )
    return out


def lore_motif_hits(needle: str) -> list[dict]:
    """Lore cards whose title or class is this word, or whose line holds the phrase."""
    want = norm_chip(needle)
    if not want:
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for mouth, spec in CATALOG.items():
        inbox = spec.get("inbox")
        if inbox is None or not inbox.is_dir():
            continue
        tray = spec.get("tray") or mouth
        for p in sorted(inbox.glob("*.md"), key=lambda x: x.name.lower()):
            if p.name.lower() in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}:
                continue
            meta = read_md_meta(p)
            if not is_card_note(meta):
                continue
            title = str(meta.get("title") or p.stem).strip() or p.stem
            klass = str(meta.get("class") or "").strip()
            line = str(meta.get("line") or "").strip()
            hit = norm_chip(title) == want or norm_chip(klass) == want
            if not hit and " " in want and want in norm_chip(line):
                hit = True
            if not hit:
                continue
            crate = norm_crate(str(meta.get("crate") or ""))
            key = crate or str(p)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "title": title,
                    "class": klass,
                    "house": str(meta.get("house") or spec.get("house") or "").strip(),
                    "file": p.name,
                    "href": lore_href(tray, p.name),
                    "crate": crate,
                    "line": line,
                    "mouth": mouth,
                }
            )
    out.sort(key=lambda b: str(b.get("title") or "").lower())
    return out


def lore_search_notes(q: str) -> list[dict]:
    """Keyword look across every filed lore card."""
    needle = (q or "").strip().lower()
    if not needle:
        return []
    out: list[dict] = []
    seen: set[str] = set()
    hide = {n.lower() for n in (INDEX_NAME, INDEX_LEGACY, PAPER_NAME)}
    for mouth, spec in CATALOG.items():
        inbox = spec.get("inbox")
        if inbox is None or not inbox.is_dir():
            continue
        tray = spec.get("tray") or mouth
        for p in inbox.glob("*.md"):
            if p.name.lower() in hide:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            meta, body = parse_fm(text)
            if not is_card_note(meta):
                continue
            title = str(meta.get("title") or p.stem).strip() or p.stem
            klass = str(meta.get("class") or "").strip()
            line = str(meta.get("line") or "").strip()
            maker = str(meta.get("maker") or "").strip()
            house = str(meta.get("house") or spec.get("house") or "").strip()
            frm = str(meta.get("from") or "").strip()
            blob = " ".join(
                [title, klass, line, maker, house, frm, body or ""]
            ).lower()
            if needle not in blob:
                continue
            crate = norm_crate(str(meta.get("crate") or ""))
            key = crate or str(p)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "title": title,
                    "class": klass,
                    "house": house,
                    "maker": maker,
                    "file": p.name,
                    "href": lore_href(tray, p.name),
                    "pop": card_pop_href(crate) if crate else "",
                    "crate": crate,
                    "line": line,
                    "from": frm,
                    "mouth": mouth,
                }
            )
    out.sort(key=lambda b: str(b.get("title") or "").lower())
    return out[:60]


def lore_search_form() -> str:
    q = html.escape(_LORE_Q.get() or "", True)
    return (
        '<form class="tag-search lore-search" method="get" action="/">'
        + '<input type="hidden" name="h" value="trays">'
        + '<input type="search" name="lore" value="'
        + q
        + '" placeholder="search the deck" '
        + 'autocomplete="off" spellcheck="false">'
        + '<button type="submit">look</button>'
        + "</form>"
    )


def lore_look_block() -> str:
    q = (_LORE_Q.get() or "").strip()
    if not q:
        return ""
    hits = lore_search_notes(q)
    if not hits:
        return (
            '<div class="lorelook taglook-empty">'
            "nothing in the deck matches "
            + html.escape(q)
            + "</div>"
        )
    items: list[str] = []
    for hit in hits:
        bits = [
            '<a class="lorelook-title" href="'
            + html.escape(str(hit.get("href") or ""), True)
            + '">'
            + html.escape(str(hit.get("title") or "card"))
            + "</a>"
        ]
        klass = str(hit.get("class") or "").strip()
        house = str(hit.get("house") or "").strip()
        meta = " · ".join(x for x in (klass, house) if x)
        if meta:
            bits.append(
                '<span class="lorelook-meta">' + html.escape(meta) + "</span>"
            )
        line = str(hit.get("line") or "").strip()
        if line:
            bits.append(
                '<span class="lorelook-line">' + html.escape(line) + "</span>"
            )
        items.append("<li>" + "".join(bits) + "</li>")
    return (
        '<div class="lorelook">'
        '<div class="lorelook-mark">in the deck</div>'
        "<ul>"
        + "".join(items)
        + "</ul></div>"
    )


def catalog_field_hits(mouth: str, label: str, value: str) -> list[dict]:
    """Pages whose catalog YAML has this label, and this value if given."""
    if mouth == "tps":
        return tps_hits(kind=label, value=value)
    mouth = mouth_canon(mouth)
    if mouth not in ("librarian", "detective", "developer"):
        return []
    spec = SHELF_KIND.get(mouth)
    if not spec:
        return []
    root = spec["root"]
    want_label = norm_chip(label)
    want_value = norm_chip(value)
    if not want_label or not root.is_dir():
        return []
    seen: set[str] = set()
    out: list[dict] = []
    try:
        base = root.resolve()
    except OSError:
        return []
    for path in root.rglob("*.yaml"):
        try:
            path.resolve().relative_to(base)
        except ValueError:
            continue
        if path.name.lower() == "_suggest.yaml":
            continue
        obj = catalog_read(path, "", CATALOG[mouth]["house"])
        pocket = str(obj.get("pocket") or "").strip()
        if not pocket or pocket in seen:
            continue
        hit_vals: list[str] = []
        for f in obj.get("fields") or []:
            if not isinstance(f, dict):
                continue
            if norm_chip(str(f.get("label") or "")) != want_label:
                continue
            vals = chip_values(f)
            if want_value:
                if not any(norm_chip(v) == want_value for v in vals):
                    continue
                hit_vals.append(value)
            else:
                hit_vals.extend(vals)
            break
        else:
            continue
        seen.add(pocket)
        with using_pocket(pocket) as host:
            if host is None:
                continue
            target = resolve_vault_page(pocket)
            crate = bag_crate(target) if target is not None else str(obj.get("crate") or "")
            out.append(
                {
                    "pocket": pocket,
                    "title": pocket_title(pocket),
                    "href": href_from_pocket(pocket),
                    "crate": crate,
                    "values": hit_vals,
                }
            )
    out.sort(key=lambda b: str(b.get("title") or b.get("pocket") or "").lower())
    return out


def _catalog_vals(mouth: str, label: str, vals: list) -> str:
    bits = []
    for v in vals:
        v = str(v or "").strip()
        if not v:
            continue
        bits.append(
            f'<a class="tagbay-val" href="{html.escape(value_door_href(mouth, label, v), True)}">'
            f"{html.escape(v)}</a>"
        )
    if not bits:
        return ""
    return '<span class="tagbay-vals">' + "".join(bits) + "</span>"


def _tps_stamp_vals(stamps: list) -> str:
    bits = []
    for s in stamps:
        if not isinstance(s, dict):
            continue
        title = str(s.get("title") or s.get("stamp_title") or "").strip()
        if not title:
            continue
        when = str(s.get("when") or "").strip()
        title_href = str(s.get("title_href") or tps_href("title", title))
        when_href = str(s.get("when_href") or s.get("unix_href") or "")
        kind = (
            f'<a class="tagbay-val tps-kind" href="{html.escape(title_href, True)}">'
            f"{html.escape(title)}</a>"
        )
        when_html = ""
        if when:
            shown = html.escape(when)
            if when_href:
                shown = (
                    f'<a class="tps-hit-when" href="{html.escape(when_href, True)}">'
                    f"{shown}</a>"
                )
            else:
                shown = f'<span class="tps-hit-when">{shown}</span>'
            when_html = shown
        bits.append(f'<span class="tps-hit-stamp">{kind}{when_html}</span>')
    if not bits:
        return ""
    return '<span class="tagbay-vals tps-hit-vals">' + "".join(bits) + "</span>"


def tps_sort_rows(rows: list[dict], sort: str, order: str) -> list[dict]:
    sort = (sort or "when").strip().lower()
    if sort not in TPS_SORT_KEYS:
        sort = "when"
    reverse = (order or "asc").strip().lower() == "desc"

    def key(r: dict):
        if sort == "when":
            return int(r.get("at") or 0)
        if sort == "page":
            return str(r.get("page") or "").lower()
        if sort == "environment":
            return str(r.get("environment") or "").lower()
        return str(r.get("pocket") or "").lower()

    return sorted(rows, key=key, reverse=reverse)


def tps_crumb(filters: dict[str, str]) -> str:
    if not filters:
        return ""
    bits = []
    sofar: dict[str, str] = {}
    for k in TPS_FILTER_KEYS:
        val = str(filters.get(k) or "").strip()
        if not val:
            continue
        sofar[k] = val
        drop = {x: y for x, y in filters.items() if x != k}
        bits.append(
            '<span class="tps-crumb-bit">'
            f'<a class="tps-crumb-on" href="{html.escape(tps_href(sofar), True)}">'
            f"{html.escape(k)} {html.escape(val)}</a>"
            f'<a class="tps-crumb-x" href="{html.escape(tps_href(drop), True)}" title="drop {html.escape(k, True)}">Ã—</a>'
            "</span>"
        )
    return '<p class="tps-crumb">' + "".join(bits) + "</p>"


def tps_further_html(rows: list[dict], filters: dict[str, str]) -> str:
    kinds = ("month", "day", "year", "hour")
    blocks = []
    for kind in kinds:
        if str(filters.get(kind) or "").strip():
            continue
        counts: dict[str, int] = {}
        for r in rows:
            word = str((r.get("slices") or {}).get(kind) or "").strip()
            if word:
                counts[word] = counts.get(word, 0) + 1
        if not counts:
            continue
        chips = []
        items = [{"value": w, "n": n} for w, n in counts.items()]
        items.sort(key=lambda x: tps_bucket_key(kind, str(x["value"])))
        for it in items:
            href = tps_href(filters, extra={kind: it["value"]})
            count = int(it["n"] or 0)
            nbit = f'<span class="tps-n">{count}</span>' if count > 1 else ""
            chips.append(
                f'<a class="catalog-hit" href="{html.escape(href, True)}">'
                f"{html.escape(str(it['value']))}{nbit}</a>"
            )
        blocks.append(
            '<div class="tps-bin"><span class="tps-bin-label">'
            + html.escape(kind)
            + '</span><span class="tps-bucket">'
            + "".join(chips)
            + "</span></div>"
        )
    if not blocks:
        return ""
    return '<div class="tps-narrow"><div class="catalog-head">narrow</div>' + "".join(blocks) + "</div>"


def tps_sort_href(filters: dict[str, str], col: str, cur_sort: str, cur_order: str) -> str:
    if cur_sort == col:
        nxt = "desc" if cur_order != "desc" else "asc"
    else:
        nxt = "asc" if col != "when" else "asc"
    return tps_href(filters, sort=col, order=nxt)


def tps_table(rows: list[dict], filters: dict[str, str], sort: str, order: str) -> str:
    def th(col: str, label: str) -> str:
        href = tps_sort_href(filters, col, sort, order)
        mark = ""
        if sort == col:
            mark = " â†“" if order == "desc" else " â†‘"
        return (
            f'<th class="tps-col-{html.escape(col, True)}">'
            f'<a href="{html.escape(href, True)}">{html.escape(label)}{html.escape(mark)}</a></th>'
        )

    body = []
    for r in rows:
        page_name = str(r.get("page") or r.get("pocket") or "")
        href = str(r.get("href") or "#")
        when = str(r.get("when") or "")
        when_href = str(r.get("when_href") or r.get("unix_href") or "")
        env = str(r.get("environment") or "").strip() or "â€”"
        pocket = str(r.get("pocket") or "").lstrip("/")
        when_cell = (
            f'<a href="{html.escape(when_href, True)}">{html.escape(when)}</a>'
            if when_href
            else html.escape(when)
        )
        body.append(
            "<tr>"
            f'<td class="tps-col-when">{when_cell}</td>'
            f'<td class="tps-col-page">{_tagbay_note(href, page_name)}</td>'
            f'<td class="tps-col-environment">{html.escape(env)}</td>'
            f'<td class="tps-col-path" title="{html.escape(pocket, True)}">{html.escape(pocket)}</td>'
            "</tr>"
        )
    return (
        '<table class="tps-table">'
        "<colgroup>"
        '<col class="tps-col-when">'
        '<col class="tps-col-page">'
        '<col class="tps-col-environment">'
        '<col class="tps-col-path">'
        "</colgroup>"
        "<thead><tr>"
        + th("when", "when")
        + th("page", "page")
        + th("environment", "environment")
        + th("path", "path")
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table>"
    )


def _tps_report_body(filters: dict[str, str], sort: str = "when", order: str = "asc") -> str:
    spec = CATALOG_BAY["tps"]
    sort = (sort or "when").strip().lower()
    if sort not in TPS_SORT_KEYS:
        sort = "when"
    order = (order or "asc").strip().lower()
    if order not in ("asc", "desc"):
        order = "asc"
    rows = tps_sort_rows(tps_hits(filters), sort, order)
    shown_bits = [str(filters.get(k) or "") for k in TPS_FILTER_KEYS if filters.get(k)]
    shown = html.escape(" Â· ".join(shown_bits) if shown_bits else "all dates")
    if not rows:
        inner = f'<p class="tagbay-void">{html.escape(spec["empty"])}</p>'
    else:
        groups: dict[str, list[dict]] = {}
        for r in rows:
            t = str(r.get("stamp_title") or "date").strip() or "date"
            groups.setdefault(t, []).append(r)
        inner = tps_further_html(rows, filters)
        for title, group in groups.items():
            inner += _tagbay_chest(
                title,
                '<li class="tps-table-hit">' + tps_table(group, filters, sort, order) + "</li>",
                len(group),
            )
    return (
        f'<article class="tagbay {spec["cls"]} is-tps-report">'
        '<header class="tagbay-mast">'
        f'<p class="tagbay-sys"><span>{html.escape(spec["brick"])}</span> '
        f'{html.escape(spec["who"])}</p>'
        f"<h1>{shown}<span class=\"tagbay-cursor\" aria-hidden=\"true\"></span></h1>"
        f"{tps_crumb(filters)}"
        "</header>"
        f"{inner}"
        "</article>"
    )


def tps_report_fragment(qs: dict) -> bytes:
    try:
        filters = tps_filters_from_qs(qs)
        sort = unquote((qs.get("sort") or ["when"])[0])
        order = unquote((qs.get("dir") or ["asc"])[0])
        return _tps_report_body(filters, sort, order).encode("utf-8")
    except Exception:
        return b'<p class="tagbay-void">could not build this tps report.</p>'


def tps_report_page(qs: dict) -> bytes:
    filters = tps_filters_from_qs(qs)
    sort = unquote((qs.get("sort") or ["when"])[0])
    order = unquote((qs.get("dir") or ["asc"])[0])
    spec = CATALOG_BAY["tps"]
    shown_bits = [str(filters.get(k) or "") for k in TPS_FILTER_KEYS if filters.get(k)]
    shown = " Â· ".join(shown_bits) if shown_bits else "tps"
    return sheet_page(
        shown,
        _tps_report_body(filters, sort, order),
        spec["accent"],
        spec["skin"],
        spec["mark"],
        extra_css=["/tagbay.css"],
        kind="tps",
    )


def lore_maker_shown(house: str = "", mouth: str = "") -> str:
    who = lore_house_label(house, mouth)
    if not who:
        return ""
    if who.isupper() or who.islower():
        return who[:1].upper() + who[1:]
    return who


def paint_card_meta(meta: dict | None) -> str:
    """Every held YAML field, for the pop copy. Inbox face stays sparse."""
    meta = meta or {}
    rows: list[str] = []
    seen: set[str] = set()

    def emit(key: object, raw: object) -> None:
        name = str(key or "").strip()
        low = name.lower()
        if not name or low in seen:
            return
        seen.add(low)
        if low == "edges":
            crates = lore_edge_crates(meta)
            if not crates:
                return
            val = "".join(
                f'<span class="card-meta-crate">{crate_mark_html(c)}</span>'
                for c in crates
            )
        elif low in ("crate", "source_crate"):
            c = norm_crate(str(raw or ""))
            if not c:
                return
            val = crate_mark_html(c)
        else:
            text = str(raw or "").strip().strip('"').strip("'")
            if not text or text.startswith("["):
                return
            val = html.escape(text)
        rows.append(
            '<div class="card-meta-row">'
            f"<dt>{html.escape(name)}</dt>"
            f"<dd>{val}</dd>"
            "</div>"
        )

    for key in CARD_META_ORDER:
        emit(key, meta.get(key))
    for key, raw in meta.items():
        emit(key, raw)
    if not rows:
        return ""
    return '<dl class="card-back">' + "".join(rows) + "</dl>"


def attach_card_meta(inner: str, meta: dict | None) -> str:
    back = paint_card_meta(meta)
    if not back:
        return inner
    marked = inner.replace('class="lorecard"', 'class="lorecard has-back"', 1)
    marked = marked.replace("class='lorecard'", 'class="lorecard has-back"', 1)
    close = marked.rfind("</div>")
    if close < 0:
        return marked + back
    return marked[:close] + back + marked[close:]


def paint_card_inner(p: Path, meta: dict, src: str) -> str:
    host = host_for_path(p)
    rel = p.name
    if host is not None:
        try:
            rel = p.relative_to(host.root).as_posix()
        except ValueError:
            rel = p.name

    def _paint() -> str:
        return fill_slots(
            md_lite(src, p.parent), p.parent, auto=False, crumb_rel=rel, meta=meta
        )

    if host is not None:
        with using_host(host):
            return _paint()
    return _paint()


def paint_lorecard_shelf_item(p: Path) -> str:
    """One traveler-dressed .lorecard for the cards cabinet shelf.

    Cached by path+mtime so deck shelf and Attach picker share the same face
    without re-painting sixty cards on every open.
    """
    try:
        key = str(p.resolve())
        mtime = p.stat().st_mtime
    except OSError:
        return ""
    hit = _LORE_SHELF_FACE_CACHE.get(key)
    if hit and hit[0] == mtime and hit[1]:
        return hit[1]
    html = _paint_lorecard_shelf_item(p)
    if html:
        _LORE_SHELF_FACE_CACHE[key] = (mtime, html)
    return html


def _paint_lorecard_shelf_item(p: Path) -> str:
    """Paint one traveler .lorecard (uncached)."""
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    meta, src = parse_fm(text)
    if not is_card_note(meta):
        return ""
    meta = dict(meta or {})
    meta["maker"] = card_maker(meta)
    inner = attach_card_meta(paint_card_inner(p, meta, src), meta)
    inner = stamp_lorecard_strip(inner, meta)
    crate = str(meta.get("crate") or "").strip()
    klass = str(meta.get("class") or "").strip()
    title = str(meta.get("title") or p.stem).strip() or p.stem
    crate_attr = f' data-crate="{html.escape(crate, True)}"' if crate else ""
    class_attr = f' data-class="{html.escape(klass, True)}"' if klass else ""
    title_attr = f' data-title="{html.escape(title, True)}"'
    return (
        f'<article class="card-shelf-item"{crate_attr}{class_attr}{title_attr}>'
        f"{inner}</article>"
    )


def cards_shelf_get(pocket_raw: str) -> tuple[int, dict | None, str]:
    """Shelf of lore cards on this page and its shell, from every cabinet."""
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        target = resolve_vault_page(pocket_raw)
        if target is None:
            return 400, None, "not a vault page"
        pocket = pocket_key(target)
        crate = bag_crate(target)
        crates = page_lore_crates(target)
        route = pocket_key(nearest_index_folder(target) or target)
        seen: set[str] = set()
        cards: list[dict] = []
        bits: list[str] = []
        for mouth in ("librarian", "detective", "charlie", "tps", "developer"):
            for want in crates:
                for card in lore_cards_for(mouth, want):
                    own = str(card.get("crate") or "").strip()
                    key = own or f"{mouth}:{card.get('file')}"
                    if key in seen:
                        continue
                    seen.add(key)
                    spec = CATALOG.get(mouth) or {}
                    inbox = spec.get("inbox")
                    p = None
                    fname = str(card.get("file") or "").strip()
                    if inbox is not None and fname:
                        cand = inbox / fname
                        if cand.is_file():
                            p = cand
                    if p is None and own:
                        p = find_file_by_crate(own)
                    painted = paint_lorecard_shelf_item(p) if p is not None else ""
                    item = dict(card)
                    item["mouth"] = mouth
                    item["html"] = painted
                    cards.append(item)
                    if painted:
                        bits.append(painted)
        shelf_html = (
            '<div class="card-shelf">' + "".join(bits) + "</div>" if bits else ""
        )
        return (
            200,
            {
                "house": "CARDS",
                "pocket": pocket,
                "crate": crate or "",
                "route": route,
                "cards": cards,
                "html": shelf_html,
            },
            "",
        )


def cards_lore_list(*, faces: bool = False) -> tuple[int, dict | None, str]:
    """All lore cards across every catalog mouth — for the deck Attach picker.

    Metadata is always returned. When faces=True, each card also gets the same
    traveler paint as the Cards shelf (lorecard.css), cached by path+mtime.
    """
    seen: set[str] = set()
    cards: list[dict] = []
    for mouth in ("librarian", "detective", "charlie", "tps", "developer"):
        code, obj, err = catalog_lore_list(mouth)
        if code != 200 or not obj:
            continue
        house = str((obj or {}).get("house") or mouth).strip()
        spec = CATALOG.get(mouth) or {}
        inbox = spec.get("inbox")
        for card in obj.get("cards") or []:
            if not isinstance(card, dict):
                continue
            own = str(card.get("crate") or "").strip()
            key = own or f"{mouth}:{card.get('file')}"
            if not own or key in seen:
                continue
            seen.add(key)
            item = dict(card)
            item["mouth"] = mouth
            item["house"] = str(card.get("house") or house).strip() or house
            if faces:
                path = find_lore_file(mouth, own)
                if path is None and inbox is not None:
                    fname = str(card.get("file") or "").strip()
                    if fname:
                        cand = inbox / fname
                        if cand.is_file():
                            path = cand
                item["html"] = (
                    paint_lorecard_shelf_item(path) if path is not None else ""
                )
            cards.append(item)
    cards.sort(key=lambda c: (str(c.get("house") or "").lower(), str(c.get("title") or "").lower()))
    return 200, {"cards": cards, "house": "CARDS", "faces": bool(faces)}, ""


def cards_lore_attach(
    pocket_raw: str, card_crate: str, mouth: str = "", onto: str = ""
) -> tuple[int, dict | None, str]:
    """Attach a lore card (from any mouth) onto the open page; return the deck shelf."""
    mouth = mouth_canon(mouth)
    card_crate = norm_crate(card_crate)
    if not card_crate:
        return 400, None, "need a lore crate"
    if mouth not in CATALOG:
        # Resolve mouth from the crate if the client omitted it.
        for cand in ("librarian", "detective", "charlie", "tps", "developer"):
            if find_lore_file(cand, card_crate) is not None:
                mouth = cand
                break
    if mouth not in CATALOG:
        return 404, None, "no such lore"
    code, obj, err = catalog_lore_attach(mouth, pocket_raw, card_crate, onto)
    if code != 200 or obj is None:
        return code, None, err
    shelf_code, shelf, shelf_err = cards_shelf_get(pocket_raw)
    if shelf is None:
        return shelf_code, None, shelf_err
    shelf["attached"] = bool(obj.get("attached", True))
    shelf["file"] = str(obj.get("file") or "")
    shelf["mouth"] = mouth
    return 200, shelf, ""


def _resolve_lore_mouth(mouth: str, card_crate: str) -> str:
    mouth = mouth_canon(mouth)
    card_crate = norm_crate(card_crate)
    if mouth in CATALOG and card_crate and find_lore_file(mouth, card_crate) is not None:
        return mouth
    for cand in ("librarian", "detective", "charlie", "tps", "developer"):
        if card_crate and find_lore_file(cand, card_crate) is not None:
            return cand
    if mouth in CATALOG:
        return mouth
    return ""


def catalog_lore_detach(
    mouth: str, pocket_raw: str, card_crate: str, onto: str = ""
) -> tuple[int, dict | None, str]:
    """Remove a lore card edge from the open page (mirror of attach)."""
    mouth = _resolve_lore_mouth(mouth, card_crate)
    card_crate = norm_crate(card_crate)
    if not card_crate:
        return 400, None, "need a lore crate"
    if mouth not in CATALOG:
        return 404, None, "no such lore"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _catalog_lore_detach(mouth, pocket_raw, card_crate, onto)


def _catalog_lore_detach(
    mouth: str, pocket_raw: str, card_crate: str, onto: str = ""
) -> tuple[int, dict | None, str]:
    spec = CATALOG[mouth]
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest, anchor, pocket, crate = catalog_onto_bag(mouth, target, onto)
    if dest is None:
        return 400, None, "not a vault page"
    if not crate:
        dest_md = crate_file_for(anchor)
        if dest_md is not None:
            crate = ensure_crate(dest_md)
    if not crate:
        return 400, None, "no crate on this page"
    path = find_lore_file(mouth, card_crate)
    if path is None:
        return 404, None, "no such lore"
    with LBR_LOCK:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read lore"
        meta, _body = parse_fm(text)
        if norm_crate(str(meta.get("crate") or "")) != card_crate:
            return 404, None, "no such lore"
        # edges: field and born-on are separate; page {{cards}} uses both via lore_edge_crates
        edge_list = lore_edges_field(meta)
        born = norm_crate(str(meta.get("source_crate") or ""))
        had_edge = crate in edge_list
        had_born = born == crate
        had = had_edge or had_born
        if had:
            if had_edge:
                edge_list = [e for e in edge_list if e != crate]
                text = apply_lore_edges_fm(text, edge_list)
            if had_born:
                text = apply_lore_source_crate_fm(text, "")
            path.write_text(text, encoding="utf-8")
        try:
            page_text = target.read_text(encoding="utf-8")
        except OSError:
            page_text = ""
        page_meta, _page_body = parse_fm(page_text) if page_text else ({}, "")
        if is_card_note(page_meta) and card_crate:
            page_edges = lore_edge_crates(page_meta)
            if card_crate in page_edges:
                page_edges = [e for e in page_edges if e != card_crate]
                try:
                    target.write_text(
                        apply_lore_edges_fm(page_text, page_edges), encoding="utf-8"
                    )
                except OSError:
                    pass
        if spec.get("blot"):
            obj = blot_read(dest, pocket, spec["house"])
            if crate:
                obj["crate"] = crate
            if mouth == "charlie":
                charlie_normalize(obj)
                charlie_decorate(obj, pocket)
            obj["lore"] = lore_cards_for(mouth, crate)
        else:
            obj = catalog_view(mouth, target) or catalog_payload(mouth, dest, pocket, crate)
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    obj["href"] = lore_href(spec["tray"], path.name)
    obj["file"] = path.name
    obj["detached"] = bool(had)
    return 200, obj, ""


def cards_lore_faces(items: list | None = None) -> tuple[int, dict | None, str]:
    """Paint traveler faces for a small set of crates (Attach picker lazy load)."""
    faces_map: dict[str, str] = {}
    cards_out: list[dict] = []
    for raw in items or []:
        if not isinstance(raw, dict):
            continue
        mouth = str(raw.get("mouth") or raw.get("house") or "").strip().lower()
        crate = norm_crate(str(raw.get("crate") or raw.get("card") or ""))
        if not crate:
            continue
        mouth = _resolve_lore_mouth(mouth, crate)
        if mouth not in CATALOG:
            continue
        path = find_lore_file(mouth, crate)
        if path is None:
            continue
        html = paint_lorecard_shelf_item(path)
        if not html:
            continue
        faces_map[crate] = html
        cards_out.append({"crate": crate, "mouth": mouth, "html": html})
    return 200, {"faces": faces_map, "cards": cards_out}, ""


def cards_lore_sync(
    pocket_raw: str,
    attach_list: list | None = None,
    detach_list: list | None = None,
    onto: str = "",
) -> tuple[int, dict | None, str]:
    """Attach and/or detach several lore cards, then return the deck shelf."""
    attached = 0
    detached = 0
    for raw in attach_list or []:
        if not isinstance(raw, dict):
            continue
        mouth = str(raw.get("mouth") or raw.get("house") or "")
        crate = str(raw.get("crate") or raw.get("card") or "")
        code, obj, err = catalog_lore_attach(mouth, pocket_raw, crate, onto)
        if code != 200 or obj is None:
            return code, None, err or "attach failed"
        if obj.get("attached"):
            attached += 1
    for raw in detach_list or []:
        if not isinstance(raw, dict):
            continue
        mouth = str(raw.get("mouth") or raw.get("house") or "")
        crate = str(raw.get("crate") or raw.get("card") or "")
        code, obj, err = catalog_lore_detach(mouth, pocket_raw, crate, onto)
        if code != 200 or obj is None:
            return code, None, err or "detach failed"
        if obj.get("detached"):
            detached += 1
    shelf_code, shelf, shelf_err = cards_shelf_get(pocket_raw)
    if shelf is None:
        return shelf_code, None, shelf_err
    shelf["attached_n"] = attached
    shelf["detached_n"] = detached
    return 200, shelf, ""


def card_pop_page(qs: dict) -> bytes:
    crate = norm_crate(unquote((qs.get("card") or [""])[0]))
    miss = (
        "<p class=\"card-miss\">that card isn't here.</p>"
    )
    p = find_file_by_crate(crate) if crate else None
    if p is None or not p.is_file():
        return sheet_page(
            "quest card",
            miss,
            "#c45c4a",
            "is-lorecard",
            "oix:card",
            extra_css=["/dress.css?v=20261014171500", "/styles/lorecard.css"],
            kind="card",
        )
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return sheet_page(
            "quest card",
            miss,
            "#c45c4a",
            "is-lorecard",
            "oix:card",
            extra_css=["/dress.css?v=20261014171500", "/styles/lorecard.css"],
            kind="card",
        )
    meta, src = parse_fm(text)
    if not is_card_note(meta):
        return sheet_page(
            "quest card",
            miss,
            "#c45c4a",
            "is-lorecard",
            "oix:card",
            extra_css=["/dress.css?v=20261014171500", "/styles/lorecard.css"],
            kind="card",
        )
    inner = attach_card_meta(paint_card_inner(p, meta, src), meta)
    inner = stamp_lorecard_strip(inner, meta)
    strip = css_hex(card_strip_color(meta)) or "#c45c4a"
    return sheet_page(
        card_chrome(meta),
        inner,
        strip,
        "is-lorecard",
        "oix:card",
        extra_css=["/dress.css?v=20261014171500", "/styles/lorecard.css"],
        kind="card",
        strip=strip,
    )


def _catalog_bay_article(
    mouth: str, label: str, value: str, inner: str, binning: str = ""
) -> str:
    spec = CATALOG_BAY[mouth]
    word = (value or "").strip()
    shown_label = (label or "").strip() or (word and "word") or "field"
    shown = html.escape(shown_label)
    if word and label:
        shown = (
            f'<a class="tagbay-field" href="{html.escape(catalog_field_href(mouth, label), True)}">'
            f"{html.escape(label)}</a>"
        )
    elif word:
        shown = html.escape(word)
    sub = (
        f'<p class="tagbay-sub">{html.escape(word)}</p>' if word and label else ""
    )
    return (
        f'<article class="tagbay {spec["cls"]}">'
        '<header class="tagbay-mast">'
        f'<p class="tagbay-sys"><span>{html.escape(spec["brick"])}</span> '
        f'{html.escape(spec["who"])}</p>'
        f'<h1>{shown}<span class="tagbay-cursor" aria-hidden="true"></span></h1>'
        f"{sub}"
        f"{_catalog_bin_nav(mouth, label, value, binning) if binning else ''}"
        "</header>"
        f"{inner}"
        "</article>"
    )


def _catalog_bin_nav(mouth: str, label: str, value: str, mode: str) -> str:
    mode = catalog_bin_of(value, mode)
    by_val = "by " + (label.strip() or "value")
    host_on = ' class="is-on"' if mode == "host" else ""
    val_on = ' class="is-on"' if mode == "value" else ""
    return (
        '<p class="tagbay-bin">'
        f'<a data-sheet-stay href="{html.escape(catalog_field_href(mouth, label, value, "host"), True)}"{host_on}>by host</a>'
        f'<a data-sheet-stay href="{html.escape(catalog_field_href(mouth, label, value, "value"), True)}"{val_on}>{html.escape(by_val)}</a>'
        "</p>"
    )


def _catalog_hit_li(
    mouth: str, label: str, value: str, b: dict, hide_vals: bool = False, skip_val: str = ""
) -> str:
    pocket = str(b.get("pocket") or "").lstrip("/")
    title = str(b.get("title") or pocket)
    crate = str(b.get("crate") or "").strip()
    href = str(b.get("href") or href_from_pocket(str(b.get("pocket") or "")))
    vals = [v for v in (b.get("values") or []) if v]
    if skip_val:
        skip = norm_chip(skip_val)
        vals = [v for v in vals if norm_chip(v) != skip]
    extra = "" if hide_vals else _catalog_vals(mouth, label, vals)
    return (
        '<li class="tagbay-hit">'
        '<div class="tagbay-hit-main">'
        f"{_tagbay_note(href, title)}"
        f"{extra}"
        "</div>"
        f"{_tagbay_meta(pocket, crate, off=not crate)}"
        "</li>"
    )


def _catalog_motif_body(mouth: str, label: str, value: str) -> str:
    """A value is a motif: this field, other fields, the other mouth, lore titles."""
    chests: list[str] = []

    def add_field_chests(who: str, prefix: str) -> None:
        groups: dict[str, list[dict]] = {}
        for b in catalog_chip_hits(who, value):
            lab = str(b.get("label") or "").strip() or "field"
            groups.setdefault(lab, []).append(b)
        names: list[str] = []
        if who == mouth and label:
            for k in groups:
                if norm_chip(k) == norm_chip(label):
                    names.append(k)
                    break
        names.extend(sorted(k for k in groups if k not in names))
        for lab in names:
            bags = groups.get(lab) or []
            if not bags:
                continue
            items = [
                _catalog_hit_li(who, lab, value, b, skip_val=value) for b in bags
            ]
            mark = "as " + lab if not prefix else prefix + " Â· " + lab
            chests.append(_tagbay_chest(mark, "".join(items), len(bags)))

    add_field_chests(mouth, "")
    other = (
        "detective"
        if mouth == "librarian"
        else "librarian"
        if mouth == "detective"
        else ""
    )
    if other:
        add_field_chests(other, "as " + other)
    lore = lore_motif_hits(value)
    if lore:
        tiles = "".join(
            _crate_lore_hit(
                href=str(card.get("href") or ""),
                klass=str(card.get("class") or ""),
                title=str(card.get("title") or ""),
                house=str(card.get("house") or card.get("mouth") or ""),
                crate_id=str(card.get("crate") or ""),
            )
            for card in lore
        )
        chests.append(_tagbay_chest("as lore", tiles, len(lore), "is-tiles"))
    if not chests:
        inner = f'<p class="tagbay-void">nothing else wears this word.</p>'
    else:
        inner = "".join(chests)
    return _catalog_bay_article(mouth, label, value, inner, "")


def _catalog_body(mouth: str, label: str, value: str, binning: str = "") -> str:
    mouth = (mouth or "librarian").strip().lower()
    if mouth not in CATALOG_BAY:
        mouth = "librarian"
    label = (label or "").strip()
    value = (value or "").strip()
    spec = CATALOG_BAY[mouth]
    if mouth == "tps":
        filt = {label: value} if value else ({label: ""} if label else {})
        filt = {k: v for k, v in filt.items() if k in TPS_FILTER_KEYS and v}
        return _tps_report_body(filt)
    if value:
        return _catalog_motif_body(mouth, label, value)
    bags = catalog_field_hits(mouth, label, value)
    mode = catalog_bin_of(value, binning)
    if not bags:
        return _catalog_bay_article(
            mouth,
            label,
            value,
            f'<p class="tagbay-void">{html.escape(spec["empty"])}</p>',
            mode,
        )
    bins: dict[str, list[dict]] = {}
    shown: dict[str, str] = {}
    if mode == "host":
        for b in bags:
            key = pocket_host_bin(str(b.get("pocket") or ""))
            bins.setdefault(key, []).append(b)
            shown[key] = key

        def sort_key(name: str) -> tuple:
            return (0, name) if name == "start" else (1, name.lower())

    else:
        for b in bags:
            vals = [v for v in (b.get("values") or []) if str(v).strip()]
            if not vals:
                key = ""
                bins.setdefault(key, []).append(b)
                shown[key] = "unfiled"
                continue
            seen_n: set[str] = set()
            for v in vals:
                n = norm_chip(v)
                if not n or n in seen_n:
                    continue
                seen_n.add(n)
                bins.setdefault(n, []).append(b)
                shown.setdefault(n, str(v).strip())

        def sort_key(name: str) -> tuple:
            return (1, "") if name == "" else (0, shown.get(name, name).lower())

    parts = []
    hide_vals = bool(value) and mode == "host"
    for key in sorted(bins, key=sort_key):
        hits = bins[key]
        skip = shown.get(key, key) if mode == "value" else ""
        items = [
            _catalog_hit_li(mouth, label, value, b, hide_vals=hide_vals, skip_val=skip)
            for b in hits
        ]
        parts.append(_tagbay_chest(shown.get(key, key), "".join(items), len(hits)))
    return _catalog_bay_article(mouth, label, value, "".join(parts), mode)


def catalog_field_fragment(mouth: str, label: str, value: str, binning: str = "") -> bytes:
    return _catalog_body(mouth, label, value, binning).encode("utf-8")


def catalog_field_page(mouth: str, label: str, value: str, binning: str = "") -> bytes:
    mouth = (mouth or "librarian").strip().lower()
    if mouth not in CATALOG_BAY:
        mouth = "librarian"
    label = (label or "").strip()
    value = (value or "").strip()
    spec = CATALOG_BAY[mouth]
    shown = (label + ((" Â· " + value) if value else "")).strip(" Â·") or value or mouth
    return sheet_page(
        shown,
        _catalog_body(mouth, label, value, binning),
        spec["accent"],
        spec["skin"],
        spec["mark"],
        extra_css=["/tagbay.css"],
        kind=mouth,
    )


def shelf_get(kind: str, pocket_raw: str) -> tuple[int, dict | None, str]:
    kind = mouth_canon(kind)
    spec = SHELF_KIND.get(kind)
    if not spec:
        return 400, None, "no such shelf"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _shelf_get(kind, pocket_raw, spec)


def _shelf_get(kind: str, pocket_raw: str, spec: dict) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = shelf_file(kind, target)
    if dest is None:
        return 400, None, "not a vault page"
    anchor = shelf_anchor(kind, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    if kind == "tps":
        with LBR_LOCK:
            obj = tps_payload(dest, pocket, crate)
        obj["route"] = pocket_key(nearest_index_folder(target) or target)
        return 200, obj, ""
    if kind in CATALOG and not CATALOG[kind].get("blot"):
        with LBR_LOCK:
            obj = catalog_view(kind, target)
        if obj is None:
            return 400, None, "not a vault page"
        return 200, obj, ""
    with LBR_LOCK:
        obj = blot_read(dest, pocket, spec["house"])
        if kind == "charlie":
            before_ids = [str(t.get("id") or "") for t in (obj.get("thoughts") or [])]
            charlie_normalize(obj)
            after_ids = [str(t.get("id") or "") for t in (obj.get("thoughts") or [])]
            if dest.is_file() and before_ids != after_ids:
                blot_write(dest, obj)
            charlie_decorate(obj, pocket)
    crate = bag_crate(anchor)
    if crate:
        obj["crate"] = crate
    elif not obj.get("crate"):
        obj["crate"] = ""
    if kind == "charlie":
        obj["lore"] = lore_cards_for("charlie", crate or str(obj.get("crate") or ""))
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    return 200, obj, ""


def shelf_add(
    kind: str,
    pocket_raw: str,
    leaf: str,
    frm: str = "",
    rel: str = "",
    to: str = "",
) -> tuple[int, dict | None, str]:
    spec = SHELF_KIND.get(kind)
    if not spec:
        return 400, None, "no such shelf"
    leaf = (leaf or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    frm = str(frm or "").strip()
    rel = str(rel or "").strip()
    to = str(to or "").strip()
    if kind == "charlie":
        if not frm and not rel and not to:
            frm = leaf
        if not charlie_split(frm) and not charlie_split(rel) and not charlie_split(to):
            return 400, None, "empty leaf"
    else:
        if not leaf:
            return 400, None, "empty leaf"
        if len(leaf) > LEAF_MAX:
            return 413, None, "leaf too long"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _shelf_add(kind, pocket_raw, spec, leaf, frm, rel, to)


def _shelf_add(
    kind: str,
    pocket_raw: str,
    spec: dict,
    leaf: str,
    frm: str = "",
    rel: str = "",
    to: str = "",
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = shelf_file(kind, target)
    if dest is None:
        return 400, None, "not a vault page"
    anchor = shelf_anchor(kind, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    marks = parse_sigils(leaf)
    prefix = spec["prefix"]
    with LBR_LOCK:
        obj = blot_read(dest, pocket, spec["house"])
        if crate:
            obj["crate"] = crate
        nxt = int(obj.get("next") or 1)
        if nxt < 1:
            nxt = 1
        if kind == "charlie":
            charlie_normalize(obj)
            issued = charlie_weave(obj, frm, rel, to)
            obj["pocket"] = pocket
            obj["house"] = spec["house"]
            blot_write(dest, obj)
            charlie_decorate(obj, pocket)
            obj["lore"] = lore_cards_for("charlie", crate)
            obj["route"] = pocket_key(nearest_index_folder(target) or target)
            obj["issued"] = issued
            return 200, obj, ""
        thought_id = f"{prefix}-{nxt:04d}"
        thought = {
            "id": thought_id,
            "at": int(time.time()),
            "leaf": leaf,
            "tags": marks["tags"],
            "namespaces": marks["namespaces"],
            "times": marks["times"],
            "cites": marks["cites"],
        }
        thoughts = list(obj.get("thoughts") or [])
        thoughts.insert(0, thought)
        obj["thoughts"] = thoughts
        obj["next"] = nxt + 1
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        blot_write(dest, obj)
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    return 200, obj, ""


def shelf_update(
    kind: str, pocket_raw: str, thought_id: str, leaf: str
) -> tuple[int, dict | None, str]:
    spec = SHELF_KIND.get(kind)
    if not spec:
        return 400, None, "no such shelf"
    thought_id = (thought_id or "").strip()
    if not thought_id:
        return 400, None, "missing id"
    leaf = (leaf or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not leaf:
        return 400, None, "empty leaf"
    if len(leaf) > LEAF_MAX:
        return 413, None, "leaf too long"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _shelf_update(kind, pocket_raw, spec, thought_id, leaf)


def _shelf_update(
    kind: str, pocket_raw: str, spec: dict, thought_id: str, leaf: str
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = shelf_file(kind, target)
    if dest is None:
        return 400, None, "not a vault page"
    anchor = shelf_anchor(kind, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    marks = parse_sigils(leaf)
    with LBR_LOCK:
        obj = blot_read(dest, pocket, spec["house"])
        if crate:
            obj["crate"] = crate
        found = False
        thoughts = list(obj.get("thoughts") or [])
        for t in thoughts:
            if str(t.get("id") or "") != thought_id:
                continue
            t["leaf"] = leaf
            t["tags"] = marks["tags"]
            t["namespaces"] = marks["namespaces"]
            t["times"] = marks["times"]
            t["cites"] = marks["cites"]
            found = True
            break
        if not found:
            return 404, None, "no such thought"
        obj["thoughts"] = thoughts
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        blot_write(dest, obj)
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    return 200, obj, ""


def shelf_delete(
    kind: str, pocket_raw: str, thought_id: str, what: str = ""
) -> tuple[int, dict | None, str]:
    spec = SHELF_KIND.get(kind)
    if not spec:
        return 400, None, "no such shelf"
    thought_id = (thought_id or "").strip()
    if not thought_id:
        return 400, None, "missing id"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        return _shelf_delete(kind, pocket_raw, spec, thought_id, what)


def _shelf_delete(
    kind: str, pocket_raw: str, spec: dict, thought_id: str, what: str = ""
) -> tuple[int, dict | None, str]:
    target = resolve_vault_page(pocket_raw)
    if target is None:
        return 400, None, "not a vault page"
    dest = shelf_file(kind, target)
    if dest is None:
        return 400, None, "not a vault page"
    anchor = shelf_anchor(kind, target)
    pocket = pocket_key(anchor)
    crate = bag_crate(anchor)
    drop_thread = (what or "").strip().lower() == "thread" or "*" in thought_id
    with LBR_LOCK:
        obj = blot_read(dest, pocket, spec["house"])
        if crate:
            obj["crate"] = crate
        if kind == "charlie":
            charlie_normalize(obj)
            thoughts = list(obj.get("thoughts") or [])
            threads = list(obj.get("threads") or [])
            if drop_thread:
                after_th = [t for t in threads if str(t.get("id") or "") != thought_id]
                if len(after_th) == len(threads):
                    return 404, None, "no such thought"
                obj["threads"] = after_th
            else:
                slug = tag_slug(thought_id)
                after = [t for t in thoughts if str(t.get("id") or "") != slug]
                if len(after) == len(thoughts):
                    return 404, None, "no such thought"
                obj["thoughts"] = after
            thoughts = list(obj.get("thoughts") or [])
            threads = list(obj.get("threads") or [])
            empty = not thoughts and not threads
        else:
            before = list(obj.get("thoughts") or [])
            after = [t for t in before if str(t.get("id") or "") != thought_id]
            if len(after) == len(before):
                return 404, None, "no such thought"
            obj["thoughts"] = after
            empty = not after
        obj["pocket"] = pocket
        obj["house"] = spec["house"]
        if empty and dest.is_file():
            try:
                dest.unlink()
            except OSError:
                blot_write(dest, obj)
        else:
            blot_write(dest, obj)
        if kind == "charlie":
            charlie_decorate(obj, pocket)
    if kind == "charlie":
        obj["lore"] = lore_cards_for("charlie", crate)
    obj["route"] = pocket_key(nearest_index_folder(target) or target)
    return 200, obj, ""


def tps_page_stamps(folder: Path, rel: str | None) -> list[dict]:
    """Decorated TPS stamps for this page's report shelf."""
    target = slot_page(folder, rel)
    dest = shelf_file("tps", target)
    if dest is None:
        return []
    pocket = pocket_key(target)
    obj = tps_read(dest, pocket)
    return tps_decorate_stamps(obj.get("stamps") or [])


def tps_meta_chips(folder: Path, rel: str | None) -> str:
    """Print this page's TPS stamps as chips (title → when), like Lib/Agent meta."""
    stamps = tps_page_stamps(folder, rel)
    if not stamps:
        return ""
    grouped: dict[str, list[tuple[str, str]]] = {}
    order: list[str] = []
    for s in stamps:
        title = str(s.get("title") or "").strip()
        when = str(s.get("when") or "").strip()
        if not title or not when:
            continue
        if title not in grouped:
            grouped[title] = []
            order.append(title)
        href = str(s.get("when_href") or s.get("title_href") or "").strip()
        pair = (when, href)
        if pair not in grouped[title]:
            grouped[title].append(pair)
    chips: list[str] = []
    for title in order:
        vals = grouped.get(title) or []
        if not vals:
            continue
        label_href = tps_href("title", title)
        bits: list[str] = []
        for when, href in vals:
            if href:
                bits.append(
                    '<a class="chip-value" href="'
                    + html.escape(href, True)
                    + '">'
                    + html.escape(when)
                    + "</a>"
                )
            else:
                bits.append(
                    '<span class="chip-value">' + html.escape(when) + "</span>"
                )
        values_html = "".join(
            (('<span class="chip-sep">, </span>' if i else "") + bit)
            for i, bit in enumerate(bits)
        )
        multi = " chip-group" if len(vals) > 1 else ""
        chips.append(
            f'<span class="chip{multi}">'
            '<a class="chip-label" href="'
            + html.escape(label_href, True)
            + '">'
            + html.escape(title)
            + '</a><span class="chip-values">'
            + values_html
            + "</span></span>"
        )
    if not chips:
        return ""
    return '<span class="chips chips-tps">' + "".join(chips) + "</span>"


def catalog_chip_token(folder: Path, rel: str | None, mouth: str, label: str) -> str:
    """{{chip:lib:label}} — one tiny labeled chip. Missing → blank."""
    mouth = mouth_canon(mouth or "librarian")
    vals = catalog_field_values(folder, rel, mouth, label)
    bit = one_meta_chip_html(mouth, label, vals)
    if not bit:
        return ""
    return wrap_meta_chips(mouth, [bit], lone=True)


def _stamp_rot(word: str) -> int:
    h = 0
    for ch in word:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return int(h % 13) - 8


def event_host() -> Host | None:
    found = discover_hosts()
    host = found.get(EVENT_HOST_SLUG)
    if host is not None:
        return host
    for host in found.values():
        if (host.kind or "go") == "roam":
            continue
        env = str(host.environment or "").strip().lower()
        if env == "event":
            return host
    return None


def event_host_slug() -> str:
    host = event_host()
    return host.name if host is not None else EVENT_HOST_SLUG


def event_code_chip(raw: str) -> str:
    """^EV-001 is the event file on go.code.event, not a compost ZIP."""
    code = event_code_norm(raw)
    if not code:
        return html.escape("^" + str(raw or ""))
    dest = ensure_event_note(code)
    href = era_note_href(code + ".md") if dest is not None else era_note_href(code + ".md")
    return (
        '<a class="eventcode" href="'
        + html.escape(href, True)
        + '" title="'
        + html.escape("^" + code, True)
        + '">^'
        + html.escape(code)
        + "</a>"
    )


def ensure_event_note(code: str) -> Path | None:
    """Mint a flat EV-00n.md on go.code.event. Never a compost EV/ folder."""
    use = event_code_norm(code)
    if not use:
        return None
    root = events_root()
    if root is None:
        root = HOSTS_ROOT / EVENT_HOST_SLUG
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
    dest = root / (use + ".md")
    if dest.is_file():
        return dest
    ensure_events_index()
    own = mint_crate_id()
    era_write_note(dest, own=own, title=use, sit="", body="", code=use)
    return dest


def _local_stamp(at: int | None) -> datetime | None:
    if not at:
        return None
    try:
        return datetime.fromtimestamp(int(at))
    except (OSError, OverflowError, ValueError, TypeError):
        return None


def _stamp_code_hashes(rel: str, slugs: list[str]) -> None:
    """Keep hashes in YAML tags: so go.lookup.tags can see them. Paper face stays just the code."""
    want: list[str] = []
    seen: set[str] = set()
    for raw in slugs:
        word = tag_slug(raw)
        if not word or word in seen:
            continue
        seen.add(word)
        want.append(word)
        ensure_tag_page(word)
    path = _codes_note_from_rel(rel)
    if path is None or not path.is_file():
        return
    with LBR_LOCK:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            return
        meta, _body = parse_fm(raw)
        kind = str(meta.get("kind") or "").strip().lower()
        if kind and kind not in ("code", "chip", "chipcode"):
            return
        headers, markdown = split_note(raw)
        new_md, pulled = _strip_code_paper_stock(markdown)
        headers2 = _header_set_tags(headers, want + pulled, replace=True)
        new_raw = join_note(headers2, new_md)
        if note_text(new_raw) == note_text(raw):
            return
        write_note(path, new_raw)


def insert_strip_html(src: str) -> str:
    return re.sub(r"<[^>]+>", "\n", src or "")


def insert_mouth(raw: str) -> str:
    s = (raw or "").strip().lower()
    if s in INSERT_YAML_MOUTHS:
        return "yaml"
    return mouth_canon(s)


def parse_injector_fields(inner: str) -> list[tuple[str, str, str]]:
    text = insert_strip_html(inner)
    row_label: dict[str, str] = {}
    for line in text.split("\n"):
        line = line.strip()
        fm = INJECTOR_FIELD_RE.search(line)
        if not fm:
            continue
        name = fm.group(2).lower()
        prefix = line.split("{{", 1)[0]
        if ":" in prefix:
            lab = prefix.split(":", 1)[0].strip()
            if lab and not lab.startswith("{{"):
                row_label[name] = lab.replace("_", " ")
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for m in INJECTOR_FIELD_RE.finditer(text):
        kind = m.group(1).lower()
        name = m.group(2).lower()
        if name in seen:
            continue
        seen.add(name)
        label = (
            (m.group(3) or "").strip()
            or row_label.get(name)
            or name.replace("-", " ").replace("_", " ")
        )
        out.append((kind, name, label))
    return out or [("text", "line", "line")]


def insert_title_from(
    fields: dict[str, str], prefer: list[str] | None = None
) -> str:
    keys = list(prefer or []) + [k for k in INSERT_TITLE_KEYS if k not in (prefer or [])]
    for key in keys:
        t = str(fields.get(key) or "").strip()
        if t:
            return t.split("\n", 1)[0].strip()[:80]
    for key in INSERT_BODY_KEYS:
        t = str(fields.get(key) or "").strip()
        if t:
            return t.split("\n", 1)[0].strip()[:80]
    for v in fields.values():
        t = str(v or "").strip()
        if t:
            return t.split("\n", 1)[0].strip()[:80]
    return ""


def insert_body_from(
    fields: dict[str, str], title: str, body_names: list[str] | None = None
) -> str:
    if body_names is not None:
        bits: list[str] = []
        for name in body_names:
            t = str(fields.get(name) or "").strip()
            if t:
                bits.append(t)
        if bits:
            return "\n\n".join(bits)
        return title
    for key in INSERT_BODY_KEYS:
        t = str(fields.get(key) or "").strip()
        if t:
            return t
    line = str(fields.get("line") or "").strip()
    if line:
        return line
    return title


def insert_dest(folder: Path, title: str) -> Path | None:
    fname = note_filename(title)
    if not fname:
        fname = note_filename(datetime.now().strftime("%Y-%m-%d-%H%M"))
    if not fname:
        return None
    dest = folder / fname
    if not dest.exists():
        return dest
    stem = dest.stem
    for i in range(2, 80):
        alt = folder / (stem + "-" + str(i) + ".md")
        if not alt.exists():
            return alt
    return None


def insert_land_folder(standing: Path, land: str) -> Path | None:
    land = (land or "here").strip()
    if not land or land.lower() in ("here", "this", "."):
        folder = clay_folder(standing) if standing.is_file() else standing
        if folder is not None and _rd.is_rosedoc(folder):  # ROSEDOC_WIRE: land beside the package, not in it
            folder = folder.parent
        return folder if folder is not None and folder.is_dir() else None
    raw = land
    if not GO_PREFIX.match(raw.replace("\\", "/").strip()):
        host = active_host()
        raw = format_pocket(host, land.strip("/")) if host else land
    target = resolve_vault_page(raw)
    if target is None:
        return None
    folder = clay_folder(target) if target.is_file() else target
    if folder is not None and _rd.is_rosedoc(folder):  # ROSEDOC_WIRE
        folder = folder.parent
    if folder is None or not folder.is_dir() or not _in_active_vault(folder):
        return None
    return folder


def insert_standing_src(standing: Path) -> tuple[dict, str]:
    if standing.is_file() and standing.suffix.lower() == ".md":
        try:
            meta, body = parse_fm(standing.read_text(encoding="utf-8-sig"))
            return meta, rewrite_tool_slots(body)
        except OSError:
            return {}, ""
    paper = load_paper(standing) if standing.is_dir() else None
    if paper:
        meta, body = paper
        return meta, rewrite_tool_slots(body)
    loaded = load_index(standing) if standing.is_dir() else None
    if loaded:
        meta, body = loaded
        return meta, rewrite_tool_slots(body)
    return {}, ""


def insert_resolve_value(
    spec: str, standing_meta: dict, now: datetime, fields: dict[str, str]
) -> str:
    text = str(spec or "")
    unix = str(int(now.timestamp()))
    when = now.strftime("%Y-%m-%d %H:%M")

    def field_token(m: re.Match[str]) -> str:
        return str(fields.get(m.group(2).lower()) or "").strip()

    text = INJECTOR_FIELD_RE.sub(field_token, text)

    def time_token(m: re.Match[str]) -> str:
        """{{time}} / {{time:now}} → now. {{time:when}} → field override (TPS-parseable), else now."""
        name = (m.group(1) or "now").strip().lower()
        if name in ("", "now"):
            return unix
        raw = str(fields.get(name) or "").strip()
        if not raw:
            return unix
        # Prefer unix seconds if user pasted epoch; else parse_tps_time / librarian time.
        if re.fullmatch(r"\d{9,12}", raw) or re.fullmatch(r"u:?\d{9,12}", raw, re.I):
            dig = re.sub(r"^u:?", "", raw, flags=re.I)
            return dig
        try:
            got = parse_tps_time(raw)
            if got is None:
                got = parse_librarian_time(raw)
            if got is None:
                return unix
            if isinstance(got, tuple) and got:
                return str(int(got[0]))
            if isinstance(got, (int, float)):
                return str(int(got))
            if isinstance(got, datetime):
                return str(int(got.timestamp()))
            return unix
        except Exception:
            return unix

    text = INJECTOR_TIME_RE.sub(time_token, text)

    def slot_token(m: re.Match[str]) -> str:
        key = m.group(1)
        low = key.lower()
        if low in ("when",):
            return when
        if low in ("date",):
            return now.strftime("%Y-%m-%d")
        got = str(fields.get(low) or "").strip()
        if got:
            return got
        for mk, mv in (standing_meta or {}).items():
            if str(mk).lower() == low:
                return str(mv or "").strip()
        return ""

    text = INJECTOR_SLOT_RE.sub(slot_token, text)
    return text.strip()


def insert_parse_recipe(src: str) -> dict:
    """Visible clay → page. hidden:mouth → that cabinet (or yaml)."""
    inners = [m.group(2) or "" for m in INJECTOR_RE.finditer(src or "")]
    raw = insert_strip_html("\n".join(inners) if inners else src)
    spans: list[tuple[int, int, str, str]] = []
    for m in INJECTOR_HIDDEN_RE.finditer(raw):
        spans.append((m.start(), m.end(), insert_mouth(m.group(1)), m.group(2) or ""))
    body_names: list[str] = []
    yaml_names: list[str] = []
    seen_body: set[str] = set()
    seen_yaml: set[str] = set()
    for m in INJECTOR_FIELD_RE.finditer(raw):
        name = m.group(2).lower()
        dest = "body"
        for start, end, mouth, _inner in spans:
            if start <= m.start() < end:
                dest = mouth
                break
        if dest == "yaml":
            if name not in seen_yaml:
                seen_yaml.add(name)
                yaml_names.append(name)
        elif dest == "body" and name not in seen_body:
            seen_body.add(name)
            body_names.append(name)
    cabinets: dict[str, list[tuple[str, str, str]]] = {}
    for _start, _end, mouth, inner in spans:
        if mouth == "yaml":
            continue
        inner = insert_strip_html(inner)
        rows: list[tuple[str, str, str]] = []
        for line in inner.split("\n"):
            line = line.strip()
            if not line:
                continue
            if INJECTOR_FIELD_RE.fullmatch(line):
                continue
            label = ""
            spec = ""
            prefix = line.split("{{", 1)[0]
            if ":" in prefix:
                label, spec = line.split(":", 1)
                label = label.strip()
                spec = spec.strip()
            elif INJECTOR_TIME_RE.search(line):
                tm = INJECTOR_TIME_RE.search(line)
                label = line[: tm.start()].strip() if tm else ""
                spec = tm.group(0) if tm else line
            else:
                continue
            if not label:
                continue
            kind = "time" if INJECTOR_TIME_RE.search(spec) else "input"
            rows.append((label, spec, kind))
        if rows:
            cabinets.setdefault(mouth, []).extend(rows)
    events: list[tuple[int, str, str]] = []
    for start, _end, mouth, _inner in spans:
        events.append((start, "hidden", mouth))
    for m in INJECTOR_FIELD_RE.finditer(raw):
        name = m.group(2).lower()
        inside = any(start <= m.start() < end for start, end, _mouth, _inner in spans)
        if not inside:
            events.append((m.start(), "field", name))
    events.sort(key=lambda e: e[0])
    face: list[tuple[str, str]] = []
    seen_meta: set[str] = set()
    heading_done = False
    for _start, kind, name in events:
        if kind == "hidden":
            if name == "yaml":
                if not heading_done:
                    face.append(("heading", ""))
                    heading_done = True
            elif name not in seen_meta and name in INSERT_META_SLOT:
                seen_meta.add(name)
                face.append(("meta", name))
        elif name in INSERT_TITLE_KEYS and not heading_done:
            face.append(("heading", ""))
            heading_done = True
        else:
            face.append(("body", name))
    if not heading_done:
        face.insert(0, ("heading", ""))
    return {
        "body_names": body_names,
        "yaml_names": yaml_names,
        "cabinets": cabinets,
        "has_tps": "tps" in {m for _s, _e, m, _i in spans},
        "face": face,
    }


def insert_face_parts(
    recipe: dict, fields: dict[str, str], title: str
) -> list[str]:
    """Minted page face, in injector clay order."""
    parts: list[str] = []
    seen_heading = False
    for kind, name in recipe.get("face") or []:
        if kind == "heading":
            parts.append("# {{title}}")
            seen_heading = True
            continue
        if kind == "meta":
            slot = INSERT_META_SLOT.get(name)
            if slot:
                parts.append(slot)
            continue
        t = str(fields.get(name) or "").strip()
        if not t:
            continue
        if seen_heading and t == title:
            continue
        # section-ish fields dress as ## so ingest can match daily-inventory shape
        if name in ("type", "section", "heading", "kind") and not t.lstrip().startswith("#"):
            t = "## " + t
        parts.append(t)
    if not seen_heading:
        parts.insert(0, "# {{title}}")
    if not parts:
        parts.append("# {{title}}")
    return parts


def insert_file_cabinets(
    dest: Path,
    standing: Path,
    standing_meta: dict,
    now: datetime,
    fields: dict | None = None,
    recipe: dict | None = None,
) -> list[str]:
    """Only hidden:mouth rows file cabinets. Visible fields stay on the page."""
    new_pocket = pocket_key(dest)
    _meta, src = insert_standing_src(standing)
    standing_meta = standing_meta or _meta or {}
    fields = fields or {}
    if recipe is None:
        recipe = insert_parse_recipe(src)
    printed: list[str] = []
    cabinets: dict[str, list[tuple[str, str, str]]] = recipe.get("cabinets") or {}
    tps_rows = cabinets.get("tps") or []
    if recipe.get("has_tps") or tps_rows:
        if not tps_rows:
            tps_stamp_add(new_pocket, "created", str(int(now.timestamp())))
        for label, spec, _kind in tps_rows:
            val = insert_resolve_value(spec, standing_meta, now, fields)
            tps_stamp_add(new_pocket, label, val or str(int(now.timestamp())))
        printed.append("tps")
    else:
        tps_stamp_add(new_pocket, "created", str(int(now.timestamp())))
    for mouth, items in cabinets.items():
        if mouth == "tps":
            continue
        if mouth not in CATALOG:
            continue
        for label, spec, kind in items:
            val = insert_resolve_value(spec, standing_meta, now, fields)
            if not val:
                continue
            use = kind if kind in FIELD_TYPES else "input"
            catalog_field_add(mouth, new_pocket, use, label, val)
        printed.append(mouth)
    return printed


def insert_post(data: dict) -> tuple[int, dict | None, str]:
    """Mint a crate'd note. Visible clay → body. hidden:mouth → that cabinet."""
    if not isinstance(data, dict):
        return 400, None, "bad body"
    pocket_raw = str(data.get("pocket") or data.get("from") or "").strip()
    land = str(data.get("land") or "here").strip()
    fields_in = data.get("fields")
    fields: dict[str, str] = {}
    if isinstance(fields_in, dict):
        for k, v in fields_in.items():
            key = str(k or "").strip().lower()
            if not re.match(r"^[a-z][a-z0-9_-]*$", key):
                continue
            fields[key] = str(v or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    else:
        for k, v in data.items():
            ks = str(k or "")
            if ks.startswith("f_"):
                key = ks[2:].strip().lower()
                if re.match(r"^[a-z][a-z0-9_-]*$", key):
                    fields[key] = str(v or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not any(fields.values()):
        return 400, None, "need a line"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        standing = resolve_vault_page(pocket_raw)
        if standing is None:
            return 400, None, "not a vault page"
        folder = insert_land_folder(standing, land)
        if folder is None:
            return 400, None, "bad landing"
        standing_meta, src = insert_standing_src(standing)
        recipe = insert_parse_recipe(src)
        title = insert_title_from(fields, recipe.get("yaml_names"))
        if not title:
            return 400, None, "need a line"
        dest = insert_dest(folder, title)
        if dest is None:
            return 409, None, "could not name the page"
        now = datetime.now()
        crate = mint_crate_id()
        env = (
            zone_page_env(standing)
            or zone_shell_env(standing)
            or zone_page_env(folder)
            or zone_shell_env(folder)
            or ""
        )
        lines = [
            "---",
            "crate: " + crate,
            "title: " + yaml_scalar(title),
        ]
        # ENV-STAMP-FIX 20261009: the page inherits the zone coat at render time; copying it
        # here froze it onto the page. (env kept computed for nothing else.)
        skip_yaml = {"title", "crate", "environment"}
        for name in recipe.get("yaml_names") or []:
            if name in skip_yaml:
                continue
            extra = str(fields.get(name) or "").strip()
            if extra:
                lines.append(name + ": " + yaml_scalar(extra))
        lines.append("---")
        lines.append("")
        face_bits = insert_face_parts(recipe, fields, title)
        # Keep injector clay tight: one newline between parts (not a blank line
        # per field). Blank line only after the heading so md still breathes.
        if face_bits and face_bits[0].startswith("# "):
            lines.append(face_bits[0])
            rest = face_bits[1:]
            if rest:
                lines.append("")
                lines.append("\n".join(rest))
        else:
            lines.append("\n".join(face_bits))
        lines.append("")
        with LBR_LOCK:  # ROSEDOC_WIRE: the new page is a <slug>.rosedoc package
            stem = rosedoc_free_stem(folder, rosedoc_slug(title) or dest.stem)
            if not stem:
                return 409, None, "could not name the page"
            try:
                dest = rosedoc_mint_page(folder, stem, title, crate, "\n".join(lines)) / _rd.PAGE
            except FileExistsError:
                return 409, None, "already a page by that name"
            except OSError:
                return 500, None, "could not write"
        insert_file_cabinets(dest, standing, standing_meta, now, fields, recipe)
        rel = dest.parent.relative_to(active_vault()).as_posix()  # ROSEDOC_WIRE
        return 200, {
            "file": dest.parent.name,
            "href": page_href(rel),
            "pocket": pocket_key(dest),
            "crate": crate,
            "title": title,
        }, ""


def page_card_shelf(rel: str, meta: dict | None) -> str:
    """Reverse-edged lorecards for this page's crate â€” same query as the cards cabinet shelf."""
    meta = meta or {}
    # Prefer the open page path. Shell dress keeps the bay's own crate in meta["crate"].
    crates: list[str] = []
    crate = ""
    if rel:
        try:
            target = active_vault() / rel
            if target.exists():
                crates = page_lore_crates(target)
                crate = crates[0] if crates else ""
        except Exception:
            crates = []
            crate = ""
    if not crates:
        crate = norm_crate(str(meta.get("crate") or ""))
        if crate:
            crates = [crate]
    bits: list[str] = []
    seen: set[str] = set()
    if crates:
        for mouth in ("librarian", "detective", "charlie", "tps", "developer"):
            for want in crates:
                for card in lore_cards_for(mouth, want):
                    own = str(card.get("crate") or "").strip()
                    key = own or f"{mouth}:{card.get('file')}"
                    if key in seen:
                        continue
                    seen.add(key)
                    spec = CATALOG.get(mouth) or {}
                    inbox = spec.get("inbox")
                    p = None
                    fname = str(card.get("file") or "").strip()
                    if inbox is not None and fname:
                        cand = Path(inbox) / fname
                        if cand.is_file():
                            p = cand
                    if p is None and own:
                        p = find_file_by_crate(own)
                    painted = paint_lorecard_shelf_item(p) if p is not None else ""
                    if painted:
                        bits.append(painted)
    cls = "card-shelf yard-shelf"
    if not bits:
        cls += " is-empty"
    crate_attr = f' data-crate="{html.escape(crate, True)}"' if crate else ""
    return f'<div class="{cls}" data-shelf="lore"{crate_attr}>' + "".join(bits) + "</div>"


def catalog_field_values(folder: Path, rel: str | None, mouth: str, label: str) -> list[str]:
    """Values for one catalog label on this page's librarian/detective/tps shelf."""
    mouth = mouth_canon(mouth or "librarian")
    if mouth == "tps":
        want = (label or "").strip().lower()
        if not want:
            return []
        stamps = tps_page_stamps(folder, rel)
        out: list[str] = []
        if want in ("title", "titles"):
            for s in stamps:
                v = str(s.get("title") or "").strip()
                if v and v not in out:
                    out.append(v)
            return out
        if want in ("when", "date", "dates"):
            for s in stamps:
                v = str(s.get("when") or "").strip()
                if v and v not in out:
                    out.append(v)
            return out
        # {{tps:created}} → when(s) for stamps with that title
        for s in stamps:
            if str(s.get("title") or "").strip().lower() != want:
                continue
            v = str(s.get("when") or "").strip()
            if v and v not in out:
                out.append(v)
        return out
    if mouth not in ("librarian", "detective", "developer"):
        return []
    want = (label or "").strip().lower()
    if not want:
        return []
    target = slot_page(folder, rel)
    dest = shelf_file(mouth, target)
    if dest is None:
        return []
    house = CATALOG[mouth]["house"]
    obj = catalog_read(dest, pocket_key(target), house)
    out = []
    for f in obj.get("fields") or []:
        if not isinstance(f, dict):
            continue
        lab = str(f.get("label") or "").strip()
        if lab.lower() != want:
            continue
        for value in chip_values(f):
            v = str(value or "").strip()
            if v and v not in out:
                out.append(v)
    return out


def catalog_field_token(folder: Path, rel: str | None, mouth: str, label: str) -> str:
    """Print one cabinet field into clay. Missing → blank. Multi → comma-joined."""
    vals = catalog_field_values(folder, rel, mouth, label)
    if not vals:
        return ""
    if len(vals) == 1:
        return fm_inline(vals[0])
    return fm_inline(", ".join(vals))


def door_cards(folder: Path, here: str = "", mode: str = "cards", scope: str = "") -> str:
    """Folder doors. Title/deck/section from each child shell front matter.
    Lobby pins float via _hosts.yaml pin:. section: groups doors into neighborhoods.
    Lobby show: false in _hosts.yaml hides a host from go/roam {{doors}} only.
    mode: "cards" (fat lobby cards) or "chips" (thin host-nav door chips).
    scope: go (native ~hosts folders plus exterior kind: go + source:), roam, all.
    On the Go lobby, {{doors}} is go-only. Roam lobby uses {{doors:roam}}.
    kind: go + source: still counts as a go door (not roam).
    """
    mode_n = (mode or "cards").strip().lower()
    if mode_n not in ("cards", "chips"):
        mode_n = "cards"
    is_chips = mode_n == "chips"
    scope_n = (scope or "").strip().lower()
    if scope_n not in ("go", "roam", "all"):
        scope_n = "go" if is_lobby() else "all"
    include_go = (not is_lobby()) or scope_n in ("go", "all")
    include_roam = is_lobby() and scope_n in ("roam", "all")
    dirs = [w for w in visible_kids(folder) if w.is_dir()] if include_go else []
    pins = host_pin_map() if is_lobby() else {}
    show_map = host_show_map() if is_lobby() else {}
    icons = host_icon_map() if is_lobby() else {}
    folder_alias = _hosts_folder_alias_slugs() if is_lobby() else {}
    here_n = (here or "").replace("\\", "/").strip("/").lower()

    doors: list[dict] = []
    for i, w in enumerate(dirs, start=1):

        if is_lobby():
            own = host_slug(w.name) or ""
            alias = folder_alias.get(w.name.lower(), "")
            check = [s for s in (own, alias) if s]
            if any(show_map.get(s, True) is False for s in check):
                continue
            roam_slugs = {
                h.name for h in discover_hosts().values() if h.kind == "roam"
            }
            if own in roam_slugs or (alias and alias in roam_slugs):
                continue
        n = sum(
            1
            for _ in walk_host_notes(w)
            if _.name.lower() not in {INDEX_NAME, INDEX_LEGACY, PAPER_NAME}
        )
        slug = door_slug(w.name)
        classes = ["world", f"door-n{i}"]
        if is_chips:
            classes.append("door-chip")
        if slug:
            classes.append(f"door-{slug}")
        try:
            door_rel = (
                w.relative_to(active_vault())
                .as_posix()
                .replace("\\", "/")
                .strip("/")
                .lower()
            )
        except ValueError:
            door_rel = w.name.lower()
        if here_n and (here_n == door_rel or here_n.startswith(door_rel + "/")):
            classes.append("on")
        pin_slug = host_slug(w.name) or slug
        pin_rank = None
        if pin_slug and pin_slug in pins:
            classes.append("door-pinned")
            pin_rank = pins[pin_slug]
        meta: dict = {}
        loaded = load_index(w)
        if loaded:
            meta = loaded[0] or {}
        label = str(meta.get("title") or "").strip() or w.name
        section = str(meta.get("section") or meta.get("neighborhood") or "").strip()
        deck = ""
        if not is_chips:
            for key in ("deck", "blurb", "lede", "description", "summary"):
                raw = str(meta.get(key) or "").strip()
                if raw:
                    deck = raw
                    break
        bits = [f"<strong>{html.escape(label)}</strong>"]
        if deck:
            bits.append(f"<span class='door-deck'>{html.escape(deck)}</span>")
            classes.append("has-deck")
        if not is_chips:
            bits.append(f"<span class='note-details'>{n}</span>")
        yaml_icon = icons.get(pin_slug, "") if pin_slug else ""
        face = door_face_html(label, meta, yaml_icon)
        classes.append("has-face")
        cover_meta = meta
        if not cover_name(meta):
            papered = load_paper(w)
            if papered and cover_name(papered[0] or {}):
                cover_meta = papered[0] or {}
        found = media_src(cover_name(cover_meta)) if cover_name(cover_meta) else None
        art = ""
        if found:
            src, _fname = found
            classes.append("has-cover")
            art = (
                f'<img class="door-cover" src="{html.escape(src, True)}" alt="" '
                f'aria-hidden="true">'
            )
        hue = door_hue(meta, label)
        card = (
            f'<a class="{html.escape(" ".join(classes), True)}" '
            f'href="{html.escape(kid_href(w), True)}" '
            f'data-door="{html.escape(w.name, True)}"'
            + (f' data-section="{html.escape(section, True)}"' if section else "")
            + f' style="--door-hue:{html.escape(hue, True)}"'
            + ">"
            + art
            + ("<span class='door-scrim'></span>" if art else "")
            + face
            + "<span class='door-copy'>"
            + "".join(bits)
            + "</span>"
            + "</a>"
        )
        doors.append(
            {
                "card": card,
                "section": section,
                "pin": pin_rank,
                "name": w.name.lower(),
                "label": label.lower(),
            }
        )

    if include_go and is_lobby():
        seen_go = {d["name"] for d in doors}
        for slug, host in sorted(discover_hosts().items(), key=lambda kv: kv[0].lower()):
            if (host.kind or "go") == "roam":
                continue
            if not host_is_exterior(host):
                continue
            if not host_is_shown(slug):
                continue
            if slug.lower() in seen_go:
                continue
            doors.append(
                _connected_lobby_door(
                    host, here_n, pins, icons, is_chips, len(doors) + 1, scheme="go"
                )
            )
            seen_go.add(slug.lower())

    if include_roam:
        roam_map = {h.name: h for h in discover_hosts().values() if h.kind == "roam"}
        for slug, host in sorted(roam_map.items()):
            if not host_is_shown(slug):
                continue
            doors.append(
                _roam_lobby_door(host, here_n, pins, icons, is_chips, len(doors) + 1)
            )

    if not doors:
        if scope_n == "roam":
            return "<p>no roam libraries.</p>"
        return "<p>no folders here.</p>"

    def door_key(d: dict):
        # pinned first within its section; then name
        pinned = 0 if d["pin"] is not None else 1
        pin_n = d["pin"] if d["pin"] is not None else 0
        return (pinned, pin_n, d["name"])

    wrap_cls = "worlds is-chips" if is_chips else "worlds"
    any_section = any(d["section"] for d in doors)
    if not any_section:
        doors.sort(key=door_key)
        return f"<div class='{wrap_cls}'>" + "".join(d["card"] for d in doors) + "</div>"

    # group by section; unlabeled last
    order: list[str] = []
    groups: dict[str, list[dict]] = {}
    for d in doors:
        key = d["section"] or ""
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(d)
    # stable: named sections alpha, empty last
    named = sorted([k for k in order if k], key=lambda s: s.lower())
    if "" in groups:
        named.append("")
    parts: list[str] = [f'<div class="{wrap_cls} is-sectioned">']
    for sec in named:
        items = sorted(groups[sec], key=door_key)
        slug = re.sub(r"[^a-z0-9]+", "-", sec.lower()).strip("-") if sec else "loose"
        if sec:
            parts.append(
                f'<section class="door-section" data-section="{html.escape(sec, True)}">'
                f'<h2 class="door-section-head">{html.escape(sec)}</h2>'
                f'<div class="door-section-doors">'
                + "".join(d["card"] for d in items)
                + "</div></section>"
            )
        else:
            parts.append(
                f'<section class="door-section is-loose" data-section="loose">'
                f'<div class="door-section-doors">'
                + "".join(d["card"] for d in items)
                + "</div></section>"
            )
    parts.append("</div>")
    return "".join(parts)


def tray_mouth_of(path: Path | None) -> str:
    """Which go.trays mouth this path lives under, else ''."""
    if path is None:
        return ""
    try:
        here = path.resolve()
        root = TRAYS_HOST.resolve()
        rel = here.relative_to(root)
    except (OSError, ValueError):
        return ""
    parts = rel.parts
    if not parts:
        return ""
    mouth = str(parts[0] or "").strip().lower()
    return mouth if mouth in TRAY_MOUTHS else ""


def tray_folder_mouth(folder: Path | None) -> str:
    """The mouth when folder IS a tray (go.trays/<mouth>), else ''."""
    if folder is None:
        return ""
    mouth = tray_mouth_of(folder)
    if not mouth:
        return ""
    try:
        if folder.resolve() != (TRAYS_HOST / mouth).resolve():
            return ""
    except OSError:
        return ""
    return mouth


def _tray_card_href(p: Path) -> str:
    door = door_for_path(p)
    return str((door or {}).get("href") or "").strip() or kid_href(p)


def fill_fields(body: str, meta: dict | None) -> str:
    meta = meta or {}
    by_low = {str(k).lower(): v for k, v in meta.items()}

    def lookup(name: str):
        if name in meta:
            return meta[name]
        return by_low.get(name.lower())

    def repl(m: re.Match[str]) -> str:
        key = m.group(1)
        if key.lower() == "edges":
            return paint_lore_edges(meta)
        if key.lower() in SLOT_NAMES or key.lower() in ("span", "div", "block"):
            return m.group(0)
        if key.lower() in ("mark", "marks"):
            return ""
        raw = lookup(key)
        if raw is None:
            return ""
        text = str(raw or "").strip()
        painted = fm_inline(text) if text else ""
        rom = str(lookup(key + "_rom") or "").strip()
        if painted and rom:
            launched = rom_launch_html(rom, text)
            if launched:
                return launched
        href = str(lookup(key + "_href") or "").strip()
        if painted and href.startswith("/") and not href.startswith("//"):
            return (
                f'<a class="wiki" href="{html.escape(href, True)}">{painted}</a>'
            )
        outside = outlink_html(href, text) if painted and href else ""
        if outside:
            return outside
        return painted

    return FIELD_TOKEN.sub(repl, body)


def templates_list() -> list[dict]:
    out: list[dict] = []
    for tid in TEMPLATE_IDS:
        meta_path = TEMPLATES_ROOT / tid / "meta.json"
        title, desc = tid, ""
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                title = str(meta.get("title") or tid)
                desc = str(meta.get("description") or "")
            except (OSError, json.JSONDecodeError, TypeError):
                pass
        out.append({"id": tid, "title": title, "description": desc})
    return out


def template_shell_src(tid: str) -> Path | None:
    tid = (tid or "").strip().lower()
    if tid not in TEMPLATE_IDS:
        return None
    p = TEMPLATES_ROOT / tid / "_shell.md"
    return p if p.is_file() else None


def template_css_src(tid: str) -> Path | None:
    tid = (tid or "").strip().lower()
    if tid not in TEMPLATE_IDS:
        return None
    p = TEMPLATES_ROOT / tid / "base.css"
    return p if p.is_file() else None


def templates_apply(
    pocket_raw: str,
    template_id: str,
    mode: str = "overwrite",
    env_raw: str = "",
    title_raw: str = "",
) -> tuple[int, dict | None, str]:
    """Write template shell + coat CSS into a pocket. mode: overwrite|fork|new."""
    tid = (template_id or "").strip().lower()
    if tid not in TEMPLATE_IDS:
        return 400, None, "unknown template"
    mode_n = (mode or "overwrite").strip().lower()
    if mode_n not in ("overwrite", "fork", "new"):
        return 400, None, "bad mode"
    shell_src = template_shell_src(tid)
    css_src = template_css_src(tid)
    if shell_src is None or css_src is None:
        return 404, None, "template files missing"
    with using_pocket(pocket_raw) as host:
        if host is None:
            return 400, None, "no such host"
        standing = resolve_vault_page(pocket_raw)
        if standing is None:
            return 400, None, "not a vault page"
        folder = clay_folder(standing) if standing.is_file() else standing
        if folder is None or not folder.is_dir():
            return 400, None, "bad landing"
        env = env_name(env_raw) or env_name(getattr(host, "environment", "") or "") or env_name(host.name) or "coat"
        if mode_n == "fork":
            base = env
            n = 2
            while True:
                cand = env_name(f"{base}-{tid}") if n == 2 else env_name(f"{base}-{tid}-{n}")
                if not cand:
                    cand = env_name(f"{base}{n}")
                path = STYLES / f"{cand}.css"
                if not path.is_file():
                    env = cand
                    break
                n += 1
                if n > 40:
                    return 409, None, "could not fork coat name"
        title = (title_raw or "").strip() or str(getattr(host, "title", "") or host.name or env)
        try:
            raw_shell = shell_src.read_text(encoding="utf-8")
            raw_css = css_src.read_text(encoding="utf-8")
        except OSError:
            return 500, None, "could not read template"
        raw_shell = raw_shell.replace("{{TITLE}}", title).replace("{{ENV}}", env)
        shell_path = folder / INDEX_NAME
        with LBR_LOCK:
            try:
                STYLES.mkdir(parents=True, exist_ok=True)
                (STYLES / f"{env}.css").write_text(raw_css, encoding="utf-8")
                live = file_crate(shell_path) if shell_path.is_file() else ""
                if live:
                    raw_shell = force_crate_line(raw_shell, live)
                write_note(shell_path, raw_shell)
                if not live:
                    ensure_crate(shell_path)
                try:
                    dest = readme_dest_for_folder(folder)
                    if dest is not None:
                        stamp_room_environment(dest, env)
                except Exception:
                    pass
            except OSError:
                return 500, None, "could not write template"
        return 200, {
            "ok": True,
            "template": tid,
            "mode": mode_n,
            "env": env,
            "shell": pocket_key(shell_path),
            "css": f"{env}.css",
        }, ""
