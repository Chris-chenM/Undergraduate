$ErrorActionPreference='Stop'
$word=New-Object -ComObject Word.Application
$word.Visible=$false
$word.DisplayAlerts=0
try {
$doc=$word.Documents.Open((Resolve-Path '实验四 TCP与UDP-陈志宇302025315345.docx').Path,$false,$true,$false)
$doc.ExportAsFixedFormat((Join-Path $pwd '实验四 TCP与UDP-陈志宇302025315345.pdf'),17)
} finally {if($doc){$doc.Close(0)};$word.Quit()}
