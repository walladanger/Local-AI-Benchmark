# PowerShell 5.1-compatible helper functions. No global device-mask mutation.
function Get-GpuInventory {
 $rows=& nvidia-smi --query-gpu=name,uuid,pci.bus_id,memory.total,memory.used --format=csv,noheader,nounits 2>$null
 if($LASTEXITCODE -ne 0){throw 'nvidia-smi failed'}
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
function Write-LauncherLog([string]$message){
 $dir=Join-Path $PSScriptRoot 'logs\launcher'; New-Item -ItemType Directory -Force $dir | Out-Null
 Add-Content -LiteralPath (Join-Path $dir 'launcher.log') -Value ('{0:o} {1}' -f [DateTime]::UtcNow,$message) -Encoding UTF8
}
