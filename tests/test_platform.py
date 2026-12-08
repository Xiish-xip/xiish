import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xiish_lib.core import platform


class TestPlatform(unittest.TestCase):
    def test_os_name(self):
        self.assertTrue(platform.os_pretty_name())

    def test_root_is_bool(self):
        self.assertIsInstance(platform.is_root(), bool)

    def test_default_iface_is_string(self):
        self.assertIsInstance(platform.default_iface(), str)

    def test_wireless_list(self):
        self.assertIsInstance(platform.wireless_ifaces(), list)

    def test_module_state_android_matches_detection(self):
        available, _note = platform.module_state("android")
        self.assertEqual(available, platform.is_android())

    def test_module_state_generic(self):
        for name in ("system", "network", "defense", "reporting", "setup"):
            available, note = platform.module_state(name)
            self.assertTrue(available, name)
            self.assertEqual(note, "")

    def test_install_hint(self):
        hint = platform.install_hint(["nmap"])
        self.assertIn("nmap", hint)


if __name__ == "__main__":
    unittest.main()
