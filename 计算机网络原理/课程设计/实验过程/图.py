from PIL import Image, ImageDraw,ImageFont
from pathlib import Path
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',30)
def plot(name,nodes,links,height=340):
    picture=Image.new('RGB',(1500,height),'white')
    draw=ImageDraw.Draw(picture)
    for a,b in links:
        draw.line([nodes[a][1:],nodes[b][1:]],fill='#426883',width=5)
    if name=='流程':
        for x,y,s in [(500,60,1),(1000,60,1),(1000,240,-1),(500,240,-1)]:
            draw.polygon([(x+16*s,y),(x-12*s,y-14),(x-12*s,y+14)],fill='#426883')
        draw.polygon([(1250,165),(1236,137),(1264,137)],fill='#426883')
    for label,x,y in nodes:
        w=draw.textlength(label,font=font)/2+24
        draw.rounded_rectangle((x-w,y-36,x+w,y+36),12,'#e9f1f6','#234c66',3)
        draw.text((x,y),label,font=font,anchor='mm',fill='#163954')
    picture.save(Path('实验过程')/(name+'.png'))
plot('单机',[('SW1',750,55)]+[(f'PC{i+1} · V{10*(i//2+1)}',125+250*i,275) for i in range(6)],[(0,i+1) for i in range(6)])
plot('跨机',[('SW1',375,55),('SW2',1125,55),('Trunk',750,55)]+[(f'PC{i+1} · V{10*(i%3+1)}',125+250*i,275) for i in range(6)],[(0,2),(1,2)]+[(i//3,i+3) for i in range(6)])
for rip in [False,True]:
    plot('动态' if rip else '静态',[(s,125+i*250,65 if not rip or i in [2,3] else 265) for i,s in enumerate(['PC1','R1','R2','R3','R4','PC2'])],[(i,i+1) for i in range(5)]+([(1,4)] if rip else []),330 if rip else 130)
plot('企业',[(s,175,60+i*120) for i,s in enumerate(['行政部 PC1','财务部 PC2','技术部 PC3'])]+[('SW1',490,180),('R1',760,180),('R2',1020,180),('Server1',1340,180)],[(0,3),(1,3),(2,3),(3,4),(4,5),(5,6)],360)
plot('流程',[(s,250+i%3*500,60 if i<3 else 240) for i,s in enumerate(['选择网卡','筛选 IPv4 包','检查版本和长度','达到数量或超时后结束','输出字段并继续监听','拆分首部字段'])],[(0,1),(1,2),(2,5),(5,4),(4,3)],310)

