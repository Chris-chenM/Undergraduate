from pathlib import Path
import subprocess
import re
import json

folder = Path(__file__).parent
records = {}

def record(command):
    result = subprocess.run(command.split(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25)
    output = result.stdout.decode('gbk', 'replace').strip()
    records[command] = output
    print(command, result.returncode, len(output))

record('ipconfig /all')
record('ipconfig /displaydns')
record('ping -n 3 -l 32 -i 32 10.131.97.206')
record('netstat -an')
record('netstat -e')
record('netstat -p tcp -n')
with subprocess.Popen(['netstat','-e','2'],stdout=subprocess.PIPE) as task:
    try:
        output = task.communicate(timeout=4.5)[0]
    except subprocess.TimeoutExpired:
        task.kill()
        output = task.communicate()[0]
    records['netstat -e 2'] = output.decode('gbk','replace')
record('tracert -d -h 4 -w 500 10.131.97.206')
record('arp -a')
record('route print -4')
record('ipconfig /registerdns')
record('ipconfig /flushdns')
if '以太网:' in records['ipconfig /all'] and 'disconnected' in records['ipconfig /all'].split('以太网:')[-1][:140]:
    record('ipconfig /release 以太网')
    record('ipconfig /renew 以太网')
for command in ['arp -s 192.0.2.45 02-00-00-00-00-45 10.131.97.249',
                'route add 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 45']:
    if '192.0.2.45' in records['route print -4'] + records['arp -a']:
        break
    record(command)
    if command.startswith('arp'):
        record('arp -d 192.0.2.45 10.131.97.249')
    else:
        record('route change 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 50')
        record('route delete 192.0.2.45 mask 255.255.255.255 10.131.97.206')
(folder/'操作记录.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
