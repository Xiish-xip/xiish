import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "xiish_lib"))

from xiish_lib.modules import sniff

try:
    from scapy.all import DNS, DNSQR, IP, Raw, TCP, UDP
    HAVE_SCAPY = True
except Exception:
    HAVE_SCAPY = False


def make_client_hello(hostname):
    rec = bytes([0x16, 0x03, 0x01])
    hello = b"\x03\x03" + b"\x00" * 32 + b"\x00" + b"\x00\x02\x13\x01" + b"\x01\x00"
    nb = b"\x00" + struct.pack(">H", len(hostname)) + hostname.encode()
    ext = struct.pack(">HH", 0x0000, 2 + len(nb)) + struct.pack(">H", len(nb)) + nb
    hello += struct.pack(">H", len(ext)) + ext
    hs = b"\x01" + len(hello).to_bytes(3, "big") + hello
    return rec + len(hs).to_bytes(2, "big") + hs


@unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
class TestParseDns(unittest.TestCase):
    def test_dns_query(self):
        pkt = DNS(qd=DNSQR(qname="example.com.")).build()
        self.assertEqual(sniff.parse_dns_qname(pkt), ["example.com"])

    def test_empty(self):
        self.assertEqual(sniff.parse_dns_qname(b""), [])


class TestParseTlsSni(unittest.TestCase):
    def test_sni_extracted(self):
        hello = make_client_hello("mydns.example")
        self.assertEqual(sniff.parse_tls_sni(hello), "mydns.example")

    def test_not_tls(self):
        self.assertIsNone(sniff.parse_tls_sni(b"GET / HTTP/1.1\r\n\r\n"))

    def test_too_short(self):
        self.assertIsNone(sniff.parse_tls_sni(b"\x16\x03\x01\x00"))

    def test_no_sni_ext(self):
        rec = bytes([0x16, 0x03, 0x01])
        hello = b"\x03\x03" + b"\x00" * 32 + b"\x00" + b"\x00\x02\x13\x01" + b"\x01\x00"
        hello += b"\x00\x00"
        hs = b"\x01" + len(hello).to_bytes(3, "big") + hello
        self.assertIsNone(sniff.parse_tls_sni(rec + len(hs).to_bytes(2, "big") + hs))


class TestParseHttpHost(unittest.TestCase):
    def test_host(self):
        req = b"GET / HTTP/1.1\r\nHost: my-site.test\r\nUser-Agent: x\r\n"
        self.assertEqual(sniff.parse_http_host(req), "my-site.test")

    def test_host_with_port(self):
        req = b"GET / HTTP/1.1\r\nhost: my-site.test:8080\r\n"
        self.assertEqual(sniff.parse_http_host(req), "my-site.test")

    def test_no_host(self):
        self.assertIsNone(sniff.parse_http_host(b"GET / HTTP/1.1\r\n\r\n"))


@unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
class TestParseUa(unittest.TestCase):
    def test_android_model(self):
        h = sniff.parse_ua("Mozilla/5.0 (Linux; Android 14; SM-G991B Build/UP1A) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36")
        self.assertEqual(h["os"], "Android 14")
        self.assertEqual(h["devtype"], "phone")
        self.assertEqual(h["model"], "SM-G991B")

    def test_windows(self):
        h = sniff.parse_ua("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        self.assertEqual(h["os"], "Windows 10.0")
        self.assertEqual(h["devtype"], "PC")

    def test_iphone(self):
        h = sniff.parse_ua("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) Safari/604.1")
        self.assertEqual(h["os"], "iOS 17.5")
        self.assertEqual(h["devtype"], "phone")

    def test_tool(self):
        self.assertEqual(sniff.parse_ua("curl/8.5.0")["devtype"], "tool")

    def test_garbage(self):
        self.assertIsNone(sniff.parse_ua("not-a-user-agent"))

    def test_parse_http_ua(self):
        req = b"GET / HTTP/1.1\r\nHost: x\r\nUser-Agent: curl/8.0\r\n"
        self.assertEqual(sniff.parse_http_ua(req), "curl/8.0")


class TestParseDhcp(unittest.TestCase):
    def _pkt(self, opts):
        p = b"\x01" + b"\x00" * 235 + b"\x63\x82\x53\x63"
        for code, data in opts:
            p += bytes([code, len(data)]) + data
        return p + b"\xff"

    def test_hostname_and_vendor(self):
        pkt = self._pkt([(12, b"galaxy-phone"), (60, b"dhcpcd-6.8.2")])
        h = sniff.parse_dhcp(pkt)
        self.assertEqual(h["hostname"], "galaxy-phone")
        self.assertEqual(h["os"], "Android/Linux")

    def test_windows_vendor(self):
        pkt = self._pkt([(60, b"MSFT 5.0")])
        self.assertEqual(sniff.parse_dhcp(pkt)["os"], "Windows")

    def test_not_request(self):
        pkt = b"\x02" + b"\x00" * 235 + b"\x63\x82\x53\x63-\xff"
        self.assertIsNone(sniff.parse_dhcp(pkt))

    def test_bad_option_gap(self):
        pkt = b"\x01" + b"\x00" * 235 + b"\x63\x82\x53\x63-\xff"
        self.assertIsNone(sniff.parse_dhcp(pkt))


class TestParseNbns(unittest.TestCase):
    def test_workstation_response(self):
        name = b"DESKTOP-7F3K2Q" + b" " * 3
        an_name = name + b"\x20" + b"\x00" * 15
        pkt = b"\x00\x00\x85\x00" + b"\x00\x00\x00\x01\x00\x00\x00\x00"
        pkt += an_name + b"\x00\x20\x00\x01" + b"\x00\x00\x00\x00" + b"\x00\x04" + b"\x0a\x00\x00\x01"
        h = sniff.parse_nbns(pkt)
        self.assertEqual(h["hostname"], "DESKTOP-7F3K2Q")

    def test_non_response(self):
        self.assertIsNone(sniff.parse_nbns(b"\x00" * 60))


class TestParseMdns(unittest.TestCase):
    def _txt(self, items):
        return b"".join(bytes([len(s)]) + s.encode() for s in items)

    def test_device_info_txt(self):
        buf = b"\x00\x00\x84\x00\x00\x00\x00\x01\x00\x00\x00\x00"
        buf += b"\x0c_device-info\x04_tcp\x05local\x00" + b"\x00\x10\x00\x01\x00\x00\x11\x94"
        strings = self._txt(["model=SM-X", "manufacturer=Samsung", "osvers=14"])
        buf += len(strings).to_bytes(2, "big") + strings
        h = sniff.parse_mdns(buf)
        self.assertEqual(h["model"], "SM-X")
        self.assertEqual(h["manufacturer"], "Samsung")
        self.assertEqual(h["osvers"], "14")

    def test_ptr_hostname(self):
        buf = b"\x00\x00\x84\x00\x00\x00\x00\x01\x00\x00\x00\x00"
        buf += b"\x08sm-n960n\x05local\x00" + b"\x00\x0c\x00\x01\x00\x00\x11\x00\x00\x02" + b"\xc0\x0c"
        h = sniff.parse_mdns(buf)
        self.assertEqual(h["hostname"], "sm-n960n")


class TestMdnsNoise(unittest.TestCase):
    def _store(self):
        return sniff.TrafficStore()

    def test_service_names_skipped(self):
        st = self._store()
        for name in ("_airplay._tcp.local", "_raop._tcp.local",
                     "_companion-link._tcp.local", "_device-info._tcp.local"):
            st.note("192.168.1.23", name)
        self.assertEqual(st.total_hits(), 0)

    def test_macbook_announce_skipped(self):
        st = self._store()
        st.note("192.168.1.23", "Example MacBook Pro._airplay._tcp.local")
        st.note("192.168.1.23", "lb._dns-sd._udp.0.1.168.192.in-addr.arpa")
        self.assertEqual(st.total_hits(), 0)

    def test_real_site_kept(self):
        st = self._store()
        st.note("192.168.1.23", "www.youtube.com")
        st.note("192.168.1.23", "push.apple.com")
        self.assertEqual(st.total_hits(), 2)
        self.assertEqual(len(st.snapshot()["192.168.1.23"]["sites"]), 2)


class TestTcpFp(unittest.TestCase):
    def test_apple(self):
        self.assertEqual(sniff.tcp_fp(64, 65535, 1460, 3), "Apple (macOS/iOS)")
        self.assertEqual(sniff.tcp_fp(64, 65535, 1440, 7), "Apple (macOS/iOS)")

    def test_linux(self):
        self.assertIn("Linux", sniff.tcp_fp(64, 64240, 1460, 8))
        self.assertIn("Linux", sniff.tcp_fp(64, 29200, 1460, 7))

    def test_windows(self):
        self.assertEqual(sniff.tcp_fp(128, 64240, 1460, 6), "Windows")
        self.assertIn("Windows", sniff.tcp_fp(110, 65535, None, None))

    def test_none(self):
        self.assertIsNone(sniff.tcp_fp(64, 0))


class TestIdentity(unittest.TestCase):
    def test_oui(self):
        self.assertEqual(sniff.oui_vendor("58:6b:14:11:22:33"), "Samsung")
        self.assertEqual(sniff.oui_vendor("b8:27:eb:aa:bb:cc"), "Raspberry Pi")
        self.assertEqual(sniff.oui_vendor("00:00:00:00:00:01"), "")

    def test_classify_device(self):
        self.assertEqual(sniff.classify_device("Samsung", "SM-G991B", "galaxy", "", ""), "Samsung Galaxy")
        self.assertEqual(sniff.classify_device("Apple", "", "", "", ""), "Apple device")
        self.assertEqual(sniff.classify_device("", "", "esp32-abc", "", ""), "ESP32 (IoT)")
        self.assertEqual(sniff.classify_device("", "", "", "Windows 10.0", ""), "PC")
        self.assertEqual(sniff.classify_device("", "", "desktop-ab12", "", ""), "Windows PC")

    def test_compose_os(self):
        self.assertEqual(sniff.compose_os({"os": "Windows 10.0"}), "Windows 10.0")
        self.assertEqual(sniff.compose_os({"model": "SM-G991B", "osvers": "14"}), "Android 14")
        self.assertEqual(sniff.compose_os({"model": "iPhone16,2", "osvers": "18.1"}), "iOS 18.1")
        self.assertEqual(sniff.compose_os({}), "")


class TestStoreIdentity(unittest.TestCase):
    def test_identify_merge_first_wins(self):
        st = sniff.TrafficStore()
        st.identify("1.1.1.1", {"hostname": "phone", "os": "Android 14"})
        st.identify("1.1.1.1", {"hostname": "other", "model": "SM-G991B"})
        v = st.snapshot()["1.1.1.1"]
        self.assertEqual(v["hostname"], "phone")
        self.assertEqual(v["os"], "Android 14")
        self.assertEqual(v["model"], "SM-G991B")

    def test_events_feed(self):
        st = sniff.TrafficStore()
        st.note("1.1.1.1", "a.com", "DNS")
        st.note("1.1.1.1", "b.com", "SNI")
        ev = st.drain_feed()
        self.assertEqual(len(ev), 2)
        self.assertEqual(ev[0][2:], ("a.com", "DNS"))
        self.assertEqual(st.drain_feed(), [])
        self.assertEqual(list(st.snapshot()), ["1.1.1.1"])

    def test_snapshot_identity_fields(self):
        st = sniff.TrafficStore()
        st.identify("1.1.1.1", {"hostname": "phone", "os": "Android 14"})
        v = st.snapshot()["1.1.1.1"]
        for k in ("mac", "vendor", "hostname", "os", "manufacturer", "model",
                  "osvers", "devtype", "last_seen", "sites"):
            self.assertIn(k, v)
    @unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
    def test_dns(self):
        pkt = IP(src="192.168.1.50", dst="192.168.1.1") / UDP(sport=5353, dport=53) / \
            DNS(qd=DNSQR(qname="example.com."))
        self.assertEqual(sniff.classify(pkt), ("192.168.1.50", "example.com"))

    @unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
    def test_tls(self):
        pkt = IP(src="192.168.1.50", dst="1.2.3.4") / TCP(sport=40000, dport=443) / \
            Raw(load=make_client_hello("secure.example"))
        self.assertEqual(sniff.classify(pkt), ("192.168.1.50", "secure.example"))

    @unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
    def test_http(self):
        req = b"GET / HTTP/1.1\r\nHost: www.example.com\r\n"
        pkt = IP(src="192.168.1.50", dst="1.2.3.4") / TCP(sport=40000, dport=80) / Raw(load=req)
        self.assertEqual(sniff.classify(pkt), ("192.168.1.50", "www.example.com"))

    @unittest.skipUnless(HAVE_SCAPY, "scapy not installed")
    def test_unrelated(self):
        pkt = IP(src="192.168.1.50", dst="1.2.3.4") / TCP(sport=40000, dport=22) / Raw(b"x")
        self.assertIsNone(sniff.classify(pkt))


class TestTrafficStore(unittest.TestCase):
    def test_aggregation(self):
        st = sniff.TrafficStore()
        st.note("1.1.1.1", "a.com")
        st.note("1.1.1.1", "a.com")
        st.note("1.1.1.1", "b.com")
        st.note("2.2.2.2", "a.com")
        snap = st.snapshot()
        self.assertEqual(snap["1.1.1.1"]["sites"]["a.com"]["n"], 2)
        self.assertEqual(snap["1.1.1.1"]["sites"]["b.com"]["n"], 1)
        self.assertEqual(snap["2.2.2.2"]["sites"]["a.com"]["n"], 1)

    def test_set_device(self):
        st = sniff.TrafficStore()
        st.set_device("1.1.1.1", "aa:bb:cc:dd:ee:ff", "ACME")
        snap = st.snapshot()
        self.assertEqual(snap["1.1.1.1"]["mac"], "aa:bb:cc:dd:ee:ff")
        self.assertEqual(snap["1.1.1.1"]["vendor"], "ACME")

    def test_total_hits(self):
        st = sniff.TrafficStore()
        st.note("1.1.1.1", "a.com")
        st.note("1.1.1.1", "a.com")
        st.note("1.1.1.1", "b.com")
        st.note("2.2.2.2", "a.com")
        self.assertEqual(st.total_hits(), 4)

    def test_clear_sites(self):
        st = sniff.TrafficStore()
        st.set_device("1.1.1.1", "aa:bb:cc:dd:ee:ff", "ACME")
        st.note("1.1.1.1", "a.com")
        st.clear_sites()
        snap = st.snapshot()
        self.assertEqual(snap["1.1.1.1"]["sites"], {})
        self.assertEqual(snap["1.1.1.1"]["mac"], "aa:bb:cc:dd:ee:ff")
        self.assertEqual(st.total_hits(), 0)


if __name__ == "__main__":
    unittest.main()
