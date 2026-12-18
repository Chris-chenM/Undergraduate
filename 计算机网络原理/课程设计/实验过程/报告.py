from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm
from docx.oxml.ns import qn
from copy import deepcopy
folder=Path('实验过程')
doc=Document(next(Path('参考资料').glob('*模板*')))
ps=doc.paragraphs
for i,value in [(10,'302025315345'),(11,'陈志宇'),(12,'计算机科学与技术03'),(14,'2026 年 12 月 25 日')]:
    runs=[r for r in ps[i].runs if r.underline]
    for r in runs:
        r.text=''
    runs[0].text='   '+value+'   '
for p in ps[57:]:
    p._p.getparent().remove(p._p)
for t in doc.tables:
    t._tbl.getparent().remove(t._tbl)
def heading(i,page=False):
    p=ps[i]
    doc._element.body.insert(-1,p._p)
    p.paragraph_format.page_break_before=page
    p.paragraph_format.keep_with_next=True
def para(text,bold=False,code=False):
    p=doc.add_paragraph()
    f=p.paragraph_format
    f.line_spacing=1.28
    f.space_after=Pt(6)
    f.first_line_indent=Pt(0 if bold or code else 24)
    r=p.add_run(text)
    r.font.size=Pt(10 if code else 12)
    r.font.name='Consolas' if code else 'Times New Roman'
    r.bold=bold
    r._element.rPr.rFonts.set(qn('w:eastAsia'),'黑体' if bold else '宋体')
    return p
def title(s,page=False):
    p=para(s,True)
    p.paragraph_format.page_break_before=page
def fig(name,caption):
    p=doc.add_paragraph()
    p.alignment=1
    p.paragraph_format.line_spacing=1
    p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(folder/(name+'.png')),width=Cm(14.5))
    p=doc.add_paragraph()
    p.alignment=1
    p.add_run(caption).font.size=Pt(10)
def code(s):
    para(s,code=True)
def table(rows):
    t=doc.add_table(rows=0,cols=len(rows[0].split('|')))
    t.style='Table Grid'
    for i,row in enumerate(rows):
        for cell,value in zip(t.add_row().cells,row.split('|')):
            p=cell.paragraphs[0]
            p.paragraph_format.line_spacing=1.1
            p.paragraph_format.space_after=Pt(3)
            r=p.add_run(value)
            r.font.size=Pt(10.5)
            r.bold=i==0
ps[56].paragraph_format.page_break_before=True
heading(57)
title('（1）用 ipconfig 确定实验网卡')
para('电脑中同时有无线网卡和虚拟网卡。我先运行 ipconfig /all，找到正在连接的 WLAN。它的 IPv4 地址是 10.131.97.249，掩码是 255.255.255.0。把地址和掩码按位相与得到 10.131.97.0，因此网关 10.131.97.206 与本机在同一网段。以下命令图截取自本机运行日志，长表只选取与实验有关的行。')
fig('参数','图 1　WLAN 参数及有线接口的 DHCP 操作记录')
para('我对断开的有线接口执行了 /release 和 /renew。两次都提示媒体已断开，因此没有观察到租约变化。正常情况下，前者释放 DHCP 租约，后者请求续租，得到的地址有可能与原来相同。')
title('（2）查看 DNS 缓存并测试名称注册',True)
code('ipconfig /displaydns\nipconfig /registerdns\nipconfig /flushdns')
fig('DNS','图 2　DNS 记录、注册请求及刷新结果')
para('在普通终端中执行时系统提示需要提升权限。换到管理员终端后，缓存中能看到 cloud.huawei.com 的 AAAA 记录，其生存时间还剩 26 秒。AAAA 记录对应 IPv6 地址。')
para('执行 /registerdns 后，系统提示已启动注册，是否注册成功还要查看事件日志。/flushdns 返回已成功刷新 DNS 解析缓存，下一次查询可能需要重新向 DNS 服务器请求结果。')
title('（3）用 ping 和 tracert 测试网关',True)
para('为了把无线链路问题和外部网络问题分开，我先测默认网关。-n 3 指定发送三次，-l 32 指定每次携带 32 字节数据，-i 32 设置请求包的初始 TTL。')
fig('连通','图 3　同一目标的回显测试和路径跟踪')
para('三次往返时间分别为 6、2、3 ms，命令显示平均 3 ms，丢包率为 0%。回复中的 TTL 是 64。它来自网关发回的应答包，和我设置的请求 TTL 分属不同的数据包。')
para('tracert 加 -d 跳过名称解析，-h 4 最多探测四跳，-w 500 将每次等待设为 500 ms。第一跳就到达目标，符合网关与电脑直连的情况。这次测试能说明到网关可达，访问外网还要检查上游路由和域名解析。')
title('（4）用 netstat 查看连接和接口统计',True)
fig('连接','图 4　监听端口、TCP 状态以及每两秒采样的字节计数')
para('netstat -an 用数字显示地址和端口。TCP 的 LISTENING 表示等待建立连接。UDP 没有建立连接的握手过程，所以结果中没有对应的 TCP 状态。使用 -p tcp -n 可以单独查看 TCP 连接。')
para('本机端口 50157 的连接处于 ESTABLISHED，端口 49667 对应的连接处于 TIME_WAIT，说明后者已经进入关闭后的等待阶段。')
para('netstat -e 显示接口的累计收发量。加上间隔参数 2 后，每两秒重新输出一次。比较相邻两行 Bytes 的差值，再除以 2，才能估计该时间段内每秒传输的字节数。')
title('（5）ARP 缓存与路由表',True)
para('执行 arp -a 后，在网关地址旁边看到了动态学习到的 MAC 地址。为了观察静态项，我选用测试地址 192.0.2.45，指定本机 WLAN 接口，添加后查询，再删除并复查。')
code('arp -s 192.0.2.45 02-00-00-00-00-45 10.131.97.249\narp -a 192.0.2.45\narp -d 192.0.2.45 10.131.97.249')
fig('表项','图 5　网关映射、临时静态项和主机路由的变化')
code('route add 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 45\nroute change 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 50\nroute delete 192.0.2.45 mask 255.255.255.255 10.131.97.206')
para('route print -4 中有两条活动默认路由，其中 WLAN 对应的跃点数较小。实验添加的 /32 路由只匹配一个地址。将 metric 从 45 改成 50，显示值从 80 变成 85，差值都是 5。显示值还计入了接口度量。删除后按目标查询，活动路由为空。')
heading(59,True)
heading(60)
para('设备统一使用 CZY45 前缀，图中省略前缀。选用 2960 交换机和 2911 路由器。以下五项为设计与预期结果，尚待 Packet Tracer 上机验证。')
title('（1）单交换机按端口划分 VLAN')
fig('单机','图 6　单交换机拓扑设计，V10 表示 VLAN 10')
table(['端口|主机|VLAN|主机地址（/24）','Fa0/1、Fa0/2|PC1、PC2|10|192.168.10.1、.2','Fa0/3、Fa0/4|PC3、PC4|20|192.168.20.1、.2','Fa0/5、Fa0/6|PC5、PC6|30|192.168.30.1、.2'])
para('主机网关留空。进入特权模式和全局配置模式，修改设备名，创建 VLAN，再将接入端口划入相应 VLAN。以第一组为例。')
code('enable\nconfigure terminal\nhostname CZY45-SW1\nvlan 10\nexit\ninterface range fa0/1 - 2\nswitchport mode access\nswitchport access vlan 10\nend\nshow vlan brief')
para('预期 PC1 能 ping 通 PC2。PC1 与 PC3 分属两个网段且没有网关，预期无法互通。为单独验证二层隔离，可临时把 PC3 改为 192.168.10.3/24，保持 VLAN 20，观察 ARP 请求是否到达 PC3，随后恢复原地址。')
title('（2）跨交换机划分 VLAN',True)
fig('跨机','图 7　两台交换机之间由 G0/1 连接')
table(['VLAN|SW1 主机|SW2 主机|两端接入口','10|PC1　192.168.10.1|PC4　192.168.10.2|Fa0/1','20|PC2　192.168.20.1|PC5　192.168.20.2|Fa0/2','30|PC3　192.168.30.1|PC6　192.168.30.2|Fa0/3'])
para('两端都创建三个 VLAN，主机仍用 /24 掩码。交换机之间只有一根连线，采用 Trunk 携带不同 VLAN 的帧。两端的互联口都使用下列配置。')
code('interface g0/1\nswitchport mode trunk\nswitchport trunk allowed vlan 10,20,30\nend\nshow interfaces trunk\nshow vlan brief')
para('依次测试 PC1 到 PC4、PC2 到 PC5、PC3 到 PC6，预期三组都能互通。如果只有第三组不通，先检查两端有没有创建 VLAN 30，再看 Fa0/3 的归属和 Trunk 允许列表。若三组全部失败，先检查互联口状态。')
heading(61,True)
fig('静态','图 8　四台路由器串联的静态路由设计')
para('PC1 为 192.168.10.2/24，PC2 为 192.168.40.2/24，默认网关均取各自网段的 .1。路由器间每段只用两个地址，选择 /30 掩码。')
table(['设备|G0/0|G0/1','R1|192.168.10.1/24|10.0.12.1/30','R2|10.0.12.2/30|10.0.23.1/30','R3|10.0.23.2/30|10.0.34.1/30','R4|10.0.34.2/30|192.168.40.1/24'])
para('使用 hostname 修改路由器名。为接口设置地址，再用 no shutdown 启用。R2 位于中间，去左右两边需要不同的下一跳。')
code('hostname CZY45-R2\ninterface g0/0\nip address 10.0.12.2 255.255.255.252\nno shutdown\nexit\ninterface g0/1\nip address 10.0.23.1 255.255.255.252\nno shutdown\nexit\nip route 192.168.10.0 255.255.255.0 10.0.12.1\nip route 192.168.40.0 255.255.255.0 10.0.23.2')
table(['路由器|去 PC1 网段|去 PC2 网段','R1|直连|10.0.12.2','R2|10.0.12.1|10.0.23.2','R3|10.0.23.1|10.0.34.2','R4|10.0.34.1|直连'])
para('用 show ip route 检查 C 和 S 条目。即使请求到达 PC2，若 R4 缺少到 PC1 的路由，应答也无法返回。两端都要测试 ping。')
heading(62,True)
fig('动态','图 9　RIPv2 的两条候选路径')
para('新建独立拓扑，沿用图 8 的地址，另外将 R1、R4 的 G0/2 相连，地址分别为 10.0.14.1/30 和 10.0.14.2/30。各路由器只配置直连地址和 RIPv2，避免先前的静态路由影响观察。')
code('router rip\nversion 2\nno auto-summary\nnetwork 10.0.0.0\nnetwork 192.168.10.0\nend\nshow ip route\nshow ip protocols')
para('上面是 R1 的命令。R2 和 R3 只需宣告 10.0.0.0，R4 还要宣告 192.168.40.0。关闭自动汇总后可以在更新中保留各个子网。')
table(['观察位置|目标网段|预期下一跳','R1|192.168.40.0/24|10.0.14.2','R2|192.168.10.0/24|10.0.12.1','R3|192.168.40.0/24|10.0.34.2','R4|192.168.10.0/24|10.0.14.1'])
para('先在 PC1 执行 tracert 192.168.40.2。RIP 按跳数选路，预计经 R1、R4 到达 PC2。将 R1 的 G0/2 关闭，等待收敛后再跟踪，预期路径改为 R1、R2、R3、R4。恢复接口后再次查看 R1 到目的网段的路由。')
heading(63,True)
fig('企业','图 10　三个部门通过单臂路由互联，R2 连接模拟外网')
table(['部门|VLAN|主机地址|网关','行政部|10|192.168.10.2|192.168.10.1','财务部|20|192.168.20.2|192.168.20.1','技术部|30|192.168.30.2|192.168.30.1'])
para('三个部门各用一个 /24 网段。SW1 的 G0/1 接 R1 的 G0/0。R1 在同一物理接口上划出三个子接口，分别作为各部门网关。这样可以少占两个物理接口，但部门间流量共用一条链路。')
code('interface g0/0\nno shutdown\nexit\ninterface g0/0.10\nencapsulation dot1Q 10\nip address 192.168.10.1 255.255.255.0\nexit\nip route 0.0.0.0 0.0.0.0 10.0.12.2')
para('R1 和 R2 的互联地址分别为 10.0.12.1/30 和 10.0.12.2/30。外部服务器为 203.0.113.2/24，网关为 203.0.113.1。R2 为三个内部网段分别添加经 10.0.12.1 的回程路由。')
para('从行政部先 ping 自己的网关，再测试财务部、技术部和外部服务器。若部门间能通信而外部访问失败，重点检查 R1 的默认路由、R2 的回程路由及服务器网关。')
heading(64,True)
heading(65)
para('实验环境为 Windows 11、Python 3、Scapy 2.8.0 和 WinPcap 4.1.3。第一次程序自动选中了 Radmin VPN，15 秒内读到 0 个 IPv4 包。根据 ipconfig 的结果改用 WLAN 后，程序捕获到 6 个包。')
code('python -m pip install scapy==2.8.0\npython ip_capture.py WLAN 10.131.97.206')
heading(66)
para('Scapy 负责从网卡读取数据，我把 IPv4 层转为字节串，按下表从第 0 字节开始读取。多字节整数采用网络字节序，高字节在前。')
table(['字节位置|字段|作用','0|版本、首部长度|高 4 位为版本，低 4 位乘 4 得字节数','1|区分服务与拥塞通知|表示业务类别和拥塞信息','2～3|总长度|首部和数据之和，单位为字节','4～5|标识|用于分片重组','6～7|标志、片偏移|高 3 位为标志，低 13 位表示偏移','8|TTL|转发时递减，防止无限循环','9|协议|1 为 ICMP，6 为 TCP，17 为 UDP','10～11|首部校验和|检查首部传输差错','12～15|源地址|发送方 IPv4 地址','16～19|目的地址|接收方 IPv4 地址','20 起（可选）|选项与填充|首部超过 20 字节时存在'])
heading(67,True)
fig('流程','图 11　抓包与解析流程')
para('程序以非混杂模式监听，默认最多抓取 6 个 IPv4 包，15 秒后超时。指定目标地址时，只保留与该地址有关的 IPv4 包。遇到长度不足 20 字节、版本不对或首部长度异常的数据就跳过。')
code("total, identification, fragment = struct.unpack('!HHH', data[2:8])\nflags = fragment >> 13\noffset = fragment & 0x1fff")
para('标志位和片偏移合在两个字节里。将这个数右移 13 位就只剩下最高的三位。与 0x1fff 做按位与，能取出低 13 位。片偏移以 8 字节为单位，乘 8 后才是该片数据在原始数据中的起始字节位置。')
heading(68,True)
para('在运行抓包程序后，向网关发送三个带 32 字节数据的回显请求。共捕获六个 ICMP 包，图中选出第一对请求和应答。')
fig('ICMP','图 12　抓包程序输出的 ICMP 请求与应答')
para('请求从 10.131.97.249 发往 10.131.97.206，应答的源地址和目的地址正好互换。请求 TTL 为 32，应答 TTL 为 64。总长度为 60 字节，其中 IPv4 首部 20 字节，ICMP 首部 8 字节，剩余 32 字节与 ping 的参数一致。')
fig('WLAN','图 13　未限定对端时捕获的两个 TCP 包')
para('这两个包的协议号是 6，总长度分别为 1420 和 192 字节。标志 010 的中间一位 DF 为 1，表示禁止分片，最低位 MF 为 0，片偏移也是 0。')
heading(70,True)
para('这次实验中，我花时间最多的是确认数据经过哪张网卡。第一次抓包时程序能运行，却一直没有输出。我原本以为是解析函数写错了，后来对照网卡名称和 IP 地址，发现选中的接口是虚拟网卡。指定 WLAN 后，才看到了实际的数据。以后遇到类似问题，我会先确认网卡和目标地址，再检查代码。')
para('刚开始我把 ping 显示的 32 字节当成了整个 IP 包的长度。抓包结果显示 60 字节，把两个首部的长度加进去，两个结果就能对应起来。请求和应答的 TTL 也能从同一组数据中分别读到。')
para('设计路由时，我先按 PC1 到 PC2 的方向写出每个下一跳，再从 PC2 往回检查。这样可以发现只考虑去程时容易漏掉的路由。后续上机验证时，需要把每台路由器上的实际路由表与设计表逐项对照，特别要观察断开短路径后 RIP 的收敛过程。')
doc.core_properties.author='陈志宇'
from docx.oxml import OxmlElement
footer=doc.sections[-1].footer
footer.is_linked_to_previous=False
for child in list(footer._element):
    footer._element.remove(child)
page=footer.add_paragraph()
page.alignment=1
field=OxmlElement('w:fldSimple')
field.set(qn('w:instr'),'PAGE')
page._p.append(field)
doc.save(folder/'报告.docx')
