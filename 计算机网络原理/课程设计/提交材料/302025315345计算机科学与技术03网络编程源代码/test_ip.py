"""纯标准库离线测试。每个用例从 IPv4 层开始，不要求抓包驱动。"""
import unittest
from ip_capture import decode_ip

BASE = bytes.fromhex("45 00 00 3c 12 34 00 00 20 01 00 00 c0 00 02 01 c6 33 64 02") + bytes(40)


class IPv4Test(unittest.TestCase):
    def test_icmp(self):
        self.assertEqual(decode_ip(BASE), dict(version=4, header_size=20, total=60,
            identification=4660, flags=0, offset=0, protocol="ICMP", number=1,
            ttl=32, src="192.0.2.1", dst="198.51.100.2"))

    def test_df_tcp(self):
        pkt = bytearray(BASE)
        pkt[6], pkt[9] = 64, 6
        info = decode_ip(pkt)
        self.assertEqual((info["flags"], info["protocol"]), (2, "TCP"))

    def test_udp_fragment(self):
        pkt = bytearray(BASE)
        pkt[6:8], pkt[9] = bytes.fromhex("20 03"), 17
        info = decode_ip(pkt)
        self.assertEqual((info["flags"], info["offset"] * 8, info["protocol"]), (1, 24, "UDP"))

    def test_options_and_padding(self):
        info = decode_ip(b"F" + BASE[1:] + bytes(4))
        self.assertEqual((info["header_size"], info["total"]), (24, 60))

    def test_unknown_protocol(self):
        self.assertEqual(decode_ip(BASE[:9] + bytes([253]) + BASE[10:])["protocol"], "其他")

    def test_invalid_headers(self):
        for pkt in (BASE[:19], BASE[:-1], b"e"+BASE[1:], b"D"+BASE[1:],
                    bytes.fromhex("46000014")+BASE[4:]):
            with self.subTest(header=pkt[:4]):
                self.assertIsNone(decode_ip(pkt))


if __name__ == "__main__":
    unittest.main(verbosity=2)
