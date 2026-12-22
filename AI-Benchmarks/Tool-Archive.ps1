# Extract only the requested executables and adjacent runtime DLLs.
function Expand-ToolArchive([string]$Archive,[string]$Destination,[string[]]$Executables){
 if(!$Executables -or @($Executables | Where-Object {$_ -notmatch '^[A-Za-z0-9_.-]+\.exe$'}).Count){throw 'Invalid executable list'}
 Add-Type -AssemblyName System.IO.Compression.FileSystem
 $zip=[IO.Compression.ZipFile]::OpenRead($Archive)
 try{
  $wanted=@{}; foreach($exe in $Executables){$wanted[$exe]=$true}
  $entries=@{}
  foreach($entry in $zip.Entries){
   $name=$entry.Name
   if(!$name -or (!$wanted.ContainsKey($name) -and $name -notmatch '^[A-Za-z0-9_.-]+\.dll$')){continue}
   if($entries.ContainsKey($name)){throw "Duplicate archive filename: $name"}
   $entries[$name]=$entry
  }
  foreach($exe in $Executables){if(!$entries.ContainsKey($exe)){throw "Archive missing $exe"}}
  # Names are flattened and restricted above, so archive paths cannot escape Destination.
  New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  foreach($name in $entries.Keys){
   [IO.Compression.ZipFileExtensions]::ExtractToFile($entries[$name],(Join-Path $Destination $name),$true)
  }
  @($Executables)
 }finally{$zip.Dispose()}
}
