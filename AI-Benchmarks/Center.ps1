param([ValidateSet('Launcher','Install','History')][string]$Mode='Launcher')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Core.ps1"
$root=$PSScriptRoot;$tools=Join-Path $root 'tools';$history=Join-Path $root 'results'
New-Item -ItemType Directory -Force $tools,$history | Out-Null
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$catalogJson=ConvertFrom-Json (Get-Content "$root\Catalog.json" -Raw) # PS 5.1 quirk: @(ConvertFrom-Json ...) and pipeline forms wrap array results into one element; assign first, wrap after
$catalog=@($catalogJson)
$script:inventory=@();$state=[pscustomobject]@{OwnedJobs=(New-Object System.Collections.ArrayList)};$script:currentCategory='benchmark'
$registrations=@{}
$config=Join-Path $root 'registered-apps.json'
if(Test-Path $config){try { (Get-Content $config -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object {$registrations[$_.Name]=[string]$_.Value} }catch{Write-LauncherLog "Registration read failed: $($_.Exception.Message)"}}
function Report-Error($e){Write-LauncherLog ([string]$e);[void][Windows.Forms.MessageBox]::Show([string]$e,'Launcher error')}
function Register-Exe($id,$path){$registrations[$id]=$path;$registrations | ConvertTo-Json | Set-Content $config -Encoding UTF8}
$script:uiFont=New-Object Drawing.Font('Segoe UI',9.75)
$script:tileFont=New-Object Drawing.Font('Segoe UI',10.5,[Drawing.FontStyle]::Bold)
$f=New-Object Windows.Forms.Form;$f.Text='AI Benchmark Control Center - v0.4 development';$f.Size=New-Object Drawing.Size(1050,800);$f.MinimumSize=New-Object Drawing.Size(760,560);$f.StartPosition='CenterScreen';$f.BackColor=[Drawing.Color]::FromArgb(29,33,40);$f.ForeColor=[Drawing.Color]::White;$f.Font=$script:uiFont
$top=New-Object Windows.Forms.FlowLayoutPanel;$top.Dock='Top';$top.Height=78;$top.Padding=New-Object Windows.Forms.Padding(10);$top.WrapContents=$true;$f.Controls.Add($top)
$body=New-Object Windows.Forms.FlowLayoutPanel;$body.Dock='Fill';$body.AutoScroll=$true;$body.Padding=New-Object Windows.Forms.Padding(12);$f.Controls.Add($body);$body.BringToFront()
$footer=New-Object Windows.Forms.Label;$footer.Dock='Bottom';$footer.Height=32;$footer.Text='Ready - prototype; verify GPU placement before interpreting scores';$f.Controls.Add($footer);$footer.BringToFront()
function Get-StageAccent([string]$stage){switch($stage){'Prototype adapter'{[Drawing.Color]::FromArgb(96,165,250)}'Adapter required'{[Drawing.Color]::FromArgb(250,176,5)}default{[Drawing.Color]::FromArgb(148,163,184)}}}
function Add-Button($parent,[string]$label,[scriptblock]$action,[int]$width=150,[int]$height=36){
 $b=New-Object Windows.Forms.Button;$b.Text=$label;$b.Width=$width;$b.Height=$height;$b.ForeColor=[Drawing.Color]::White;$b.BackColor=[Drawing.Color]::FromArgb(55,65,81);$b.Font=$script:uiFont;$b.FlatStyle='Flat';$b.FlatAppearance.MouseOverBackColor=[Drawing.Color]::FromArgb(75,85,99);$b.FlatAppearance.BorderSize=0;$b.Margin=New-Object Windows.Forms.Padding(6);$b.Add_Click($action);$parent.Controls.Add($b);$b
}
function Add-Tile($parent,[string]$name,[string]$stage,[scriptblock]$action){
 $accent=Get-StageAccent $stage
 $b=Add-Button $parent ("{0}`r`n`r`n{1}" -f $name,$stage) $action 176 176
 $b.Font=$script:tileFont;$b.FlatAppearance.BorderColor=$accent;$b.FlatAppearance.BorderSize=2
 $b
}
function Add-Label($parent,[string]$value,[int]$width=690,[int]$height=28){$l=New-Object Windows.Forms.Label;$l.Text=$value;$l.Width=$width;$l.Height=$height;$l.ForeColor=[Drawing.Color]::White;$l.Font=$script:uiFont;$parent.Controls.Add($l);$l}
function Reset-Body($tiles=$false){$body.Controls.Clear();if($tiles){$body.FlowDirection='LeftToRight';$body.WrapContents=$true}else{$body.FlowDirection='TopDown';$body.WrapContents=$false}}
$script:gpuError=''
function Refresh-Inventory {try{$script:inventory=@(Get-GpuInventory);$script:gpuError=''}catch{$script:inventory=@();$script:gpuError="$_";Write-LauncherLog "GPU discovery: $($_.Exception.Message)"}}
function Show-System {Refresh-Inventory;try{$c=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name;$r=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)}catch{$c='CPU unavailable';$r='?'};$sys.Text="$c | RAM $r GiB | GPUs: $($script:inventory.Count)$(if($script:gpuError){' | GPU discovery failed: '+$script:gpuError})"}
function Browse-File($filter,$initial){$d=New-Object Windows.Forms.OpenFileDialog;$d.Filter=$filter;if(Test-Path $initial){$d.InitialDirectory=$initial};try{if($d.ShowDialog() -eq 'OK'){$d.FileName}}finally{$d.Dispose()}}
function Show-Grid([string]$category){
 $script:currentCategory=$category;Reset-Body $true
 foreach($item in @($catalog | Where-Object category -eq $category)){
  $tile=$item;$handler={Show-Dashboard $tile}.GetNewClosure()
  [void](Add-Tile $body $item.name $item.stage $handler)
 }
}
# Get-RunMetricRows is shared from Core.ps1
function Show-RunChart($dir){
 $metrics=@(Get-RunMetricRows $dir)
 if(!$metrics.Count){[void][Windows.Forms.MessageBox]::Show('No supported measured chart data in this run. Open raw results instead.');return}
 Add-Type -AssemblyName System.Windows.Forms.DataVisualization
 $w=New-Object Windows.Forms.Form;$w.Text='Selected run - measured throughput (placement may be unverified)';$w.Size=New-Object Drawing.Size(780,490);$w.StartPosition='CenterParent'
 $chart=New-Object Windows.Forms.DataVisualization.Charting.Chart;$chart.Dock='Fill';$w.Controls.Add($chart)
 $area=New-Object Windows.Forms.DataVisualization.Charting.ChartArea('Results');$area.AxisY.Title='Tokens/sec';$area.AxisX.Interval=1;$area.AxisX.LabelStyle.Angle=-35;$chart.ChartAreas.Add($area)
 $series=New-Object Windows.Forms.DataVisualization.Charting.Series('Measured throughput');$series.ChartType='Column';$series.ChartArea='Results';$series.IsValueShownAsLabel=$true;$series.LabelFormat='0.00';$chart.Series.Add($series)
 foreach($m in $metrics){[void]$series.Points.AddXY([string]$m.Workload,[double]$m.TokensPerSecond)}
 try{[void]$w.ShowDialog($f)}finally{$w.Dispose()}
}
function Show-History {
 Reset-Body;[void](Add-Label $body 'Results history - select a row for details or graph; click column headers to sort' 850 36)
 $table=New-Object Windows.Forms.DataGridView;$table.Width=[math]::Max(660,$body.ClientSize.Width-40);$table.Height=350;$table.ReadOnly=$true;$table.AllowUserToAddRows=$false;$table.AllowUserToDeleteRows=$false;$table.AllowUserToOrderColumns=$true;$table.RowHeadersVisible=$false;$table.SelectionMode='FullRowSelect';$table.MultiSelect=$false;$table.AutoSizeColumnsMode='DisplayedCells';$table.ClipboardCopyMode='EnableAlwaysIncludeHeaderText';$body.Controls.Add($table)
 $search=New-Object Windows.Forms.TextBox;$search.Width=690;$search.Text=[string]$script:historyFilter;$body.Controls.Add($search)
 # Pure-WinForms placeholder: no P/Invoke, no PlaceholderText (both fail on this PS 5.1/.NET FX combo)
 $script:searchCue='Search results (date, tool, model, status, GPU…)'
 $script:cueBusy=$false
 $setCue={if($script:cueBusy){return};$script:cueBusy=$true;try{if(!$search.Text){$search.Text=$script:searchCue;$search.ForeColor=[Drawing.Color]::FromArgb(120,130,150)}}finally{$script:cueBusy=$false}}
 & $setCue
 $search.Add_GotFocus({if($search.Text -eq $script:searchCue){$script:cueBusy=$true;try{$search.Text='';$search.ForeColor=[Drawing.Color]::White}finally{$script:cueBusy=$false}}})
 $search.Add_LostFocus({& $setCue})
 $applyFilter={param($text)$script:historyFilter=[string]$text;foreach($row in $table.Rows){$row.Visible=(!$script:historyFilter -or ((@($row.Cells | ForEach-Object {[string]$_.Value}) -join ' ') -like ('*'+$script:historyFilter+'*')))}}.GetNewClosure()
 $search.Add_TextChanged({if(!$script:cueBusy){& $applyFilter ([string]$search.Text -replace [regex]::Escape($script:searchCue),'')}})
 foreach($col in @('Date UTC','Tool','Phase','Experiment','Status','GPU UUIDs','Model','Preset','Prompt','Generation','Repeats','Throughput (t/s)','Run ID')){[void]$table.Columns.Add($col,$col)}
 $entries=@(Get-ChildItem $history -Filter result.json -Recurse -File | Sort-Object LastWriteTime -Descending)
 foreach($entry in $entries){try{
  $r=Get-Content -LiteralPath $entry.FullName -Raw | ConvertFrom-Json;$s=$r.settings;$metrics=@(Get-RunMetricRows $entry.DirectoryName)
  $summary=($metrics | ForEach-Object { '{0}: {1:N2}' -f $_.Workload,$_.TokensPerSecond }) -join '; '
  $idx=$table.Rows.Add();$row=$table.Rows[$idx];$values=@($r.started,$r.tool,$r.phase,$r.experiment,$r.status,($s.gpus -join ', '),$s.model,$s.preset,$s.prompt,$s.generation,$s.repeats,$summary,$r.runId)
  for($i=0;$i -lt $values.Count;$i++){$row.Cells[$i].Value=$values[$i]};$row.Tag=$entry.DirectoryName
 }catch{Write-LauncherLog "Bad result: $($entry.FullName) : $($_.Exception.Message)"}}
 & $applyFilter $search.Text
 [void](Add-Button $body 'View selected run graph' ({try{if($table.SelectedRows.Count){Show-RunChart $table.SelectedRows[0].Tag}}catch{Report-Error $_}}.GetNewClosure()) 220)
 [void](Add-Button $body 'Open selected run details' ({if($table.SelectedRows.Count){Invoke-Item -LiteralPath $table.SelectedRows[0].Tag}}.GetNewClosure()) 220)
 [void](Add-Button $body 'Copy selected rows' ({try{
  $txt=@($table.SelectedRows | ForEach-Object { (@($_.Cells | ForEach-Object {[string]$_.Value}) -join "`t") }) -join "`r`n"
  if($txt){[Clipboard]::SetText($txt); $footer.Text="Copied $($table.SelectedRows.Count) row(s)"} else {$footer.Text='No rows selected'}
 }catch{Report-Error $_}}.GetNewClosure()) 220)
 [void](Add-Button $body 'Export visible rows CSV' ({try{
  $rows=@(foreach($row in $table.Rows){if($row.Visible){,@($row.Cells | ForEach-Object {[string]$_.Value})}})
  $headers=@($table.Columns | ForEach-Object {[string]$_.HeaderText})
  $out=Join-Path $history ('export-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.csv')
  Export-HistoryCsv $rows $headers $out; Invoke-Item $out
 }catch{Report-Error $_}}.GetNewClosure()) 230)
 [void](Add-Button $body 'Open results folder' {Invoke-Item $history} 180)
 [void](Add-Button $body 'Refresh results' {Show-History} 180)
 [void](Add-Label $body 'Prototype: selected-run graph only for readable llama-bench metrics. High scores, PRE/POST comparisons and other metric adapters remain pending. CSV export includes filtered-visible rows.' 850 55)
}
function Show-Dashboard($item){
 Reset-Body;[void](Add-Label $body $item.name 690 38);[void](Add-Label $body ($item.description+' | '+$item.stage) 690 30)
 [void](Add-Button $body 'Back to apps' {Show-Grid $script:currentCategory})
 if($item.url){$url=$item.url;[void](Add-Button $body 'Official / source page' ({Start-Process $url}.GetNewClosure()) 190)}
 if($item.dashboardNotes){
  [void](Add-Label $body ('Model format: '+($item.modelFormats -join ', ')) 690 30)
  [void](Add-Label $body ([string]$item.dashboardNotes) 690 110)
  [void](Add-Label $body 'Planned adapter controls (not yet executable):' 690 30)
  foreach($control in @($item.controls)){[void](Add-Label $body ('  - '+$control) 690 25)}
  foreach($doc in @($item.docs)){$docUrl=[string]$doc;[void](Add-Button $body $docUrl ({Start-Process $docUrl}.GetNewClosure()) 690 32)}
 }
 $id=$item.id
 if($id -ne 'llama-bench'){
  [void](Add-Label $body 'Automated presets, installer, device verification and result adapters still need implementation.' 690 50)
  # Native GUI registration only for named GUI applications, not CLI tools or server executables.
  if($id -in @('MLPerf','OCCT','HWiNFO','Procyon','AIDA64','GeekbenchAI','3DMark','LMStudio')){
   $native=$id
   [void](Add-Button $body 'Locate installed native GUI' ({try{$p=Browse-File 'Applications|*.exe' $root;if($p){Register-Exe $native $p;$footer.Text="Registered $native"}}catch{Report-Error $_}}.GetNewClosure()) 235)
   [void](Add-Button $body 'Open native GUI (manual)' ({try{$p=$registrations[$native];if(!$p -or !(Test-Path -LiteralPath $p)){throw 'Locate the installed application first'};Start-Process -FilePath $p -WorkingDirectory (Split-Path -Parent $p);Write-LauncherLog "Manual native launch: $native (GPU selection not enforced)"}catch{Report-Error $_}}.GetNewClosure()) 235)
   [void](Add-Label $body 'Manual GUI only: no CUDA isolation, settings injection or app log capture is claimed.' 690 45)
  }
  return
 }
 Refresh-Inventory
 [void](Add-Label $body 'Select actual cards. Default: both 3090s. Mixed 3090/4070 runs require opt-in.' 690 30)
 $gpuList=New-Object Windows.Forms.CheckedListBox;$gpuList.Width=690;$gpuList.Height=95;$gpuList.CheckOnClick=$true;$body.Controls.Add($gpuList)
 $inv=@($script:inventory);foreach($g in $inv){[void]$gpuList.Items.Add("$($g.Name) | $($g.Bus) | $($g.UsedMiB)/$($g.TotalMiB) MiB | $($g.UUID)",$g.Name -eq 'NVIDIA GeForce RTX 3090')}
 $mixed=New-Object Windows.Forms.CheckBox;$mixed.Text='Allow selected 3090(s) + 4070 in one benchmark (manual opt-in)';$mixed.Width=690;$mixed.Height=30;$mixed.Checked=$false;$body.Controls.Add($mixed)
 $model=New-Object Windows.Forms.TextBox;$model.Width=690;$model.ReadOnly=$true;$body.Controls.Add($model)
 [void](Add-Button $body 'Choose GGUF model' ({$p=Browse-File 'GGUF models|*.gguf' 'D:\MODELS';if($p){$model.Text=$p}}.GetNewClosure()) 195)
 $exe=New-Object Windows.Forms.TextBox;$exe.Width=690;$exe.ReadOnly=$true;$exe.Text=[string]$registrations['llama-bench'];$body.Controls.Add($exe)
 if(!$exe.Text){$candidate=Get-ChildItem (Join-Path $tools 'llama') -Filter llama-bench.exe -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 1;if($candidate){$exe.Text=$candidate.FullName}}
 [void](Add-Button $body 'Locate llama-bench.exe' ({$p=Browse-File 'llama-bench executable|llama-bench.exe' $tools;if($p){$exe.Text=$p;Register-Exe 'llama-bench' $p}}.GetNewClosure()) 220)
 $preset=New-Object Windows.Forms.ComboBox;$preset.DropDownStyle='DropDownList';$preset.Width=300;[void]$preset.Items.AddRange(@('Quick','Standard','Long prompt','Custom'));$body.Controls.Add($preset)
 $settings=@{};foreach($spec in @(@('prompt',512,1,262144),@('generation',128,1,8192),@('repeats',3,1,30),@('layers',999,1,999),@('batch',512,1,8192),@('threads',8,1,128))){
  [void](Add-Label $body ([string]$spec[0]) 300 20);$n=New-Object Windows.Forms.NumericUpDown;$n.Width=150;$n.Minimum=$spec[2];$n.Maximum=$spec[3];$n.Value=$spec[1];$settings[$spec[0]]=$n;$body.Controls.Add($n)
 }
 $preset.Add_SelectedIndexChanged({switch($preset.Text){'Quick'{$settings.prompt.Value=512;$settings.generation.Value=128;$settings.repeats.Value=1};'Standard'{$settings.prompt.Value=2048;$settings.generation.Value=128;$settings.repeats.Value=3};'Long prompt'{$settings.prompt.Value=8192;$settings.generation.Value=256;$settings.repeats.Value=3}}}.GetNewClosure());$preset.SelectedIndex=1
 [void](Add-Label $body 'Worker timeout in seconds (0 = no timeout)' 300 20);$timeoutN=New-Object Windows.Forms.NumericUpDown;$timeoutN.Width=150;$timeoutN.Minimum=0;$timeoutN.Maximum=604800;$timeoutN.Value=3600;$timeoutN.Increment=60;$body.Controls.Add($timeoutN)
 [void](Add-Label $body 'Experiment name / change notes (optional)');$experiment=New-Object Windows.Forms.TextBox;$experiment.Width=400;$experiment.Text='baseline';$body.Controls.Add($experiment)
 $phase=New-Object Windows.Forms.ComboBox;$phase.DropDownStyle='DropDownList';[void]$phase.Items.AddRange(@('PRE','POST','Diagnostic'));$phase.SelectedIndex=0;$body.Controls.Add($phase)
 [void](Add-Button $body 'Run selected benchmark' ({
  try{
   if(@($state.OwnedJobs | Where-Object {!$_.Process.HasExited}).Count){throw 'A launcher benchmark is already running'}
   $ids=@(foreach($i in $gpuList.CheckedIndices){$inv[[int]$i].UUID});$ids=@(Resolve-GpuSelection (Get-GpuInventory) $ids $mixed.Checked)
   $selected=@($inv | Where-Object {$_.UUID -in $ids});$isMixed=($selected.Count -gt 1 -and @($selected | Where-Object Name -eq 'NVIDIA GeForce RTX 4070').Count -gt 0)
   if($isMixed){$confirm=[Windows.Forms.MessageBox]::Show('Run one benchmark across the selected 3090(s) and PCIe x1 4070? This may slow shared inference and affect the display.','Confirm mixed GPU run','YesNo','Warning');if($confirm -ne 'Yes'){return}}
   if(!(Test-Path -LiteralPath $model.Text -PathType Leaf)){throw 'Select a GGUF model'};if(!(Test-Path -LiteralPath $exe.Text -PathType Leaf)){throw 'Locate llama-bench.exe'}
   $runId=[guid]::NewGuid().ToString();$dir=Join-Path $history $runId;New-Item -ItemType Directory -Path $dir | Out-Null
   $request=[ordered]@{runId=$runId;tool='llama-bench';gpus=$ids;allowMixed=[bool]$isMixed;model=$model.Text;exe=$exe.Text;experiment=$experiment.Text;phase=$phase.Text;preset=$preset.Text;timeoutSeconds=[int]$timeoutN.Value}
   foreach($k in $settings.Keys){$request[$k]=[int]$settings[$k].Value}
   $path=Join-Path $dir 'request.json';$request | ConvertTo-Json -Depth 5 | Set-Content $path -Encoding UTF8
   $p=Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList "-NoProfile -File `"$root\Run-Job.ps1`" -Request `"$path`"" -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$dir\worker-out.txt" -RedirectStandardError "$dir\worker-error.txt" -PassThru
   [void]$state.OwnedJobs.Add([pscustomobject]@{Process=$p;Dir=$dir;Reported=$false});$footer.Text="Running $runId";Write-LauncherLog "Started $runId"
  }catch{Report-Error $_}
 }.GetNewClosure()) 230 42)
 [void](Add-Button $body 'Cancel running benchmark' ({try{
  $n=0;foreach($j in @($state.OwnedJobs)){if(!$j.Process.HasExited){Set-Content -LiteralPath (Join-Path $j.Dir 'cancel') -Value 'requested' -Encoding UTF8;$n++}}
  $footer.Text="Cancellation requested for $n run(s)";Write-LauncherLog "Cancel requested ($n)"
 }catch{Report-Error $_}}.GetNewClosure()) 230)
 [void](Add-Label $body 'Prototype: no timeout, cancellation or full-offload proof. Stay present during tests; do not use for unattended operation yet.' 690 65)
}
[void](Add-Button $top 'Benchmark apps' {Show-Grid 'benchmark'} 135)
[void](Add-Button $top 'Model runtimes' {Show-Grid 'runtime'} 135)
[void](Add-Button $top 'Results / scores' {Show-History} 135)
[void](Add-Button $top 'Launcher logs' {New-Item -ItemType Directory -Force "$root\logs\launcher" | Out-Null;Invoke-Item "$root\logs\launcher"} 125)
[void](Add-Button $top 'Refresh hardware' {Show-System} 135)
$sys=Add-Label $top 'Discovering hardware' 900 25
$timer=New-Object Windows.Forms.Timer;$timer.Interval=1000;$timer.Add_Tick({foreach($j in $state.OwnedJobs){if(!$j.Reported -and $j.Process.HasExited){$j.Reported=$true;$footer.Text="Finished (exit $($j.Process.ExitCode)); open Results. $($j.Dir)";Write-LauncherLog $footer.Text}}});$timer.Start()
$f.Add_FormClosing({param($sender,$e) if(@($state.OwnedJobs | Where-Object {!$_.Process.HasExited}).Count){$e.Cancel=$true;[void][Windows.Forms.MessageBox]::Show('A benchmark is running. Wait until it exits before closing.')}})
try{Write-LauncherLog 'Launcher started';Show-System;if($Mode -eq 'History'){Show-History}else{Show-Grid 'benchmark'};if($Mode -eq 'Install'){[void][Windows.Forms.MessageBox]::Show('Automated dependency installer is pending adapter validation. Use the app dashboards to locate installed tools.')} ;[void]$f.ShowDialog()}catch{Report-Error $_}finally{$timer.Dispose();$f.Dispose()}
