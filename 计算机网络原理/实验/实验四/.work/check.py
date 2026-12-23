import pypdfium2 as pdf
from PIL import Image
import glob
d=pdf.PdfDocument(glob.glob('*.pdf')[0])
out=Image.new('RGB',(960,341*((len(d)+3)//4)),'#aaaaaa')
for j,page in enumerate(d):
 t=page.get_textpage().get_text_range().replace('\r\n','')
 print(j+1,len(t),t[:15],t[-15:])
 out.paste(page.render(scale=.397).to_pil(),(240*(j%4),341*(j//4)))
out.save('.work/check.jpg',quality=92)
