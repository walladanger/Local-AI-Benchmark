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
'Core assertions passed'
