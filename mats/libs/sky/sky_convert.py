"""Sky converter: .md pages with {{tokens}} -> .sky (SKYSHARED 20261113). DRY RUN unless --write.

  python sky_convert.py <file-or-folder> [...]           dry run: a unified diff per page + notes, writes nothing
  python sky_convert.py <folder> --summary                one line per page: tokens left for hand work, nothing written
  python sky_convert.py <one\\page.md> --write            writes the .sky twin beside it (never overwrites, never
                                                         touches the .md). A rosedoc's file.md gets file.sky in the
                                                         same package. The .sky wins the lookup, so deleting it undoes.

Names: x.md -> x.sky, _shell.md -> _shell.sky, index.md -> index.sky, README.md -> README.sky, X.rosedoc\\file.md
-> X.rosedoc\\file.sky. Folders under an excluded library (a library folder named with --exclude)
are skipped. Line endings are kept, no BOM is written, and nothing is written at all without --write.
"""
from __future__ import annotations

import argparse
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sky_legacy as legacy  # noqa: E402

EXCLUDE = ("Old Library",)
SKIP_DIRS = {"_bak", ".obsidian", ".git", "prod", "node_modules", "__pycache__"}


def sky_twin(md: Path) -> Path:
    return md.with_suffix(".sky")


def excluded(p: Path, extra: list[str]) -> bool:
    s = str(p).replace("/", "\\").lower()
    return any(x.replace("/", "\\").lower() in s for x in (*EXCLUDE, *extra))


def pages(paths: list[str], extra: list[str]):
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix.lower() == ".md":
            if not excluded(p, extra):
                yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*.md")):
                if any(part in SKIP_DIRS for part in f.relative_to(p).parts[:-1]) or excluded(f, extra):
                    continue
                yield f


def read(p: Path) -> str:
    b = p.read_bytes()
    if b.startswith(b"\xef\xbb\xbf"):
        b = b[3:]
    return b.decode("utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--summary", action="store_true", help="one line per page, no diffs")
    ap.add_argument("--all", action="store_true", help="also list pages with nothing to convert")
    ap.add_argument("--exclude", action="append", default=[], help="skip paths containing this text")
    ap.add_argument("--write", action="store_true", help="write the .sky twin of ONE named .md file")
    a = ap.parse_args(argv)
    todo = list(pages(a.paths, a.exclude))
    if a.write:
        if len(a.paths) != 1 or not Path(a.paths[0]).is_file() or len(todo) != 1:
            print("--write takes exactly one .md file (not a folder, not an excluded library)", file=sys.stderr)
            return 2
    changed = 0
    for p in todo:
        old = read(p)
        new, notes = legacy.to_sky(old)
        if new == old and not a.all:
            continue
        changed += 1
        target = sky_twin(p)
        if a.summary:
            manual = sum(1 for n in notes if n.startswith("manual:"))
            print(f"{p}  ->  {target.name}  ({'same text' if new == old else 'converts'}; {manual} manual)")
            continue
        print(f"=== {p}  ->  {target}")
        sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                   fromfile=str(p), tofile=str(target)))
        if not new.endswith(("\n", "\r\n")) and new != old:
            print()
        for n in notes:
            print("  note: " + n)
        if a.write:
            if target.exists():
                print(f"  not written: {target} already exists", file=sys.stderr)
                return 1
            with open(target, "xb") as fh:  # never overwrites
                fh.write(new.encode("utf-8"))
            print(f"  wrote {target} (the .md is untouched; delete the .sky to undo)")
    print(f"-- {changed} page(s) {'shown' if not a.write else 'converted'} of {len(todo)} scanned."
          + ("" if a.write else " Dry run: nothing was written."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
