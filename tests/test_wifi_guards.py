import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))

from xiish_lib.modules import wifi, bluetooth


class FakeApp:
    def __init__(self):
        self.config = mock.Mock()
        self.config.sessions_dir.return_value = "/tmp/xiish-tests"


class TestWpaProfileConf(unittest.TestCase):
    def test_visible_conf(self):
        s = wifi._wpa_conf("Test_Net", "secret123", hidden=False)
        self.assertIn('ssid="Test_Net"', s)
        self.assertIn("psk=secret123", s)
        self.assertIn("key_mgmt=WPA-PSK", s)
        self.assertNotIn("scan_ssid", s)

    def test_hidden_conf(self):
        s = wifi._wpa_conf("Lair", "hunter2", hidden=True)
        self.assertIn("scan_ssid=1", s)

    def test_special_chars(self):
        s = wifi._wpa_conf('Qu"ote', "p w", hidden=False)
        self.assertIn('ssid="Qu"ote"', s)


class TestStaChannel(unittest.TestCase):
    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "_ifaces", return_value=["wlan0"])
    def test_2ghz(self, ifaces, run):
        run.return_value.out = "Connected to 00:11:22:33:44:55\n\tfreq: 2437.0\n"
        self.assertEqual(wifi._sta_channel(), (6, "g"))

    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "_ifaces", return_value=["wlan0"])
    def test_5ghz(self, ifaces, run):
        run.return_value.out = "Connected to 00:11:22:33:44:55\n\tfreq: 5180.0\n"
        self.assertEqual(wifi._sta_channel(), (36, "a"))

    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "_ifaces", return_value=["wlan0"])
    def test_not_connected(self, ifaces, run):
        run.return_value.out = "Not connected.\n"
        self.assertIsNone(wifi._sta_channel())

    def test_ap_params_noask_locks_to_sta(self):
        with mock.patch.object(wifi, "_sta_channel", return_value=(11, "g")):
            self.assertEqual(wifi._ap_params_noask(), (11, "g"))

    def test_ap_params_noask_fallback(self):
        with mock.patch.object(wifi, "_sta_channel", return_value=None):
            self.assertEqual(wifi._ap_params_noask("6"), (6, "g"))


class TestWifiteMonitorGuard(unittest.TestCase):
    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "have", side_effect=lambda t: True)
    @mock.patch.object(wifi, "_mon_capable", return_value=False)
    @mock.patch.object(wifi, "render")
    def test_refuses_without_monitor(self, render, _mon, have, run):
        wifi.wifite_run(FakeApp())
        run.assert_not_called()
        render.pause.assert_called_once()
        warned = " ".join(str(c) for c in render.warn.call_args)
        self.assertIn("MONITOR", warned)

    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "have", return_value=True)
    @mock.patch.object(wifi, "_mon_capable", return_value=True)
    @mock.patch.object(wifi, "render")
    def test_launches_with_monitor(self, render, _mon, have, run):
        wifi.wifite_run(FakeApp())
        run.assert_called_once()
        self.assertIn("wifite", str(run.call_args))


class TestReaverMonitorGuard(unittest.TestCase):
    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "menu")
    @mock.patch.object(wifi, "have", return_value=True)
    @mock.patch.object(wifi, "_mon_iface", return_value=None)
    @mock.patch.object(wifi, "render")
    def test_refuses_on_fullmac(self, render, _mon, have, menu, run):
        wifi.reaver_run(FakeApp())
        menu.ask.assert_not_called()
        run.assert_not_called()
        self.assertIn("reaver", str(render.warn.call_args))

    @mock.patch.object(wifi, "run")
    @mock.patch.object(wifi, "have", return_value=True)
    @mock.patch.object(wifi, "_mon_iface", return_value="wlan1")
    @mock.patch.object(wifi, "menu")
    @mock.patch.object(wifi, "render")
    def test_runs_on_monitor_iface(self, render, menu, _mon, have, run):
        menu.ask.side_effect = ["00:11:22:33:44:55", "6"]
        menu.select.side_effect = [("select", 0)]
        wifi.reaver_run(FakeApp())
        run.assert_called_once()
        self.assertIn("wlan1", str(run.call_args))

    def test_reaver_route_registered(self):
        self.assertIn("reaver", wifi.ACTIONS)


class TestBluetoothDongle(unittest.TestCase):
    @mock.patch.object(bluetooth, "run")
    def test_usb_detected_via_lsusb(self, run):
        run.return_value.out = "Bus 001 Device 002: ID 0a12:0001 Cambridge Silicon Radio Bluetooth\n"
        self.assertEqual(bluetooth._usb_bt(), ["Bus 001 Device 002: ID 0a12:0001 Cambridge Silicon Radio Bluetooth"])

    @mock.patch.object(bluetooth, "_read", return_value="Wireless dongle",
                       create=True)
    @mock.patch.object(bluetooth, "glob")
    @mock.patch.object(bluetooth, "run", return_value=mock.Mock(out=""))
    def test_usb_but_falls_back_to_sysfs(self, run, glob_, read_):
        glob_.glob.return_value = ["/sys/bus/usb/devices/1-1/product"]
        res = bluetooth._usb_bt()
        self.assertTrue(any("1-1" in x and "Wireless" in x for x in res))

    @mock.patch.object(bluetooth, "_usb_bt", return_value=[])
    @mock.patch.object(bluetooth, "render")
    def test_dongle_absent_warns(self, render, _usb):
        bluetooth.dongle_t(FakeApp())
        self.assertEqual(render.pause.call_count, 1)

    def test_dongle_route_registered(self):
        self.assertIn("dongle", bluetooth.ACTIONS)
        self.assertEqual(bluetooth.ACTIONS["dongle"][0], bluetooth.dongle_t)


if __name__ == "__main__":
    unittest.main()