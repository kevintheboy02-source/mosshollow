# Cast approval models

The source is `src/videos/mosshollow/blender/mosshollow_chars.py`. Static GLBs are in `public/mosshollow/chars/`. The builder uses Pebble’s spline and tube construction code with original character geometry. Coordinates are Blender Z-up with the face toward −Y, exported as glTF Y-up facing +Z.

| GLB | Approx. height in metres | Meshes | Indexed triangles | Bytes |
|---|---:|---:|---:|---:|
| Willow.glb | 1.89 | 63 | 14,404 | 384,080 |
| Elder_Bramble.glb | 1.54 | 147 | 21,576 | 473,808 |
| Pip.glb | 0.29 | 75 | 21,044 | 489,500 |
| Tansy.glb | 1.67 | 50 | 17,234 | 441,740 |

Counts come from the exported GLB mesh primitives. Each file has five materials and vertex normals. These are static approval poses with separate accessories and face pieces. Rigging, visemes, follow-through, production texture bakes and the toon/ink material pass belong to later stages.

## Reproduce the review

Run from PowerShell. The builder exports all four GLBs and renders four transparent 600 × 600 PNGs per character in Blender Cycles. It checks free space before each still.

```powershell
Set-Location "E:\Animationvideo"
$env:REMOTION_TMP = "E:/remotion-tmp"; $env:TEMP = $env:REMOTION_TMP; $env:TMP = $env:REMOTION_TMP
& 'E:/Blender/blender-5.3.0-windows-x64/blender.exe' -b --factory-startup --python-exit-code 1 -P src/videos/mosshollow/blender/mosshollow_chars.py
& ./out/mosshollow/tools/cast_sheets.ps1
```

Review `turnarounds.png` for color and accessory placement. Review `silhouettes_120px.png` for the front contours at equal height.

