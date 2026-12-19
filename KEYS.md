```
  --------   --------  ---      ---      ----    ---- ------------ ---      --- ------------ 
 **********  ********   ***    ***       ****   ****  ************  ***    ***  ************ 
----    ----   ----      ---  ---        ----  ----   ----           ---  ---   ----         
***      ***   ****       ******         *********    ************    ******    ************ 
---      ---   ----       ------         ---------    ------------     ----     ------------ 
****    ****   ****      ***  ***        ****  ****   ****             ****            ***** 
 ----------  --------   ---    ---       ----   ----  ------------     ----     ------------ 
  ********   ********  ***      ***      ****    **** ************     ****     ************ 
```

`documentation status`: rewritten by aubel 2026-10-10, needs Dani review
`doc needs review`: yes
`review next on`: --/--/---- [set after review complete]
# OIX keys

**Agent-facing.** How clay talks to the reader: addresses, tokens, sigils, coats, lookups, keys. User-facing manual pages belong in `~help/` (MIRA → help door, `/api/help`). Checked against `prod/www_sys/server.py`, `librarian.js`, `www.js` and `dress.css` on 2026-10-10. Anything marked *(unverified)* was not traced in code.

Tokens are `{{like this}}`. They work in any `.md` under a host (a folder in `~hosts/`) and on the start page. The coat (`environment:`) decides how a list *looks*; the token decides *what* is listed.

---

## Names

| thing | shown as | still in folders / keys / routes |
|---|---|---|
| the pocket | **OIX** | fork of pocket-go / pocket-pi; `SKU` and some strings still say Go |
| an address | `oix.{host}/path` | `go.{host}` still accepted on the bar and in `?h=`; `roam.{slug}` for connected outside folders |
| room editor | **MIRA** (ex-BIOS, ex-README drawer) | id `readme`, `/api/readme`, `~readme/` |
| terminal IO | **IO** (title THE ARCHIVIST) | `librarian`, `~librarian/`, `/api/librarian`, mouth `lib` |
| terminal AB | **AB** | `detective` (and older `agent`), `~detective/`, `/api/detective`, `/api/agent`, mouths `det` / `agt` |
| terminal CU | **CU** | `charlie`, `~charlie/`, `/api/charlie` |
| terminal DX | **DX** | `developer`, `~developer/`, `/api/developer`, mouth `dev` |
| terminal TPS | **TPS** | `tps`, `~tps/`, `/api/tps` |
| quest cards | **QUEST CARDS** (DECK) | `cards`, `/api/cards`; lives under the MIRA title chip |

Display names only changed (stage 1, `TERMINAL_LABEL` in server.py). Keys, folders, routes and `house:` data keep the old words.

---

## Addresses

The bar shows `oix.{host}/path`. Underneath, every page is a query: `/?h={host}&p={path}`. Hosts are not a hardcoded list; a folder in `~hosts/` is a host as soon as it exists.

| type on the bar | becomes |
|---|---|
| `go`, `oix`, `start` | `/` — the lobby, `~hosts/start.md` |
| `roam` | `/?p=roam` — `~hosts/roam.md`, connected roam libraries |
| `recent` | `/?p=recent` — `~hosts/recent.md`, last 25 kept notes |
| `oix.{name}` / `go.{name}` | `~hosts/{name}/` |
| `roam.{slug}` | outside folder from `_hosts.yaml` (`kind: roam` + `source:`) |
| `tags` / `meta` / `crate` / `dict` | jump words from `bar:` in `_hosts.yaml` (lookup.tags, lookup.meta, lookup.crate, dictionary) |

Reserved slugs (never a host): `www start recent go oix roam`. Old `go.inbox/{mouth}/…` remaps to `trays`; `code.glass` / `codes.glass` / `codes` alias `lookup.codebay` (same path); `code.event/EV-001.md` → `lookup.codebay/EV/001`; `code.tags` 302s to `lookup.tags`.

`~hosts/_hosts.yaml` (optional): aliases (`folder:`), `title:`, `bar:` jump words, `pin:` order on `{{doors}}`, `show: false`, `icon:`, `environment:` for a host, and `kind: roam` + `source:` (the yaml line is the allowlist). `_marks.yaml` and `_serial.yaml` are machine files, not doors.

Type a name with no folder yet and the pocket says the room isn't here *now* — not that it can never be.

---

## Special files

| file | job |
|---|---|
| `_shell.md` | optional shell for a folder. `{{paper}}` makes it the dress room; notes below wear its chrome. `{{subshell}}` instead nests it in the *next* shell's paper hole. Never a listed note. |
| `index.md` | the paper that fills `{{paper}}`. Hidden from `{{files}}`. Has its own crate. |
| `~readme/{host}/…/README.md` | the room letter (MIRA **room** face). Can carry `environment:`. |
| `.chip` | guest paper (Sophia / FILES own the pen). Crates bind in `~librarian/{host}/_chip_crates.yaml` by `chip.uid`. MIRA Keep / Rename stay off. |
| `.txt` / `.py` / other text | guest paper, read-only text sheet. No crate stamped. |
| `.html` / `.htm` | live, in a frame; neighbors (css, pics, fonts) load with it. |

Names starting `~` or `.` stay off lists. Underscore folders are ordinary and sort above A-Z. Pictures: `mats/imgs/`. Coats: `mats/styles/`.

---

## Environment (coats)

**Rule:** `environment:` lives only in `_shell.md` or a `~readme` letter (or a host line in `_hosts.yaml`). Never on a regular page. No writer stamps it on pages anymore (cabinet notes, case papers, slips, lore cards, people / tag / code pages, injector notes, MIRA page Keep all drop it).

Render order (`dress_environment`), first hit wins:

1. page `environment:` — legacy only; still honored where an old line remains (e.g. news.gazette)
2. room letter, walking up `~readme/`
3. the wearing shell's `environment:`
4. nearest `_shell.md` walking up
5. host `environment:` from `_hosts.yaml`
6. type fallback (`KIND_FALLBACK_ENV`): `kind:` `hunt`→hunt, `blot`→stacks, `dev`→developer, `event`→event, `kven`→people, `tag`→tags, `code`→codes; else the blotter shelf's own coat

`environment: name` loads `mats/styles/{name}.css` (`/styles/{name}.css`). Drop a css file there and the name works. Lore cards read the coat's `:root` for the strip: `--strip`, `--card-strip`, `--accent`, `--stamp`; a card's own `strip:` / `color:` wins.

Known gap: `ensure_events_index` still writes `environment: event` onto the events index page (see [[PLANS]]).

---

## Slots

Print a list or a hole where you put them. Every slot also answers `{{tool:name}}` (`{{tool:codelook}}`, `{{tool:doors:roam}}`).

| token | also | prints |
|---|---|---|
| `{{files}}` | | notes in **this folder** (not subfolders). Bookstore paints covers; `cover:` art wears as the jacket. On `_shell.md` it repeats on every note wearing the shell — put it on `index.md` for the hall only. |
| `{{files:date}}` | | same, newest first |
| `{{spines}}` | | same notes with a `spines` class (shelf spines) |
| `{{doors}}` | `{{worlds}}` | subfolders as door cards (name + note count). On the lobby, native hosts only. |
| `{{doors:cards}}` / `{{doors:chips}}` | `{{worlds:cards}}` / `{{worlds:chips}}` | doors as cards / as chips |
| `{{doors:roam}}` | `{{roam}}` | connected `roam.*` libraries |
| `{{dir}}` | `{{list}}` | notes **and** subfolders |
| `{{dirtree}}` | `{{dirtree:all\|folders\|files\|flat}}` | nested tree, 3 levels from this folder; the open path wears `on` |
| `{{tree}}` | `{{dirtree:shell}}` `{{dirtree:root}}` | tree rooted at the dress shell, not the open hall (sidebar that doesn't follow you) |
| `{{navbar}}` | `{{nav}}` | link strip from the shell root |
| `{{navbar:files}}` | `{{nav:files}}` `{{navfiles}}` | file strip from the shell root |
| `{{navbar:dirtree}}` | `{{nav:dirtree}}` | folders-only tree from the shell root |
| `{{prev}}` `{{next}}` | `{{flip}}` | sibling page links; `flip` is both in a `nav.flipper` |
| `{{paper}}` | `{{insertdata}}` | hole in a dress `_shell.md` |
| `{{subshell}}` | | hole in a nested `_shell.md`; sits in the next `{{paper}}` |
| `{{images}}` | `{{slides}}` | this folder's images as a slideshow (filename order, thumb rail included) |
| `{{faces}}` | `{{cards}}` | the **body** of each note in the open hall, as a card grid |
| `{{faces:created}}` | `{{cards:created}}` | same grid, TPS `created` newest first (falls back to mtime) |
| `{{face:crate.XXXX}}` | `{{card:crate.XXXX}}` | one note anywhere, by crate; prints its body. `crate.` prefix optional. |
| `{{link:crate.XXXX}}` | `{{crate:XXXX}}` | plain door to that crate (title as link). Optional `\|label`. Also takes a pocket path. |
| `{{cover}}` | `{{jacket}}` | this page's `cover:` / `jacket:` object; no picture → cloth with title |
| `{{shelf}}` | | lore cards whose edges touch this page's crate |
| `{{edges}}` | | crates this lore card touches, as doors (born-on first) |
| `{{headers}}` | | this page's YAML as a folded slip (opt-in; `crate:` stays off) |
| `{{uses}}` | `{{bags}}` | same-stem files and pages that `[[link]]` here. Appended at the bottom if omitted and there's something to show. |
| `{{recent}}` | `{{recent:N}}` | last 25 kept notes, newest first (cap 100) |
| `{{trayfaces}}` | | trays front: one wood box per tray (name, count, newest card) |
| `{{injector}}` … `{{/injector}}` | `{{injector:…}}` | on-page insert form. `{{hidden:frontmatter}}` / `{{hidden:lib}}` / `{{hidden:tps}}` … `{{/hidden}}`, fields `{{text:key}}` / `{{textarea:key}}` (optional `\|hint`), `{{time:now}}`, standing `{{log-type}}`. Minted note YAML stays thin (`crate`, `title`; no `environment`). |
| `{{editable}}` | | **(new 2026-10-14, needs Dani review)** prints nothing; makes the page body click-to-edit (click or **write**, Ctrl+Enter keeps, Esc lets go). Works on a folder's `index.md` paper. The editor holds the raw body (front matter, the `# heading` and the token line stay out of it and are kept as-is on save). Saves go to `POST /api/page/body` `{h, p, v, body}`: only `.md` inside `~hosts` whose file currently has the token (codebay boxes too), and a stale `v` (file changed since load) is refused gently. Never stamps front matter. Look via `.cb-desk*` / `--codebay-*` in dress.css. |
| `{{editable}}` . `{{/editable}}` | | **(new 2026-10-15, needs Dani review)** paired form, on **any** `~hosts` page (rosedoc `file.md` too). Put each marker on its own line around a block; markers print nothing. Every block gets its own small **edit** button (top right, shows on hover); the editor holds only that block's raw markdown, and **keep** rewrites only those lines (blocks matched by order). Many blocks per page. Saves go to `POST /api/page/block` `{h, p, v, i, body}`; if the file changed since load (`v`) or the block is gone, nothing is written. No nesting. A lone `{{editable}}` with no close keeps the old whole-body desk on `index.md`; a page with paired blocks uses blocks only. |

No slot at all (none of files / spines / doors / dir / dirtree / tree / images / faces / recent)? The reader appends doors at the vault root or a `{{dir}}` listing elsewhere.

`{{thumbs}}` is reserved in `SLOT_NAMES` but has no handler (the thumb rail lives inside `{{images}}`).

---

## Look / search tools

Search forms and look blocks for the lookup and bank hosts. Each pair is form + results.

| search | look | for |
|---|---|---|
| `{{tagsearch}}` | `{{taglook}}` | tag pages (CU words) on `oix.lookup.tags` |
| `{{metasearch}}` | `{{metalook}}` | catalog fields on `oix.lookup.meta` |
| `{{cratesearch}}` | `{{cratelook}}` | the crate report on `oix.lookup.crate` |
| `{{codesearch}}` | `{{codelook}}` | box cites on `oix.lookup.codebay`: "cited as", rolling up every deeper cite (loads via `/api/codelook`). The search box mints on submit |
| `{{huntsearch}}` | `{{huntlook}}` | AB case blotter (`?hunt=`) on `oix.detective` |
| `{{blotsearch}}` | `{{blotlook}}` | IO blotter (`?blot=`) on `oix.librarian` |
| `{{devsearch}}` | `{{devlook}}` | DX blotter (`?grep=`) on `oix.developer` |
| `{{eventsearch}}` = `{{erasearch}}` | `{{eventlook}}` = `{{eralook}}` | events (`?event=`) on `oix.code.event` (that host is retired in OIX; `^EV-` cites go to the codebay EV bank) |
| `{{peoplesearch}}` = `{{kvensearch}}` | `{{peoplelook}}` = `{{kvenlook}}` | people (`?people=`) on `oix.lookup.vens`, now a window onto the codebay EN bank |
| `{{loresearch}}` = `{{cardsearch}}` | `{{lorelook}}` = `{{cardlook}}` | lore cards (`?lore=`) |
| | `{{compost}}` | lead section of a box. Glass banks: headlines, cuts and tags from Glass Compost (needs yard.db / bench.db). Hand banks: the child boxes (title + first line), never compost |
| | `{{codebanks}}` | the bank registry (`_banks.yaml`) plus bank folders on disk, with box counts (codebay index) |
| | `{{codebank}}` | every box in one bank, nested; the bank comes from `bank:` in front matter (vens index: `bank: EN`) |

---

## This page (YAML fills)

`{{the-key}}` prints that YAML field of the file you are in. Missing → nothing. `[[links]]` in a field stay links. Slots win over fields of the same name.

- `{key}_href: /path` → `{{key}}` is a door. `{key}_href: https://…` → an outlink.
- `{key}_rom: recipe` → `{{key}}` is a ROM launch. `_rom` wins over `_href`.
- Window bar: nearest `_shell.md` `title:`, then this page's `title:`.

| key | does |
|---|---|
| `title:` | list label, `{{title}}`, window bar |
| `author:` | `{{author}}` |
| `color:` | accent, bookstore cloth, lore strip. `red green purple blue amber yellow orange` or `#hex` |
| `strip:` | lore card stripe only; wins over `color:` |
| `cover:` / `jacket:` | jacket picture (`mats/imgs/`, then this host) |
| `icon:` `favicon:` `avatar:` `faveicon:` | host face on door cards and the tab |
| `kind:` | page type (`bay`, `lorecard`, `hunt`, `blot`, `tag`, `code`, …); drives type fallback coats and some slots |
| `shell:` | `none` / `off` / `no` / `false` / `0` — don't wear a parent shell |
| `codeword:` | soft gate on a `_shell.md` (aliases `password:` `lock:` `code:`). Session cookie; `?cw=clear` drops it. Not crypto. |
| `tags:` / `tag:` | tags, plus `#hash` in the body |
| `mark:` / `marks:` | rubber stamps from `~hosts/_marks.yaml` |
| `crate:` | stable id, `crate.` + 16 hex. Minted on first open; never overwritten. `_shell.md` and `index.md` each get one. |
| `threads-*` | CU chain lines; suffix is who observed (`threads-charlie`, `threads-mouse`). Not painted. |
| `environment:` | **shell / readme only** — see Environment |

CU thread grammar: `a*rel>b`, `a*rel>b,c` (fan), `a*rel>b&other>d` (same subject), `;` new chain, bare word = tag. Rel names are free strings.

---

## Crumbs and home

| token | also | prints |
|---|---|---|
| `{{crumb}}` | `{{bread}}` | full trail `home / folder / note` |
| `{{shellcrumb}}` | | trail from the nearest paper shell |
| `{{crumbback}}` | | one step up |
| `{{home}}` | `{{root}}` | door to the nearest `_shell.md` walking up (else host root) |

---

## Sigils (clay, not tokens)

| write | does |
|---|---|
| `[[Note]]` / `[[Note\|label]]` | wiki: a file of that name, or a room (folder name, or its `index.md` / `_shell.md` title). Stays inside this host. Searches `/?h={host}&q=`. |
| `#tag` | chip → the tag page `oix.lookup.tags/{word}` |
| `^crate.XXXX` | cite chip → crate lookup |
| `^BANK-name.name-name` | **box cite** on `oix.lookup.codebay`. Bank = letters before the first dash (case-insensitive, stored upper); after it **every dot and every dash nests one box deeper**, words / numbers / `_` allowed, name case kept. `^EN-MIS.ELD` → `EN/MIS/ELD/`, `^MAL-2-3` → `MAL/2/3/`, `^MAL-2.cats` → `MAL/2/cats/`. One level with several words: underscores (`^EN-new_thing`); `^EN-new-thing` nests as `new/thing`. Ends on a letter, digit, `_` or `*`, so trailing punctuation stays prose. Every level is a box with its own writable `index.md`. Box missing → dotted `is-missing` link; only its click (`&touch=`) mints the chain. Viewing never mints. |
| `^OT-008.T01.B002.L03` | **glass bank** (OT, NT, ONT; `source: glass`) keeps the chip shorthand: group-log, trunk, branch, leaf (T/B/L), wild trunk `*` / `T*`; L-leaf is a `.md` file. Same paths as the old `code.glass`. |
| `^EN-…` `^EV-…` `^MAL-…` `^MIS-777` | banks like any other: EN = entity, EV = event / environment (hand banks). Bare codes such as `^MIS-777` land in bank `MIS` (`MIS/777/`). Banks not in `_banks.yaml` are hand banks. `oix.lookup.vens` is now a window onto the EN bank; old `lookup.vens/<x>.md` (not on disk) and `code.people/<x>.md` 302 to `EN/<x nested>`. |
| `$word` | dictionary link → `oix.dictionary/{word}` (old `oix.see.dictionary/…` still resolves). `$` must start a word and be followed by a letter (`$25`, paths, `$x$` stay plain; not in code). Missing word → dotted `is-missing` link that mints a blank page on click (`&touch=`). |
| `{{def:word}}` / `{{def:word\|shown}}` | same dictionary link, explicit |
| `[label](url)` | **now parsed.** `http(s)` leaves the pocket; a pocket path or `oix.host/path` walks like `{{link:}}`; a bare 16-hex is a crate door. `javascript:` / `mailto:` refused. |
| `- [x] line` | marked bullet (see Bullets) |

---

## Dress, out, ROM, images

| token | does |
|---|---|
| `{{.class}}` `{{#id}}` `{{.class#id}}` | lead: class / id on the paragraph or heading it starts |
| `{{span:name}}…{{/span}}` | inline span (or rest of line; close optional) |
| `{{div:name}}` / `{{block:name}}` … `{{/div}}` | block, nestable; also same-line `{{div:.x}}text{{/div}}` |
| `{{outlink:https://…\|label}}` | `{{out:…}}` — opens the OS browser. http/https only. |
| `{{rom:recipe-id\|label}}` | opens another Deck Host window via `launches.json` |
| `{{img:file.gif\|alt}}` | also `![[file.gif\|alt]]`, `![alt](file.gif)`. `mats/imgs/`, then this host. |

Bullets: `[.]`/`[ ]` task, `[x]` done, `[>]` migrated, `[<]` scheduled, `[o]` event, `[-]` note, `[*]` look, `[/]` doing, `[!]` bang, `[?]` ask. Click task/done to cycle (writes the clay). Coats dress `ul.bullets > li[data-mark]`.

---

## Meta chips

| token | prints |
|---|---|
| `{{meta}}` / `{{chips}}` | this page's IO catalog as chips |
| `{{meta:X}}` / `{{chips:X}}` | X = `all`, `librarian`/`lib`, `detective`/`det`/`agent`, `tps`, `developer`/`dev` |
| `{{lib:label}}` | one filed value, plain text (also `det: agt: tps: dev:` and long names). Missing → blank; multi → comma-joined. |
| `{{chip:lib:label}}` | one labeled chip, same atom as `{{meta}}` (same mouth names) |

Markup: `.chips` > `.chip` > `.chip-label` / `.chip-sep` / `.chip-value`. Quiet by default (transparent, `currentColor`, `:where()`), so a coat can override. Dress vars in `dress.css`: `--meta-font --meta-size --meta-gap --meta-pad --meta-margin --meta-bg --meta-chip-bg --meta-chip-pad --meta-edge --meta-radius --meta-rule --meta-sep --meta-label --meta-value --meta-tuck`. `tags.css` / `corkboard-tags.css` keep their own older chip look.

---

## Lookups

All lookups are built-in host pages (shell only on disk). `&bay=1` returns the sheet fragment.

| door | lands on | notes |
|---|---|---|
| `/?k=crate.XXXX` | `/?h=lookup.crate&c=…` | the crate report: headers, IO / AB / TPS, lore tiles, CU pins and hashes, blotter notes |
| `/?c=word` or `/?t=word` | `/?h=lookup.tags&p=word.md` | tag page (minted if missing). A crate id goes to the crate lookup. |
| `/?m=lib&f=label&v=value` | `/?h=lookup.meta&f=&v=` | field / motif ledger for IO, AB, DX. `bin=` picks binning. |
| `/?m=tps&f=…` | TPS report sheet | narrows by slices; click a column head to sort |
| `/?card=crate.XXXX` | lore card pop | face and back |
| `/?q=` / `/?h=host&q=` | wiki / search in a host | `/api/search?q=` is the read-only pocket search |

**Crate lookup extras** (`{{cratelook}}`):
- Pinned threads have bins: **by relation** (one row per `from · rel` with target chips), **by word** (a card per from-word), **list**. Toggle remembered in `localStorage` `oix.crateBins` (`rel` / `word` / `list`); no JS = by relation. Vars `--crate-*`.
- Blotter note links show a **peek** card on hover / focus (~200 ms; Escape or leave closes): title, cabinet, short fields (`mindset`, `from`), ~600 chars of clean body. Built server-side into a hidden `<template>`, no fetch. Vars `--peek-*`.

**Tags view**: tag pages and the tags index have a **plain · emporium** toggle. Emporium (default) is Charlie's Tag Emporium shell + `corkboard-tags` coat. Plain is server-rendered: counts, pages using the word, threads in bins, related tags, cabinet notes with peek, the word page's own text; the index is an A–Z list with counts. `?view=plain` / `?view=emporium` sets it and the cookie `oix_tags_view` (1 year) remembers; the script also keeps `localStorage` `oix.tagsView` and, with no `?view=`, reloads to the stored view. Vars `--tags-*`.

**Codebay view**: `oix.lookup.codebay` has a **plain · bureau** toggle, built the same way. Bureau (default) is the code bank shell + `codes` coat; its toggle docks inside the host page. Plain is server-rendered with the same quiet lookup styling: the box text, boxes inside, the bank tree, "cited as", and a start link on empty boxes. `?view=plain|bureau` picks and remembers (cookie `oix_codebay_view`, localStorage `oix.codebayView`). Glass banks with no compost DBs (OIX has none) show their boxes inside instead of compost.

---

## Terminals (cabinets)

Drawers, not tokens. Gem **Cabinets** menu, or the hotkey. Each docks as a rail in the desk, or pops out (440×760). Data mirrors the host path under its `~folder`.

| hotkey | terminal | shelf | does |
|---|---|---|---|
| **Ctrl+Shift+M** | MIRA | `~readme/` | room letter + page editor (headers / markdown, paper / shell faces), New, help door |
| **Ctrl+Shift+L** | IO (librarian) | `~librarian/` | Add Meta Data (`time bool input textbox`), Add / Attach / Edit Lore, pop |
| **Ctrl+Shift+A** | AB (detective) | `~detective/` | same shelf actions, its own labels; red |
| **Ctrl+Shift+C** | CU (charlie) | `~charlie/` | `from * rel > to` threads and pins; lookups go to the tag page |
| **Ctrl+Shift+D** | DX (developer) | `~developer/` | same catalog shelf for dev notes *(details unverified)* |
| **Ctrl+Shift+T** | TPS | `~tps/` | named dates (`created`, `referenced`, any title), Pin event (`EV-00n`; `oix.code.event` is retired, `^EV-` cites go to the codebay EV bank) (unverified: TPS pin flow not re-tested) |
| **Ctrl+Shift+Q** | QUEST CARDS | `/api/cards` | flips the MIRA chip to DECK and back |
| **Ctrl+Shift+O** | all | | opens every terminal as a window |

Same hotkey inside a popped terminal closes it. In MIRA: **Ctrl+S**, **Ctrl+K** or **Ctrl+Enter** Keep; **Ctrl+E** edit the room letter; **Tab** / **Shift+Tab** indent two spaces. Desk: **Ctrl+T** new tab, **Ctrl+W** close tab, **F5** / **Ctrl+R** refresh, **Ctrl+F5** / **Shift+F5** / **Ctrl+Shift+R** hard refresh.

The header comment of `librarian.js` still says `Ctrl+Shift+B bios · Ctrl+Shift+L librarian`; the live config is M for MIRA and L for IO.

Lore cards: one `.md` per card in `oix.trays/{mouth}/` (`~hosts/trays/…`, old `go.inbox/{mouth}/` still finds them), named `{Title}-LORE_{n}.md`, `house:` the mouth, own crate, `kind: lorecard` (not `environment:`). Back holds `crate source_crate edges from house tps`. A lore card is still a crate on the backside: do not mint `card.` ids. The face is a card; the nail stays a crate.

TPS: **created** and **referenced** are the clocks that count. Do not stamp bulk `imported on` or last-write from a file transfer; those pile every page on one day and wreck the report.

---

## Files

| where | what |
|---|---|
| `prod/www_sys/server.py` | the reader. Port `GO_PORT` (default **43230**), host `GO_HOST` |
| `prod/run-go.bat` / `run-go-browser.bat` | Deck Host / browser-only start |
| `prod/www_sys/oix-www.css` | outer shell (`www.css` is the older chrome kept for revert) |
| `prod/www_sys/mira.css` | MIRA, loaded last by `librarian.css` |
| `prod/www_sys/librarian.css` | terminal loader: `term-shared.css` + `term-io/ab/cu/dx/tps.css` + `mira.css` |
| `prod/www_sys/dress.css` | meta chips, crate bins, peek cards, tags toggle / plain view |
| `prod/www_sys/tagbay.css` | lookup / report sheets |
| `prod/www_sys/index.css` | old `.world` door cards on folder halls and shelled notes |
| `prod/www_sys/librarian.js` / `www.js` | terminals + MIRA / desk, bar, tabs |
| `mats/styles/*.css` | coats; `fonts.css` + `fonts/` is the type catalog (`--font-*`) |
| `mats/imgs/` | shared pictures |
| `~hosts/` | hosts, `start.md`, `_hosts.yaml`, `_marks.yaml` |
| `~readme/` `~librarian/` `~detective/` `~charlie/` `~developer/` `~tps/` | MIRA letters and terminal shelves |
| `~help/` | user-facing manual (empty on disk 2026-10-10) |
| `prod/last.json` `been.json` `jumps.json` | last desk page, visited, jump history |

The crate is the page. Not a sixth mouth; the crate is the box the terminals already share.
