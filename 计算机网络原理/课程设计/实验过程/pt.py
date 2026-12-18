from pathlib import Path
import zlib,struct,xml.etree.ElementTree as E
from collections import Counter
files=list(Path('D:/PacketTracer').rglob('*.pkt'))
def convert(data):
    return bytes(b^((len(data)-i)&255) for i,b in enumerate(data))
def read(f):
    return E.fromstring(zlib.decompress(convert(f.read_bytes())[4:]))
def save(root,path):
    xml=E.tostring(root,encoding='utf-8')
    path.write_bytes(convert(struct.pack('>I',len(xml))+zlib.compress(xml)))
if __name__=='__main__':
    for f in files:
        try:
            r=read(f)
        except Exception:
            continue
        print(f.stem,Counter(d.findtext('ENGINE/TYPE') for d in r.findall('NETWORK/DEVICES/DEVICE')))
