param(
    [Parameter(Mandatory=$true)][string]$InputDocx,
    [Parameter(Mandatory=$true)][string]$OutputPdf
)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$document = $null
try {
    $document = $word.Documents.Open((Resolve-Path $InputDocx).Path, $false, $true)
    $document.Repaginate()
    $document.ExportAsFixedFormat((Resolve-Path (Split-Path $OutputPdf -Parent)).Path + '\' + (Split-Path $OutputPdf -Leaf), 17)
}
finally {
    if ($document) { $document.Close($false) }
    $word.Quit()
    [Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
