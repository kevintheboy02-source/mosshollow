# Mosshollow Town · Batch 1 handoff to Sol

Gate 1 was approved on 2026-12-05. The four unbaked Blender rigs below are the inputs for task 2.3. Their numeric cards preserve the primary volumes and prop placement from Sol’s approved blockouts. Material slots carry the sheet palettes. Added detail includes Nana’s facial stripes and apron pockets, Ottilie’s face rings and half-moon spectacles, Barnaby’s incisors and adze, and Rook’s split beak and patched waistcoat.

| Character | Source rig | Numeric recipe | Triangles | Joints | Standing height | Prop sockets |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Nana Clover | [Blender](cast/nana_clover/rig.blend) | [Card](cast/nana_clover/rig_card.json) | 11,008 | 21 | 1.773 m | rolling_pin, bread_peel |
| Ottilie Hush | [Blender](cast/ottilie_hush/rig.blend) | [Card](cast/ottilie_hush/rig_card.json) | 13,924 | 20 | 2.239 m | star_chart_scroll |
| Barnaby | [Blender](cast/barnaby/rig.blend) | [Card](cast/barnaby/rig_card.json) | 10,056 | 21 | 2.052 m | adze, fitting_plank |
| Rook | [Blender](cast/rook/rig.blend) | [Card](cast/rook/rig_card.json) | 10,200 | 21 | 1.866 m | wick_pole, small_ladder |

Height is measured from sole to crown or ear, excluding hand props. The shipped Willow skin measures 1.865825 m. The corresponding Willow ratios are 0.95, 1.20, 1.10 and 1.00.

All four rigs have Blink, Smile, Frown, Surprise, Concern, Anger and Curiosity plus the five speech targets AA, EE, OH, MBP and FV. Mouth targets drive both aperture and lower jaw. Set a named key on every mesh that carries it. The first prop in each row is included and weighted to its attachment joint. Bones carry the prefix `socket_`. The secondary sockets on the opposite hand are available for the bread peel, fitting plank and ladder described as set props on the sheets.

### Verify the saved rigs

Run this block from PowerShell. The check reopens each saved rig, measures the height and triangle count, checks all vertex weights and facial target displacements, then temporarily moves each wrist and checks the socket and held prop follow. The pose checks run in memory.

```powershell
Set-Location "E:\Animationvideo"
$env:REMOTION_TMP = "E:/remotion-tmp"; $env:TEMP = $env:REMOTION_TMP; $env:TMP = $env:REMOTION_TMP
$blender = "E:/Blender/blender-5.3.0-windows-x64/blender.exe"
$kit = "blender/mosshollow_town_charkit.py"
$cards = @("nana_clover","ottilie_hush","barnaby","rook") | ForEach-Object { "out/mosshollow_town/cast/$_/rig_card.json" }
& $blender -b --factory-startup --python-exit-code 1 -P $kit -- --verify-rig @cards
```

### Rebuild or publish

In the same PowerShell session, regenerate any rig from its card with the first command below. This replaces that character’s saved rig, so use it when applying card edits. For 2.3 the saved rigs are already ready. The second command reads all four saved rigs, bakes the 1024 albedo, normal and mask atlases, and exports the skinned GLBs with morphs, sockets and the embedded mask.

```powershell
& $blender -b --factory-startup --python-exit-code 1 -P $kit -- --rig-only $cards[0]
& $blender -b --factory-startup --python-exit-code 1 -P $kit -- @cards
```

The atlas PNGs go to each character’s `maps/` directory alongside the rig. The GLBs go to `public/mosshollow_town/chars/<slug>.glb`. The original short’s texture checker hard-codes the original cast and world manifest. For 2.3, run its material, UV, map and triangle checks against the town output with the SUPPORT limits. Check each published GLB is below 15 MB and the audit returns zero issues. Use the town toon material and ink for the review renders. Deliver front, three-quarter, side and back at 540 × 960 plus a shared-scale lineup with Willow. Stop for Gate 2 approval.

