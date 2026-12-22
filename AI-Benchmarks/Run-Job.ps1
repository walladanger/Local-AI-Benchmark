param([Parameter(Mandatory=$true)][string]$Request)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Core.ps1"
$job=Get-Content -LiteralPath $Request -Raw | ConvertFrom-Json
$dir=Split-Path -Parent $Request
if(Test-Path -LiteralPath "$dir\cancel"){Remove-Item -LiteralPath "$dir\cancel" -Force} # stale cancel from a previous attempt must not kill this run
$status='failed';$message='';$exitCode=-1;$started=[DateTime]::UtcNow.ToString('o')
try {
 if($job.tool -ne 'llama-bench'){throw 'Adapter not implemented'}
 $ids=@(Resolve-GpuSelection (Get-GpuInventory) @($job.gpus) ($job.allowMixed -eq $true))
 # Dedicated worker process: environment dies with worker; never changes Windows user/machine settings.
 $env:CUDA_DEVICE_ORDER='PCI_BUS_ID';$env:CUDA_VISIBLE_DEVICES=$ids -join ','
 if(!(Test-Path -LiteralPath $job.model -PathType Leaf) -or [IO.Path]::GetExtension($job.model) -ne '.gguf'){throw 'Select a valid GGUF file'}
 if(!(Test-Path -LiteralPath $job.exe -PathType Leaf) -or [IO.Path]::GetFileName($job.exe) -ne 'llama-bench.exe'){throw 'Select llama-bench.exe'}
 $argsList=Get-LlamaArguments $job.model $job.prompt $job.generation $job.repeats $job.layers $job.batch $job.threads
 & nvidia-smi -q | Out-File "$dir\gpu-before.txt" -Encoding utf8
 # Supervised execution: owned process only, timeout + cancellation via cancel file in the run dir.
 $quoted=(@($argsList | ForEach-Object {'"'+($_ -replace '"','\\"')+'"'}) -join ' ')
 $worker=Start-Process -FilePath $job.exe -ArgumentList $quoted -WorkingDirectory (Split-Path -Parent $job.exe) -WindowStyle Hidden -PassThru -RedirectStandardOutput "$dir\benchmark.json" -RedirectStandardError "$dir\stderr.txt"
 $timeout=0; if($job.PSObject.Properties['timeoutSeconds']){$timeout=[int]$job.timeoutSeconds}
 $sw=[Diagnostics.Stopwatch]::StartNew();$cancelled=$false;$timedOut=$false
 while(!$worker.HasExited){
  if(Test-Path -LiteralPath "$dir\cancel"){try{$worker.Kill()}catch{};$cancelled=$true;break}
  if($timeout -gt 0 -and $sw.Elapsed.TotalSeconds -ge $timeout){try{$worker.Kill()}catch{};$timedOut=$true;break}
  Start-Sleep -Milliseconds 500
 }
 $worker.WaitForExit();$exitCode=$worker.ExitCode
 if($cancelled){$status='cancelled';throw 'Run cancelled by user'}
 if($timedOut){$status='timeout';throw "Run exceeded timeout of $timeout s"}
 if($exitCode -ne 0){throw "llama-bench exited $exitCode"}
 $parsed=Get-Content "$dir\benchmark.json" -Raw | ConvertFrom-Json
 if(!$parsed){throw 'Empty benchmark JSON'}
 $status='completed-unverified-placement'
} catch {$message=$_.Exception.Message; $_ | Out-String | Out-File "$dir\diagnostic.txt" -Encoding utf8} finally {
 try {& nvidia-smi -q | Out-File "$dir\gpu-after.txt" -Encoding utf8} catch {}
 try {& nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name --format=csv,noheader | Out-File "$dir\gpu-apps-after.txt" -Encoding utf8} catch {}
 $result=[ordered]@{schema=1;runId=$job.runId;tool=$job.tool;phase=$job.phase;experiment=$job.experiment;started=$started;finished=[DateTime]::UtcNow.ToString('o');status=$status;exitCode=$exitCode;message=$message;settings=$job;placement='not independently verified'}
 $result | ConvertTo-Json -Depth 10 | Set-Content "$dir\result.tmp" -Encoding utf8
 Move-Item "$dir\result.tmp" "$dir\result.json" -Force
}
if($status -eq 'failed'){exit 1};exit 0
