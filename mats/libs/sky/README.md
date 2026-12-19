# Sky (shared)

One Sky module for every host (SKYSHARED, 13 Nov 2026). `mypi.yaml` `root:` points at the drawer, and this folder is `<root>\libs\sky`.

| file | what |
|---|---|
| `sky.py` | The Sky painter: boxes, actions, shells, coats and `render()`. mira.ide's `preview.py` stands in for it. DEVOPS's `components\sky_wire.py` subclasses `Ctx`. |
| `sky_legacy.py` | The `{{token}}` <-> Sky map. `to_sky()` converts page text. `legacy_token()` gives DEVOPS its own token for a Sky action. |
| `sky_convert.py` | A converter you run from the command line. It is a dry run unless you pass `--write`. |
| `sky-read.css` | The reading defaults (CRUMBS): mira's preview look in one sheet. mira.ide links it in the preview (`render(..., read_href=)`), be.imported links it on every page it serves. All `:where()`, so a site's `style.viz` always wins. be.imported keeps a byte-identical copy. |
| `tests\test_sky.py` | `python -m unittest discover -s tests`, run from this folder. |

## How hosts plug in
Subclass `sky.Ctx` and override these:
- `host_act(verb, target, parts, say, raw)`: return html, or `None` to use the built-in.
- `host_line(...)`: an action alone on its line that the host keeps as a raw block.
- `tag_html`, `dict_html`, `crate_cite_html`, `cb_cite_html`: the `#tag`, `$word` and `^cite` sigils.
- `sky_pages`, `sky_folders`, `sky_title` and the rest: used by `<list:>` and `<nav:>`.

`render(..., site_href=fn)` (opt-in, VIZCSS): links be.imported's site sheets (`site_sheets()`: `style.viz`, else `style.css`, bin root down to the page's folder) last, at the hrefs `fn` gives. Leave it out and render is unchanged.

The defaults are mira.ide's preview, where host-only things show as dashed chips. `sky.LIVE_LISTS = True` turns on be.imported's live lists. It stays off here. be.imported keeps a byte-identical copy of `sky.py` and `sky-read.css` in its `app` folder (its Fly build can't see this drawer) and sets it on; its `sky_sync_test.py` fails when the copies drift.

## Crumbs (CRUMBS 13 Nov 2026)
- `<insert: crumbs>`: the trail from the top to this page, `home / folder / This page`. Each step is a plain `<link:>` (the same targets `<list:>` uses), the page itself is plain text. `<insert: crumbs " > ">` swaps the separator.
- `<insert: crumbs: back>`: one link one step up (`← folder`; on a folder's home page, back to the top's home; nothing on the top's home). `<insert: crumbs: back "Back">` names it.
- Works in a page or in a `_shell.sky` (it always follows the page being shown). Classes to dress: `.sky-crumbs`, `.sky-crumb`, `.sky-crumb-here`, `.sky-crumb-sep`, `.sky-crumbs-back`, `.sky-crumbs-end`.
- DEVOPS keeps its own: `legacy_token` turns them into `{{crumb}}` / `{{crumbback}}`, and the converter turns `{{crumb}}` / `{{bread}}` / `{{crumbback}}` into them.

## Converter
```
python sky_convert.py "C:\Users\you\pocket-internet-surface\~hosts\bible"            (a dry-run diff of every page)
python sky_convert.py "C:\Users\you\pocket-internet-surface\~hosts" --summary         (one line per page)
python sky_convert.py "C:\...\some-page.md" --write                         (writes some-page.sky beside it, never overwrites)
```
- `--write` takes exactly one `.md` file. It never touches the `.md`.
- The `.sky` wins DEVOPS's lookup, so deleting it undoes the conversion.
- Library folders named with the exclude option are skipped.
