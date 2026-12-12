param([string[]]$Slugs)
# Bake 1024x1024 albedo/mask/normal atlases, verify rigs, and export GLBs for all 22 town characters.
# Runs in small parallel waves (max 3 concurrent Blender processes) to stay safe on 15 GB RAM.
Set-Location (Split-Path $PSScriptRoot -Parent)
$blender = if ($env:BLENDER) { $env:BLENDER } else { "blender" }  # set $env:BLENDER to your blender.exe

if (-not $Slugs -or $Slugs.Count -eq 0) {
  $Slugs = @(
    "nana_clover","ottilie_hush","barnaby","rook",
    "lottie","mossback","thistle","vesper",
    "ivy","sorrel","posy","kip",
    "nettle","odo","quill","heron",
    "juniper","umber","wick","xyla","yarrow","zinnia"
  )
}

$maxConcurrent = 3
for ($i = 0; $i -lt $Slugs.Count; $i += $maxConcurrent) {
  $batch = $Slugs[$i..([Math]::Min($i + $maxConcurrent - 1, $Slugs.Count - 1))]
  $procs = @()
  foreach ($slug in $batch) {
    $dir = "out\mosshollow_town\cast\$slug\v2"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $p = Start-Process -FilePath $blender -ArgumentList '-b','--factory-startup','--python-exit-code','1','-P','blender/mosshollow_town_charkit.py','--','--publish',$slug `
         -RedirectStandardOutput "$dir\publish_log.txt" -RedirectStandardError "$dir\publish_err.txt" -NoNewWindow -PassThru
    $null = $p.Handle
    $procs += @{ slug = $slug; proc = $p; dir = $dir }
  }
  $batchFailed = $false
  foreach ($item in $procs) {
    $item.proc.WaitForExit()
    $code = $item.proc.ExitCode
    $slug = $item.slug
    $glb = "public\mosshollow_town\chars\$slug.glb"
    if ($code -ne 0 -or -not (Test-Path $glb)) {
      "FAILED publish $slug exit $code"
      Get-Content "$($item.dir)\publish_log.txt" -Tail 10 -ErrorAction SilentlyContinue
      Get-Content "$($item.dir)\publish_err.txt" -Tail 15 -ErrorAction SilentlyContinue
      $batchFailed = $true
      continue
    }
    $sz = [int]((Get-Item $glb).Length / 1024)
    $ver = (Get-Content "$($item.dir)\publish_log.txt" | Select-String 'SUPPORT VERIFIED' | Select-Object -Last 1)
    "PUBLISHED $slug ($sz KB) | $ver"
  }
  if ($batchFailed) { exit 1 }
}
