# Export the presentation to PDF with Microsoft PowerPoint (COM automation).
# Usage: powershell -ExecutionPolicy Bypass -File scripts/build_deliverables/export_pptx_pdf.ps1
$root = Resolve-Path "$PSScriptRoot\..\.."
$pptx = Join-Path $root "deliverables\01_DR_Project_Presentation.pptx"
$pdf  = Join-Path $root "deliverables\01_DR_Project_Presentation.pdf"
$app = New-Object -ComObject PowerPoint.Application
try {
    $pres = $app.Presentations.Open($pptx, $true, $false, $false)   # read-only, no window
    $pres.SaveAs($pdf, 32)                                          # 32 = ppSaveAsPDF
    $pres.Close()
    Write-Output "ok $pdf"
} finally {
    $app.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($app) | Out-Null
}
