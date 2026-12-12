param([Parameter(Mandatory=$true)][string[]]$Slugs)
# Look preview for authored Mosshollow Town characters: Cycles turnaround, Willow lineup,
# silhouette, then the labelled sheets. Logs go to out/mosshollow_town/cast/<slug>/v2/look_log.txt.
Set-Location (Split-Path $PSScriptRoot -Parent)
$blender = if ($env:BLENDER) { $env:BLENDER } else { "blender" }  # set $env:BLENDER to your blender.exe
foreach ($slug in $Slugs) {
  $dir = "out\mosshollow_town\cast\$slug\v2"
  New-Item -ItemType Directory -Force $dir | Out-Null
  $p = Start-Process -FilePath $blender -ArgumentList '-b','--factory-startup','--python-exit-code','1','-P','blender/mosshollow_town_charkit.py','--','--look',$slug `
       -RedirectStandardOutput "$dir\look_log.txt" -RedirectStandardError "$dir\look_err.txt" -NoNewWindow -PassThru -Wait
  Get-Content "$dir\look_log.txt" | Select-String 'LOOK MEASURES|REFERENCE HEIGHT'
  if ($p.ExitCode -ne 0) { "FAILED $slug exit $($p.ExitCode)"; Get-Content "$dir\look_err.txt" -Tail 12; continue }
  python blender/mosshollow_town_look_sheet.py $slug
  "OK $slug"
}
