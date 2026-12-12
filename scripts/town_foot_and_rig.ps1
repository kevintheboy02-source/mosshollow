param([Parameter(Mandatory=$true)][string[]]$Slugs)
# Runs look-bounds + foot close-up render, then --rig-only and --verify-rig for each slug.
Set-Location (Split-Path $PSScriptRoot -Parent)
$blender = if ($env:BLENDER) { $env:BLENDER } else { "blender" }  # set $env:BLENDER to your blender.exe
foreach ($slug in $Slugs) {
  $dir = "out\mosshollow_town\cast\$slug\v2"
  New-Item -ItemType Directory -Force $dir | Out-Null

  $p1 = Start-Process -FilePath $blender -ArgumentList '-b','--factory-startup','--python-exit-code','1','-P','blender/mosshollow_town_foot_preview.py','--',$slug `
        -RedirectStandardOutput "$dir\foot_log.txt" -RedirectStandardError "$dir\foot_err.txt" -NoNewWindow -PassThru -Wait
  Get-Content "$dir\foot_log.txt" | Select-String 'LOOK MEASURES|FOOT CLOSEUP'
  if ($p1.ExitCode -ne 0) { "FAILED foot_preview $slug exit $($p1.ExitCode)"; Get-Content "$dir\foot_err.txt" -Tail 15; exit 1 }

  $p2 = Start-Process -FilePath $blender -ArgumentList '-b','--factory-startup','--python-exit-code','1','-P','blender/mosshollow_town_charkit.py','--','--rig-only',$slug `
        -RedirectStandardOutput "$dir\rig_log.txt" -RedirectStandardError "$dir\rig_err.txt" -NoNewWindow -PassThru -Wait
  Get-Content "$dir\rig_log.txt" | Select-String 'SUPPORT VERIFIED'
  if ($p2.ExitCode -ne 0) { "FAILED rig-only $slug exit $($p2.ExitCode)"; Get-Content "$dir\rig_err.txt" -Tail 15; exit 1 }

  $p3 = Start-Process -FilePath $blender -ArgumentList '-b','--factory-startup','--python-exit-code','1','-P','blender/mosshollow_town_charkit.py','--','--verify-rig',$slug `
        -RedirectStandardOutput "$dir\verify_log.txt" -RedirectStandardError "$dir\verify_err.txt" -NoNewWindow -PassThru -Wait
  Get-Content "$dir\verify_log.txt" | Select-String 'SUPPORT VERIFIED'
  if ($p3.ExitCode -ne 0) { "FAILED verify-rig $slug exit $($p3.ExitCode)"; Get-Content "$dir\verify_err.txt" -Tail 15; exit 1 }

  "OK $slug"
}
