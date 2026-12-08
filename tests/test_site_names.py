import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))

from xiish_lib.data import site_names

TEST_HOSTS = {
    "google.com": "Google",
    "samsungcloud.com": "Samsung Cloud",
    "samsung.com": "Samsung",
    "youtube.com": "YouTube",
    "jsdelivr.net": "jsDelivr",
    "tplinkwifi.net": "TP-Link Router Admin",
}


class TestLookup(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(site_names.lookup("google.com", TEST_HOSTS), "Google")

    def test_www_stripped(self):
        self.assertEqual(site_names.lookup("www.google.com", TEST_HOSTS), "Google")

    def test_subdomain_suffix(self):
        self.assertEqual(site_names.lookup("play.google.com", TEST_HOSTS), "Google")

    def test_longest_suffix_wins(self):
        self.assertEqual(site_names.lookup("cloud.samsungcloud.com", TEST_HOSTS),
                         "Samsung Cloud")

    def test_upper_trailing_dot(self):
        self.assertEqual(site_names.lookup("WWW.GOOGLE.COM.", TEST_HOSTS), "Google")

    def test_port_stripped(self):
        self.assertEqual(site_names.lookup("google.com:8443", TEST_HOSTS), "Google")

    def test_ip_returns_none(self):
        self.assertIsNone(site_names.lookup("192.168.1.8", TEST_HOSTS))
        self.assertIsNone(site_names.lookup("10.0.0.1", TEST_HOSTS))

    def test_single_label_never_matches(self):
        self.assertIsNone(site_names.lookup("com", TEST_HOSTS))
        self.assertIsNone(site_names.lookup("router", TEST_HOSTS))

    def test_unknown_none(self):
        self.assertIsNone(site_names.lookup("nobody.org", TEST_HOSTS))

    def test_empty(self):
        self.assertIsNone(site_names.lookup("", TEST_HOSTS))
        self.assertIsNone(site_names.lookup(None, TEST_HOSTS))


class TestDisplay(unittest.TestCase):
    def test_known(self):
        self.assertEqual(site_names.display("www.youtube.com", TEST_HOSTS), "YouTube")

    def test_pretty_fallback(self):
        self.assertEqual(site_names.display("my-awesome-site.org", TEST_HOSTS),
                         "My Awesome Site")

    def test_pretty_upper_words(self):
        self.assertEqual(site_names.display("cdn-api.example", TEST_HOSTS),
                         "CDN API")

    def test_ip_raw(self):
        self.assertEqual(site_names.display("10.0.0.5", TEST_HOSTS), "10.0.0.5")

    def test_empty(self):
        self.assertEqual(site_names.display("", TEST_HOSTS), "?")


class TestPretty(unittest.TestCase):
    def test_hyphens(self):
        self.assertEqual(site_names._pretty("xda-developers.com"), "Xda Developers")

    def test_digits(self):
        self.assertEqual(site_names._pretty("game2app.com"), "Game 2 App")

    def test_sld_taken(self):
        self.assertEqual(site_names._pretty("www.thing.tv"), "Thing")


if __name__ == "__main__":
    unittest.main()
