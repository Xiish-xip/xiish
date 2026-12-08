import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xiish_lib.core.config import Config
from xiish_lib.core import setup


class TestConfigPortability(unittest.TestCase):
    def test_data_dir_env(self):
        old = os.environ.get("XIISH_DATA_DIR")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XIISH_DATA_DIR"] = tmp
            try:
                cfg = Config()
                self.assertEqual(cfg.data_dir(), os.path.abspath(tmp))
                self.assertTrue(cfg.logs_dir().startswith(os.path.abspath(tmp)))
                self.assertTrue(cfg.sessions_dir().startswith(os.path.abspath(tmp)))
            finally:
                if old is None:
                    os.environ.pop("XIISH_DATA_DIR", None)
                else:
                    os.environ["XIISH_DATA_DIR"] = old

    def test_config_roundtrip(self):
        old = os.environ.get("XIISH_DATA_DIR")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XIISH_DATA_DIR"] = tmp
            try:
                cfg = Config()
                cfg.set("theme", "ocean")
                cfg2 = Config()
                self.assertEqual(cfg2.get("theme"), "ocean")
                self.assertTrue(os.path.exists(os.path.join(tmp, "config.json")))
            finally:
                if old is None:
                    os.environ.pop("XIISH_DATA_DIR", None)
                else:
                    os.environ["XIISH_DATA_DIR"] = old


class TestSetupCheck(unittest.TestCase):
    def test_check_output(self):
        old = os.environ.get("XIISH_DATA_DIR")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XIISH_DATA_DIR"] = tmp
            try:
                cfg = Config()
                app = SimpleNamespace(config=cfg)
                buf = io.StringIO()
                with redirect_stdout(buf):
                    setup.check(app, pause=False)
                out = buf.getvalue()
                self.assertIn("Python", out)
                self.assertIn("Platform", out)
                self.assertIn(tmp, out)
            finally:
                if old is None:
                    os.environ.pop("XIISH_DATA_DIR", None)
                else:
                    os.environ["XIISH_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
