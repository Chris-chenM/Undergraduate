from pathlib import Path
prefix = '302025315345计算机科学与技术03'
out = Path('提交材料') / (prefix+'网络配置')
out.mkdir(exist_ok=True)
mask = '255.255.255.0'
wan = '255.255.255.252'
def device(name,commands):
    return f'【CZY45-{name}】\nenable\nconfigure terminal\nhostname CZY45-{name}\n{commands}end\nwrite memory\n'

def switch(n, single=False, trunk=True):
    commands = ''
    for i in range(1,4):
        port = f'range fa0/{2*i-1} - {2*i}' if single else f'fa0/{i}'
        commands += f'vlan {i*10}\nname V{i*10}\nexit\ninterface {port}\nswitchport mode access\nswitchport access vlan {i*10}\nexit\n'
    if trunk:
        commands += 'interface g0/1\nswitchport mode trunk\nswitchport trunk allowed vlan 10,20,30\nexit\n'
    return device('SW'+str(n),commands)

def port(number,ip,subnet=mask):
    return f'interface g0/{number}\nip address {ip} {subnet}\nno shutdown\nexit\n'

def save(title,plan,config,tests):
    (out/(title+'.txt')).write_text(title+'\n设备选 2960 和 2911，连线用自动选择。节点显示名加 CZY45- 前缀。\n'+plan+'\n\n每台设备进入 CLI，若询问初始配置对话，输入 no。分设备粘贴以下命令。\n\n'+config+'\n验证步骤与预期\n'+tests+'\n',encoding='utf-8-sig')

for single in [True,False]:
    plan = '各 PC 掩码 /24，网关留空。\n'
    for i in range(6):
        vlan = (i//2+1 if single else i%3+1)*10
        host = i%2+1 if single else i//3+1
        plan += f'PC{i+1}  192.168.{vlan}.{host}  SW{1 if single else host} Fa0/{i+1 if single else i%3+1}\n'
    check = 'show vlan brief\n'
    if not single:
        plan += 'SW1 G0/1 —— SW2 G0/1'
        check += 'show interfaces trunk\n'
    save('01 单交换机VLAN' if single else '02 跨交换机VLAN',plan,switch(1,single,not single)+('' if single else switch(2)),check+'PC1 ping 192.168.10.2 应成功，ping 192.168.20.1 应失败。再分别验证 VLAN20、30 内两台主机互通。')

for rip in [False,True]:
    plan = """PC1 192.168.10.2/24 网关 192.168.10.1 —— R1 G0/0
R1 G0/1 —— R2 G0/0
R2 G0/1 —— R3 G0/0
R3 G0/1 —— R4 G0/0
R4 G0/1 —— PC2 192.168.40.2/24 网关 192.168.40.1"""
    if rip:
        plan += '\nR1 G0/2 —— R4 G0/2'
    config = ''
    for i in range(1,5):
        left = f'10.0.{11*i-10}.1'
        right = f'10.0.{11*i+1}.2'
        commands = port(0,'192.168.10.1') if i==1 else port(0,left[:-1]+'2',wan)
        commands += port(1,'192.168.40.1') if i==4 else port(1,right[:-1]+'1',wan)
        if rip:
            if i in (1,4):
                commands += port(2,'10.0.14.'+('1' if i==1 else '2'),wan)
            commands += 'router rip\nversion 2\nno auto-summary\nnetwork 10.0.0.0\n'
            if i in (1,4):
                commands += f'network 192.168.{i*10}.0\n'
        else:
            if i>1:
                commands += f'ip route 192.168.10.0 {mask} {left}\n'
            if i<4:
                commands += f'ip route 192.168.40.0 {mask} {right}\n'
            for link in range(1,4):
                if link not in (i-1,i):
                    commands += f'ip route 10.0.{link*11+1}.0 {wan} {left if link<i else right}\n'
        config += device('R'+str(i),commands)
    check = '各路由器 show ip interface brief 和 show ip route。PC1 ping 192.168.40.2，再 tracert 192.168.40.2。\n'
    check += '预期 R1 → R4。将 R1 G0/2 shutdown，等待收敛后应经 R2、R3。最后 no shutdown 恢复直连，复查路由。' if rip else '预期 R1 → R2 → R3 → R4。PC2 反向 ping 192.168.10.2。'
    save('04 RIP动态路由' if rip else '03 静态路由',plan,config,check)

plan = 'SW1 G0/1 —— R1 G0/0，R1 G0/1 —— R2 G0/0，R2 G0/1 —— Server1 203.0.113.2/24 网关 203.0.113.1\n'
commands = 'interface g0/0\nno shutdown\nexit\n'
for i,dept in enumerate(['行政部','财务部','技术部'],1):
    v = i*10
    plan += f'{dept} PC{i} 192.168.{v}.2/24 网关 192.168.{v}.1 —— SW1 Fa0/{i}\n'
    commands += f'interface g0/0.{v}\nencapsulation dot1Q {v}\nip address 192.168.{v}.1 {mask}\nexit\n'
commands += port(1,'10.0.12.1',wan)+'ip route 0.0.0.0 0.0.0.0 10.0.12.2\n'
external = port(0,'10.0.12.2',wan)+port(1,'203.0.113.1')
for v in (10,20,30):
    external += f'ip route 192.168.{v}.0 {mask} 10.0.12.1\n'
save('05 企业综合网络',plan,switch(1)+device('R1',commands)+device('R2',external),'SW1 show interfaces trunk，R1、R2 show ip route。PC1 依次 ping 192.168.10.1、192.168.20.2、192.168.30.2、203.0.113.2，预期均成功。')
