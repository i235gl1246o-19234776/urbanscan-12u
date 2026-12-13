$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

& "$PSScriptRoot\build.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nRunning firmware tests..."
& "$root\build\tests.exe"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nRunning flight simulation..."
& "$root\build\simulator.exe"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$env:PYTHONPATH = "$root\analysis;$root\groundstation;$root\ml"

Write-Host "`nRunning Python tests..."
& python -m unittest discover -s analysis/tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& python -m unittest discover -s groundstation/tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& python -m unittest discover -s ml/tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nDecoding the simulated downlink..."
& python -m urbanscan_gs.cli decode --input build/radio.bin --out-dir build/gs --compare build/source_image.pgm
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nDecoding a real 128x128 frame..."
& "$root\build\simulator.exe" --frame "$root\assets\frame.pgm" --out-dir "$root\build\frame"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& python -m urbanscan_gs.cli decode --input build/frame/radio.bin --out-dir build/frame/gs --compare build/frame/source_image.pgm
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nGenerating the engineering report..."
& python -m urbanscan_analysis.cli report
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nTraining the change-detection model..."
& python -m urbanscan_ml.cli demo --out-dir build/ml/demo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nAll checks passed."
exit 0
