$ErrorActionPreference='Stop'
. "$PSScriptRoot\..\AI-Benchmarks\Tool-Archive.ps1"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$base=Join-Path ([IO.Path]::GetTempPath()) ('abcc-archive-test-'+[guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $base | Out-Null
function New-TestArchive($path,[string[]]$names){
 $z=[IO.Compression.ZipFile]::Open($path,[IO.Compression.ZipArchiveMode]::Create)
 try{foreach($name in $names){$e=$z.CreateEntry($name);$s=$e.Open();try{$s.WriteByte(42)}finally{$s.Dispose()}}}finally{$z.Dispose()}
}
try{
 $archive=Join-Path $base 'good.zip';$dest=Join-Path $base 'installed'
 New-TestArchive $archive @('bin/llama-bench.exe','bin/ggml-cuda.dll','../ignored.txt')
 $result=@(Expand-ToolArchive $archive $dest @('llama-bench.exe'))
 if($result.Count -ne 1 -or !(Test-Path (Join-Path $dest 'ggml-cuda.dll')) -or !(Test-Path (Join-Path $dest 'llama-bench.exe'))){throw 'Runtime files missing'}
 $bad=Join-Path $base 'bad.zip';New-TestArchive $bad @('a/llama-bench.exe','b/llama-bench.exe')
 $failed=$false;try{Expand-ToolArchive $bad (Join-Path $base 'bad-dest') @('llama-bench.exe') | Out-Null}catch{$failed=$true}
 if(!$failed -or (Test-Path (Join-Path $base 'bad-dest'))){throw 'Duplicate archive entries were accepted'}
 $failed=$false;try{Expand-ToolArchive $archive (Join-Path $base 'missing-dest') @('missing.exe') | Out-Null}catch{$failed=$true}
 if(!$failed -or (Test-Path (Join-Path $base 'missing-dest'))){throw 'Missing executable was accepted'}
 'Tool archive assertions passed'
}finally{
 # Remove only the known files created by this test.
 foreach($name in @('good.zip','bad.zip','installed\llama-bench.exe','installed\ggml-cuda.dll','installed','')){
  $p=if($name){Join-Path $base $name}else{$base}
  if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Force}
 }
}
