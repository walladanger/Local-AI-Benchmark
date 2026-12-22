$ErrorActionPreference='Stop'
$root='D:\AI-Benchmarks'
New-Item -ItemType Directory -Force $root | Out-Null
foreach($name in @('Center.ps1','Core.ps1','Run-Job.ps1','Catalog.json','README.txt','Install.ps1','Install.cmd')){
 $src=Join-Path $PSScriptRoot $name;$dst=Join-Path $root $name
 if([IO.Path]::GetFullPath($src) -ne [IO.Path]::GetFullPath($dst)){
  if(Test-Path $dst){$backup=Join-Path $root 'upgrade-backup';New-Item -ItemType Directory -Force $backup | Out-Null;Copy-Item $dst (Join-Path $backup ("$name."+[guid]::NewGuid().ToString()))}
  Copy-Item -LiteralPath $src -Destination $dst -Force
 }
}
# Copy web application files while retaining backups of installed versions.
foreach($name in @('Web-Server.ps1','Tool-Archive.ps1','Tools-Manifest.json','Start-Web.ps1','web\index.html')){
 $src=Join-Path $PSScriptRoot $name;$dst=Join-Path $root $name
 if([IO.Path]::GetFullPath($src) -eq [IO.Path]::GetFullPath($dst)){continue}
 New-Item -ItemType Directory -Force (Split-Path -Parent $dst) | Out-Null
 if(Test-Path -LiteralPath $dst){
  $backup=Join-Path $root 'upgrade-backup';New-Item -ItemType Directory -Force $backup | Out-Null
  Copy-Item -LiteralPath $dst -Destination (Join-Path $backup ((Split-Path -Leaf $name)+'.'+[guid]::NewGuid().ToString()))
 }
 Copy-Item -LiteralPath $src -Destination $dst -Force
}
$desktop=[Environment]::GetFolderPath('Desktop');$shell=New-Object -ComObject WScript.Shell
foreach($mode in @('Launcher','Install','History')){
 $link=$shell.CreateShortcut((Join-Path $desktop "AI Benchmarks - $mode.lnk"));$link.TargetPath="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe";$link.Arguments="-NoProfile -WindowStyle Hidden -File `"$root\Center.ps1`" -Mode $mode";$link.WorkingDirectory=$root;$link.Save()
}
$link=$shell.CreateShortcut((Join-Path $desktop 'AI Benchmark Control Center.lnk'))
$link.TargetPath="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$link.Arguments="-NoProfile -File `"$root\Start-Web.ps1`""
$link.WorkingDirectory=$root;$link.Save()
& "$root\Start-Web.ps1"
