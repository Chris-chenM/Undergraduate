"""安装 Scapy 后运行 python ip_capture.py，可在另一窗口 ping 网关。"""
import socket
import sys
import struct
from scapy.all import IP, sniff, conf


def parse_ip(data):
    # IPv4 首部至少有 20 字节，首字节的高四位表示版本。
    if len(data) < 20 or data[0] >> 4 != 4:
        return
    header_size = (data[0] & 15) * 4
    # ! 表示按网络字节序读取，H 表示两个字节的无符号整数。
    total, identification, fragment = struct.unpack('!HHH', data[2:8])
    if not 20 <= header_size <= total <= len(data):
        return
    flags = fragment >> 13
    offset = fragment & 0x1fff
    protocol = {1: 'ICMP', 6: 'TCP', 17: 'UDP'}.get(data[9], '其他')
    print(f'版本号 {data[0] >> 4}    首部长度 {header_size} 字节    总长度 {total} 字节')
    print(f'标识 {identification}    标志位 {flags:03b}    片偏移 {offset}（{offset * 8} 字节）')
    print(f'协议 {protocol} ({data[9]})    TTL {data[8]}')
    print('源地址', socket.inet_ntoa(data[12:16]), '  目的地址', socket.inet_ntoa(data[16:20]))
    print('-' * 54)


def show_packet(packet):
    parse_ip(bytes(packet[IP]))


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'WLAN'
    interface = conf.ifaces.dev_from_name(name)
    # 可选的第二个参数用于只观察指定主机的通信。
    peer = sys.argv[2] if len(sys.argv) > 2 else None
    print('网卡', interface.name, interface.ip, '等待 IPv4 数据包……')
    packets = sniff(iface=interface, promisc=False, timeout=15, count=6,
                    filter='ip host ' + socket.gethostbyname(peer) if peer else 'ip',
                    lfilter=lambda packet: IP in packet, prn=show_packet)
    print('共捕获', len(packets), '个 IPv4 包')
