import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))

from xiish_lib.modules import backup


class TestStampNames(unittest.TestCase):
    def test_name(self):
        self.assertEqual(backup.snap_name("20260802-121500"), "20260802-121500")

    def test_parse(self):
        self.assertIn("2026-08-02 12:15", backup.parse_stamp("20260802-121500-full.tar"))
        self.assertEqual(backup.parse_stamp("notatar"), None)
        self.assertEqual(backup.parse_stamp("20260802.tar"), None)


class TestChains(unittest.TestCase):
    def _mk(self, t, files):
        for f in files:
            path = os.path.join(t, f)
            with open(path, "w") as fh:
                fh.write("x")

    def test_grouping(self):
        with tempfile.TemporaryDirectory() as t:
            self._mk(t, [
                "20260801-100000-full.tar", "20260801-110000-inc.tar",
                "20260802-100000-full.tar", "20260802-110000-inc.tar",
                "20260802-120000-inc.tar",
                "20260803-100000-full.tar",
            ])
            cs = list(backup.chains(t))
            self.assertEqual(len(cs), 3)
            self.assertEqual(len(cs[0]), 2)
            self.assertEqual(len(cs[1]), 3)
            self.assertEqual(len(cs[2]), 1)

    def test_prune_keeps_newest_chains(self):
        with tempfile.TemporaryDirectory() as t:
            files = [
                "20260801-100000-full.tar", "20260801-110000-inc.tar",
                "20260802-100000-full.tar", "20260802-110000-inc.tar",
                "20260803-100000-full.tar",
            ]
            self._mk(t, files)
            killed = backup.prune_chains(t, 2)
            self.assertEqual(len(killed), 2)
            left = sorted(os.listdir(t))
            self.assertEqual(left, ["20260802-100000-full.tar", "20260802-110000-inc.tar",
                                    "20260803-100000-full.tar"])

    def test_never_prune_last_chain(self):
        with tempfile.TemporaryDirectory() as t:
            self._mk(t, ["20260802-100000-full.tar"])
            self.assertEqual(backup.prune_chains(t, 0), [])

    def test_empty_dir(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(backup.prune_chains(t, 4), [])

    def test_members_sorted(self):
        with tempfile.TemporaryDirectory() as t:
            self._mk(t, ["20260802-100000-inc.tar", "20260801-100000-full.tar"])
            ms = [os.path.basename(f) for f in backup.members(t)]
            self.assertEqual(ms, ["20260801-100000-full.tar", "20260802-100000-inc.tar"])


class TestSnarGuard(unittest.TestCase):
    def test_corrupt_snar_forces_rebase(self):
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "backups", "sdcard")
            os.makedirs(d)
            with open(os.path.join(d, "20260801-100000-full.tar"), "wb") as f:
                f.write(b"x" * 1000)
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"GNU tar-1.35-2\npartial")
            with open(os.path.join(d, "20260802-100000-inc.tar"), "wb") as f:
                f.write(b"x" * 10)
            self.assertTrue(backup._need_rebase(t, "sdcard"))

    def test_valid_snar_not_rebased(self):
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "backups", "sdcard")
            os.makedirs(d)
            with open(os.path.join(d, "20260801-100000-full.tar"), "wb") as f:
                f.write(b"x" * 1000)
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"GNU tar-1.35-2\nok state")
            with open(os.path.join(d, ".state-ok"), "w") as f:
                f.write(backup._sha256(os.path.join(d, "latest.snar")))
            with open(os.path.join(d, "20260802-100000-inc.tar"), "wb") as f:
                f.write(b"x" * 10)
            self.assertFalse(backup._need_rebase(t, "sdcard"))

    def test_mark_and_check_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "backups", "sdcard")
            os.makedirs(d)
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"state v1")
            self.assertFalse(backup._snar_ok(d))
            backup._mark_snar_ok(d)
            self.assertTrue(backup._snar_ok(d))
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"state v2 (corrupt)")
            self.assertFalse(backup._snar_ok(d))


class TestBatteryGuard(unittest.TestCase):
    def tearDown(self):
        backup.BATTERY_PATH = "/sys/class/power_supply/battery/capacity"

    def test_low_battery(self):
        with tempfile.TemporaryDirectory() as t:
            with open(os.path.join(t, "cap"), "w") as f:
                f.write("15")
            backup.BATTERY_PATH = os.path.join(t, "cap")
            self.assertTrue(backup._battery_low())

    def test_ok_battery(self):
        with tempfile.TemporaryDirectory() as t:
            with open(os.path.join(t, "cap"), "w") as f:
                f.write("85")
            backup.BATTERY_PATH = os.path.join(t, "cap")
            self.assertFalse(backup._battery_low())

    def test_missing_file_safe(self):
        backup.BATTERY_PATH = "/nonexistent/cap"
        self.assertFalse(backup._battery_low())


class TestScopes(unittest.TestCase):
    def test_all_scopes(self):
        for name, _d, _r in backup.SCOPES:
            src, opts = backup.scope_args(name)
            self.assertTrue(src)
            self.assertTrue(opts)

    def test_android_excludes_media_and_chroot(self):
        _src, opts = backup.scope_args("android")
        self.assertIn("--exclude=./media", opts)
        self.assertIn("--exclude=./local/nhsystem", opts)

    def test_nethunter_excludes_mounts(self):
        _src, opts = backup.scope_args("nethunter")
        self.assertIn("--one-file-system", opts)
        for e in ("proc", "sys", "dev", "sdcard", "system", "mnt", "storage", "kali-arm64"):
            self.assertIn(f"--exclude=./{e}", opts)
        self.assertIn("--xattrs", opts)

    def test_tar_cmd_wellformed(self):
        with tempfile.TemporaryDirectory() as t:
            args, out = backup._tar_cmd("sdcard", t, "20260802-100000", False)
            self.assertTrue(out.endswith("-inc.tar"))
            self.assertIn(f"--listed-incremental={t}/backups/sdcard/latest.snar", args)
            self.assertNotIn("--level=0", args)
            args, out = backup._tar_cmd("sdcard", t, "20260802-100000", True)
            self.assertTrue(out.endswith("-full.tar"))
            self.assertIn("--level=0", args)

    def test_need_rebase_full_last_never_rebases(self):
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "backups", "sdcard")
            os.makedirs(d)
            with open(os.path.join(d, "20260801-100000-full.tar"), "wb") as f:
                f.write(b"x" * 100000)
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"state")
            with open(os.path.join(d, ".state-ok"), "w") as f:
                f.write(backup._sha256(os.path.join(d, "latest.snar")))
            self.assertFalse(backup._need_rebase(t, "sdcard"))

    def test_need_rebase(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertTrue(backup._need_rebase(t, "sdcard"))
            d = os.path.join(t, "backups", "sdcard")
            os.makedirs(d)
            with open(os.path.join(d, "latest.snar"), "wb") as f:
                f.write(b"state")
            with open(os.path.join(d, ".state-ok"), "w") as f:
                f.write(backup._sha256(os.path.join(d, "latest.snar")))
            with open(os.path.join(d, "20260801-100000-full.tar"), "wb") as f:
                f.write(b"x" * 1000)
            with open(os.path.join(d, "20260802-100000-inc.tar"), "wb") as f:
                f.write(b"x" * 800)
            self.assertFalse(backup._need_rebase(t, "sdcard"))
            with open(os.path.join(d, "20260803-100000-inc.tar"), "wb") as f:
                f.write(b"x" * 3000)
            self.assertTrue(backup._need_rebase(t, "sdcard"))


class TestManifestPackages(unittest.TestCase):
    def test_user_apps_parsed_sorted(self):
        xml = (
            '<package name="com.system.app" codePath="/system/app/Foo" version="1" userId="10001">\n'
            '<package name="com.foo.bar" codePath="/data/app/com.foo.bar-xyz==" version="42" userId="10122" installer="com.uptodown">\n'
            '<package name="com.sh.a" codePath="/data/app/com.sh.a-abc==" version="7" sharedUserId="10125">\n'
        )
        apps = backup._user_apps(xml)
        self.assertEqual(len(apps), 2)
        self.assertEqual(apps[0][:3], (10122, "com.foo.bar", "42"))
        self.assertEqual(apps[1][:3], (10125, "com.sh.a", "7"))
        self.assertEqual(apps[0][3], "com.uptodown")

    def test_user_apps_missing_uid(self):
        xml = '<package name="com.no.uid" codePath="/data/app/x==" version="3">\n'
        self.assertEqual(backup._user_apps(xml)[0][0], 0)


if __name__ == "__main__":
    unittest.main()
