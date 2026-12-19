"""OIX component: dictionary. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


def dict_word_slug(raw: str) -> str:
    """DICTIONARY: same slug rules as tags (lowercase, dashes); never a sub-path."""
    word = tag_slug(raw)
    return word.replace("/", "-").replace("\\", "-").strip("-") if word else ""


def dict_host_root() -> Path | None:
    host = get_host(DICT_HOST_SLUG)
    return host.root if host is not None else None


def dict_page_path(raw: str) -> Path | None:
    """ROSEDOC 20261016: a word page is <word>.rosedoc/file.md on the dictionary host."""
    word = dict_word_slug(raw)
    root = dict_host_root()
    if not word or root is None or not root.is_dir():
        return None
    return root / (word + _rd.SUFFIX) / _rd.PAGE


def ensure_dict_page(raw: str) -> Path | None:
    """DICTIONARY: on-touch mint of a blank word rosedoc (kind/word live in meta.yaml io:)."""
    word = dict_word_slug(raw)
    dest = dict_page_path(word)
    if dest is None:
        return None
    if dest.is_file():
        return dest
    reserved = {n.lower() for n in RESERVED_NOTES}
    if (word + ".md").lower() in reserved or dest.parent.exists():
        return None
    nl = "\n"
    page = "---" + nl + "title: " + yaml_scalar(word) + nl + "---" + nl + nl + "# {{title}}" + nl + nl + "_no definition yet._" + nl
    with LBR_LOCK:
        if dest.is_file():
            return dest
        try:
            folder = rosedoc_mint_page(dest.parent.parent, word, word, mint_crate_id(), page)
            _rd.set_house(folder, "io", {"fields": [
                {"type": "input", "label": "kind", "value": "word"},
                {"type": "input", "label": "word", "value": word},
            ]})
        except OSError:
            return None
    return dest


def dict_page_href(raw: str) -> str:
    word = dict_word_slug(raw)
    if not word:
        return "/?h=" + DICT_HOST_SLUG
    return "/?h=" + DICT_HOST_SLUG + "&p=" + quote(word + _rd.SUFFIX, safe="/")

def dict_href(raw: str) -> tuple[str, bool]:
    """(href, exists). Missing words go through &touch= so a click mints the blank page."""
    word = dict_word_slug(raw)
    if not word:
        return "/?h=" + DICT_HOST_SLUG, False
    dest = dict_page_path(word)
    if dest is not None and dest.is_file():
        return dict_page_href(word), True
    return "/?h=" + DICT_HOST_SLUG + "&touch=" + quote(word), False
