import json,os,re
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='windows'
from PyQt5.QtWidgets import QApplication,QLabel
from PyQt5.QtCore import Qt
app=QApplication([])
folder=Path('实验过程')
data=json.loads((folder/'操作记录.json').read_text(encoding='utf8'))
extra=(folder/'补测.txt').read_text(encoding='utf8')
def shot(name,content):
    label=QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setText('\n'.join(line.rstrip() for line in content.splitlines() if line.strip()))
    label.setStyleSheet('background:#112636;color:#f1f7ff;font:24px Consolas,"Microsoft YaHei";padding:22px')
    label.adjustSize()
    label.resize(max(1020,label.sizeHint().width()),label.sizeHint().height())
    label.grab().save(str(folder/(name+'.png')))
def lines(key,pattern):
    return '\n'.join(x for x in data[key].splitlines() if re.search(pattern,x))
wifi=data['ipconfig /all'].split('adapter WLAN:')[1].split('Ethernet adapter')[0]
shot('参数','ipconfig /all    WLAN\n'+'\n'.join(x for x in wifi.splitlines() if re.search('Physical|DHCP Enabled|IPv4|Subnet|10.131.97.206',x))+'\n'+ '\n'.join(k+'\n'+v for k,v in data.items() if '以太网' in k))
shot('DNS',extra[extra.index('Windows IP 配置'):extra.index('接口:')])
shot('连通','\n'.join(k+'\n'+v for k,v in data.items() if k.startswith(('ping','tracert'))))
shot('连接','netstat -an\n'+lines('netstat -an','LISTENING').splitlines()[0]+'\n'+lines('netstat -an','UDP').splitlines()[0]+'\nnetstat -p tcp -n\n'+'\n'.join(data['netstat -p tcp -n'].replace('\r','').splitlines()[:5])+'\nnetstat -e\n'+data['netstat -e']+'\nnetstat -e 2\n'+lines('netstat -e 2','Bytes'))
shot('表项','arp -a\n'+lines('arp -a','10.131.97.206')+'\n'+extra[extra.index('接口:'):extra.index(' 操作完成!')]+'\nroute print -4\n'+lines('route print -4',r'^\s+0.0.0.0\s+0.0.0.0')+'\nroute print 192.0.2.45\n'+'\n'.join(x for x in extra.splitlines() if '192.0.2.45 ' in x and '255.255' in x)+'\n'+extra.split('IPv4 路由表')[-1].split('IPv6')[0])
for name in ['ICMP','WLAN']:
    text=(folder/(name+'.txt')).read_text(encoding='utf-8-sig').splitlines()
    shot(name,'\n'.join(text[:11] if name=='ICMP' else text[-11:]))

