$ErrorActionPreference='Stop'
$files=Get-ChildItem -LiteralPath "$PSScriptRoot/../AI-Benchmarks" -Filter '*.ps1' -File
foreach($file in $files){
    $tokens=$null
    $errors=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile($file.FullName,[ref]$tokens,[ref]$errors)
    if($errors){throw ($errors | Out-String)}
    Write-Output "Parsed $($file.Name)"
}
& "$PSScriptRoot/../legacy-tests/Test-Core.ps1"
