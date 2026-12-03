from pathlib import Path
import zipfile, json, xml.etree.ElementTree as ET
from docx import Document
root=Path('delivery_audit_current.txt').read_text(encoding='utf-8-sig').strip()
p=Path(root)/'B_Word'/'302025315345-陈志宇-NumberEnglish.docx'
with zipfile.ZipFile(p) as z:
    bad=z.testzip()
    assert bad is None, bad
    for k in ['[Content_Types].xml','_rels/.rels','word/document.xml']:
        ET.fromstring(z.read(k))
    xmls=[n for n in z.namelist() if n.endswith('.xml') or n.endswith('.rels')]
    for n in xmls: ET.fromstring(z.read(n))
    media=[n for n in z.namelist() if n.startswith('word/media/')]
d=Document(p)
paras=[v.text for v in d.paragraphs]
r={'zip_crc':'PASS','xml_files_parsed':len(xmls),'paragraphs':len(paras),'tables':len(d.tables),'inline_shapes':len(d.inline_shapes),'embedded_media':len(media),'nonempty_paragraphs':sum(bool(v.strip()) for v in paras),'text_characters':sum(map(len,paras)),'first_paragraphs':paras[:12]}
Path(root,'evidence','docx_check.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
Path(root,'evidence','docx_text.txt').write_text('\n'.join(paras)+'\n'+'\n'.join('\t'.join(c.text for c in row.cells) for t in d.tables for row in t.rows),encoding='utf-8')
print(json.dumps(r,ensure_ascii=False,indent=2))
