import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))


class TestColors(unittest.TestCase):
    def test_strip(self):
        from xiish_lib.ui.colors import strip, ok, bold
        self.assertEqual(strip(ok("x")), "x")
        self.assertEqual(strip(bold("ab") + "cd"), "abcd")

    def test_palette_distinct(self):
        from xiish_lib.ui.colors import DANGER, WARN, OK, CYAN, BLUE, ORANGE
        colors = [DANGER, WARN, OK, CYAN, BLUE, ORANGE]
        self.assertEqual(len(set(colors)), 6)


class TestTheme(unittest.TestCase):
    def test_accent_fallback(self):
        from xiish_lib.ui import theme
        theme.set_theme("nonsense")
        self.assertEqual(theme.accent_name(), "default")
        theme.set_theme("emerald")
        self.assertEqual(theme.accent_name(), "emerald")


class TestRun(unittest.TestCase):
    def test_have(self):
        from xiish_lib.core.run import have
        self.assertTrue(have("sh"))
        self.assertFalse(have("definitely-not-a-tool-xyz"))

    def test_run_ok(self):
        from xiish_lib.core.run import run
        r = run("echo hello")
        self.assertEqual(r.rc, 0)
        self.assertIn("hello", r.out)

    def test_run_check_fails(self):
        from xiish_lib.core.run import run
        from xiish_lib.core.errors import XiishError
        with self.assertRaises(XiishError):
            run("false", check=True)


class TestConfig(unittest.TestCase):
    def test_defaults(self):
        from xiish_lib.core.config import Config
        c = Config()
        self.assertTrue(c.get("timeout", 0) > 0)
        self.assertTrue(c.logs_dir().endswith("logs"))


class TestLogger(unittest.TestCase):
    def test_ring_and_rotation_flag(self):
        import tempfile
        from xiish_lib.core.log import Logger
        d = tempfile.mkdtemp()
        lg = Logger(d, session_name="t")
        lg.info("one")
        lg.error("two")
        self.assertEqual(len(lg.tail()), 2)
        self.assertTrue(os.path.exists(lg.path))
        lg.close()

    def test_rotate(self):
        import tempfile
        from xiish_lib.core.log import Logger, MAX_SIZE
        d = tempfile.mkdtemp()
        lg = Logger(d, session_name="r")
        lg._fh.seek(0, 2)
        lg._fh.write("x" * MAX_SIZE)
        lg._fh.flush()
        lg._rotate()
        self.assertTrue(os.path.exists(lg.path + ".1"))
        lg.close()


class TestHid(unittest.TestCase):
    def test_chars(self):
        from xiish_lib.modules.hid import chars_to_events, parse_ducky
        ev = chars_to_events("aA1")
        self.assertEqual(ev[0], (0, 0x04))
        self.assertEqual(ev[1][0], 2)  # shift
        self.assertEqual(ev[2], (0, 0x1E))
        steps = parse_ducky("STRING hi\nDELAY 100\nENTER\nCTRL ALT DEL\nREM x\n")
        kinds = [len(s[1]) for s in steps]
        self.assertTrue(kinds[0] == 2)  # h i
        self.assertEqual(steps[1][0], 100)
        self.assertEqual(steps[2][1], [(0, 0x28)])
        self.assertEqual(steps[3][1], [(0x05, 0x4C)])  # ctrl+alt delete
        self.assertEqual(len(steps), 4)

    def test_frame(self):
        from xiish_lib.modules.hid import _frame
        f = _frame(0x02, 0x04)
        self.assertEqual(len(f), 8)
        self.assertEqual(f[0], 0x02)
        self.assertEqual(f[2], 0x04)


class TestGadget(unittest.TestCase):
    def test_report_desc(self):
        from xiish_lib.core.gadget import HID_REPORT_DESC
        self.assertEqual(len(HID_REPORT_DESC), 63)

    def test_list_empty(self):
        from xiish_lib.core.gadget import list_gadgets
        self.assertIsInstance(list_gadgets(), list)


class TestMenuRender(unittest.TestCase):
    def test_kv_and_bullets_no_crash(self):
        import io
        from contextlib import redirect_stdout
        from xiish_lib.ui import render
        buf = io.StringIO()
        with redirect_stdout(buf):
            render.kv("t", [("a", "b")])
            render.bullets(["x", "y"])
        self.assertIn("a:", buf.getvalue())
        self.assertIn("x", buf.getvalue())


class TestDuckyBuilderPayload(unittest.TestCase):
    def test_templates_format(self):
        from xiish_lib.modules.hid import PAYLOADS
        for name, tpl in PAYLOADS.items():
            body = tpl["template"].format(LHOST="1.2.3.4", LPORT=4444, CMD="echo x", ENC="")
            if "{LHOST}" in tpl["template"]:
                self.assertIn("1.2.3.4", body, name)
            if "{LPORT}" in tpl["template"]:
                self.assertIn("4444", body, name)


if __name__ == "__main__":
    unittest.main()
