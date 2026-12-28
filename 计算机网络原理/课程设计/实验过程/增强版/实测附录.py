from pathlib import Path
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor
import fitz
for n,f in [('body','simsun.ttc'),('head','simhei.ttf')]:
    pm.registerFont(TTFont(n,'C:/Windows/Fonts/'+f))
folder=Path('实验过程/增强版')
out=next(Path('提交材料').glob('*配置'))/'06 企业增强网络实测附录.pdf'
c=Canvas(str(out),pagesize=(595,842))
c.setTitle('企业增强网络实测附录 | 陈志宇')
navy='#132D47';teal='#006E70'
def line(t,y,x=43,size=11,font='body',color=navy):
    assert x+pm.stringWidth(t,font,size)<580,t
    c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,842-y,t)
def rect(y,h,col):
    c.setFillColor(HexColor(col));c.rect(43,842-y-h,509,h,stroke=0,fill=1)
def page(i,t):
    if i>1:c.showPage()
    line('计算机网络课程设计   /   2.2.4 网络集成设计附录',44,43,10,'head',teal)
    line('实验 06    /    0%d'%i,44,462,10,'head',teal)
    rect(55,1,teal);line(t,95,43,22,'head')
    rect(788,1,'#CADBDD');line('陈志宇    302025315345    计算机科学与技术03',810,43,9)
    line('Packet Tracer 5.3.2',810,448,9)
def para(y,*rows):
    for j,t in enumerate(rows):line(t,y+j*19)
def sub(y,t):line(t,y,43,14,'head',teal)
def fig(prefix,box,y,h,caption):
    a=Image.open(next(folder.rglob(prefix+'-*.png'))).crop(box)
    w=min(509,h*a.width/a.height);h=w*a.height/a.width
    c.drawImage(ImageReader(a),(595-w)/2,842-y-h,w,h)
    line(caption,y+h+16,43,10,'head',teal)
def table(y,rows,widths,step=28):
    for j,row in enumerate(rows):
        rect(y+j*step,step,navy if not j else ('#E7F2F3' if j%2 else '#F3F6FA'))
        for x,t in zip(widths,row.split('|')):
            line(t,y+j*step+step/2+4,x,10,'head' if not j else 'body','#FFFFFF' if not j else navy)
page(1,'总部、分公司与模拟外网的互联')
para(125,'实验 05 验证了单臂路由和静态回程。本实验重新划分部门，增加第二台交换机、分公司和',
'独立服务器区，分别验证跨交换机通信、分支选路、财务访问限制和边界地址转换。')
fig('00',(6,190,1260,880),163,277,'图 A1   实验 06 拓扑。14 台设备均以 CZY45 命名，图中虚线连接两台接入交换机。')
sub(494,'地址与端口规划')
table(510,['区域|终端地址|网关|接入位置','研发 / VLAN 10|192.168.10.11、.12|192.168.10.1|SW1、SW2 Fa0/1','市场 / VLAN 20|192.168.20.11、.12|192.168.20.1|SW1、SW2 Fa0/2','财务 / VLAN 30|192.168.30.11、.12|192.168.30.1|SW1、SW2 Fa0/3','内部 / VLAN 40|192.168.40.10|192.168.40.1|SW1 Fa0/4','分公司|192.168.50.2|192.168.50.1|R3 Fa0/0','模拟外网|203.0.113.2|203.0.113.1|R2 Fa1/0'],[53,166,310,423],26)
para(723,'各终端使用 /24 掩码。SW1 的 Fa0/23 与 SW2 的 Fa0/24 仅传递 VLAN 10、20、30。',
'内部服务器只接在 SW1 上，因此只需在 SW1 通向 R1 的 Fa0/24 上额外放行 VLAN 40。',
'R1 与 R2、R3 的两段点对点链路分别使用 10.0.12.0/30、10.0.13.0/30。')
page(2,'分公司流量为什么没有走默认出口')
para(125,'PC1 访问 192.168.50.2 时，R1 同时匹配默认路由和分公司 /24 路由。最长前缀匹配使',
'报文经 10.0.13.2 到达 R3。回程在 R3 匹配研发网段，由 10.0.13.1 返回总部。')
fig('11',(28,529,1155,897),164,160,'图 A2   R1 的分公司路由标记为 R，方括号内 120 是管理距离，1 是 RIP 跳数。')
fig('12',(28,529,1155,897),364,156,'图 A3   R3 学到四条总部部门及服务器网段路由，下一跳均为 R1。')
fig('05b',(42,507,890,926),558,161,'图 A4   PC1 向分公司 PC7 发送四次请求，收到三次回复，平均 107 ms。')
para(759,'单凭 ping 成功无法判断路由来源。两端路由表中的 R 标记和下一跳补充了选路证据。')
page(3,'财务访问受限时，如何排除整网故障')
para(125,'R1 在 Fa0/0.30 的入方向应用 ACL 100。第一条规则拒绝从财务网段发往研发网段的',
'IP 报文，第二条放行其余流量。用同一台财务主机访问三个目的地，可以验证策略范围。')
fig('06',(40,208,950,660),166,199,'图 A5   PC3 访问研发 PC1，四次均收到网关返回的主机不可达消息。')
fig('08',(42,207,882,930),407,251,'图 A6   同一台 PC3 访问内部服务器和模拟外网服务器，分别收到四次应答。')
sub(711,'反向通信的边界')
para(735,'该规则按每个报文的源、目的地址匹配。即使研发先向财务发起 ping，返回研发的回显',
'应答仍会被拒绝。这是根据配置得出的推断，现有截图只验证了财务发起的三组测试。')
page(4,'出口地址转换与九组连通性测试')
para(125,'PC1 访问模拟外网服务器后，在 R2 执行 show ip nat translations。表中内部本地地址',
'为 192.168.10.11，内部全局地址为 203.0.113.1，外部目标仍为 203.0.113.2。')
fig('09',(28,558,1140,903),165,156,'图 A7   R2 的 ICMP 转换记录。冒号后是回显标识符，不能当作 TCP 或 UDP 端口。')
sub(378,'实测结果汇总')
table(398,['发起端|目的地|收到 / 发出|回复 TTL|判读','PC1|总部网关|4 / 4|255|网关可达','PC1|研发 PC4|4 / 4|128|同 VLAN 跨交换机','PC1|市场 PC2|3 / 4|127|跨 VLAN 转发','PC1|内部 Server1|3 / 4|127|服务器区可达','PC1|外部 Server2|2 / 4，复测 4 / 4|126|配合图 A7 核对转换','PC1|分公司 PC7|3 / 4|126|双向路由见图 A2、A3','PC3|研发 PC1|0 / 4|无回显|符合 ACL 拒绝规则','PC3|内部 Server1|4 / 4|127|允许内部服务流量','PC3|外部 Server2|4 / 4|126|允许外部访问'],[53,115,222,333,410],28)
para(710,'收到数只统计目标回显应答。首次超时可能与地址解析或收敛时序有关，需结合同步抓包',
'才能定位。外网复测的四次应答只说明当时可达，无法据此估计长期丢包率。以上结果均',
'来自已有 Packet Tracer 实测截图，模拟外网测试范围限于 203.0.113.2。')
c.save()
d=fitz.open(out)
thumb=Image.new('RGB',(960,340),'white')
for i,p in enumerate(d):
 pix=p.get_pixmap(matrix=fitz.Matrix(.4,.4));thumb.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(240*i,0))
thumb.save('实验过程/check.png')
