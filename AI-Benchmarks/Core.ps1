# PowerShell 5.1-compatible helper functions. No global device-mask mutation.
function Get-GpuInventory {
 # PS 5.1 + ErrorActionPreference=Stop turns native stderr writes into terminating errors; run with Continue
 $oldEAP=$ErrorActionPreference;$global:LASTEXITCODE=0;$ErrorActionPreference='Continue'
 try{ $rows=& nvidia-smi --query-gpu=name,uuid,pci.bus_id,memory.total,memory.used --format=csv,noheader,nounits 2>$null } finally { $ErrorActionPreference=$oldEAP }
 if($LASTEXITCODE -ne 0 -or !$rows){throw 'nvidia-smi failed'}
 @($rows | ForEach-Object {
  $p=$_ -split ',\s*'; if($p.Count -ne 5){throw 'Unexpected nvidia-smi CSV'}
  [pscustomobject]@{Name=$p[0].Trim();UUID=$p[1].Trim();Bus=$p[2].Trim();TotalMiB=[int]$p[3];UsedMiB=[int]$p[4]}
 } | Sort-Object Bus)
}
function Resolve-GpuSelection($inventory,[string[]]$ids,[bool]$allowMixed=$false){
 if(!$ids -or $ids.Count -gt 3 -or @($ids | Select-Object -Unique).Count -ne $ids.Count){throw 'Select one to three distinct supported GPUs.'}
 $selected=@(foreach($id in $ids){$m=@($inventory | Where-Object UUID -eq $id); if($m.Count -ne 1){throw "GPU absent or ambiguous: $id"}; $m[0]})
 if(@($selected | Where-Object {$_.Name -notin @('NVIDIA GeForce RTX 3090','NVIDIA GeForce RTX 4070')}).Count){throw 'Unsupported device'}
 if($selected.Count -gt 1 -and @($selected | Where-Object Name -eq 'NVIDIA GeForce RTX 4070').Count -and !$allowMixed){throw 'Mixed 3090/4070 workloads require explicit opt-in.'}
 $ids
}
function Get-LlamaArguments([string]$model,[int]$prompt,[int]$generation,[int]$repeats,[int]$layers,[int]$batch,[int]$threads){
 if(!$model -or $prompt -lt 1 -or $generation -lt 1 -or $repeats -lt 1 -or $layers -lt 1 -or $batch -lt 1 -or $threads -lt 1){throw 'Invalid benchmark options'}
 @('-m',$model,'-ngl',"$layers",'-p',"$prompt",'-n',"$generation",'-r',"$repeats",'-b',"$batch",'-t',"$threads",'-o','json')
}
# CSV helpers: Excel-compatible quoting plus formula-injection protection.
function Protect-CsvCell($value){
 $s=[string]$value
 if($s.TrimStart() -match '^[=+@\-]'){$s="'"+$s} # neutralize spreadsheet formula prefixes
 $s # return
}
function Format-CsvLine([object[]]$cells){
 (@($cells | ForEach-Object {'"'+((Protect-CsvCell $_) -replace '"','""')+'"'}) -join ',')
}
function Export-HistoryCsv([object[]]$cellRows,[string[]]$headers,[string]$path){
 if(!$path){throw 'Export path required'}
 $lines=@((Format-CsvLine $headers))
 foreach($r in @($cellRows)){ if(@($r).Count){ $lines+=,(Format-CsvLine @($r)) } }
 ($lines -join "`r`n")+"`r`n" | Set-Content -LiteralPath $path -Encoding UTF8
 Write-LauncherLog "Exported $(@($cellRows).Count) rows to $path"
}
function Get-RunMetricRows($dir){
 $p=Join-Path $dir 'benchmark.json';if(!(Test-Path -LiteralPath $p -PathType Leaf)){return @()}
 try{
  $raw=Get-Content -LiteralPath $p -Raw | ConvertFrom-Json
  @($raw | ForEach-Object {
   if($null -eq $_.avg_ts -or $null -eq $_.n_prompt -or $null -eq $_.n_gen){return}
   $v=[double]$_.avg_ts;if([double]::IsNaN($v) -or [double]::IsInfinity($v) -or $v -lt 0){return}
   [pscustomobject]@{Workload="pp $($_.n_prompt) / tg $($_.n_gen)";TokensPerSecond=$v}
  }) | Where-Object {$_}
 }catch{ Write-LauncherLog "Metric read failed: $p : $($_.Exception.Message)"; @() }
}
function Write-LauncherLog([string]$message){
 $dir=Join-Path $PSScriptRoot 'logs\launcher'; New-Item -ItemType Directory -Force $dir | Out-Null
 Add-Content -LiteralPath (Join-Path $dir 'launcher.log') -Value ('{0:o} {1}' -f [DateTime]::UtcNow,$message) -Encoding UTF8
}
