$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

& "$PSScriptRoot\build.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$out = "$root\build\real"
if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force -Path $out | Out-Null

Write-Host "`nRunning simulator with the real NASA/JPL frame..."
& "$root\build\simulator.exe" --frame "$root\assets\frame.pgm" --out-dir $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$env:PYTHONPATH = "$root\groundstation"

Write-Host "`nDecoding the real-frame downlink..."
& py -3.14 -m urbanscan_gs.cli decode `
    --input "$out\radio.bin" `
    --out-dir "$out\gs" `
    --compare "$out\source_image.pgm"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nConverting PGM to PNG..."
& py -3.14 "$root\scripts\pgm_to_png.py" "$out\gs" --scale 4
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nBuilding the comparison image..."
& py -3.14 "$root\scripts\make_frame_compare.py" `
    "$out\source_image.pgm" `
    "$out\gs\image_0003.pgm" `
    "$out\frame_compare.png"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nDone. Open:"
Write-Host "  $out\frame_compare.png"
Write-Host "  $out\gs\image_0003.png"
exit 0
