# AI Benchmark Control Center - local web server (Path B UI host)
# Binds to 127.0.0.1 only. Reuses Core.ps1 validation/CSV/metric logic. No public exposure.
param([int]$Port=8765,[string]$WebRoot="")
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Web # HttpUtility for query parsing (PS 5.1 does not load it by default)
. "$PSScriptRoot\Core.ps1"
. "$PSScriptRoot\Tool-Archive.ps1"
if(!$WebRoot){$WebRoot=Join-Path $PSScriptRoot 'web'}
$root=$PSScriptRoot;$tools=Join-Path $root 'tools';$history=Join-Path $root 'results'
New-Item -ItemType Directory -Force $tools,$history | Out-Null
$owned=@{} # runId -> process
$script:webInventory=@()
function Refresh-InventorySafe {try{$script:webInventory=@(Get-GpuInventory)}catch{$script:webInventory=@();Write-LauncherLog "GPU discovery: $($_.Exception.Message)"}}
function Send-Json($ctx,$obj){
 $json=($obj | ConvertTo-Json -Depth 12 -Compress)
 $bytes=[Text.Encoding]::UTF8.GetBytes($json)
 $ctx.Response.StatusCode=200;$ctx.Response.ContentType='application/json; charset=utf-8'
 $ctx.Response.Headers.Add('Cache-Control','no-store')
 $ctx.Response.ContentLength64=$bytes.Length;$ctx.Response.OutputStream.Write($bytes,0,$bytes.Length);$ctx.Response.Close()
}
function Send-Error($ctx,[string]$msg){Send-Json $ctx @{ok=$false;error=$msg}}
function Read-Body($ctx){
 $sr=New-Object IO.StreamReader($ctx.Request.InputStream,[Text.Encoding]::UTF8)
 $raw=$sr.ReadToEnd(); if(!$raw){@{}}else{$raw | ConvertFrom-Json}
}
function Get-Results {
 $rows=@()
 foreach($entry in @(Get-ChildItem $history -Filter result.json -Recurse -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)){
  try{
   $r=Get-Content -LiteralPath $entry.FullName -Raw | ConvertFrom-Json
   $metrics=@(Get-RunMetricRows $entry.DirectoryName)
   $rows += [pscustomobject]@{
    runId=$r.runId;started=$r.started;finished=$r.finished;tool=$r.tool;phase=$r.phase;experiment=$r.experiment
    status=$r.status;exitCode=$r.exitCode;message=$r.message
    gpus=@($r.settings.gpus);model=$r.settings.model;preset=$r.settings.preset
    prompt=$r.settings.prompt;generation=$r.settings.generation;repeats=$r.settings.repeats
    dir=$entry.DirectoryName
    metrics=@($metrics | ForEach-Object {[pscustomobject]@{Workload=$_.Workload;TokensPerSecond=$_.TokensPerSecond}})
   }
  }catch{Write-LauncherLog "Bad result: $($entry.FullName)"}
 }
 ,$rows
}
$listener=New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://127.0.0.1:$Port/")
$listener.Start()
Write-LauncherLog "Web server listening on http://127.0.0.1:$Port/"
Write-Host "AI Benchmark Control Center web UI: http://127.0.0.1:$Port/  (Ctrl+C to stop)"
try{
while($listener.IsListening){
 $ctx=$listener.GetContext()
 $path=$ctx.Request.Url.AbsolutePath
 try{
  switch -regex ($path){
   '^/api/system$' {
    Refresh-InventorySafe
    $cpu='unknown';$ramUsed=0;$ramTotal=0
    try{$cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name;$os=Get-CimInstance Win32_OperatingSystem;$ramTotal=[math]::Round($os.TotalVisibleMemorySize/1MB,1);$ramUsed=[math]::Round(($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)/1MB,1)}catch{}
    Send-Json $ctx @{ok=$true;cpu=$cpu;ramUsedGiB=$ramUsed;ramTotalGiB=$ramTotal;gpus=@($script:webInventory)}
    break
   }
   '^/api/catalog$' {
    $catJson=ConvertFrom-Json (Get-Content "$root\Catalog.json" -Raw)
    Send-Json $ctx @{ok=$true;entries=@($catJson)}
    break
   }
   '^/api/results$' {
    Send-Json $ctx @{ok=$true;rows=@(Get-Results)}
    break
   }
   '^/api/run$' {
    if($ctx.Request.HttpMethod -ne 'POST'){Send-Error $ctx 'POST only';break}
    $body=Read-Body $ctx
    $runId=[guid]::NewGuid().ToString()
    $dir=Join-Path $history $runId;New-Item -ItemType Directory -Path $dir | Out-Null
    $bodyHash=@{};foreach($prop in $body.PSObject.Properties){$bodyHash[$prop.Name]=$prop.Value}
    $bodyHash['runId']=$runId
    try{
     $ids=@(Resolve-GpuSelection (Get-GpuInventory) @($bodyHash.gpus) ($bodyHash.allowMixed -eq $true))
     $bodyHash['gpus']=$ids
     # auto-detect tool executable when field is empty/invalid
     if(-not $bodyHash.exe -or !(Test-Path -LiteralPath ([string]$bodyHash.exe) -PathType Leaf)){
      $cand=@(Get-ChildItem (Join-Path $tools 'llama-cpp-cuda') -Filter 'llama-bench.exe' -File -ErrorAction SilentlyContinue | Select-Object -First 1)
      if($cand){$bodyHash.exe=$cand[0].FullName;Write-LauncherLog "Auto-detected $($cand[0].FullName)"}
     }
     ($bodyHash | ConvertTo-Json -Depth 8) | Set-Content "$dir\request.json" -Encoding UTF8
     $p=Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$root\Run-Job.ps1`" -Request `"$dir\request.json`"" -WindowStyle Hidden -PassThru -RedirectStandardOutput "$dir\worker-out.txt" -RedirectStandardError "$dir\worker-error.txt"
     $owned[$runId]=$p
     Write-LauncherLog "Web run started $runId"
     Send-Json $ctx @{ok=$true;runId=$runId}
    }catch{Send-Error $ctx $_.Exception.Message}
    break
   }
   '^/api/run-status$' {
    $statuses=@()
    foreach($k in @($owned.Keys)){
     $p=$owned[$k];$done=Test-Path (Join-Path (Join-Path $history $k) 'result.json')
     $exited=$p.HasExited
     $statuses += [pscustomobject]@{runId=$k;running=(!$exited -and !$done);exitCode=$(if($exited){$p.ExitCode}else{$null})}
     if($done -and $exited){$owned.Remove($k)}
    }
    Send-Json $ctx @{ok=$true;runs=@($statuses)}
    break
   }
   '^/api/cancel$' {
    if($ctx.Request.HttpMethod -ne 'POST'){Send-Error $ctx 'POST only';break}
    $body=Read-Body $ctx
    $id=[string]$body.runId
    if($id -eq '*'){
     $n=0
     foreach($k in @($owned.Keys)){$d=Join-Path $history $k;if(Test-Path $d){Set-Content "$d\cancel" 'requested' -Encoding UTF8;$n++}}
     Write-LauncherLog "Web cancel requested for $n run(s)"
     Send-Json $ctx @{ok=$true;cancelled=$n}
    }else{
     $dir=Join-Path $history $id
     if(Test-Path $dir){Set-Content "$dir\cancel" 'requested' -Encoding UTF8;Send-Json $ctx @{ok=$true}}else{Send-Error $ctx 'unknown run'}
    }
    break
   }
   '^/api/models$' {
    $modelsRoot='D:\MODELS'
    $list=@()
    if(Test-Path $modelsRoot){
     foreach($f in @(Get-ChildItem $modelsRoot -Filter *.gguf -Recurse -File -ErrorAction SilentlyContinue)){
      $list += [pscustomobject]@{path=$f.FullName;name=$f.Name;sizeGiB=[math]::Round($f.Length/1GB,2);modified=$f.LastWriteTime.ToString('yyyy-MM-dd')}
     }
    }
    Send-Json $ctx @{ok=$true;models=@($list | Sort-Object sizeGiB)}
    break
   }
   '^/api/presets$' {
    $pdir=Join-Path $root 'presets';New-Item -ItemType Directory -Force $pdir | Out-Null
    if($ctx.Request.HttpMethod -eq 'GET'){
     $presets=@()
     foreach($f in @(Get-ChildItem $pdir -Filter *.json -File -ErrorAction SilentlyContinue)){
      try{$presets += [pscustomobject]@{name=$f.BaseName;modified=$f.LastWriteTime.ToString('yyyy-MM-dd HH:mm')}}catch{}
     }
     Send-Json $ctx @{ok=$true;presets=@($presets | Sort-Object name)}
    }elseif($ctx.Request.HttpMethod -eq 'POST'){
     $body=Read-Body $ctx
     $name=([string]$body.name -replace '[^A-Za-z0-9 _.-]','').Trim()
     if(!$name){Send-Error $ctx 'preset name required';break}
     $ph=@{};foreach($prop in $body.PSObject.Properties){$ph[$prop.Name]=$prop.Value}
     $ph['preset_name']=$name;$ph['saved']=(Get-Date).ToString('o')
     ($ph | ConvertTo-Json -Depth 10) | Set-Content (Join-Path $pdir "$name.json") -Encoding UTF8
     Write-LauncherLog "Preset saved: $name"
     Send-Json $ctx @{ok=$true;name=$name}
    }elseif($ctx.Request.HttpMethod -eq 'DELETE'){
     $body=Read-Body $ctx
     $name=([string]$body.name -replace '[^A-Za-z0-9 _.-]','').Trim()
     $f=Join-Path $pdir "$name.json"
     if(Test-Path -LiteralPath $f){Remove-Item -LiteralPath $f -Force;Write-LauncherLog "Preset deleted: $name";Send-Json $ctx @{ok=$true}}else{Send-Error $ctx 'no such preset'}
    }else{Send-Error $ctx 'method not allowed'}
    break
   }
   '^/api/preset-load$' {
    $q=[System.Web.HttpUtility]::ParseQueryString($ctx.Request.Url.Query)
    $name=([string]$q['name'] -replace '[^A-Za-z0-9 _.-]','').Trim()
    $f=Join-Path $root "presets\$name.json"
    if(Test-Path -LiteralPath $f){Send-Json $ctx @{ok=$true;preset=(Get-Content -LiteralPath $f -Raw | ConvertFrom-Json)}}else{Send-Error $ctx 'no such preset'}
    break
   }
   '^/api/tools$' {
    $man=Join-Path $root 'Tools-Manifest.json'
    if(!$man){Send-Error $ctx 'no manifest';break}
    $manJson=ConvertFrom-Json (Get-Content $man -Raw); $manArr=@($manJson)
    $toolsDir=Join-Path $root 'tools'
    $status=@()
    foreach($t in $manArr){
     $dest=Join-Path $toolsDir $t.installDir
     $found=@()
     foreach($exe in @($t.exes)){$p=Join-Path $dest $exe; if(Test-Path -LiteralPath $p){$found+=$exe}}
     $hashFile=Join-Path $toolsDir ($t.installDir+'.sha256')
     $status += [pscustomobject]@{id=$t.id;name=$t.name;tag=$t.tag;asset=$t.assetTemplate;note=$t.note;installed=@($found).Count -eq @($t.exes).Count;exeCount=@($found).Count;of=@($t.exes).Count;pinned=(Test-Path -LiteralPath $hashFile);dest=$dest}
    }
    Send-Json $ctx @{ok=$true;tools=@($status)}
    break
   }
   '^/api/tools/install$' {
    if($ctx.Request.HttpMethod -ne 'POST'){Send-Error $ctx 'POST only';break}
    $body=Read-Body $ctx
    $id=[string]$body.id
    $man=Join-Path $root 'Tools-Manifest.json'
    $manJson=ConvertFrom-Json (Get-Content $man -Raw); $manArr=@($manJson)
    $t=@($manArr | Where-Object id -eq $id) | Select-Object -First 1
    if(!$t){Send-Error $ctx "unknown tool: $id";break}
    try{
     $toolsDir=Join-Path $root 'tools'; New-Item -ItemType Directory -Force $toolsDir | Out-Null
     $asset=([string]$t.assetTemplate) -replace '\{tag\}',[string]$t.tag
     $url="https://github.com/ggml-org/llama.cpp/releases/download/$($t.tag)/$asset"
     $zip=Join-Path $toolsDir "$($t.id)-$($t.tag).zip.part"
     Write-LauncherLog "Tool install started: $id ($url)"
     # Stream download with progress log
     $wc=New-Object Net.WebClient
     $wc.Headers.Add('User-Agent','abcc-downloader')
     $wc.DownloadFile($url,$zip)
     $size=(Get-Item -LiteralPath $zip).Length
     Write-LauncherLog "Downloaded $($t.id) $($size/1MB) MB"
     # SHA256: TOFU-pin on first install; verify against pin on every later install
     $sha=(Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
     $hashFile=Join-Path $toolsDir ($t.installDir+'.sha256')
     if(Test-Path -LiteralPath $hashFile){
      $pin=(Get-Content -LiteralPath $hashFile -Raw).Trim()
      if($pin -ne $sha){Remove-Item -LiteralPath $zip -Force; throw "SHA256 mismatch vs pinned hash for $id — refusing to install"}
     } else {
      $sha | Set-Content -LiteralPath $hashFile -Encoding ASCII
      Write-LauncherLog "TOFU-pinned SHA256 for $id`: $sha"
     }
     $dest=Join-Path $toolsDir $t.installDir
     New-Item -ItemType Directory -Force $dest | Out-Null
     $extracted=@(Expand-ToolArchive $zip $dest @($t.exes))
     Remove-Item -LiteralPath $zip -Force
     Write-LauncherLog "Installed $id`: $($extracted -join ', ') -> $dest"
     Send-Json $ctx @{ok=$true;installed=@($extracted);dest=$dest;sha256=$sha}
    }catch{Write-LauncherLog "Tool install failed ($id): $($_.Exception.Message)";Send-Error $ctx $_.Exception.Message}
    break
   }
   '^/api/logs$' {
    $file=Join-Path $root 'logs\launcher\launcher.log'
    $tail=@()
    if(Test-Path -LiteralPath $file){$tail=@(Get-Content -LiteralPath $file -Tail 200)}
    Send-Json $ctx @{ok=$true;lines=@($tail)}
    break
   }
   '^/api/open$' {
    $q=[System.Web.HttpUtility]::ParseQueryString($ctx.Request.Url.Query)
    $dir=Join-Path $history ([string]$q['runId'])
    if((Test-Path $dir) -and (Test-Path (Join-Path $dir 'result.json'))){Invoke-Item $dir;Send-Json $ctx @{ok=$true}}else{Send-Error $ctx 'unknown run'}
    break
   }
   default {
    $rel=$path.TrimStart('/'); if(!$rel){$rel='index.html'}
    $file=Join-Path $WebRoot $rel
    $full=[IO.Path]::GetFullPath($file)
    if($full.StartsWith([IO.Path]::GetFullPath($WebRoot)) -and (Test-Path -LiteralPath $full -PathType Leaf)){
     $ext=[IO.Path]::GetExtension($full).ToLower()
     $mime=@{'.html'='text/html; charset=utf-8';'.js'='text/javascript';'.css'='text/css';'.svg'='image/svg+xml';'.png'='image/png';'.ico'='image/x-icon'}[$ext]
     if(!$mime){$mime='application/octet-stream'}
     $bytes=[IO.File]::ReadAllBytes($full)
     $ctx.Response.StatusCode=200;$ctx.Response.ContentType=$mime;$ctx.Response.ContentLength64=$bytes.Length
     $ctx.Response.OutputStream.Write($bytes,0,$bytes.Length);$ctx.Response.Close()
    }else{$ctx.Response.StatusCode=404;$ctx.Response.Close()}
   }
  }
 }catch{
  Write-LauncherLog "Request error: $($_.Exception.Message)"
  try{Send-Error $ctx $_.Exception.Message}catch{}
 }
}
}finally{
 $listener.Stop()
 Write-LauncherLog 'Web server stopped'
}
