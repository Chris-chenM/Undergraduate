from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm
from docx.enum.text import WD_TAB_ALIGNMENT,WD_TAB_LEADER
from docx.oxml.ns import qn
from PIL import Image
from io import BytesIO
folder=Path('实验过程')
template=Document(next(Path('参考资料').glob('*模板*.docx')))
doc=Document(folder/'报告.docx')
ps=doc.paragraphs
assert all(template.paragraphs[i].text==ps[i+1].text for i in range(37,56))
for i,n in enumerate([1,1,1,3,3,8,8,14,18,23,32,32,32,33,34,36]):
    p=ps[19+i]
    p.clear()
    tabs=p.paragraph_format.tab_stops
    tabs.clear_all()
    tabs.add_tab_stop(Cm(14.5),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
    p.add_run(template.paragraphs[18+i].text.split('\t')[0]+'\t'+str(n))
for i in (18,35):ps[i]._p.getparent().remove(ps[i]._p)
for i in (91,97):
    for run in ps[i].runs[1:]:
        run.clear()
ps[97].runs[0].text='PC1 与 PC2 同属 VLAN 10，预期互通。PC3 位于另一子网，未设网关，预期无法访问。'
ps[91].runs[0].text='六个拓扑使用 Cisco Packet Tracer 5.3.2、2960 交换机和 Router-PT 路由器。设备名均以姓名首字母和学号末两位 CZY45 开头，正文按设备后缀简称。'
exec((folder/'报告.py').read_text(encoding='utf8').split('def para',1)[1].split('def fig')[0].join(['def para','']))
exec('def code'+(folder/'报告.py').read_text(encoding='utf8').split('def code',1)[1].split('ps[56]')[0])
def pic(prefix,box,width,caption):
    a=Image.open(next((folder/'增强版').rglob(prefix+'-*.png'))).crop(box)
    b=BytesIO();a.save(b,'PNG');b.seek(0)
    p=doc.add_paragraph();p.alignment=1;p.paragraph_format.line_spacing=1;p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(b,width=Cm(width))
    p=doc.add_paragraph();p.alignment=1;p.add_run(caption).font.size=Pt(10)
def insert(i):
    body=doc._element.body
    for e in list(body)[start:-1]:ps[i]._p.addprevious(e)
start=len(doc._element.body)-1
title('企业增强网络（一）总部与分公司的地址规划',True)
para('实验 05 中三个部门各接一台主机。实验 06 将研发、市场和财务分布在两台交换机上，另设服务器区和分公司。部门与地址按下表重新分配。')
pic('00',(6,190,1260,880),14,'图 10i　两台交换机、三台路由器、七台主机和两台服务器')
table(['区域|终端地址（/24）|网关|接入端口','研发 VLAN 10|192.168.10.11、.12|192.168.10.1|两台交换机 Fa0/1','市场 VLAN 20|192.168.20.11、.12|192.168.20.1|两台交换机 Fa0/2','财务 VLAN 30|192.168.30.11、.12|192.168.30.1|两台交换机 Fa0/3','内部 VLAN 40|192.168.40.10|192.168.40.1|SW1 Fa0/4','分公司 PC7|192.168.50.2|192.168.50.1|R3 Fa0/0','外部 Server2|203.0.113.2|203.0.113.1|R2 Fa1/0'])
para('SW1 的 Fa0/23 与 SW2 的 Fa0/24 之间放行 VLAN 10、20、30。内部服务器只接在 SW1，因此只在 SW1 通向 R1 的 Fa0/24 上额外放行 VLAN 40。R1 用四个子接口分别作为网关。')
title('企业增强网络（二）验证分公司的双向路由',True)
para('R1 与 R2、R3 分别使用 10.0.12.0/30、10.0.13.0/30。R1 和 R3 开启 RIPv2 并关闭自动汇总。R3 宣告分公司网段和互联网络，R1 宣告总部各网段和互联网络。')
code('router rip\nversion 2\nno auto-summary\nnetwork 10.0.0.0\nnetwork 192.168.50.0')
pic('11',(28,529,1155,897),12.4,'图 10j　R1 经 10.0.13.2 学到分公司路由，管理距离为 120，跳数为 1')
pic('12',(28,529,1155,897),12.4,'图 10k　R3 经 10.0.13.1 学到总部四个 /24 网段')
pic('05b',(42,507,890,926),8.8,'图 10l　PC1 访问 PC7，四次请求收到三次回复，平均 107 ms')
para('R1 同时匹配分公司 /24 和默认路由，按最长前缀选择 R3。回包在 R3 匹配研发网段并交回 R1。两端路由表中的 R 标记说明了路由来源。')
title('企业增强网络（三）财务部的访问控制',True)
para('要求财务部能访问服务器，同时限制其访问研发网段。在 R1 的财务子接口入方向应用扩展访问控制列表，先拒绝指定网段组合，再允许其他流量。')
code('access-list 100 deny ip 192.168.30.0 0.0.0.255 192.168.10.0 0.0.0.255\naccess-list 100 permit ip any any\ninterface FastEthernet0/0.30\nip access-group 100 in')
pic('06',(40,208,950,660),12.6,'图 10m　PC3 访问研发 PC1 时，网关四次返回主机不可达')
pic('08',(42,207,882,930),10,'图 10n　同一台 PC3 访问内部与外部服务器，各收到四次回复')
para('两组成功测试排除了 PC3 完全断网的情况。ACL 对每个报文独立匹配。若研发先向财务发起 ping，财务返回研发的应答也会被过滤。这一反向场景仅为配置推断。')
title('企业增强网络（四）出口转换与连通性对照',True)
para('在 R2 将 Fa0/0 设为内部接口，Fa1/0 设为外部接口，添加经 10.0.12.1 返回 192.168.0.0/16 的汇总路由。PC1 访问 Server2 后立即查看转换表。')
code('access-list 1 permit 192.168.0.0 0.0.255.255\nip nat inside source list 1 interface FastEthernet1/0 overload\nend\nshow ip nat translations')
pic('09',(28,558,1140,903),14,'图 10o　R2 将 192.168.10.11 转换为 203.0.113.1，目的地址保持不变')
para('表中 ICMP 地址后的数字是回显标识符。下表统计目标回显应答，网关返回的不可达消息不计入成功次数。')
table(['测试方向|应答数 / 请求数|回复 TTL|验证内容','PC1 到网关|4 / 4|255|本地网关','PC1 到 PC4|4 / 4|128|跨交换机同 VLAN','PC1 到 PC2|3 / 4|127|跨部门转发','PC1 到 Server1|3 / 4|127|内部服务器','PC1 到 Server2|2 / 4，复测 4 / 4|126|出口地址转换','PC1 到 PC7|3 / 4|126|分公司路由','PC3 到 PC1|0 / 4|无回显|访问受限','PC3 到 Server1|4 / 4|127|允许内部访问','PC3 到 Server2|4 / 4|126|允许外部访问'])
para('首轮超时可能与地址解析或收敛时序有关，需同步抓包才能定位。外部服务器使用模拟地址，复测结果只说明当时可达，不能据此估算长期丢包率。')
insert(219)
start=len(doc._element.body)-1
title('解析程序的关键代码与边界测试',True)
para('实时模式用 Scapy 取出 IPv4 层。decode_ip 负责解析，parse_ip 负责显示。把两步分开后，可以直接给解析函数传入已知字节串，逐项核对返回值。')
code("""# IHL 以 32 位字为单位。先检查固定首部，再读取可变长度。
if len(data) < 20 or data[0] >> 4 != 4:
    return
header_size = (data[0] & 15) * 4
# 网络字节序，依次读出总长度、标识和分片字段
total, identification, fragment = struct.unpack('!HHH', data[2:8])
if not 20 <= header_size <= total <= len(data):
    return
flags = fragment >> 13      # 保留位、DF、MF
offset = fragment & 0x1fff  # 低 13 位，单位为 8 字节""")
para('在源代码目录执行 python test_ip.py，六组测试均通过。以下为人工构造的输入，用于验证解析逻辑，网卡实际捕获的数据见图 12 和图 13。')
table(['测试对象|输入条件|核对结果','ICMP|总长 60，协议号 1|地址、标识及长度一致','TCP|标志字段 0x4000|DF 为 1，偏移为 0','UDP 分片|分片字段 0x2003|MF 为 1，偏移 24 字节','选项与填充|IHL 为 6，末尾多 4 字节|首部 24，总长仍为 60','未知协议|协议号 253|保留编号，显示“其他”','无效输入|截断、版本错或长度冲突|跳过，不读取越界字段'])
para('复现实验时先执行 python ip_capture.py --list，核对当前网卡，再用下列命令开始监听，并在另一窗口发起三次回显。网关地址需随网络环境更新。')
code('python ip_capture.py WLAN 10.131.97.206 --icmp\nping -n 3 -l 32 -i 32 10.131.97.206')
para('程序只解析首部，不校验首部校验和，也不重组分片。超时未捕获时，应先核对接口、驱动权限和过滤条件。')
insert(239)
para('在企业网络中，单臂路由节省了物理接口，但四个 VLAN 的跨网段流量都经过同一条上联链路。增加接入交换机能扩展接入端口，却不能解除这条链路的带宽限制。若要决定是否采购三层交换机，我会先记录高峰期的接口利用率、丢包和时延，再比较设备投入和停机成本。')
doc.save(folder/'网络实验报告.docx')

