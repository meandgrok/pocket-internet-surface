![POCKET INTERNET](header.png)

# POCKET INTERNET · Pocket Internet Surface

**Early-stage production — runs.**

Pocket Internet is your whole local data system as a pocket internet. It is the historic little surface the ROM network grew out of, once called pocket-pi and pocket-go. Every folder of markdown notes becomes a tiny website with its own pocket address, and you browse between them with an old-style browser bar: type an address, press **GO!**.

This release wears the classic `www` chrome again: the gray matte frame, blue title bar, address bar, jump bar, working tabs, and status line from the pocket-go / pocket-pi days.

Built by Dani and Grok · ALICE_BOX ([alicebox.io](https://alicebox.io), [dani@alicebox.io](mailto:dani@alicebox.io)), shared as part of [me & grok](https://github.com/meandgrok).

![Pocket Internet lobby in the classic www chrome](screenshot.png)

## What it does

- **Pocket address bar.** The bar shows pocket paths like `oix.demo/garden`. Underneath, pages are plain queries (`/?h=demo&p=garden`). `oix`, `go`, or `start` goes home.
- **`~hosts/` folders.** Each folder in `~hosts/` is a host as soon as it exists. Drop in markdown notes and they become pages. `~hosts/start.md` is the lobby, and `~hosts/_hosts.yaml` can give hosts titles, pins, and jump words.
- **`{{token}}` templating.** Tokens such as `{{doors}}`, `{{files}}`, `{{crumb}}`, and `{{link:...}}` print listings, door cards, trails, and links. Every token is listed in [`KEYS.md`](KEYS.md).
- **`{{editable}}` blocks.** Wrap part of a page in `{{editable}}` / `{{/editable}}` on their own lines, and that block gets its own **edit** button. Edit it right in the browser and **keep** rewrites only those lines.
- **Page coats.** `environment: name` in a shell or the lobby loads `mats/styles/name.css`, so each host can wear its own look. The lobby wears the classic `pocketgo-home` coat.
- **Classic `www` chrome.** `prod/www_sys/www.css` is the original pocket-go / pocket-pi chrome, restored as the default. The later OIX desk chrome is still included as `prod/www_sys/oix-www.css` if you want to switch back.
- **Sky pages.** The shared Sky parser ships in `mats/libs/sky/`, so `.sky` pages work too.

A small demo neighborhood lives at `oix.demo`, with a library note and a garden note that has an editable block.

## Requirements

- Python 3.9 or newer. The server uses only the standard library.
- Any browser. On Windows, the optional Deck Host window from [ROM DECK](https://github.com/meandgrok/rom-deck-surface) can hold it instead.

## Quick start

Browser only, on Windows: double-click `prod/run-go-browser.bat`.

Anywhere:

```
cd prod/www_sys
python server.py
```

Then open http://127.0.0.1:43230/.

Set `GO_PORT` to use another port (default `43230`).

Deck Host window, on Windows: double-click `prod/run-go.bat`. It finds the Deck Host from `POCKET_INTERNET_DECK_HOST`, from ROM DECK's `roms/` folder, or from a sibling `rom-deck-surface` folder. Without a Deck Host it says so and suggests the browser launcher.

The pocket runs standalone from its own folder. Page coats and the Sky parser are read from `mats/`, so no shared `.mypi` folder is needed.

## Files

| Path | Role |
| --- | --- |
| `prod/run-go-browser.bat` | Windows launcher, browser only |
| `prod/run-go.bat` | Windows launcher, Deck Host window |
| `prod/run-in-deck-host.py` | Finds the Deck Host and opens the pocket in it |
| `prod/rom.manifest` | Pocket ROM manifest |
| `prod/www_sys/server.py` | The pocket server (port 43230) |
| `prod/www_sys/components/` | Server code |
| `prod/www_sys/www.css` | Classic www chrome (default) |
| `prod/www_sys/oix-www.css` | Later OIX desk chrome (kept for switching back) |
| `prod/www_sys/mypi.yaml` | Points the shared drawers at `mats/` |
| `mats/styles/` | Page coats and pixel fonts |
| `mats/libs/sky/` | Shared Sky parser |
| `mats/imgs/` | Pictures for `{{img:...}}` |
| `~hosts/` | Your hosts; `start.md` is the lobby, `demo/` is the sample neighborhood |
| `KEYS.md` | Every token, address, and key |
