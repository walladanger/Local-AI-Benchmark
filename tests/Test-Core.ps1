$ErrorActionPreference='Stop'
. "$PSScriptRoot\..\AI-Benchmarks\Core.ps1"
$g=@([pscustomobject]@{Name='NVIDIA GeForce RTX 3090';UUID='GPU-A';Bus='01'},[pscustomobject]@{Name='NVIDIA GeForce RTX 3090';UUID='GPU-B';Bus='03'},[pscustomobject]@{Name='NVIDIA GeForce RTX 4070';UUID='GPU-C';Bus='05'})
function Assert($condition,$message){if(!$condition){throw $message}}
Assert (((Resolve-GpuSelection $g @('GPU-B','GPU-A')) -join ',') -eq 'GPU-B,GPU-A') 'Explicit dual selection lost'
Assert (((Resolve-GpuSelection $g @('GPU-C')) -join ',') -eq 'GPU-C') '4070 selection failed'
Assert (((Resolve-GpuSelection $g @('GPU-A','GPU-C') $true) -join ',') -eq 'GPU-A,GPU-C') 'Explicit mixed pair rejected'
Assert (((Resolve-GpuSelection $g @('GPU-A','GPU-B','GPU-C') $true) -join ',') -eq 'GPU-A,GPU-B,GPU-C') 'Explicit three-card selection rejected'
foreach($case in @(@{ids=@('GPU-A','GPU-C')},@{ids=@('GPU-A','GPU-B','GPU-C')},@{ids=@('GPU-X')},@{ids=@('GPU-A','GPU-A')},@{ids=@()})){
 $ids=$case.ids
 $failed=$false; try {Resolve-GpuSelection $g $ids | Out-Null} catch {$failed=$true}; Assert $failed 'Unsafe selection accepted'
}
Assert ((Get-LlamaArguments 'D:\models\test model.gguf' 512 128 3 999 512 8) -contains 'D:\models\test model.gguf') 'Model path altered'
# CSV quoting + formula-injection protection
$line=Format-CsvLine @('plain','with,comma','with"quote',"with`r`nnewline",' =cmd|calc','+1','@risk','-1','')
$ap=[char]39
$exp=('"plain","with,comma","with""quote","with'+"`r`n"+'newline","'+$ap+' =cmd|calc","'+$ap+'+1","'+$ap+'@risk","'+$ap+'-1",""')
Assert ($line -eq $exp) 'CSV quoting/injection wrong'
$tmp=Join-Path ([IO.Path]::GetTempPath()) ('abcc-export-'+[guid]::NewGuid().ToString()+'.csv')
Export-HistoryCsv @(,@('2026-01-01','tool','PRE','exp','ok','GPU-X','m.gguf','Standard',512,128,3,'1.23','run-1')) @('Date UTC','Tool','Phase','Experiment','Status','GPU UUIDs','Model','Preset','Prompt','Generation','Repeats','Throughput (t/s)','Run ID') $tmp
$back=@(Import-Csv -LiteralPath $tmp)
Assert ($back.Count -eq 1 -and $back[0].'Run ID' -eq 'run-1' -and [int]$back[0].Prompt -eq 512) 'CSV round-trip failed'
Remove-Item $tmp -Force
# All launcher scripts must parse cleanly on this PowerShell version
$errs=@()
foreach($f in @('Core.ps1','Center.ps1','Run-Job.ps1','Install.ps1','Web-Server.ps1','Tool-Archive.ps1','Start-Web.ps1')){
 $pe=$null;$tk=$null;[void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot "..\AI-Benchmarks\$f"),[ref]$tk,[ref]$pe)
 foreach($e in $pe){if($e -is [System.Management.Automation.ParseError]){$errs+="$f`: $($e.Message)"}}
}
Assert ($errs.Count -eq 0) "Parse errors: $($errs -join '; ')"
# Catalog must load as 30 discrete entries (16 benchmark + 14 runtime), not a pipeline-wrapped single object
$catJson=ConvertFrom-Json (Get-Content "$(Join-Path $PSScriptRoot ..\AI-Benchmarks\Catalog.json)" -Raw); $cat=@($catJson)
Assert ($cat.Count -eq 30 -and @($cat | Where-Object category -eq 'benchmark').Count -eq 16 -and @($cat | Where-Object category -eq 'runtime').Count -eq 14) 'Catalog load broken'
# .NET Framework 4.8 WinForms TextBox has no PlaceholderText property; forbid it in UI code
Assert (-not ((Get-Content "$(Join-Path $PSScriptRoot ..\AI-Benchmarks\Center.ps1)" -Raw) -match '\$[\w:]+\.PlaceholderText')) 'PlaceholderText is unavailable on PS 5.1/.NET FX WinForms'
# Marshal::SendMessage P/Invoke does not bind on this PS 5.1 machine; keep UI code P/Invoke-free
Assert (-not ((Get-Content "$(Join-Path $PSScriptRoot ..\AI-Benchmarks\Center.ps1)" -Raw) -match 'Marshal.*SendMessage')) 'Marshal::SendMessage does not bind on this PS 5.1; use pure-WinForms placeholder instead'
'Core assertions passed'
