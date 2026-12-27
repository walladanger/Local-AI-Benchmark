# Read-only post-install smoke checks for the current user on Windows.
$ErrorActionPreference = 'Stop'
$reg = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070'
$exe = $reg.DisplayIcon
$root = Split-Path -Parent $exe
if ((Split-Path -Leaf $exe) -ne 'AI-Benchmark.exe') {throw 'Unexpected application target'}
foreach ($name in 'AI-Benchmark.exe','WebView2Loader.dll','python\python.exe','workers\engine.py','Uninstall.exe') {
    if (!(Test-Path -LiteralPath (Join-Path $root $name) -PathType Leaf)) {throw "Missing $name"}
}
$desktop = [Environment]::GetFolderPath('Desktop')
$wsh = New-Object -ComObject WScript.Shell
$links = @{
    'AI Benchmark Control Center 0.7.lnk' = ''
    'AI Benchmark History 0.7.lnk' = 'history'
    'AI Benchmark Repair 0.7.lnk' = 'repair'
}
foreach ($item in $links.GetEnumerator()) {
    $path = Join-Path $desktop $item.Key
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) {throw "Missing $path"}
    $lnk = $wsh.CreateShortcut($path)
    if ($lnk.TargetPath -ne $exe -or $lnk.Arguments -ne $item.Value) {throw "Incorrect shortcut $path"}
    Write-Output "Verified $path"
}
foreach ($line in (Get-Content -LiteralPath (Join-Path $root 'SHA256SUMS.txt'))) {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') {throw 'Invalid checksum manifest'}
    $expected = $Matches[1]
    $path = Join-Path $root $Matches[2]
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {throw "Checksum mismatch for $path"}
}
Write-Output 'Application files, shortcut targets and per-user registration passed.'

$link = $wsh.CreateShortcut((Join-Path $desktop 'AI Benchmark Diagnostics 0.7.lnk'))
if ((Split-Path -Leaf $link.TargetPath) -ne 'explorer.exe' -or !(Test-Path -LiteralPath $link.Arguments.Trim('"') -PathType Container)) {throw 'Diagnostics shortcut failed'}
Write-Output 'Diagnostics folder shortcut passed.'
