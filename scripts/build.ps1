$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force -Path "$root\build" | Out-Null

$include = "$root\firmware\include"
$common = @("-std=c++17", "-O2", "-Wall", "-Wextra", "-I", $include)
$core = @(
    "$root\firmware\src\types.cpp",
    "$root\firmware\src\crc16.cpp",
    "$root\firmware\src\frame.cpp",
    "$root\firmware\src\power.cpp",
    "$root\firmware\src\adcs.cpp",
    "$root\firmware\src\payload.cpp",
    "$root\firmware\src\flight_computer.cpp"
)

Write-Host "Building simulator..."
& g++ @common @core "$root\firmware\src\simulator.cpp" -o "$root\build\simulator.exe"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Building firmware tests..."
& g++ @common "$root\firmware\tests\test_main.cpp" @core -o "$root\build\tests.exe"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Build OK: build\simulator.exe, build\tests.exe"
exit 0
