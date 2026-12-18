from pathlib import Path
from PIL import Image
folder=Path('实验过程')
src=(folder/'报告.py').read_text(encoding='utf8')
src=src.replace('2911','Router-PT').replace('以下五项为设计与预期结果，尚待 Packet Tracer 上机验证。','五个拓扑均在 Cisco Packet Tracer 5.3.2 中打开。各节列出配置方案及实测截图。')
src=src.replace('两台交换机之间由 G0/1','两台交换机之间由 Fa0/24').replace('SW1 的 G0/1','SW1 的 Fa0/24').replace('interface g0/1\\nswitchport','interface fa0/24\\nswitchport')
for a,b in [('G0/2','Fa6/0'),('G0/1','Fa1/0'),('G0/0','Fa0/0'),('g0/0','fa0/0'),('g0/1','fa1/0')]:
    src=src.replace(a,b)
src=src.replace('后续上机验证时，需要把每台路由器上的实际路由表与设计表逐项对照，特别要观察断开短路径后 RIP 的收敛过程。','我在 R1 上查到 RIP 路由后，又用 PC1 跟踪路径。看到第二跳正好是路由表里的下一跳地址，我才把路由表中的数字和实际走过的线路对应起来。')
def crop(name,box):
    Image.open(folder/(name+'.jpg')).crop(box).save(folder/(name+'.png'))
def insert(before,number,label,detail,analysis):
    key='t'+str(number)
    crop(key,(28,268 if number!=3 else 468,1410,960 if number!=3 else 824))
    addition=f"title('仿真实测　{label}',True)\nfig('{key}','图 {number+5}a　{label}拓扑')\n"
    for name,capt,box in detail:
        crop(name,box)
        addition+=f"fig('{name}','图 {number+5}{'bc'[detail.index((name,capt,box))]}　{capt}')\n"
    srcpart=addition+f"para('{analysis}')\n"
    return src.replace(before,srcpart+before)
src=insert("title('（2）跨交换机",1,'单交换机 VLAN',[('v1','SW1 的端口与 VLAN 对应关系',(30,355,1218,846))],'执行 show vlan brief 后，V10、V20、V30 均显示 active。Fa0/1 和 Fa0/2 在 VLAN 10，Fa0/3 和 Fa0/4 在 VLAN 20，Fa0/5 和 Fa0/6 在 VLAN 30。其余未分配端口仍在默认 VLAN 中。')
src=insert('heading(61,True)',2,'跨交换机 VLAN',[('v2','SW2 接入口和 Trunk 的运行状态',(30,283,1218,900))],'在 SW2 上执行 show interfaces trunk。Fa0/24 显示 trunking，封装方式为 802.1Q。允许通过、已激活和处于生成树转发状态的 VLAN 列表都是 10、20、30。')
src=insert('heading(62,True)',3,'静态路由',[('r3','中间路由器 R2 的路由表',(30,313,1218,894))],'R2 有两个直接相连的网段。到左侧主机网段的静态路由经 10.0.12.1，到右侧的经 10.0.23.2。两条记录都以 S 开头，和设计表中 R2 的两个下一跳一致。')
for n in [4,5]:
    crop('t'+str(n),(30,280,1400,945))
src=insert('heading(63,True)',4,'RIPv2 选路',[('r4','R1 的 RIP 路由和下一跳',(30,610,1200,890)),('trace','PC1 到 PC2 的路径跟踪',(37,253,1200,563))],'R1 到 192.168.40.0/24 的记录为 R，方括号中的 120 是管理距离，1 是跳数。路径跟踪依次显示 192.168.10.1、10.0.14.2 和 192.168.40.2，确认经过 R1、R4 到达 PC2。第三跳有一次探测超时，后两次收到回复。')
src=insert('heading(64,True)',5,'企业网络',[('r5','R1 的三个直连部门网段及默认路由',(30,610,1200,888)),('trace5','行政部 PC1 到外部服务器的路径',(37,248,1200,564))],'R1 上的三个 /24 网段分别对应三个子接口，默认路由指向 10.0.12.2。PC1 的跟踪结果依次出现本部门网关、R2 和服务器 203.0.113.2。尽管有个别探测超时，最终收到了服务器的回复。')
exec(compile(src,'报告.py','exec'))

