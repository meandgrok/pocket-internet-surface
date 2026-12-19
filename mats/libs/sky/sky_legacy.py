"""Sky <-> pocket-md {{tokens}} (SKYSHARED 20261113): one token map, both directions.

to_sky(text)            .md page text -> (.sky text, notes). Pure text: reads and writes nothing.
legacy_token(...)       one Sky action -> the {{token}} DEVOPS already knows (its back support:
                        DEVOPS paints a .sky page by handing these to its own fill_slots).

The map (20261113, settled defaults):
  {{div:x}} .. {{/div}}          <x> .. </>          (<div x> when x is a Sky element name)
  {{span:x}} .. {{/span}}        <span x> .. </>
  {{.cls#id}} line lead          <dress: cls #id>
  {{editable}} .. {{/editable}}  <editable> .. </>
  {{paper}} {{insertdata}}       <insert: paper>      {{subshell}}  <insert: subshell>
  {{title}} / any header field   <field: title>       {{lib:creator}}  <field: lib: creator>
  {{files}} {{dir}} {{doors:cards}} ... host slots   <insert: files> <insert: doors: cards>
  {{crumb}} {{bread}}            <insert: crumbs>     {{crumbback}}  <insert: crumbs: back>
  {{chip:lib:x}}                 <insert: chip: lib: x>
  {{tagsearch}} {{taglook}} ...  <tool: tagsearch>
  {{outlink:u|t}} {{out:u|t}}    <outlink: u "t">     [t](https://u)  <outlink: https://u "t">
  {{link:x|t}} [[x|t]] [t](x.md) <link: x "t">        {{crate:h|t}}  <crate: h "t">
  {{face:h}} {{card:h}}          <crate: h: face>     <crate: h: card>
  {{img:x|a}} ![[x|a]] ![a](x)   <img: x "a">
  {{def:w|t}}  {{rom:c|t}}       <def: w "t">         <rom: c "t">
  a < before a letter            \\<   (Sky would read it as a box)
Anything else in {{...}} (injector blocks, odd shapes) is left as typed and listed in notes as manual.
"""
from __future__ import annotations

import re

SKY_ELEMENTS = frozenset("header main nav section article aside footer figure figcaption details summary "
                         "address span div".split())
FIELD_NS = ("lib", "librarian", "det", "detective", "agt", "agent", "tps", "dev", "developer")
TOOL_SLOTS = frozenset("""tagsearch taglook metasearch metalook cratesearch cratelook codelook codesearch huntsearch
huntlook biblenav blotsearch blotlook erasearch eralook eventsearch eventlook peoplesearch peoplelook kvensearch
kvenlook loresearch lorelook cardsearch cardlook devsearch devlook""".split())
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
SPEC = r"(\.[A-Za-z][\w.-]*(?:#[A-Za-z][\w-]*)?|#[A-Za-z][\w-]*|[A-Za-z][\w.-]*)"
DIV_OPEN = re.compile(r"^\{\{(?:div|block):" + SPEC + r"\}\}(.*)$")
DIV_CLOSE = re.compile(r"^\{\{/(?:div|block)\}\}\s*$")
DIV_INLINE = re.compile(r"\{\{(?:div|block):" + SPEC + r"\}\}(.*?)\{\{/(?:div|block)\}\}")
SPAN_LINE = re.compile(r"^\{\{span(?::" + SPEC + r")?\}\}(.*)$")
SPAN_CLOSE = re.compile(r"^\{\{/span\}\}\s*$")
SPAN_INLINE = re.compile(r"\{\{span(?::" + SPEC + r")?\}\}(.*?)\{\{/span\}\}")
DRESS_LEAD = re.compile(r"^(?:\{\{\.([A-Za-z][\w.-]*?)(?:#([A-Za-z][\w-]*))?\}\}|\{\{#([A-Za-z][\w-]*)\}\})\s*")
LINE_PREFIX = re.compile(r"^(\s*(?:#{1,5}\s+|[-*]\s+(?:\[.{0,2}\]\s*)?|>\s?)?)")
IMG_EMBED = re.compile(r"!\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]")
IMG_TOKEN = re.compile(r"\{\{img:([^}|]+)(?:\|([^}]*))?\}\}")
OUTLINK = re.compile(r"\{\{(?:outlink|out):([^}|]+)(?:\|([^}]*))?\}\}", re.I)
DEF_TOKEN = re.compile(r"\{\{def:([^}|]+)(?:\|([^}]*))?\}\}", re.I)
ROM_TOKEN = re.compile(r"\{\{rom:([A-Za-z0-9][A-Za-z0-9._-]{0,63})(?:\|([^}]*))?\}\}", re.I)
FACE_CRATE = re.compile(r"\{\{(face|card):(crate\.[A-Fa-f0-9]{16}|[A-Fa-f0-9]{16})\}\}", re.I)
LINK_CRATE = re.compile(r"\{\{(link|crate):([^}|]+)(?:\|([^}]*))?\}\}", re.I)
IMG_MD = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
MD_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)]+)\)")
MD_LINK_CODE = re.compile(r"(?<!!)\[(`[^`\]]+`)\]\(([^)\s]+)\)")
WIKI = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
TOKEN = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_-]*)((?::[A-Za-z0-9_.-]+(?: [A-Za-z0-9_.-]+)*)*)\}\}")  # {{lib:author credit}}
LT_SYNTAX = re.compile(r"<(?=[A-Za-z]|/>)")


def _q(s: str | None) -> str:
    """A print-text argument: ` "text"` with \\ and " escaped, or nothing."""
    s = (s or "").strip()
    return ' "' + s.replace("\\", "\\\\").replace('"', '\\"') + '"' if s else ""


def _box(spec: str) -> str:
    """{{div:}} spec (.a.b#id | #id | name) -> Sky box head, without < >."""
    spec = spec.strip()
    eid = ""
    if "#" in spec:
        spec, eid = spec.split("#", 1)
    classes = [c for c in spec.replace(".", " ").split() if c]
    if not classes or classes[0].lower() in SKY_ELEMENTS:
        classes = ["div"] + classes
    return " ".join(classes + (["#" + eid] if eid else []))


def _dress(m: re.Match) -> str:
    cls = (m.group(1) or "").replace(".", " ").strip()
    eid = m.group(2) or m.group(3) or ""
    return "<dress: " + " ".join([c for c in [cls, ("#" + eid) if eid else ""] if c]) + "> "


def _link_dest(label: str, dest: str) -> str:
    d = dest.strip()
    if re.match(r"(?i)(https?://|mailto:)", d) or re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", d):
        return "<outlink: " + d + _q(label) + ">"
    return "<link: " + d + _q(label) + ">"


def token_to_sky(name: str, args: list[str], notes: list[str]) -> str | None:
    """One {{name:a:b}} -> its Sky action, or None (left as typed)."""
    low = name.lower()
    if low in ("paper", "insertdata") and not args:
        return "<insert: paper>"
    if low == "subshell" and not args:
        return "<insert: subshell>"
    if low in ("crumb", "bread") and not args:
        return "<insert: crumbs>"
    if low == "crumbback" and not args:
        return "<insert: crumbs: back>"
    if low in FIELD_NS and len(args) == 1:
        return f"<field: {low}: {args[0]}>"
    if low in TOOL_SLOTS:
        return "<tool: " + ": ".join([low] + args) + ">"
    if low in ("injector", "editable", "span", "div", "block", "tool"):
        return None
    if not args:
        return None  # decided by the caller: field or host slot
    return "<insert: " + ": ".join([low] + args) + ">"


def to_sky(text: str, host_slots: frozenset[str] | set[str] = frozenset()) -> tuple[str, list[str]]:
    """Convert one .md page. Front matter and code stay byte for byte; line endings are kept.
    host_slots: names that are host slots (-> <insert:>); any other bare {{name}} is a field (-> <field:>)."""
    from sky import HOST_SLOTS  # the shared module's list of DEVOPS host slots
    slots = set(HOST_SLOTS) | set(host_slots) | {"prev", "next", "nav", "navbar", "navfiles", "flip", "editable"}
    notes: list[str] = []
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    out: list[str] = []
    i = 0
    if lines and lines[0].strip() == "---":  # front matter: untouched
        for k in range(1, len(lines)):
            if lines[k].strip() == "---":
                out.extend(lines[: k + 1])
                i = k + 1
                break
    fence = False
    depth = {"span": 0, "div": 0}  # open block spans / divs: a close with nothing open is dropped, as in DEVOPS
    for line in lines[i:]:
        if line.strip().startswith("```"):
            fence = not fence
            out.append(line)
            continue
        if fence:
            out.append(line)
            continue
        out.append(_line(line, slots, notes, depth))
    left = sorted({m.group(0) for m in re.finditer(r"\{\{[^{}\n]*\}\}", re.sub(r"`[^`\n]+`", "", eol.join(out)))})
    for t in left:
        notes.append("manual: " + t + " (left as typed; prints as typed in Sky)")
    return eol.join(out), notes


def _line(line: str, slots: set[str], notes: list[str], depth: dict | None = None) -> str:
    s = line.strip()
    depth = depth if depth is not None else {"span": 9, "div": 9}
    if DIV_CLOSE.match(s) or SPAN_CLOSE.match(s):
        kind = "div" if DIV_CLOSE.match(s) else "span"
        if depth[kind] <= 0:
            return ""  # DEVOPS ignores a close with nothing open (it only ends the paragraph)
        depth[kind] -= 1
        return line[: len(line) - len(line.lstrip())] + "</>"
    if s == "{{editable}}":
        return line.replace("{{editable}}", "<editable>")
    if s == "{{/editable}}":
        return line.replace("{{/editable}}", "</>")
    m = DIV_OPEN.match(s)
    if m and not DIV_INLINE.search(s):
        depth["div"] += 1
        lead = line[: len(line) - len(line.lstrip())]
        return lead + "<" + _box(m.group(1)) + ">" + (" " + _inline(m.group(2).lstrip(), slots, notes) if m.group(2).strip() else "")
    m = SPAN_LINE.match(s)
    if m and not SPAN_INLINE.search(s):
        lead = line[: len(line) - len(line.lstrip())]
        head = "span" + ((" " + _box(m.group(1)).replace("div ", "", 1)) if m.group(1) else "")
        if m.group(2).strip():  # DEVOPS: {{span:x}}words is a one-line span (it closes at the line end)
            return lead + "<" + head + ">" + _inline(m.group(2), slots, notes) + "</>"
        depth["span"] += 1
        return lead + "<" + head + ">"
    pre = LINE_PREFIX.match(line).group(1)
    rest = line[len(pre):]
    d = DRESS_LEAD.match(rest)
    if d:
        return pre + _dress(d) + _inline(rest[d.end():], slots, notes)
    return pre + _inline(rest, slots, notes) if pre.strip() else _inline(line, slots, notes)


def _inline(s: str, slots: set[str], notes: list[str]) -> str:
    """Outside `code` spans only. Held bits are finished Sky and are not touched again."""
    lead = MD_LINK_CODE.sub(lambda m: "\x01" + _link_dest(m.group(1), m.group(2)) + "\x01", s)  # [`x`](y)
    if lead != s:
        bits = lead.split("\x01")
        return "".join(b if k % 2 else _inline(b, slots, notes) for k, b in enumerate(bits))
    parts = re.split(r"(`[^`]+`)", s)
    return "".join(p if (p.startswith("`") and p.endswith("`") and len(p) > 1) else _plain(p, slots, notes) for p in parts)


def _plain(s: str, slots: set[str], notes: list[str]) -> str:
    held: list[str] = []

    def hold(bit: str) -> str:
        held.append(bit)
        return f"\x00{len(held) - 1}\x00"

    s = IMG_EMBED.sub(lambda m: hold("<img: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)
    s = IMG_TOKEN.sub(lambda m: hold("<img: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)
    s = OUTLINK.sub(lambda m: hold("<outlink: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)
    s = DEF_TOKEN.sub(lambda m: hold("<def: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)
    s = ROM_TOKEN.sub(lambda m: hold("<rom: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)
    s = FACE_CRATE.sub(lambda m: hold("<crate: " + m.group(2) + ": " + m.group(1).lower() + ">"), s)
    s = LINK_CRATE.sub(lambda m: hold("<" + m.group(1).lower() + ": " + m.group(2).strip() + _q(m.group(3)) + ">"), s)
    s = IMG_MD.sub(lambda m: hold("<img: " + m.group(2).strip() + _q(m.group(1)) + ">"), s)
    s = MD_LINK.sub(lambda m: hold(_link_dest(m.group(1), m.group(2))), s)
    s = WIKI.sub(lambda m: hold("<link: " + m.group(1).strip() + _q(m.group(2)) + ">"), s)

    def span(m: re.Match) -> str:
        head = "span" + ((" " + _box(m.group(1)).replace("div ", "", 1)) if m.group(1) else "")
        return hold("<" + head + ">") + m.group(2) + hold("</>")

    s = SPAN_INLINE.sub(span, s)
    s = DIV_INLINE.sub(lambda m: hold("<" + _box(m.group(1)) + ">") + m.group(2) + hold("</>"), s)

    def tok(m: re.Match) -> str:
        name = m.group(1)
        args = [a for a in m.group(2).split(":") if a]
        got = token_to_sky(name, args, notes)
        if got is None and not args and name.lower() not in ("injector", "editable", "span", "div", "block", "tool"):
            got = ("<insert: " + name.lower() + ">") if name.lower() in slots else ("<field: " + name + ">")
        return hold(got) if got else m.group(0)

    s = TOKEN.sub(tok, s)
    s = LT_SYNTAX.sub(lambda m: "\\<", s)  # a typed < before a letter stays a plain <
    return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], s)


# ---------- the other way: one Sky action -> the {{token}} DEVOPS fills ----------
def legacy_token(verb: str, target: str, parts: list[str], say: str | None) -> str | None:
    """<field: lib: creator> -> {{lib:creator}}, <insert: doors: cards> -> {{doors:cards}}, <tool: tagsearch> ->
    {{tagsearch}}, <list: files> -> {{files}}, <nav: prev> -> {{prev}}, <link: x "t"> -> {{link:x|t}},
    <crate: h: face> -> {{face:h}}, <img: x "a"> -> {{img:x|a}} ... None = no pocket-md form."""
    ps = [p for p in (x.strip() for x in parts) if p]
    lab = "|" + say if (say or "").strip() else ""
    if verb == "insert" and ps and ps[0].lower() == "crumbs" and len(ps) <= 2:  # Sky's crumbs -> DEVOPS's own
        return "{{crumbback}}" if len(ps) == 2 and ps[1].lower() == "back" else "{{crumb}}" if len(ps) == 1 else None
    if verb in ("field", "insert", "tool") and ps and all(re.fullmatch(r"[A-Za-z0-9_.-]+(?: [A-Za-z0-9_.-]+)*", p) for p in ps):
        return "{{" + ":".join(ps) + "}}"
    if verb == "list" and len(ps) == 1 and ps[0].lower() in ("files", "dir", "list"):
        return "{{" + ps[0].lower() + "}}"
    if verb == "nav" and len(ps) == 1 and ps[0].lower() in ("prev", "next"):
        return "{{" + ps[0].lower() + "}}"
    if verb == "crate" and len(ps) == 2 and ps[1].lower() in ("face", "card"):
        return "{{" + ps[1].lower() + ":" + ps[0] + "}}"
    if verb in ("link", "crate") and target.strip():
        return "{{" + verb + ":" + target.strip() + lab + "}}"
    if verb in ("img", "image", "outlink", "def", "rom") and target.strip():
        v = "img" if verb == "image" else verb
        return "{{" + v + ":" + target.strip() + lab + "}}"
    return None
