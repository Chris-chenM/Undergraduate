import win32com.client
from pathlib import Path
word=win32com.client.DispatchEx('Word.Application')
word.Visible=False
word.DisplayAlerts=0
target=str(Path('提交材料/302025315345计算机科学与技术03实验报告').resolve())
try:
    doc=word.Documents.Open(str(Path('实验过程/报告.docx').resolve()),AddToRecentFiles=False)
    doc.Repaginate()
    for toc in doc.TablesOfContents:
        toc.Update()
    doc.Repaginate()
    for toc in doc.TablesOfContents:
        toc.UpdatePageNumbers()
    print(doc.ComputeStatistics(2))
    doc.Save()
    doc.SaveAs2(target+'.doc',FileFormat=0,AddToRecentFiles=False)
    doc.ExportAsFixedFormat(target+'.pdf',17)
    doc.Close(False)
finally:
    word.Quit(False)
