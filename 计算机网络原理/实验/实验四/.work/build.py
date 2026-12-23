from pathlib import Path
import docx
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from PIL import Image
d=docx.Document('实验四 TCP与UDP.docx')
p=d.paragraphs
p[1].text=docx.Document(next(Path('../实验三').glob('陈*.docx'))).paragraphs[1].text
root=Path('D:/下载/xwechat_files/wxid_qjya9gqp311652_a4e5/temp/RWTemp/2026-12')
dirs=['3c3200628df9537763b7cbf7a58f5666','9e20f478899dc29eb19741386f9343c8']
pics=[None]+[next((root/dirs[int(i>=13)]).glob(x+'*.jpg')) for i,x in enumerate('8f874 95a02 1cff 23d4 bbeb 92eda a4b00 30925 124b 389c e0ab 96a6 47223 a4a0 1d410 8f19'.split())]
last=dict(enumerate(p))
def add(i,s='',cap=False):
 a=d.add_paragraph()
 last[i]._p.addnext(a._p);last[i]=a
 f=a.paragraph_format
 f.space_before=Pt(2);f.space_after=Pt(4);f.line_spacing=Pt(17) if s and not cap else 1.0
 f.keep_together=True
 if cap or not s:a.alignment=1
 else:f.first_line_indent=Pt(21)
 if s:
  r=a.add_run(s);r.font.size=Pt(9 if cap else 10.5);r.font.name='Times New Roman';r._r.rPr.rFonts.set(qn('w:eastAsia'),'宋体');r.font.color.rgb=RGBColor.from_string('415461' if cap else '153F64')
 return a
def ans(i,s):
 p[i].paragraph_format.keep_with_next=True
 return add(i,'答：'+s)
def fig(i,n,title,rect,w=14.4):
 a=add(i);a.paragraph_format.keep_with_next=True
 x,y,X,Y=rect
 W,H=Image.open(pics[n]).size
 sh=a.add_run().add_picture(str(pics[n]),width=Cm(w),height=Cm(w*(Y-y)/(X-x)))
 b=sh._inline.graphic.graphicData.pic.blipFill
 c=E('a:srcRect')
 for k,v in zip('ltrb',[x/W,y/H,1-X/W,1-Y/H]):c.set(k,str(round(v*100000)))
 b.insert(1,c)
 add(i,'图'+title,True)
 return a
def page(a):a.paragraph_format.page_break_before=True
for i in [20,38,64,87]:page(p[i])
for t,rows in zip(d.tables[2:],[[['0','0','1'],['0（无效）','1','1'],[0,1,1],[1,1,0]],[['u','v','v','u+1'],['v','u+1','u+1','v+1'],[1]*4,[1,0,1,0]]]):
 for j,row in enumerate(rows,1):
  for k,v in enumerate(row,1):
   a=t.cell(j,k).paragraphs[0];a.alignment=1;a.add_run(str(v)).font.size=Pt(10.5)
 for row in t.rows[:-1]:
  for cell in row.cells:cell.paragraphs[0].paragraph_format.keep_with_next=True
fig(28,14,'1　172.16.0.93（49684）向 172.16.0.94（135）发起 TCP 连接',(18,350,1540,950))
add(28,'报文 1～3 依次为 SYN、SYN+ACK、ACK。表中将双方初始序列号分别记为 0，使用相对序号。首段 ACK 位为 0，确认号不起作用。').paragraph_format.keep_with_next=True
ans(30,'该选项称为最大报文段长度（MSS），表示本端愿意接收的单个 TCP 段的数据上限。按标准无标签以太网推算，1518 字节减去 14 字节帧头和 4 字节帧校验序列，得到 MTU 1500 字节。再减去 IPv4 和 TCP 的基本首部各 20 字节，得到 MSS 1460 字节。图 1 未展开双方的 MSS 选项，1460 是按上述条件推算的典型值。')
page(p[31])
add(32,'释放阶段按标准四次挥手推演，照片中未记录这一过程。设 A 主动关闭，双方下一个发送序号分别为 u、v，且无未确认数据。假定 B 在半关闭期间不再发送数据，报文方向依次为 A→B、B→A、B→A、A→B。').paragraph_format.keep_with_next=True
ans(34,'双方的 SYN 和 FIN 各占用一个序号，纯 ACK 不占序号。因此，B 确认 A 的 FIN 后仍可用序号 v 发送自己的 FIN。确认号表示期望收到的下一个字节序号，发送方据此判断哪些数据已收到，接收方则用序号识别重复数据并按序重组。')
ans(36,'第一次握手让 B 获得 A 的初始序号，第二次让 A 知道自己的 SYN 已到达，同时获得 B 的初始序号。第三次让 B 确认 A 已收到自己的 SYN。若只握手两次，一个延迟到达的旧 SYN 就可能让 B 误以为连接已建立，白白占用连接资源。')
ans(37,'A 发出 FIN 后停止发送新数据。B 回 ACK，进入 CLOSE_WAIT，此时仍能向 A 发送剩余数据。待应用关闭后，B 发 FIN 并进入 LAST_ACK。A 收到后回 ACK，进入 TIME_WAIT，等待 2MSL 后关闭。B 收到最后的 ACK 即关闭。若该 ACK 丢失，A 在等待期内还能再次确认 B 重传的 FIN。')
ans(57,'计算范围包括 12 字节 IPv4 伪首部（源 IP、目的 IP、全零字节、协议号 17 和 UDP 长度）、8 字节 UDP 首部以及全部数据。先将校验和字段清零，按 16 位反码求和，进位回卷后取反。若数据长度为奇数，末尾补一个零字节参与计算，补位不发送。')
page(fig(57,15,'2　协议编辑器中的初始状态，UDP 长度尚未填写完成',(58,122,1430,1020),11))
fig(59,16,'3　补齐长度并计算校验和后，编辑器统计发送 2 帧，失败 0 帧',(598,201,1580,843),11)
add(59,'图 3 中选中的报文从 172.16.0.93 发往 172.16.0.94，端口为 1030→2483。数据区为空，UDP 长度仍为 8 字节，IPv4 总长度为 28 字节。按这组地址和端口复算，UDP 校验和为 0x9949，与编辑器一致。发送统计只反映本机发送情况。')
page(p[60])
fig(60,5,'4　另一次抓包中，协议分析器将 41 42 43 44 解析为 ABCD',(80,250,1706,1030))
fig(60,6,'5　ABCD 单播的会话方向及端口',(58,190,1460,860),13)
add(60,'此处抓到的是 172.16.0.91 到 172.16.0.95 的报文，与图 3 的地址不同。源、目的端口仍为 1030 和 2483。ABCD 占 4 字节，UDP 长度为 12 字节，IP 总长度为 32 字节。UDP 校验和为 0x14BC，分析器标记为正确。')
ans(62,'伪首部把通信双方的 IP 地址、协议号和长度纳入校验。即使 UDP 首部和数据完好，若报文被误投到另一地址，接收端按实际地址复算时也有机会发现错误。伪首部只用于计算，不额外占用传输字节。')
ans(63,'两者都尽力交付，均不保证到达、顺序或去重。IPv4 的首部校验和只检查 IP 首部。UDP 增加端口分用，启用校验和时还能检测数据部分的差错，但发现错误通常直接丢弃，不自动重传。')
fig(66,1,'6　UDP 服务器在本机端口 2483 等待数据',(366,167,1540,850),10)
fig(69,2,'7　主机 C 收到来自 172.16.0.91 端口 51518 的 HELLO',(255,218,1360,836),11)
ans(70,'按本次单播目的地址，只有 C（172.16.0.93）的 UDP 工具收到 HELLO。其他主机即使也监听 2483，目的 IP 仍与它们不匹配。')
page(p[71])
fig(71,3,'8　第 132 帧的 UDP 首部和 HELLO 数据',(35,302,1706,1000))
fig(71,4,'9　从 172.16.0.91 到 172.16.0.93 的单向 UDP 会话',(70,396,1665,994))
add(71,'HELLO 的十六进制编码为 48 45 4C 4C 4F，共 5 字节。加上 UDP 首部后为 13 字节，再加 IPv4 首部后为 33 字节。按奇数字节补零复算的校验和为 0xF077，与抓包一致。')
ans(72,'UDP 无连接。图 9 中客户端直接发送数据，无需像图 1 那样先握手，启动延迟低，也无需维护连接状态。代价是发送前无法据此判断对方是否在线、端口是否可用。')
ans(73,'UDP 本身没有确认报文。这样减少了反向流量和等待时间，但发送方无法从 UDP 获知是否交付。需要可靠传输时，应用程序要自行设计确认、超时重传和去重机制。')
page(p[74])
ans(83,'在本实验的 IPv4 环境中可以使用 0，表示发送方未启用 UDP 校验。若地址、长度和 IP 首部校验均正确，E 正在监听 2483 且报文未被过滤，E 应能收到。图 4 中发往 E 的报文校验和是 0x14BC，不能据此确认零校验和报文已经交付。')
fig(83,7,'10　另一条接收记录，发送方为 172.16.0.53，数据为 114514',(424,42,1720,775),11)
add(83,'图 10 中的 6 字节数据来自另一台主机。接收窗口只列出来源和数据内容，判断是否启用 UDP 校验还需查看对应报文的首部。')
ans(86,'启用校验和后，UDP 能检出许多传输差错，但无法纠错或恢复丢包，也不能保证检出所有错误。若计算出的校验和恰好为零，发送时应写成 0xFFFF，从而与 IPv4 中表示未校验的 0x0000 区分。')
fig(92,10,'11　服务器在 2483 端口收到 18 字节的 UDP-BROADCAST-2483',(386,224,1330,928),10)
ans(93,'在同一广播域内，B、C、D、E、F 都能收到该广播帧。按题设，各机均监听 UDP 2483 端口，若未被防火墙过滤，其应用程序均可接收。图 11 记录了其中一次接收，源端口为 54638。')
fig(93,11,'12　源端口为 54784 的广播会话，目的端口为 2483',(0,343,1640,1005),13)
page(p[94])
fig(94,9,'13　捕获窗口 d1 中第 126、127 帧的目的地址相同',(95,216,2100,1025))
fig(94,8,'14　第 126 帧从源端口 62498 发往 255.255.255.255 的 2483 端口',(0,165,2165,1045))
ans(95,'目的 MAC 地址 FF:FF:FF:FF:FF:FF 是以太网广播地址，交换机将帧转发到同一 VLAN 中除入端口外的其他转发端口。目的 IP 地址 255.255.255.255 是 IPv4 有限广播地址，作用范围限于本地网络，路由器不转发。')
add(95,'第 126 帧中，18 字节应用数据加 8 字节 UDP 首部得到 26 字节，再加 20 字节 IPv4 首部得到 46 字节。加上 14 字节以太网首部，正好是抓包显示的 60 字节，不含帧校验序列。')
page(fig(95,13,'15　捕获窗口 e1 中从 172.16.0.91 发出的三条广播记录',(85,225,1706,990)))
fig(95,12,'16　按源端口区分三次广播，目的端口均为 2483',(0,287,1660,1023))
add(95,'图 15、16 中的源端口依次为 54784、62498、54638。图 11 的接收记录与第三条的源端口一致。前两条虽然发送内容相同，但源端口不同，参与计算的 UDP 首部也随之改变，校验和分别为 0xF86A 和 0xDA48。')
page(p[96])
ans(97,'不会。若把目的 MAC 改成某台主机的单播地址，交换机已知该地址时只向对应端口转发。即使交换机因地址未知而泛洪，其他主机的网卡通常也会过滤该单播帧。IP 层的广播地址无法使这些网卡接收该帧。')
ans(98,'同一广播域内各主机的网卡都能收到广播帧。各机检查目的 IP 后，非目标主机通常会丢弃数据报。只有目的 IP 匹配、系统允许这种帧且监听对应端口的主机才可能把数据交给应用程序。')
ans(99,'实时语音通话中，迟到的语音片段往往已错过播放时间。在线游戏的位置更新和周期性传感器读数也会很快被新值替代。这些场景可使用 UDP，让应用优先处理最新数据，减少等待旧数据重传的时间。')
ans(100,'不能。UDP 保留报文边界，但首部没有序列号，无法保证按发送顺序交付。应用若需要顺序，可在数据中加入递增序号，接收端据此缓存乱序报文、去重或丢弃过期数据。')
p[103].text='本次实验中，我先对照 TCP 的三次握手和 UDP 的单向箭头，发现接收端看到 HELLO 才能直接说明应用收到了数据。发送端显示“失败 0 帧”，只能说明本机完成了发送。'
add(103,'核对报文长度时，我发现同一条 HELLO 在接收窗口中是 5 字节，在 UDP 首部中却是 13 字节。把两者相减，正好得到 8 字节的 UDP 首部长度。再用广播数据验证，26−18 仍等于 8。今后分析抓包时，我会先核对源、目的地址和端口，再逐层检查长度与校验和，避免把不同会话中的记录混在一起。')
d.save('实验四 TCP与UDP-陈志宇302025315345.docx')
for i in [15,16,17,18,21,23,24,25,26,27,28,30]:
 a=p[i];f=a.paragraph_format;f.line_spacing=Pt(14.5);f.space_before=Pt(1);f.space_after=Pt(1)
 for e in a._p.xpath('./w:pPr/w:spacing'):
  for k in ['beforeLines','afterLines']:e.attrib.pop(qn('w:'+k),None)
for i in [20,22]:
 f=p[i].paragraph_format;f.space_before=Pt(2);f.space_after=Pt(3)
last[30].paragraph_format.line_spacing=Pt(15)
last[30].text='答：最大报文段长度（MSS）表示本端可接收的单个 TCP 段的数据上限。标准无标签以太网帧最大为 1518 字节，减去 14 字节帧头和 4 字节帧校验序列，得到 MTU 1500 字节。再减去 IPv4 和 TCP 基本首部各 20 字节，得 1460 字节。图 1 未展开 MSS 选项，此值为理论值。'
r=last[30].runs[0];r.font.size=Pt(10.5);r.font.color.rgb=RGBColor.from_string('153F64')
p[18].text='●校验和：UDP 的校验范围包括伪首部、UDP 首部和 UDP 数据。在 IPv4 中，校验和字段为零表示未启用 UDP 校验。'
footer=d.sections[0].footer.paragraphs[0];footer.alignment=1
field=E('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
d.save('实验四 TCP与UDP-陈志宇302025315345.docx')
for i in [0,2,5,7,9]:
 f=p[i].paragraph_format;f.space_before=Pt(5);f.space_after=Pt(4)
 for e in p[i]._p.xpath('./w:pPr/w:spacing'):
  for k in ['beforeLines','afterLines']:e.attrib.pop(qn('w:'+k),None)
p[15].text='●源端口：标识发送应用的端口，接收方可据此回送数据。若不需要指定源端口，可将该字段设为 0。'
p[17].text='●有效负载长度：此处指 UDP 首部与数据的总长度，最小为 8 字节。长度字段为 16 位，最大可表示 65535 字节。实际可用长度还受 IP 总长度和系统实现限制。'
d.save('实验四 TCP与UDP-陈志宇302025315345.docx')
