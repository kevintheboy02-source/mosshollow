# Mosshollow Town — Feet v3 spec (art director, greenlit 2026-12-09)

Built in `blender/mosshollow_town_feet_v3.py` (one builder per character, `build_feet(slug, ...)`).
Sheet: `out/mosshollow_town/cast/_batches/foot_types_sheet_v3.png`. Revised notes supersede originals.
Sizes are relative to foot length / toe length; colours are hex.

## Global rules
- Max 3 colours below the ankle + max 1 leg band in 1 colour.
- Band sits in the bottom 40% of the exposed leg, with at least 25% clearance below the hem / body curve.

## Per character
| Character | Toes / form | Nails / claws | Colours | Band | Stance |
|---|---|---|---|---|---|
| Yarrow (KEEP) | 2 cloven halves + rear dewclaw, V-cleft 0.25x hoof length | — | hoof/sole 4A3327 | fetlock ring 8E6D4E | 0.8x hip, out 5° |
| Ottilie (rev) | 1.15x wider; zygodactyl 2 fwd (35° apart) + 2 back (30° apart), toe 0.45x, thick 0.24x, arch 15° | hooked talons 0.35x, 30° down, 3E322B | pads A98765 | sideways-puffed scalloped feather cuff E8DCC8, 1.25x ankle, outward only | shoulder width, front pairs out 10° |
| Rook (rev) | 3 fwd + hallux, 1.1x longer, toe 0.65x, thick 0.16x, mid knuckle, 30° splay, arch 10° | talons 0.3x, 25° down, 232630 | toes 4D597A, pads 687496 | feathered collar 4D597A | out 12° |
| Kip | 0.85x length; 3 fwd + short hallux, inner+middle fused 70%, outer splays 25°, toe 0.55x, thick 0.17x | dart nails 0.22x, 20° down, 6E2C1B | toes/sole EC7A34 | electric-blue cuff 3288C8 | 0.75x hip, out 8° |
| Heron | 1.15x wider span; 3 long front (0.8x, thick 0.09x, 40° splay) + rear 0.55x middle | quill nails 0.2x, 5° down, 8C6A2E | toes/web F3CF74 | joint ring F3CF74 | 0.7x hip, out 18° |
| Zinnia (rev) | 1.1x wider fan; 3 fwd (0.7x, thick 0.22x, 45°) + raised rear nub 0.15x | flat paddle nails 0.15x, F2D2A9 | toes F28C28, web (90%, scalloped) D96B1B | cream-grey feather cuff D6D1C7 | 1.1x hip, out 22° |
| Barnaby | 1.35x larger; 4 broad fwd (0.65x, dia 0.2x, 42°), no rear toe | wood-chisel 0.25x, 15° down, 3B281E | toes/heel 8C5A3C, web (85%) 5C3B29 | fur-fold ring 8C5A3C | 1.15x hip, out 25° |
| Ivy (KEEP) | rain boot, toe box opt. 1.05x | — | boot 6BA6E5, sole F4F1E8, pull-loop F2CC59 | cuff F4F1E8 | out 15° |
| Lottie | pads 1.3x; 4 toes (3 long + inner at 45°), 0.65x, thick 0.14x, 55° | suction discs 1.4x toe thick, D8E89E; heel cushion D8E89E | toes 7EA852, web (75%, U-scallops) 5E853A | none | out 30° |
| Thistle | 1.15x wider & flatter; 4 stout (3 fwd + 1 outer), 0.38x, dia 0.26x, 35° + inner tubercle | callused toe caps + tubercle B89E6E | toes 8D6F52, web (45%) + 3-4 warts 614F38 | slouch skin-fold 8D6F52 | 1.2x hip, out 20° |
| Vesper | 1.1x; 4 unwebbed, 0.52x, thick 0.2x, 55° | gold bead tips 1.25x toe width F2B42C + 1-2 gold spots | toes 7A557A, sole 5C3D5C | 5C3D5C | 1.1x hip, out 28° |
| Wick | 0.9x wide, 1.1x long; 4 slender, 0.6x, thick 0.13x, 30°, curl 10° | teardrop tips F2DFA8 | toes E58E80, web (30%) D47266 | melted-wax ring F2DFA8 on LEFT ankle only; 2 wax drops on right foot | 0.8x hip, toes IN 10° |
| Juniper | 1.45x wide, 1.25x long; 4 broad, fused inner 50%, 0.45x, thick 0.24x, 25° | spade nails 1.05x toe width, 0.65x long, 8° scoop, C9BEB1 | toes 8E7F8A, palm + digging spur B88E8C | low cuff fold 8E7F8A | 1.25x hip, out 35° |
| Nana (rev) | 1.15x wider rounded-D; 4 stout, 0.35x, thick 0.25x, 18° | trench claws 0.45x, 25° down, DEC7A0 | paw 4E3B30; 1-2 flour smudges EFE7D8 on one foot | low toe-base band 4E3B30 | 1.05x hip, out 12° |
| Quill | 0.9x wide, 1.1x long; 4 parallel, 8°, 0.4x, thick 0.2x, arch 15° | walnut claws 0.38x, 35° down, 473931 | toes 9D8D7E, thick sole cushion 7C7065 | fur-crease ring 9D8D7E | 0.75x hip, toes 0° |
| Sorrel | 1.25x long, 0.9x narrow; 4 (middle two longer), 0.58x, thick 0.14x, 40°, arch 20° | cinnamon claws 0.28x, 35° down, 6E3419 | toes E67A35, pads F4B882 | none | 5° heel lift, 1.0x hip, out 20° |
| Posy | 0.8x bulk; 3 fwd + inner at 45°, 0.55x, thick 0.12x, 25°, curl 10° | flush nail domes 0.15x F7D7D2 | pink E4A59C | golden fur puff C99A6B | 0.7x hip, toes IN 5° |
| Nettle (rev) | 0.9x wide, 1.1x long; 4 canine oval (inner two 1.25x longer), 15°, 0.42x, thick 0.2x, arch 10° | pebble-cone 0.2x, 10° down, 2A2629 | paw 452E24, triangular sole + 4 toe pads 8F4F2E | low stocking 452E24 | 0.85x hip, out 8° |
| Odo (rev) | 1.15x long, 1.1x wide; 4 fingers (35°, 0.52x, thick 0.13x, arch 12°) + thumb-toe 50° inward | flat oval nails 0.2x B8AFC4 | fingers 4B4354, palm 8E869B | low cuff 4B4354 | 1.0x hip, out 20° |
| Mossback (rev) | 1.1x wider flared base; 4 short toes in rim, 35°, 0.25x, thick 0.26x | low horn wedges 0.35x, 5° slope, A89968 | pillar A3A073, web (40%) + 2-3 moss beads 5A7D43 | chunky double-lobe wrinkle band A3A073 | 1.2x hip, out 15° |
| Umber (rev) | 0.85x wide, 1.05x long; 4 parallel, 10°, 0.58x, thick 0.13x, 115° C-hook | crescent hooks 0.45x, wrap 115-120°, C9C0D1 | toes 7D626E, heel pad 4A3742 | narrow cuff 4A3742 | rests on knuckles, out 22°; hook also works hanging |
| Xyla (rev) | 0.9x bulk, 1.1x long; 2-segment tarsus 7F55AD; 2 prongs Y-fork 0.48x, thick 0.15x, 42° apart, arch 25° | caliper cleats 65° down + inward, 0.5x prong, 291F38; lime empodium bead 92E03A | — | bevelled lime racing cuff 92E03A | 0.95x hip, prongs out 12°; nothing >15% foot height below the claw-fork resting line |

## Build notes (2026-12-09, Claude)
- Every character stays inside the SUPPORT budget (10-16k tris at look stage). To fit, Mossback shows 3 moss beads total (2 on L, 1 on R) and its toes are blobs set into the rim.
- Stance hip-width multipliers are NOT changed in the character scripts (leg x positions kept); only toe turn-out is applied per foot.
- Ivy toe box kept at 1.0x; Yarrow V-cleft not deepened (both KEEP items, optional tweaks skipped).
