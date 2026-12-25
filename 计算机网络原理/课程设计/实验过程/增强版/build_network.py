"""生成 CZY45 科技公司增强版企业网（06）。

以 Packet Tracer 5.3.2 自带的 DHCP 示例为底层模板，克隆 PC/路由器/服务器，
再写入设备配置。生成结果用 Packet Tracer 5.3.2 实际打开并测试。
"""
from pathlib import Path
from copy import deepcopy
import re
import sys
import xml.etree.ElementTree as E

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "实验过程"))
from pt import files, read, save  # noqa: E402


def sample(stem):
    return read(next(f for f in files if f.stem == stem))


base = sample("DHCP")
devices = base.find("NETWORK/DEVICES")
links = base.find("NETWORK/LINKS")
templates = {
    "PC": deepcopy(devices[0]),
    "R": deepcopy(devices[1]),
    "Server": deepcopy(devices[2]),
    "SW": deepcopy(sample("linksys").find("NETWORK/DEVICES")[2]),
}
nodes = {n.findtext("NAME"): n for n in base.findall(".//NODE")}
physical = deepcopy(nodes["PC1"])
for name in ("Rack", "Table"):
    nodes[name].find("CHILDREN").clear()
devices.clear()
wire = deepcopy(links[0])
links.clear()
base.find("OPTIONS/RECENT_FILES").clear()
base.find("USER_PROFILE/NAME").text = "CZY45"
notes = base.find("PHYSICALWORKSPACE/NOTES")
note = deepcopy(notes[-1]) if len(notes) else None
notes.clear()

index = {}
fa = "FastEthernet"
MASK24 = "255.255.255.0"
MASK30 = "255.255.255.252"


def label(x, y, text):
    if note is None:
        return
    obj = deepcopy(note)
    for key, value in [("X", x), ("Y", y), ("Z", 40000 + len(notes)), ("TEXT", text)]:
        obj.find(key).text = str(value)
    notes.append(obj)


def add(name, x, y, ip="", gw="", config=None):
    kind = re.match("[a-zA-Z]+", name)[0]
    d = deepcopy(templates[kind])
    i = len(devices)
    index[name] = i
    devices.append(d)
    full = "CZY45-" + name
    d.find("ENGINE/NAME").text = full
    x = round(x * 0.71 + 12)
    y = round(y * 0.76 + 16)
    logical = d.find("WORKSPACE/LOGICAL")
    for key, value in [("X", x), ("Y", y), ("MEM_ADDR", 100000 + i), ("DEV_ADDR", 200000 + i)]:
        logical.find(key).text = str(value)
    pos = d.find("WORKSPACE/PHYSICAL")
    pos.text = pos.text.rsplit(",", 1)[0] + "," + full
    node = deepcopy(physical)
    node.find("NAME").text = full
    nodes["Table" if kind == "PC" else "Rack"].find("CHILDREN").append(node)
    for j, port in enumerate(d.findall("ENGINE/MODULE//PORT")):
        mac = f"0045.{i + 1:04X}.{j + 1:04X}"
        for tag in ["MACADDRESS", "BIA", "IPV6_DEFAULT_LINK_LOCAL", "IPV6_LINK_LOCAL"]:
            el = port.find(tag)
            if el is not None and el.text:
                el.text = mac if tag in ("MACADDRESS", "BIA") else f"FE80::245:{i + 1:X}FF:FE00:{j + 1:X}"
        if port.find("CHANNEL") is not None:
            port.find("CHANNEL").text = "0"
    if ip:
        label(x - 40, y + 50, ip)
        d.find(".//DHCP_CLIENT/PORT_DATA_MAP").clear()
        d.find("ENGINE/GATEWAY").text = gw
        d.find(".//DNS_CLIENT/SERVER_IP").text = ""
        p = d.findall("ENGINE/MODULE//PORT")[0]
        p.find("IP").text = ip
        p.find("SUBNET").text = MASK24
        if kind == "Server":
            d.find(".//DHCP_SERVER/ENABLED").text = "0"
            d.find(".//DHCP_SERVER/POOLS").clear()
        return

    assert config is not None, name
    # 与上一版生成脚本一致：路由器和交换机的桥 MAC/引擎地址要唯一，
    # 否则两台克隆的交换机会有相同的 STP Bridge ID，导致 Trunk 被阻塞。
    d.find("ENGINE/BUILD_IN_ADDR").text = f"0045.{i + 1:04X}.0000"
    lines = ["!", "version 12.2", "!", "hostname " + full, "!"]
    if kind == "SW":
        for v in (10, 20, 30, 40):
            E.SubElement(d.find("ENGINE/VLANS"), "VLAN", number=str(v), name="V" + str(v))
        for line in config:
            if line.startswith("interface "):
                lines.append(line)
            elif line == "exit":
                lines.append("!")
            else:
                lines.append(" " + line)
        lines.extend(["!", "line con 0", "!", "line vty 0 4", " login", "!", "end"])
    else:
        ports = d.findall("ENGINE/MODULE//PORT")
        for p in ports:
            p.find("POWER").text = "false"
            for key in ["IP", "SUBNET"]:
                if p.find(key) is not None:
                    p.find(key).text = ""
        current_name = None
        for line in config:
            if line.startswith("interface "):
                lines.append(line)
                current_name = line.split()[1]
                idx = int(re.match(r"FastEthernet(\d+)/", current_name).group(1))
                ports[idx].find("POWER").text = "true"
            elif line == "exit":
                lines.append("!")
            elif line.startswith("ip address"):
                lines.append(" " + line)
                # 仅物理口的地址写入端口对象；子接口地址由 PT 解析 running-config。
                if current_name and "." not in current_name:
                    idx = int(re.match(r"FastEthernet(\d+)/", current_name).group(1))
                    ports[idx].find("IP").text, ports[idx].find("SUBNET").text = line.split()[2:4]
            else:
                lines.append(" " + line)
        lines.extend(["!", "ip classless", "!", "line con 0", "!", "line vty 0 4", " login", "!", "end"])
    for key in ["RUNNINGCONFIG", "STARTUPCONFIG"]:
        cfg = d.find("ENGINE/" + key)
        cfg.clear()
        for line in lines:
            E.SubElement(cfg, "LINE").text = line


def connect(a, left, b, right, cross=False):
    link = deepcopy(wire)
    cable = link.find("CABLE")
    for j, (key, name, port) in enumerate([("FROM", a, left), ("TO", b, right)]):
        i = index[name]
        cable.find(key).text = str(i)
        cable.findall("PORT")[j].text = port
        cable.find(key + "_DEVICE_MEM_ADDR").text = str(200000 + i)
        cable.find(key + "_PORT_MEM_ADDR").text = str(300000 + 2 * len(links) + j)
    cable.find("TYPE").text = "eCrossOver" if cross else "eStraightThrough"
    links.append(link)


# ---------------------------------------------------------------------------
# 设备配置
# ---------------------------------------------------------------------------
def block(iface, commands):
    return [f"interface {iface}", *commands, "exit"]


sw1 = []
sw1 += block("FastEthernet0/1", ["switchport mode access", "switchport access vlan 10"])
sw1 += block("FastEthernet0/2", ["switchport mode access", "switchport access vlan 20"])
sw1 += block("FastEthernet0/3", ["switchport mode access", "switchport access vlan 30"])
sw1 += block("FastEthernet0/4", ["switchport mode access", "switchport access vlan 40"])
sw1 += block("FastEthernet0/23", ["switchport mode trunk", "switchport trunk allowed vlan 10,20,30"])
sw1 += block("FastEthernet0/24", ["switchport mode trunk", "switchport trunk allowed vlan 10,20,30,40"])

sw2 = []
sw2 += block("FastEthernet0/1", ["switchport mode access", "switchport access vlan 10"])
sw2 += block("FastEthernet0/2", ["switchport mode access", "switchport access vlan 20"])
sw2 += block("FastEthernet0/3", ["switchport mode access", "switchport access vlan 30"])
sw2 += block("FastEthernet0/24", ["switchport mode trunk", "switchport trunk allowed vlan 10,20,30"])

r1 = []
for vlan, ip in [(10, "192.168.10.1"), (20, "192.168.20.1"), (30, "192.168.30.1"), (40, "192.168.40.1")]:
    cmds = [f"encapsulation dot1Q {vlan}", f"ip address {ip} 255.255.255.0"]
    if vlan == 30:
        cmds.append("ip access-group 100 in")
    r1 += block(f"FastEthernet0/0.{vlan}", cmds)
r1 = block("FastEthernet0/0", ["no shutdown"]) + r1
r1 += block("FastEthernet1/0", ["ip address 10.0.12.1 255.255.255.252", "no shutdown"])
r1 += block("FastEthernet6/0", ["ip address 10.0.13.1 255.255.255.252", "no shutdown"])
r1 += [
    "access-list 100 deny ip 192.168.30.0 0.0.0.255 192.168.10.0 0.0.0.255",
    "access-list 100 permit ip any any",
    "router rip",
    " version 2",
    " no auto-summary",
    " network 10.0.0.0",
    " network 192.168.10.0",
    " network 192.168.20.0",
    " network 192.168.30.0",
    " network 192.168.40.0",
    " exit",
    "ip route 0.0.0.0 0.0.0.0 10.0.12.2",
]

r2 = []
r2 += block("FastEthernet0/0", ["ip address 10.0.12.2 255.255.255.252", "ip nat inside", "no shutdown"])
r2 += block("FastEthernet1/0", ["ip address 203.0.113.1 255.255.255.0", "ip nat outside", "no shutdown"])
r2 += [
    "access-list 1 permit 192.168.0.0 0.0.255.255",
    "ip nat inside source list 1 interface FastEthernet1/0 overload",
    "ip route 192.168.0.0 255.255.0.0 10.0.12.1",
]

r3 = []
r3 += block("FastEthernet0/0", ["ip address 192.168.50.1 255.255.255.0", "no shutdown"])
r3 += block("FastEthernet1/0", ["ip address 10.0.13.2 255.255.255.252", "no shutdown"])
r3 += [
    "router rip",
    " version 2",
    " no auto-summary",
    " network 10.0.0.0",
    " network 192.168.50.0",
    " exit",
    "ip route 0.0.0.0 0.0.0.0 10.0.13.1",
]

# 注释：r1 的 router rip 子命令在 PT 配置存储里通常保留一个空格缩进。
# 这里统一去掉前导空格，由后面的格式化逻辑加一个空格。
r1 = [x.strip() for x in r1]
r2 = [x.strip() for x in r2]
r3 = [x.strip() for x in r3]

# ---------------------------------------------------------------------------
# 添加设备
# ---------------------------------------------------------------------------
add("SW1", 320, 170, config=sw1)
add("SW2", 650, 170, config=sw2)
add("PC1", 80, 25, "192.168.10.11", "192.168.10.1")
add("PC2", 80, 140, "192.168.20.11", "192.168.20.1")
add("PC3", 80, 255, "192.168.30.11", "192.168.30.1")
add("Server1", 80, 380, "192.168.40.10", "192.168.40.1")
add("PC4", 900, 25, "192.168.10.12", "192.168.10.1")
add("PC5", 900, 140, "192.168.20.12", "192.168.20.1")
add("PC6", 900, 255, "192.168.30.12", "192.168.30.1")
add("R1", 485, 315, config=r1)
add("R2", 720, 325, config=r2)
add("Server2", 925, 390, "203.0.113.2", "203.0.113.1")
add("R3", 620, 405, config=r3)
add("PC7", 410, 405, "192.168.50.2", "192.168.50.1")

# ---------------------------------------------------------------------------
# 连线
# ---------------------------------------------------------------------------
connect("PC1", fa, "SW1", fa + "0/1")
connect("PC2", fa, "SW1", fa + "0/2")
connect("PC3", fa, "SW1", fa + "0/3")
connect("Server1", fa, "SW1", fa + "0/4")
connect("PC4", fa, "SW2", fa + "0/1")
connect("PC5", fa, "SW2", fa + "0/2")
connect("PC6", fa, "SW2", fa + "0/3")
connect("SW1", fa + "0/23", "SW2", fa + "0/24", True)
connect("SW1", fa + "0/24", "R1", fa + "0/0")
connect("R1", fa + "1/0", "R2", fa + "0/0", True)
connect("R2", fa + "1/0", "Server2", fa, True)
connect("R1", fa + "6/0", "R3", fa + "1/0", True)
connect("R3", fa + "0/0", "PC7", fa, True)

out = ROOT / "提交材料" / "302025315345计算机科学与技术03网络配置" / "06 企业增强网络.pkt"
# 拓扑图上的少量英文标注，坐标沿用 Packet Tracer 逻辑工作区坐标。
# 注：标注不能压住设备名称，所以只保留链路地址和 NAT 提示。
label(396, 218, "10.0.12.0/30")
label(342, 306, "10.0.13.0/30")
label(562, 322, "NAT/PAT")
save(base, out)
print("saved", out, "bytes", out.stat().st_size, "devices", len(devices), "links", len(links))
for n, i in index.items():
    print(n, i)
