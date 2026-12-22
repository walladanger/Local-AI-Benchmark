param([int]$Port=8765)
$ErrorActionPreference='Stop'
$url="http://127.0.0.1:$Port/"
# Keep the server in its own console so closing it stops the server.
$engine=Join-Path $PSHOME 'powershell.exe'
if(!(Test-Path -LiteralPath $engine)){$engine=Join-Path $PSHOME 'pwsh.exe'}
$server=Join-Path $PSScriptRoot 'Web-Server.ps1'
$process=Start-Process -FilePath $engine -ArgumentList @('-NoProfile','-File',('"'+$server+'"'),'-Port',"$Port") -PassThru
for($i=0;$i -lt 40;$i++){
 if($process.HasExited){throw "Web server exited with code $($process.ExitCode). Check launcher logs."}
 try{
  $response=Invoke-RestMethod -Uri ($url+'api/catalog') -TimeoutSec 1
  if($response.ok -and $response.entries){Start-Process $url;return}
 }catch{}
 Start-Sleep -Milliseconds 250
}
throw 'Web server did not become ready. Check its console and launcher logs.'
