r"""SKYSHARED 20261113: DEVOPS <-> shared Sky wiring. Pure checks: no page is read or written.
Run from prod\www_sys:  python -m unittest tests.test_sky_wire"""
from __future__ import annotations

import os
import sys
import types
import unittest
from pathlib import Path

WWW = Path(__file__).resolve().parent.parent
_G: dict = {}


def ns() -> dict:
    if not _G:
        cwd = os.getcwd()
        try:
            os.chdir(WWW)
            if str(WWW) not in sys.path:
                sys.path.insert(0, str(WWW))
            mod = types.ModuleType("devops_tests_ns")
            mod.__file__ = str(WWW / "server.py")
            sys.modules[mod.__name__] = mod
            exec(compile((WWW / "server.py").read_text(encoding="utf-8"), str(WWW / "server.py"), "exec"), mod.__dict__)
            _G.update(mod.__dict__)
        finally:
            os.chdir(cwd)
    return _G


class SkyWire(unittest.TestCase):
    def test_shared_module_found(self):
        self.assertIsNotNone(ns()["_skylang"], r"libs\sky\sky.py not found from mypi.yaml root:")

    def test_lookup_names(self):
        g = ns()
        self.assertEqual(g["SHELL_NAMES"][0], "_shell.sky")
        self.assertEqual(g["PAPER_NAMES"], ("index.sky", "index.md"))
        self.assertTrue(g["is_shell_name"]("_shell.sky") and g["is_shell_name"]("_shell.md"))
        self.assertIn("readme.sky", {n.lower() for n in g["RESERVED_NOTES"]})

    def test_md_sources_untouched(self):
        g = ns()
        src = "# T\n{{paper}}\n"
        self.assertFalse(g["is_sky_src"](src))
        self.assertTrue(g["has_paper_slot"](src))
        self.assertEqual(g["sky_ed_pre"](src), src)

    def test_sky_slots(self):
        g = ns()
        m = g["SKY_MARK"]
        self.assertTrue(g["has_paper_slot"](m + "<header>x</>\n<insert: paper>\n"))
        self.assertFalse(g["has_paper_slot"](m + "{{paper}}\n"))
        self.assertTrue(g["has_subshell_slot"](m + "<insert subshell>\n"))

    def test_sky_to_devops_tokens(self):
        g = ns()
        out = g["md_lite"](g["SKY_MARK"] + "# <field: title>\nby <field: lib: creator>\n<insert: doors: cards>\n<insert: files>\n<tool: tagsearch>\n")
        self.assertIn("{{title}}", out)
        self.assertIn("{{lib:creator}}", out)
        self.assertIn("\n{{doors:cards}}\n", "\n" + out + "\n")  # own-line slot stays raw, like .md
        self.assertIn("\n{{files}}\n", "\n" + out + "\n")
        self.assertIn("{{tagsearch}}", out)

    def test_typed_braces_never_fill(self):
        g = ns()
        out = g["md_lite"](g["SKY_MARK"] + "a {{title}} b\n")
        self.assertNotIn("{{title}}", out)

    def test_editable(self):
        g = ns()
        m = g["SKY_MARK"]
        got = g["sky_ed_pre"](m + "<editable>\n<box>\nx\n</>\n</>\n")
        self.assertEqual(got, m + "{{editable}}\n<box>\nx\n</>\n{{/editable}}\n")

    def test_new_pages_default_sky(self):
        g = ns()
        if "new_pages:" not in (WWW / "mypi.yaml").read_text(encoding="utf-8"):
            self.assertEqual(g["new_pages_kind"](), "sky")


if __name__ == "__main__":
    unittest.main()
