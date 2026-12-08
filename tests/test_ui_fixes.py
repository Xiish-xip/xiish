import io
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))


def _visible(s):
    import re
    return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", s)


class TestWrapTruncate(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("COLUMNS")
        os.environ["COLUMNS"] = "40"

    def tearDown(self):
        if self.old:
            os.environ["COLUMNS"] = self.old
        else:
            os.environ.pop("COLUMNS", None)

    def test_wrap_basic(self):
        from xiish_lib.ui.render import wrap
        self.assertEqual(wrap("a" * 30, 20), ["a" * 20, "a" * 10])

    def test_wrap_words(self):
        from xiish_lib.ui.render import wrap
        for part in wrap("word " * 50, 40):
            self.assertLessEqual(len(part), 40)

    def test_wrap_ansi(self):
        from xiish_lib.ui.colors import strip
        from xiish_lib.ui.render import wrap
        line = "\x1b[1m" + "x" * 100 + "\x1b[0m"
        for part in wrap(line, 25):
            self.assertLessEqual(len(strip(part)), 25)
        self.assertGreater(len(wrap(line, 25)), 2)

    def test_wrap_multiline(self):
        from xiish_lib.ui.render import wrap
        out = wrap("short line\n" + "b" * 60, 30)
        self.assertEqual(out[0], "short line")
        for part in out[1:]:
            self.assertLessEqual(len(part), 30)

    def test_truncate(self):
        from xiish_lib.ui.colors import strip
        from xiish_lib.ui.render import truncate
        t = truncate("hello world " + "\x1b[31mred\x1b[0m" + " tail", 15)
        self.assertLessEqual(len(strip(t)), 15)
        self.assertTrue(t.endswith("\u2026"))
        self.assertEqual(truncate("short", 40), "short")


class TestTableFits(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("COLUMNS")
        os.environ["COLUMNS"] = "40"

    def tearDown(self):
        if self.old:
            os.environ["COLUMNS"] = self.old
        else:
            os.environ.pop("COLUMNS", None)

    def test_table_no_overflow(self):
        from xiish_lib.ui import render
        buf = io.StringIO()
        headers = ["Tool", "Version", "Path"]
        rows = [("a-very-long-tool-name-that-keeps-going", "1.2.3.4.5", "/usr/bin/a-very-long-path")] * 5
        with redirect_stdout(buf):
            render.table(headers, rows)
        for line in buf.getvalue().splitlines():
            self.assertLessEqual(len(_visible(line)), 40, repr(line))

    def test_panel_wraps(self):
        from xiish_lib.ui import render
        buf = io.StringIO()
        with redirect_stdout(buf):
            render.panel("Some title that is very long indeed and should be cut",
                         "body line " * 30)
        for line in buf.getvalue().splitlines():
            self.assertLessEqual(len(_visible(line)), 40, repr(line))


class TestStatusbar(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("COLUMNS")
        os.environ["COLUMNS"] = "40"

    def tearDown(self):
        if self.old:
            os.environ["COLUMNS"] = self.old
        else:
            os.environ.pop("COLUMNS", None)

    def test_render_line_truncates(self):
        import xiish_lib.ui.statusbar as sb
        sb._cache["line"] = "bat 100%  \u2500  192.168.1.8  \u2500  up 999h59m extra long tail text"
        sb._cache["t"] = 0
        buf = io.StringIO()
        with redirect_stdout(buf):
            sb.render_line()
        lines = [l for l in buf.getvalue().splitlines() if l.strip()]
        self.assertTrue(lines)
        self.assertLessEqual(len(_visible(lines[-1])), 40, repr(lines[-1]))


class TestBannerCompact(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("COLUMNS")
        os.environ["COLUMNS"] = "40"

    def tearDown(self):
        if self.old:
            os.environ["COLUMNS"] = self.old
        else:
            os.environ.pop("COLUMNS", None)

    def test_compact_at_40(self):
        from xiish_lib.core.banner import render_banner
        buf = io.StringIO()
        with redirect_stdout(buf):
            render_banner("0.4.1")
        for line in buf.getvalue().splitlines():
            self.assertLessEqual(len(_visible(line)), 40, repr(line))

    def test_full_art_at_wide(self):
        os.environ["COLUMNS"] = "100"
        from xiish_lib.core.banner import render_banner
        buf = io.StringIO()
        with redirect_stdout(buf):
            render_banner("0.4.1")
        self.assertGreater(len(buf.getvalue()), 200)


class TestTasks(unittest.TestCase):
    def setUp(self):
        import xiish_lib.core.tasks as tasks
        self.tmp = tempfile.mkdtemp()
        self.orig_base = tasks.BASE
        tasks.BASE = self.tmp

    def tearDown(self):
        import xiish_lib.core.tasks as tasks
        tasks.BASE = self.orig_base

    def test_lifecycle(self):
        from xiish_lib.core import tasks
        name, pid = tasks.start("tjob", "sleep 20")
        found = [t for t in tasks.list_tasks() if t[0] == name]
        self.assertTrue(found)
        self.assertEqual(found[0][2], "running")
        time.sleep(0.2)
        tasks.stop(name)
        time.sleep(0.2)
        self.assertFalse([t for t in tasks.list_tasks() if t[0] == name and t[2] == "running"])

    def test_clean(self):
        from xiish_lib.core import tasks
        name, _ = tasks.start("gone", "true")
        time.sleep(1.0)
        tasks.clean()
        self.assertFalse(any(t[0] == name for t in tasks.list_tasks()))

    def test_tail_missing(self):
        from xiish_lib.core import tasks
        self.assertEqual(tasks.tail("nope"), ["(no log file)"])


class TestPlugins(unittest.TestCase):
    def setUp(self):
        import xiish_lib.core.plugins as plugins
        self.tmp = tempfile.mkdtemp()
        self.orig_dir = plugins.PLUGIN_DIR
        plugins.PLUGIN_DIR = self.tmp

    def tearDown(self):
        import xiish_lib.core.plugins as plugins
        plugins.PLUGIN_DIR = self.orig_dir

    def test_discovery_empty_dir(self):
        import xiish_lib.core.plugins as plugins
        self.assertEqual(plugins.discover(), [])

    def test_discovery_parses_hello(self):
        import xiish_lib.core.plugins as plugins
        with open(os.path.join(self.tmp, "p.py"), "w") as f:
            f.write("ACTIONS = {'ping': 'Ping the host'}\ndef ping(args):\n    return 'pong:' + str(args)\n")
        mods = plugins.discover()
        self.assertEqual(len(mods), 1)
        self.assertIn("ping", mods[0][2])
        self.assertEqual(mods[0][1].ping("x"), "pong:x")


class TestProgressBar(unittest.TestCase):
    def test_renders_within_width(self):
        from xiish_lib.ui.colors import strip
        from xiish_lib.ui.render import progress_bar
        s = progress_bar(50, 24)
        self.assertLessEqual(len(strip(s)), 24 + 6)
        self.assertIn("50%", s)
        self.assertEqual(strip(progress_bar(0, 10))[:1], "\u2591")
        self.assertEqual(strip(progress_bar(100, 10))[0], "\u2588")
        self.assertEqual(strip(progress_bar(130, 10))[0], "\u2588")


class TestTaskProgress(unittest.TestCase):
    def setUp(self):
        import xiish_lib.core.tasks as tasks
        self.tmp = tempfile.mkdtemp()
        self.orig_base = tasks.BASE
        tasks.BASE = self.tmp

    def tearDown(self):
        import xiish_lib.core.tasks as tasks
        tasks.BASE = self.orig_base

    def test_start_with_progress_and_readback(self):
        from xiish_lib.core import tasks
        cmd = ("bash -c 'for i in 10 40 70 100; do echo pm:status:$i:Test pkg $i >&3; "
               "sleep 0.1; done; echo done >&2'")
        name, pid = tasks.start("apt-x", cmd, use_progress=True)
        logp = os.path.join(self.tmp, name + ".log")
        deadline = time.time() + 10
        while time.time() < deadline and not os.path.exists(logp):
            time.sleep(0.1)
        self.assertTrue(os.path.exists(logp))
        deadline = time.time() + 15
        last = None
        while time.time() < deadline:
            last = tasks.read_progress(name)
            if last == (100, "done"):
                break
            time.sleep(0.2)
        self.assertEqual(last, (100, "done"))
        time.sleep(0.3)
        tasks.clean()
        self.assertFalse(any(t[0] == name for t in tasks.list_tasks()))


if __name__ == "__main__":
    unittest.main()
