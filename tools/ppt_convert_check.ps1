# Regression check: insert an SVG into PowerPoint, run "Convert to Shape", count editable text boxes, export the slide.
# Usage: powershell -File tools/ppt_convert_check.ps1 -Svg <file.svg> -OutPng <slide.png>   (opens a PowerPoint window briefly)
param([string]$Svg, [string]$OutPng)
$ErrorActionPreference = 'Stop'
$pp = New-Object -ComObject PowerPoint.Application
$pres = $pp.Presentations.Add(-1)
try {
    $slide = $pres.Slides.Add(1, 12)      # ppLayoutBlank
    $pic = $slide.Shapes.AddPicture($Svg, 0, -1, 10, 10)
    "inserted: type=$($pic.Type) w=$([math]::Round($pic.Width,1))pt h=$([math]::Round($pic.Height,1))pt"
    $pres.Windows(1).Activate()
    $pres.Windows(1).View.GotoSlide(1)
    $pic.Select()
    $pp.CommandBars.ExecuteMso("SVGEdit")   # the ribbon's "Convert to Shape"
    Start-Sleep -Milliseconds 800
    "after convert: $($slide.Shapes.Count) top-level shape(s), first type=$($slide.Shapes(1).Type)"
    $all = @()
    function Walk($s) { if ($s.Type -eq 6) { foreach ($c in $s.GroupItems) { Walk $c } } else { $script:all += $s } }
    foreach ($s in $slide.Shapes) { Walk $s }
    $texts = @($all | Where-Object { $_.HasTextFrame -and $_.TextFrame.HasText })
    "leaf shapes: $($all.Count); editable text boxes: $($texts.Count)"
    "sample texts: " + (($texts | Select-Object -First 8 | ForEach-Object { $_.TextFrame.TextRange.Text }) -join ' | ')
    "fonts: " + (($texts | ForEach-Object { $_.TextFrame.TextRange.Font.Name } | Sort-Object -Unique) -join ', ')
    $pres.Slides(1).Export($OutPng, 'PNG', 1600, 900)
} finally {
    $pres.Close()
    if ($pp.Presentations.Count -eq 0) { $pp.Quit() }
}
