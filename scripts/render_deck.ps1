$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$deckPath = Join-Path $root 'presentation\Nalora_Forge_Hackathon26_Demo_Deck_OpportunityIQ.pptx'
$renderPath = Join-Path $root 'presentation\slide-previews'
$pdfPath = Join-Path $root 'presentation\Nalora_Forge_Hackathon26_Demo_Deck_OpportunityIQ.pdf'
New-Item -ItemType Directory -Path $renderPath -Force | Out-Null
$alreadyRunning = @(Get-Process POWERPNT -ErrorAction SilentlyContinue).Count -gt 0
$powerpoint = New-Object -ComObject PowerPoint.Application
$deck = $null
try {
    $deck = $powerpoint.Presentations.Open($deckPath, $true, $false, $false)
    $deck.Export($renderPath, 'PNG', 1600, 900)
    $deck.SaveAs($pdfPath, 32)
    foreach ($slide in $deck.Slides) {
        foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -and $shape.TextFrame.HasText) {
                $bound = $shape.TextFrame2.TextRange.BoundHeight
                if ($bound -gt ($shape.Height + 2)) {
                    Write-Output "Text height warning: slide $($slide.SlideIndex), $($shape.Name), text height $bound, shape height $($shape.Height)"
                }
            }
        }
    }
    Write-Output "Exported $($deck.Slides.Count) slide previews and PDF."
} finally {
    if ($deck) { $deck.Close() }
    if (-not $alreadyRunning) { $powerpoint.Quit() }
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($powerpoint) | Out-Null
}
