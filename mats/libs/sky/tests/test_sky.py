"""Shared Sky module tests (SKYSHARED 20261113). Run: python -m unittest discover -s tests (from libs\\sky)."""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import sky_legacy as legacy  # noqa: E402
import sky  # noqa: E402
import sky_convert  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skytest-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class Hooks(Base):
    def test_defaults_are_mira_preview(self):
        c = sky.Ctx(self.tmp, 0)
        out = c.md_lite("<wrapper wide #top>\n# Hi <field: title>\n</>\n#tag $word ^ABC-12", sky=True)
        self.assertIn('<div class="wrapper wide" id="top">', out)
        self.assertIn("{{title}}", out)
        self.assertIn('class="tag"', out)
        self.assertIn("mide-pv-slot", out)  # $word and ^cite are host-only in mira

    def test_live_lists_off_by_default(self):
        c = sky.Ctx(self.tmp, 0)
        self.assertIn("mide-pv-slot", c.md_lite("<list: neighborhoods>", sky=True))
        self.assertNotIn("sky-live", c.md_lite("<list: neighborhoods>", sky=True))
        try:
            sky.LIVE_LISTS = True
            self.assertIn('data-live="neighborhoods"', sky.Ctx(self.tmp, 0).md_lite("<list: neighborhoods>", sky=True))
        finally:
            sky.LIVE_LISTS = False

    def test_host_hooks(self):
        class Host(sky.Ctx):
            def host_act(self, verb, target, parts, say, raw):
                return "{{" + target.replace(": ", ":") + "}}" if verb == "insert" and parts[0] == "doors" else None

            def host_line(self, verb, target, parts, say, raw):
                return "{{doors}}" if verb == "insert" and parts == ["doors"] else None

            def tag_html(self, m):
                return "TAG(" + m.group(1) + ")"

        c = Host(self.tmp, 0)
        self.assertEqual(c.md_lite("<insert: doors>", sky=True), "{{doors}}")  # block: raw, no <p>
        self.assertIn("<p>see {{doors:cards}}</p>", c.md_lite("see <insert: doors: cards>", sky=True))
        self.assertIn("TAG(x)", c.md_lite("a #x", sky=True))

    def test_md_pages_unchanged_by_hooks(self):
        c = sky.Ctx(self.tmp, 0)
        src = "# T\n{{div:box}}\nhi #t [[a|b]] {{outlink:https://x.y|y}}\n{{/div}}"
        self.assertIn('<div class="box">', c.md_lite(src))
        self.assertIn('href="https://x.y"', c.md_lite(src))


class Convert(Base):
    CASES = {
        "# {{title}}": "# <field: title>",
        "by {{lib:creator}}": "by <field: lib: creator>",
        "{{div:wrapper}}": "<wrapper>",
        "{{div:header}}": "<div header>",
        "{{div:.a.b#top}}": "<a b #top>",
        "{{div:box}}\n{{/div}}\n{{/div}}": "<box>\n</>\n",
        "{{span:hot}}red{{/span}} words": "<span hot>red</> words",
        "{{.lede#intro}} Hello": "<dress: lede #intro> Hello",
        "{{paper}}": "<insert: paper>",
        "{{subshell}}": "<insert: subshell>",
        "{{files}}": "<insert: files>",
        "{{doors:cards}}": "<insert: doors: cards>",
        "{{chip:lib:hebrew}}": "<insert: chip: lib: hebrew>",
        "{{tagsearch}}": "<tool: tagsearch>",
        "{{outlink:https://a.b/c|the \"site\"}}": '<outlink: https://a.b/c "the \\"site\\"">',
        "[[page|Label]]": '<link: page "Label">',
        "[t](https://x.y)": '<outlink: https://x.y "t">',
        "[t](other.md)": '<link: other.md "t">',
        "![[cat.png|a cat]]": '<img: cat.png "a cat">',
        "{{face:0123456789abcdef}}": "<crate: 0123456789abcdef: face>",
        "a <b>bold</b> c": "a \\<b>bold</b> c",
        "code `{{title}}` stays": "code `{{title}}` stays",
        "{{editable}}": "<editable>",
        "{{/editable}}": "</>",
        "{{div:.mark-sub}}THE CODEBAY{{/div}}": "<mark-sub>THE CODEBAY</>",
        "by {{lib:author credit}}": "by <field: lib: author credit>",
        "is [`start.md`](./start.md).": 'is <link: ./start.md "`start.md`">.',
        "{{span:.here}}up {{crumbback}}": "<span here>up <insert: crumbs: back></>",
        "{{crumb}} and {{bread}}": "<insert: crumbs> and <insert: crumbs>",
        "{{span:.a}}\nx\n{{/span}}\n{{/span}}": "<span a>\nx\n</>\n",
    }

    def test_cases(self):
        for md, want in self.CASES.items():
            got, _ = legacy.to_sky(md)
            self.assertEqual(got, want, md)

    def test_front_matter_fences_and_eol_kept(self):
        md = "---\r\ntitle: {{x}}\r\n---\r\n```\r\n{{title}}\r\n```\r\n{{title}}\r\n"
        got, _ = legacy.to_sky(md)
        self.assertEqual(got, "---\r\ntitle: {{x}}\r\n---\r\n```\r\n{{title}}\r\n```\r\n<field: title>\r\n")

    def test_manual_left_as_typed(self):
        got, notes = legacy.to_sky("{{injector}}")
        self.assertEqual(got, "{{injector}}")
        self.assertTrue(any(n.startswith("manual:") for n in notes))

    def test_round_trip_to_legacy(self):
        for tok in ("{{title}}", "{{lib:creator}}", "{{doors:cards}}", "{{files}}", "{{tagsearch}}", "{{recent:5}}",
                    "{{chip:lib:hebrew}}", "{{crumbback}}", "{{crumb}}", "{{meta:det}}", "{{face:0123456789abcdef}}"):
            s, _ = legacy.to_sky(tok)
            t = sky.sky_token(s, 0)
            self.assertEqual(t[0], "act", s)
            v, target, parts, say = sky.sky_act(t[2])
            self.assertEqual(legacy.legacy_token(v, target, parts, say), tok, s)

    def test_cli_dry_run_writes_nothing(self):
        p = self.tmp / "a.md"
        p.write_bytes(b"# {{title}}\r\n")
        before = sorted(x.name for x in self.tmp.iterdir())
        self.assertEqual(sky_convert.main([str(self.tmp)]), 0)
        self.assertEqual(sorted(x.name for x in self.tmp.iterdir()), before)
        self.assertEqual(p.read_bytes(), b"# {{title}}\r\n")

    def test_cli_write_one_file_never_overwrites(self):
        p = self.tmp / "a.md"
        p.write_bytes(b"# {{title}}\n")
        self.assertEqual(sky_convert.main([str(p), "--write"]), 0)
        self.assertEqual((self.tmp / "a.sky").read_bytes(), b"# <field: title>\n")
        self.assertEqual(p.read_bytes(), b"# {{title}}\n")
        self.assertEqual(sky_convert.main([str(p), "--write"]), 1)
        self.assertEqual(sky_convert.main([str(self.tmp), "--write"]), 2)

    def test_excluded_libraries(self):
        d = self.tmp / "Old Library"
        d.mkdir()
        (d / "x.md").write_text("{{title}}")
        self.assertEqual(list(sky_convert.pages([str(self.tmp)], [])), [])


class SiteSheets(Base):
    """VIZCSS: be.imported's style.viz rule, opt-in for a host (mira.ide). Off = render as before."""

    def site(self):
        (self.tmp / "fic").mkdir()
        (self.tmp / "_shell.sky").write_text("<header site>\n# Site\n</>\n<main page>\n<insert: paper>\n</>\n", encoding="utf-8")
        (self.tmp / "style.viz").write_text(":root { --ink: red; }\n", encoding="utf-8")
        (self.tmp / "fic" / "style.css").write_text("p { color: blue; }\n", encoding="utf-8")
        page = self.tmp / "fic" / "one.sky"
        page.write_text("# One\n", encoding="utf-8")
        return page

    def test_site_sheets_outermost_first_viz_before_css(self):
        page = self.site()
        self.assertEqual(sky.site_sheets(self.tmp, page.parent), [self.tmp / "style.viz", self.tmp / "fic" / "style.css"])
        (self.tmp / "fic" / "style.viz").write_text("", encoding="utf-8")
        self.assertEqual(sky.site_sheets(self.tmp, page.parent)[-1], self.tmp / "fic" / "style.viz")

    def test_render_links_site_sheets_last_and_wears_shell(self):
        page = self.site()
        r = sky.render(self.tmp, 0, page, "", "# One\n", None, None,
                       site_href=lambda p: "/site/0/" + p.relative_to(self.tmp.resolve()).as_posix())
        self.assertEqual(r["links"][-2:], ["/site/0/style.viz", "/site/0/fic/style.css"])
        self.assertIn('<link rel="stylesheet" href="/site/0/fic/style.css">', r["html"])
        self.assertIn('<header class="site">', r["body"])  # _shell.sky worn from the bin root
        self.assertIn("One", r["body"])

    def test_render_without_site_href_is_unchanged(self):
        page = self.site()
        a = sky.render(self.tmp, 0, page, "", "# One\n", None, None)
        b = sky.render(self.tmp, 0, page, "", "# One\n", None, None, site_href=None)
        self.assertEqual(a, b)
        self.assertNotIn("style.viz", a["html"])


if __name__ == "__main__":
    unittest.main()


class Crumbs(Base):
    """CRUMBS 20261113: <insert: crumbs> / <insert: crumbs: back>, plain <link:> anchors from the folder path."""

    def site(self):
        (self.tmp / "my-fic").mkdir()
        (self.tmp / "home.sky").write_text("---\ntitle: Front\n---\n# Front\n", encoding="utf-8")
        (self.tmp / "my-fic" / "index.sky").write_text("---\ntitle: My Fic\n---\nhi\n", encoding="utf-8")
        (self.tmp / "my-fic" / "ch1.sky").write_text("---\ntitle: Chapter One\n---\nx\n", encoding="utf-8")

    def paint(self, rel, text):
        meta, body = sky.parse_fm(text)
        hdr = "\n".join(f"{k}: {v}" for k, v in meta.items())
        return sky.render(self.tmp, 0, self.tmp / rel, hdr, body, None, None)

    def test_full_trail_on_a_page_in_a_folder(self):
        self.site()
        r = self.paint("my-fic/ch1.sky", "---\ntitle: Chapter One\n---\n<insert: crumbs>\n")
        self.assertIn('<span class="sky-crumbs"><a class="wiki sky-crumb" href="#" title="/home.sky">home</a>'
                      '<span class="sky-crumb-sep"> / </span><a class="wiki sky-crumb" href="#" title="/my-fic">my-fic</a>'
                      '<span class="sky-crumb-sep"> / </span><span class="sky-crumb sky-crumb-here">Chapter One</span></span>', r["body"])
        self.assertEqual(r["unfilled"], [])

    def test_back_is_one_step_up(self):
        self.site()
        r = self.paint("my-fic/ch1.sky", "---\ntitle: Chapter One\n---\n<insert: crumbs: back>\n")
        self.assertIn('<a class="wiki sky-crumbs-back" href="#" title="/my-fic">\u2190 my-fic</a>', r["body"])
        r = self.paint("my-fic/index.sky", "---\ntitle: My Fic\n---\n<insert: crumbs: back \"Up\">\n")
        self.assertIn('<a class="wiki sky-crumbs-back" href="#" title="/home.sky">Up</a>', r["body"])
        r = self.paint("my-fic/ch1.sky", "---\ntitle: Chapter One\n---\n<insert crumbs back> <insert crumbs>\n")
        self.assertIn('title="/my-fic">\u2190 my-fic</a>', r["body"])
        self.assertIn('<span class="sky-crumbs">', r["body"])
        r = self.paint("home.sky", "---\ntitle: Front\n---\n<insert: crumbs: back>\n")
        self.assertIn('<span class="sky-crumbs-back sky-crumbs-end"></span>', r["body"])
        self.assertEqual(r["unfilled"], [])

    def test_landing_pages_and_top(self):
        self.site()
        r = self.paint("my-fic/index.sky", "---\ntitle: My Fic\n---\n<insert: crumbs>\n")
        self.assertIn('title="/home.sky">home</a><span class="sky-crumb-sep"> / </span>'
                      '<span class="sky-crumb sky-crumb-here">my-fic</span></span>', r["body"])  # the folder, named as <list: folders> names it
        r = self.paint("about.sky", "---\ntitle: About me\n---\n<insert: crumbs \" > \">\n")
        self.assertIn('<span class="sky-crumb-sep"> &gt; </span><span class="sky-crumb sky-crumb-here">About me</span>', r["body"])

    def test_in_a_shell_follows_the_page(self):
        self.site()
        (self.tmp / "_shell.sky").write_text("<nav>\n<insert: crumbs>\n</>\n<insert: paper>\n", encoding="utf-8")
        r = self.paint("my-fic/ch1.sky", "---\ntitle: Chapter One\n---\nx\n")
        self.assertIn('<span class="sky-crumb sky-crumb-here">Chapter One</span>', r["body"])

    def test_other_crumb_shapes_still_unfilled(self):
        self.site()
        r = self.paint("my-fic/ch1.sky", "---\ntitle: C\n---\n<insert: crumbs: shell> <insert: crumb>\n")
        self.assertEqual(r["unfilled"], ["<insert: crumbs: shell>", "<insert: crumb>"])

    def test_legacy_devops_keeps_its_own_crumbs(self):
        for s, tok in (("<insert: crumbs>", "{{crumb}}"), ("<insert: crumbs: back>", "{{crumbback}}")):
            v, target, parts, say = sky.sky_act(sky.sky_token(s, 0)[2])
            self.assertEqual(legacy.legacy_token(v, target, parts, say), tok)


class ReadSheet(Base):
    def test_sheet_ships_and_links_only_when_asked(self):
        self.assertTrue(sky.READ_SHEET.is_file())
        css = sky.READ_SHEET.read_text(encoding="utf-8")
        self.assertIn(":where(body) { font: 17px/1.45", css)
        for line in re.sub(r"/\*.*?\*/", "", css, flags=re.S).splitlines():  # every rule is zero-specificity, so a site's style.viz always wins
            if "{" in line and not line.lstrip().startswith(("/*", "@")):
                self.assertTrue(line.lstrip().startswith(":where("), line)
        (self.tmp / "a.sky").write_text("hi\n", encoding="utf-8")
        self.assertNotIn("/sky-read.css", sky.render(self.tmp, 0, self.tmp / "a.sky", "", "hi\n", None, None)["links"])
        links = sky.render(self.tmp, 0, self.tmp / "a.sky", "", "hi\n", None, None, read_href="/sky-read.css")["links"]
        self.assertEqual(links[:2], ["/base.css", "/sky-read.css"])


class QuirkFix(Base):
    """QUIRKFIX 20261114: <nav:> follows order:, images/ stays out of folder lists, "data missing" in preview only."""

    def page(self, rel: str, fm: str = "", body: str = "hi\n") -> Path:
        f = self.tmp / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(("---\n" + fm + "\n---\n" if fm else "") + body, encoding="utf-8")
        return f

    def nav(self, page: Path) -> tuple[str, str]:
        c = sky.Ctx(self.tmp, 0)
        c.page, c.folder = page, page.parent
        return c.sky_nav_html("prev", None), c.sky_nav_html("next", None)

    def test_nav_follows_order_then_name(self):
        a = self.page("d/a-crab.sky", "title: Crab\norder: 3")
        m = self.page("d/m-moth.sky", "title: Moth\norder: 1")
        z = self.page("d/z-heron.sky", "title: Heron\norder: 2")
        b = self.page("d/b-loose.sky", "title: Loose")       # no order: after the ordered ones, by name
        y = self.page("d/y-loose.sky", "title: Yonder")
        self.page("d/index.sky", "title: Home\norder: 0")    # landing pages never flip
        prev, nxt = self.nav(m)
        self.assertIn("sky-nav-end", prev)
        self.assertIn('title="/d/z-heron.sky"', nxt)
        self.assertIn('title="/d/m-moth.sky"', self.nav(z)[0])
        self.assertIn('title="/d/a-crab.sky"', self.nav(z)[1])
        self.assertIn('title="/d/b-loose.sky"', self.nav(a)[1])
        self.assertIn('title="/d/y-loose.sky"', self.nav(b)[1])
        self.assertIn("sky-nav-end", self.nav(y)[1])

    def test_nav_ties_and_no_order_fall_back_to_names(self):
        p1 = self.page("e/p1.sky", "order: 5")
        p2 = self.page("e/p2.sky", "order: 5")
        p10 = self.page("e/p10.sky", "order: 5")
        self.assertIn('title="/e/p2.sky"', self.nav(p1)[1])
        self.assertIn('title="/e/p10.sky"', self.nav(p2)[1])   # natural name order, as before
        q1, q2 = self.page("f/ch2.sky"), self.page("f/ch10.sky")
        self.assertIn('title="/f/ch10.sky"', self.nav(q1)[1])

    def test_nav_agrees_with_list_files(self):
        for n, o in (("c.sky", 2), ("a.sky", 3), ("b.sky", 1)):
            self.page("g/" + n, f"title: {n}\norder: {o}")
        self.page("g/d.sky", "title: d.sky")
        c = sky.Ctx(self.tmp, 0)
        c.folder = self.tmp / "g"
        listed = re.findall(r'title="(/g/[^"]+)"', c.sky_list_html("files", block=True))
        walked, cur = [], None
        first = re.search(r'title="([^"]+)"', self.nav(self.tmp / "g" / "index.sky")[1]).group(1)
        cur = first
        while cur:
            walked.append(cur)
            got = re.search(r'title="([^"]+)"', self.nav(self.tmp / cur.lstrip("/"))[1])
            cur = got.group(1) if got else None
        self.assertEqual(listed, walked)
        self.assertEqual(listed, ["/g/b.sky", "/g/c.sky", "/g/a.sky", "/g/d.sky"])

    def test_images_folder_left_out_of_dir_and_folders(self):
        self.page("home.sky", "title: Home")
        self.page("work/one.sky")
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "x.png").write_bytes(b"\x89PNG")
        (self.tmp / ".images").mkdir()
        (self.tmp / "_drafts").mkdir()
        c = sky.Ctx(self.tmp, 0)
        for kind in ("folders", "dir"):
            out = c.sky_list_html(kind, block=True)
            self.assertIn('title="/work"', out)
            self.assertNotIn("/images", out)
            self.assertNotIn("_drafts", out)
        self.assertEqual(c.find_media("x.png"), self.tmp / "images" / "x.png")  # pictures still found

    def test_images_folder_with_pages_still_lists(self):
        self.page("images/gallery.sky", "title: Gallery")
        self.assertIn('title="/images"', sky.Ctx(self.tmp, 0).sky_list_html("folders", block=True))

    def test_missing_field_marker_in_preview_only(self):
        f = self.page("p.sky", "title: P\nreal: here")
        quiet = sky.render(self.tmp, 0, f, "title: P\nreal: here", "<field: real> / <field: bogus_thing>\n", None, None)
        self.assertNotIn("sky-missing", quiet["body"])  # off by default: be.imported / DEVOPS publish print nothing
        self.assertEqual(quiet["missing"], ["bogus_thing"])
        sky.MISSING_MARKS = True  # what mira.ide's preview.py turns on
        try:
            r = sky.render(self.tmp, 0, f, "title: P\nreal: here", "<field: real> / <field: bogus_thing>\n", None, None)
        finally:
            sky.MISSING_MARKS = False
        self.assertIn("here", r["body"])
        self.assertIn('<span class="sky-missing" title="&lt;field: bogus_thing&gt; has no value here">data missing</span>', r["body"])
        self.assertEqual(r["missing"], ["bogus_thing"])
        self.assertEqual(r["unfilled"], [])
        self.assertIn(".sky-missing", r["html"])
        c = sky.Ctx(self.tmp, 0)  # a host Ctx (be.imported publish) prints nothing for a missing field, as before
        self.assertEqual(c.fill("[{{bogus_thing}}]", {"real": "x"}, sky=True), "[]")
        self.assertEqual(c.fill("[{{nope}}]", {}, sky=False), "[]")  # plain markdown pages unchanged

    def test_empty_field_is_not_missing(self):
        f = self.page("q.sky", "blank:")
        sky.MISSING_MARKS = True
        try:
            r = sky.render(self.tmp, 0, f, "blank:", "[<field: blank>]\n", None, None)
        finally:
            sky.MISSING_MARKS = False
        self.assertNotIn("sky-missing", r["body"])


class BarePreview(Base):
    """MIRABARE 20261118: opt-in bare=True omits DEVOPS www sheets; #browserWindow stays."""

    def test_bare_omits_www_sheets_keeps_window(self):
        www = self.tmp / "www"
        www.mkdir()
        for n in ("oix-www.css", "dress.css", "librarian.css", "index.css"):
            (www / n).write_text("/* x */\n", encoding="utf-8")
        page = self.tmp / "home.sky"
        page.write_text("# Hi\n", encoding="utf-8")
        wrapped = sky.render(self.tmp, 0, page, "", "# Hi\n", None, www)
        self.assertIn("/oix-www.css", wrapped["links"])
        self.assertIn("/dress.css", wrapped["links"])
        self.assertIn("/librarian.css", wrapped["links"])
        # index.css is only linked when a shell is worn; it is still omitted when bare
        bare = sky.render(self.tmp, 0, page, "", "# Hi\n", None, www, bare=True)
        for n in ("/oix-www.css", "/dress.css", "/librarian.css", "/index.css"):
            self.assertNotIn(n, bare["links"])
            self.assertNotIn(n, bare["html"])
        self.assertIn('id="browserWindow"', bare["html"])
        self.assertIn('class="wwwExplorer_stage"', bare["html"])
        again = sky.render(self.tmp, 0, page, "", "# Hi\n", None, www)
        self.assertEqual(wrapped["links"], again["links"])  # default still off

    def test_resolve_wiki(self):
        (self.tmp / "fic").mkdir()
        (self.tmp / "home.sky").write_text("# Front\n", encoding="utf-8")
        (self.tmp / "fic" / "one.sky").write_text("# One\n", encoding="utf-8")
        (self.tmp / "fic" / "index.sky").write_text("# Fic\n", encoding="utf-8")
        home = self.tmp / "home.sky"
        one = self.tmp / "fic" / "one.sky"
        self.assertEqual(sky.resolve_wiki(self.tmp, home, "fic/one"), one)
        self.assertEqual(sky.resolve_wiki(self.tmp, home, "fic"), self.tmp / "fic" / "index.sky")
        self.assertEqual(sky.resolve_wiki(self.tmp, one, "/home.sky"), home)
        self.assertIsNone(sky.resolve_wiki(self.tmp, home, "no-such"))
        self.assertIsNone(sky.resolve_wiki(self.tmp, home, "../outside"))
        self.assertIsNone(sky.resolve_wiki(self.tmp, home, "javascript:alert(1)"))
