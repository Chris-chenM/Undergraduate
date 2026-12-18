from pathlib import Path
import fitz
from PIL import Image
pdf=fitz.open(next(Path('提交材料').glob('*.pdf')))
sheet=Image.new('RGB',(1000,290*((len(pdf)+4)//5)),'#dddddd')
for i,p in enumerate(pdf):
    text=p.get_text().strip()
    print(i+1,len(text),text[:15],text[-20:].replace('\n',' '))
    pix=p.get_pixmap(matrix=fitz.Matrix(.32,.32))
    sheet.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(i%5*200,i//5*290))
sheet.save('实验过程/预览.jpg')
