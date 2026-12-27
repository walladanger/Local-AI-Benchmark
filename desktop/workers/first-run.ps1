param([Parameter(Mandatory=$true)][string]$StatusPath)
$Host.UI.RawUI.WindowTitle = "AI Benchmark | First-run setup"
try {
    $Host.UI.RawUI.BackgroundColor = 'Black'
    $Host.UI.RawUI.ForegroundColor = 'Gray'
    Clear-Host
} catch {}
Write-Host "  AI BENCHMARK CONTROL CENTER" -ForegroundColor Magenta
Write-Host "  First-run setup  |  Current session" -ForegroundColor Cyan
Write-Host "  ----------------------------------" -ForegroundColor DarkGray
$last = ""
$deadline = (Get-Date).AddHours(4)
while ((Get-Date) -lt $deadline) {
    try {
        $state = Get-Content -LiteralPath $StatusPath -Raw -ErrorAction Stop | ConvertFrom-Json
        if ($state.message -ne $last) {
            Write-Host ("  [{0}] {1}" -f (Get-Date -Format HH:mm:ss), $state.message) -ForegroundColor Cyan
            $last = $state.message
        }
        if ($state.done) { break }
    } catch {}
    Start-Sleep -Seconds 1
}
Write-Host "  View Install & repair for details. Closing this window leaves the app open." -ForegroundColor DarkGray
[void](Read-Host "  Press Enter to close")
