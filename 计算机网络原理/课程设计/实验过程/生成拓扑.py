from pt import *
from copy import deepcopy
import re

def sample(name):
    return read(next(f for f in files if f.stem == name))
base=sample('DHCP')
devices=base.find('NETWORK/DEVICES')
templates={'PC':devices[0],'R':devices[1],'Server':devices[2],'SW':sample('linksys').find('NETWORK/DEVICES')[2]}
nodes={n.findtext('NAME'):n for n in base.findall('.//NODE')}
physical=deepcopy(nodes['PC1'])
for name in ['Rack','Table']:
    nodes[name].find('CHILDREN').clear()
devices.clear()
links=base.find('NETWORK/LINKS')
wire=deepcopy(links[0])
links.clear()
base.find('OPTIONS/RECENT_FILES').clear()
notes=base.find('PHYSICALWORKSPACE/NOTES')
note=deepcopy(notes[-1])
def label(x,y,text):
    obj=deepcopy(note)
    for key,value in [('X',x),('Y',y),('Z',40000+len(notes)),('TEXT',text)]:
        obj.find(key).text=str(value)
    notes.append(obj)
base.find('USER_PROFILE/NAME').text='CZY45'
base.find('OPTIONS/FONT/CLIFONT').set('pointsize','11')
fa='FastEthernet'
gi='FastEthernet0/24'
mask='255.255.255.0'
def add(name,x,y,ip='',gw=''):
    kind=re.match('[a-zA-Z]+',name)[0]
    d=deepcopy(templates[kind])
    i=len(devices)
    index[name]=i
    devices.append(d)
    full='CZY45-'+name
    d.find('ENGINE/NAME').text=full
    x=round(x*0.71+12)
    y=round(y*0.76+16)
    if ip:
        label(x-40,y+50,ip)
    logical=d.find('WORKSPACE/LOGICAL')
    for key,value in [('X',x),('Y',y),('MEM_ADDR',100000+i),('DEV_ADDR',200000+i)]:
        logical.find(key).text=str(value)
    pos=d.find('WORKSPACE/PHYSICAL')
    pos.text=pos.text.rsplit(',',1)[0]+','+full
    node=deepcopy(physical)
    node.find('NAME').text=full
    nodes['Table' if kind=='PC' else 'Rack'].find('CHILDREN').append(node)
    for j,port in enumerate(d.findall('ENGINE/MODULE//PORT')):
        mac=f'0045.{i+1:04X}.{j+1:04X}'
        for tag in ['MACADDRESS','BIA','IPV6_DEFAULT_LINK_LOCAL','IPV6_LINK_LOCAL']:
            if port.find(tag) is not None and port.findtext(tag):
                port.find(tag).text=mac if tag in ('MACADDRESS','BIA') else f'FE80::245:{i+1:X}FF:FE00:{j+1:X}'
        if port.find('CHANNEL') is not None:
            port.find('CHANNEL').text='0'
    if ip:
        d.find('.//DHCP_CLIENT/PORT_DATA_MAP').clear()
        d.find('ENGINE/GATEWAY').text=gw
        d.find('.//DNS_CLIENT/SERVER_IP').text=''
        p=d.find('ENGINE/MODULE//PORT')
        p.find('IP').text=ip
        p.find('SUBNET').text=mask
        if kind=='Server':
            d.find('.//DHCP_SERVER/ENABLED').text='0'
            d.find('.//DHCP_SERVER/POOLS').clear()
        return
    d.find('ENGINE/BUILD_IN_ADDR').text=f'0045.{i+1:04X}.0000'
    lines=['!','version 12.2','!', 'hostname '+full,'!']
    if kind=='SW':
        for v in (10,20,30):
            E.SubElement(d.find('ENGINE/VLANS'),'VLAN',number=str(v),name='V'+str(v))
        for j in range(6 if num==1 else 3):
            vlan=(j//2+1 if num==1 else j+1)*10
            lines.extend([f'interface FastEthernet0/{j+1}',f' switchport access vlan {vlan}',' switchport mode access','!'])
        if num!=1:
            lines.extend(['interface '+gi,' switchport mode trunk',' switchport trunk allowed vlan 10,20,30','!'])
    else:
        for p in d.findall('ENGINE/MODULE//PORT'):
            p.find('POWER').text='false'
            for key in ['IP','SUBNET']:
                if p.find(key) is not None:p.find(key).text=''
        section=config.split('【'+full+'】')[1].split('hostname '+full)[1].split('\nend')[0]
        for line in section.strip().splitlines():
            if line=='exit':
                lines.append('!')
            elif line.startswith('interface'):
                lines.append(line)
                p=d.findall('ENGINE/MODULE//PORT')[int(line.split('Ethernet')[1][0])]
                p.find('POWER').text='true'
                sub='.' in line
            elif line.startswith(('router','ip route')):
                lines.append(line)
            else:
                lines.append(' '+line)
                if line.startswith('ip address') and not sub:
                    p.find('IP').text,p.find('SUBNET').text=line.split()[2:4]
        lines.extend(['!','ip classless'])
    lines.extend(['!','line con 0','!','line vty 0 4',' login','!','end'])
    for key in ['RUNNINGCONFIG','STARTUPCONFIG']:
        cfg=d.find('ENGINE/'+key)
        cfg.clear()
        for line in lines:E.SubElement(cfg,'LINE').text=line

def connect(a,left,b,right,cross=False):
    link=deepcopy(wire)
    cable=link.find('CABLE')
    for j,(key,name,port) in enumerate([('FROM',a,left),('TO',b,right)]):
        i=index[name]
        cable.find(key).text=str(i)
        cable.findall('PORT')[j].text=port
        cable.find(key+'_DEVICE_MEM_ADDR').text=str(200000+i)
        cable.find(key+'_PORT_MEM_ADDR').text=str(300000+2*len(links)+j)
    cable.find('TYPE').text='eCrossOver' if cross else 'eStraightThrough'
    links.append(link)

for path in sorted(Path('提交材料').glob('*网络配置/*.txt')):
    num=int(path.name[:2])
    config=path.read_text(encoding='utf-8-sig').replace('2911','Router-PT')
    if num>=3:
        config=config.replace('G0/2','FastEthernet6/0').replace('g0/2','FastEthernet6/0')
        config=re.sub(r'[Gg]0/0','FastEthernet0/0',config)
        config=re.sub(r'[Gg]0/1','FastEthernet1/0',config)
        config=config.replace('SW1 FastEthernet1/0','SW1 G0/1')
        if num==5:config=config.replace('interface FastEthernet1/0','interface g0/1',1)
    if num in (2,5):
        config=config.replace('G0/1','Fa0/24').replace('g0/1','fa0/24')
    path.write_text(config,encoding='utf-8-sig')
    index={}
    notes.clear()
    if num==1:
        for i in range(3):label(114+i*213,205,'VLAN '+str((i+1)*10))
    if num==2:label(325,64,'Trunk')
    if num in (3,4):
        for j in range(3):label(202+j*110, (180 if num==3 else [115,46,115][j]),f'10.0.{j*11+12}.0/30')
        if num==4:label(310,240,'10.0.14.0/30')
    if num==5:
        label(240,152,'Trunk')
        label(367,152,'10.0.12.0/30')
    devices.clear()
    links.clear()
    for name in ['Table','Rack']: nodes[name].find('CHILDREN').clear()
    if num<=2:
        add('SW1',480 if num==1 else 270,100)
        if num==2:
            add('SW2',690,100)
            connect('SW1',gi,'SW2',gi,True)
        for j in range(6):
            pc=f'PC{j+1}'
            ip,sw,port=re.search(pc+r'  ([\d.]+)  (SW\d) Fa0/(\d)',config).groups()
            add(pc,105+j*150,330,ip)
            connect(pc,fa,sw,fa+'0/'+port)
    elif num<=4:
        add('PC1',90,260,'192.168.10.2','192.168.10.1')
        for j in range(1,5):
            add(f'R{j}',90+155*j,80 if num==4 and j in [2,3] else 260)
        add('PC2',865,260,'192.168.40.2','192.168.40.1')
        connect('PC1',fa,'R1',fa+'0/0',True)
        for j in range(1,4):connect(f'R{j}',fa+'1/0',f'R{j+1}',fa+'0/0',True)
        connect('R4',fa+'1/0','PC2',fa,True)
        if num==4:connect('R1',fa+'6/0','R4',fa+'6/0',True)
    else:
        add('SW1',280,220)
        for j in range(1,4):
            add(f'PC{j}',90,j*140-60,f'192.168.{j*10}.2',f'192.168.{j*10}.1')
            connect(f'PC{j}',fa,'SW1',fa+f'0/{j}')
        add('R1',470,220)
        add('R2',660,220)
        add('Server1',850,220,'203.0.113.2','203.0.113.1')
        connect('SW1',gi,'R1',fa+'0/0')
        connect('R1',fa+'1/0','R2',fa+'0/0',True)
        connect('R2',fa+'1/0','Server1',fa,True)
    save(base,path.with_suffix('.pkt'))
    print(num,len(devices),len(links))
