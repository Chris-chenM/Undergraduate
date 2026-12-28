"""安装 Scapy 后运行 python ip_capture.py，可在另一窗口 ping 网关。"""
import socket
import argparse
import struct



def decode_ip(data):
    """只读 IPv4 数据报，忽略链路填充。截断或非法长度返回 None。"""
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
    return dict(version=data[0] >> 4, header_size=header_size, total=total,
                identification=identification, flags=flags, offset=offset,
                protocol=protocol, number=data[9], ttl=data[8],
                src=socket.inet_ntoa(data[12:16]), dst=socket.inet_ntoa(data[16:20]))


def parse_ip(data):
    fields = decode_ip(data)
    if fields is None:
        return
    print('版本号 {version}    首部长度 {header_size} 字节    总长度 {total} 字节'.format(**fields))
    print('标识 {identification}    标志位 {flags:03b}    片偏移 {offset}（{byte} 字节）'.format(
        byte=fields['offset'] * 8, **fields))
    print('协议 {protocol} ({number})    TTL {ttl}'.format(**fields))
    print('源地址 {src}    目的地址 {dst}'.format(**fields))
    print('-' * 54)


def show_packet(packet):
    from scapy.layers.inet import IP
    if IP in packet:
        parse_ip(bytes(packet[IP]))


def main():
    parser = argparse.ArgumentParser(description="IPv4 报文解析 | 默认 WLAN，最多 6 包或 15 秒")
    parser.add_argument("interface", nargs="?", default="WLAN", help="网卡名称")
    parser.add_argument("peer", nargs="?", help="对端 IPv4 地址或主机名")
    parser.add_argument("--list", action="store_true", help="列出网卡")
    parser.add_argument("--icmp", action="store_true", help="仅捕获 ICMP")
    parser.add_argument("--demo", action="store_true", help="离线解析构造样例")
    args = parser.parse_args()
    if args.demo:
        print("离线构造样例 | UDP 分片，非实时抓包")
        parse_ip(bytes.fromhex("45 00 00 1c 12 34 20 03 40 11 5c 63 c0 00 02 01 c6 33 64 02") + bytes(8))
        return 0
    try:
        from scapy.all import IP, conf, sniff
    except ImportError:
        parser.error("请先执行 python -m pip install scapy==2.8.0")
    if args.list:
        for dev in conf.ifaces.values():
            print(dev.name, dev.ip)
        return 0
    try:
        nic = conf.ifaces.dev_from_name(args.interface)
        rule = "icmp" if args.icmp else "ip"
        if args.peer:
            rule += " and host " + socket.gethostbyname(args.peer)
        print("网卡", nic.name, nic.ip, "过滤条件", rule, flush=True)
        packets = sniff(iface=nic, promisc=False, timeout=15, count=6, filter=rule,
                        lfilter=lambda packet: IP in packet, prn=show_packet)
    except Exception as exc:
        parser.error(f"{exc}。请用 --list 核对网卡，检查对端地址、抓包驱动及权限。")
    print("共捕获", len(packets), "个 IPv4 包")
    if not packets:
        print("请确认流量经过所选网卡，在监听开始后再 ping 当前网关。")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
