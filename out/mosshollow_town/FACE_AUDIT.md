# Mosshollow Town — face audit (geometry half, Astra)

Measured with `blender/mosshollow_town_face_audit.py` against the published GLBs on 2026-12-09, before any face-system change. The raw data is in `face_audit_before.json`.

The numbers in the clip columns count BVH triangle-pair overlaps in world space. Pose sets:

| Pose | Keys set |
|---|---|
| blink | Blink=1 + GazeY=1 / GazeX=1 |
| jaw max | JawOpen, AA, Surprise, Teeth, Tongue = 1 |
| brow max | BrowRaise_L/R, Curiosity = 1 |

Sol owns the motion half (criteria 1, 2, 4, 5, 6 at runtime).

## Summary against criteria 1-7 (geometry)

| # | Criterion | Finding (all 22) |
|---|---|---|
| 1 | Eyes lead | Every GLB has upper and lower lid shells. They carry Blink, Blink_L/R and Squint_L/R only. None has LowerLidUp, UpperLidAngle or LidWide, so the lower lid cannot push up and the lid line cannot angle. |
| 2 | Brows | BrowRaise_L/R, BrowTilt_L/R, Concern, Anger and Curiosity exist. No BrowPinch, no squash/stretch. Glasses have no bone (Ottilie, Nettle, Juniper). |
| 3 | Species mouths | Jaw/beak hinges exist. CheekPuff and Corner_L/R exist. No CheekLift, NoseScrunch, BeakCorner or ThroatPuff. |
| 4 | Secondary drivers | Only the 7 long-ear slugs have `sec_ear_L/R_0`. There are no whisker, crest, antenna or glasses bones. Whisker meshes exist only on Posy; crest or tuft meshes on Ottilie, Rook, Ivy, Heron, Wick, Zinnia and Quill; feelers on Xyla. |
| 5, 6 | Timing, range | Runtime (Sol). Geometry range is limited by the gaps in rows 1-3. |
| 7 | Clipping | See the table below. |

## Clipping at extremes (before)

| Slug | eye/lid rest → blink up / side | inner mouth vs shell rest / jaw max | glasses vs brow rest / brow max |
|---|---|---|---|
| nana_clover, barnaby, mossback, quill, umber, wick, yarrow, juniper | 240 → 120 / 44 | 0 / 0 | juniper 0 / 0 |
| ottilie_hush, kip | 272 → 194 / 64 | ottilie 0 / 0, **kip 44 / 0** | ottilie 0 / 0 |
| rook | 212 → 132 / 64 | 0 / 0 | |
| lottie | **0 → 360 / 160, squint 326** | 0 / 0 | |
| thistle | **464 → 336 / 262, squint 222** | 0 / 0 | |
| vesper | 62 → **392** / 144, squint 136 | 0 / 0 | |
| ivy | 170 → 186 / 33, squint 169 | 0 / 0 | |
| xyla | 256 → 162 / 108, squint 268 | 0 / 0 | |
| sorrel | 240 → 120 / 44 | **67 / 67** | |
| posy | 240 → 128 / 24 | **30** / 0 | |
| nettle | 240 → 120 / 44 | 0 / 0 | **35 / 169** (goggles vs brow) |
| odo | 240 → 120 / 44 | **90 / 29** | |
| heron | 240 → 120 / 44 | **20** / 0 | |
| zinnia | 240 → 120 / 44 | 0 / **35** | |

How to read this:
- The ~240 eye/lid count at rest on the standard faces is the lid's back edge, which is tucked into the eyeball under the skin on purpose. Renders show no visible clip there. The visible problems are the counts that rise at blink or squint on the big-eyed amphibians and insects (Lottie, Thistle, Vesper, Xyla) and on Ivy.
- Inner-mouth overlaps are teeth or tongue poking through the muzzle or beak shell: Sorrel, Odo, Posy, Kip, Heron, Zinnia.
- Nettle's goggles sit on the brow and cut into it at a full brow raise. The fix is the `sec_glasses` bone; the runtime lifts the goggles with the brows.
- Visual check (pilot sheets) found two more problems the BVH count misses:
  - the mouth aperture slides out of the snout at jaw max on Nana and Lottie;
  - a small crease appears under Rook's beak at BeakCorner -1.

## Pilot (nana_clover, rook, lottie)

The changes are in `blender/mosshollow_town_enhance.py`, gated by species via `SPECIES` and `contract_morphs()`, and `support.verify` asserts them.
- **Lid keys:** LowerLidUp_L/R, UpperLidAngle_L/R, UpperLidSad_L/R (new name, announced in the brief) and LidWide_L/R.
- **Brow keys:** BrowPinch and BrowSquash_L/R (signed).
- **Every slug:** ChinTuck.
- **By species:**
  - mammal: CheekLift_L/R and NoseScrunch
  - bird: CheekLift_L/R and BeakCorner_L/R (signed)
  - amphibian: ThroatPuff
- **Bones:**
  - `sec_crest_0` on Rook.
  - Glasses, whisker and antenna bones are wired up and build only where matching meshes exist.
- **Existing keys** are byte-for-byte unchanged in name and shape.

The key counts after the change:

| Slug | Morph keys | Joints |
|---|---|---|
| nana_clover | 50 | 28 |
| rook | 49 | 26 |
| lottie | 46 | 26 |

Contact sheets (rest, each new key, Joy, Grumpy, Worried, Startle and the clip poses) are at `cast/<slug>/v2/face_keys_sheet.png`.

Open items before the remaining 19:
1. Lottie LowerLidUp: the lid edge reads flat and hard. Soften it with more arc on big domed eyes.
2. Big-eye blink clipping (Lottie, Thistle, Vesper, Xyla, Ivy): scale the lid shell radius to the eye's own bulge.
3. Mouth aperture at jaw max (Nana, Lottie): clamp the Surprise/AA aperture scale to the snout.
4. Rook BeakCorner -1: exclude the mouth aperture from the negative corner or clamp it.
5. Teeth/tongue clipping (Sorrel, Odo, Posy, Kip, Heron, Zinnia): pull the inner mouth back by the measured overlap.

Post-publish re-audit (`face_audit_pilot.json`):
- Pilot GLBs: Nana 17,408 tris / 28 joints / 50 morphs; Rook 18,150 / 26 / 49; Lottie 17,130 / 26 / 46.
- Clip counts are identical to before. The new keys add no clipping, but the pilot did not yet fix the existing clips (open items 2-5).
- Republish: `town_publish_cast.ps1` OK. tex_check: 24 GLBs, 0 issues. SUPPORT budgets held.

## Pilot round 2 (2026-12-09): Sol QA fixes + Ottilie/Nettle. Republished 5, tex_check 0 issues.
Lid shells:
- thinner rim (outer skin 2% instead of 3.8%);
- the rest basis sits closer to the eye (0.75 depth), so stacked Blink + LidAngle or LowerLidUp no longer balloon into domes;
- closed lids are flatter (0.64 depth) and the eye tucks 70% on Blink;
- the closed seam overlaps (upper -6 deg, lower +3 deg), so it reads as a thin line;
- the back edge sits high (84-86 deg), so no rim shows;
- LowerLidUp has a 12 deg smile arc.

Mouth:
- the aperture opening is scaled per slug, so JawOpen reaches about half the eye height;
- gains: Nana 1.96, Rook 2.6, Ottilie 2.6, Nettle 2.35, Lottie 1.0 (unchanged);
- the chin drop scales with it.

Rook crease:
- the bird beak gape is flattened at rest to a hairline tucked 3 mm under the beak, and BeakCorner no longer moves the gape;
- the crease is gone at rest, at concern and at -1.

Teeth/tongue:
- seated straight back until they clear the shell at rest (`_seat_inner_mouth`);
- this is generic and covers the 6 audited slugs at rollout.

Big-eye lids:
- the lid depth is never shallower than the eye (the old 0.82*rx cap is removed).

Bones:
- Ottilie: `sec_glasses` and `sec_ear_L/R_0`. Her horn tufts are the ear chain; she has no separate crest.
- Nettle: `sec_glasses` (goggles), `sec_ear_L/R_0`. Nettle has **no whisker mesh**; only Posy does.

Far eye at yaw 35 (Workbench, `face_keys/Yaw35_*.png`):
- the snout and beak occlude the far eye correctly in Blender, so the geometry depth order is right;
- the black blob in Sol's render is a runtime draw-order or outline problem (eye material depthTest/renderOrder or an ink pass);
- geometry cannot help without sinking the eyes, so the cap stays unless that is fixed.

Re-audit (`face_audit_pilot2.json`):
- inner mouth vs shell: 0 at rest, at jaw_speech (JawOpen 1 + AA .5) and at jaw_max on all 5;
- eye/lid triangle overlaps went up at blink (about 300). The flatter closed lid now passes through the tucked eye inside the lid shell, where it cannot be seen; the sheets show the eye fully covered;
- Nettle goggles vs brow is still 169 at a static brow max. This is by design: the runtime lifts `sec_glasses` with the brows.

Still open:
- Lottie's LowerLidUp edge is softer but still a visible wedge on her huge domed eyes;
- closed lids on Rook's pale face are smaller and flatter now, but still read slightly lighter than the face disc (shading of the dome).

## Round 3 + rollout (2026-12-09): all 22 published, tex_check 0 issues after every batch
- The `HappyClose_L/R` corrective is the joy "^" closed eye (see the brief for the runtime rule). Sheet: `face_qa/ASTRA_JOYLID_SHEET.png`.
- Batches: b1 barnaby/mossback/thistle/vesper/ivy; b2 sorrel/posy/kip/odo/quill; b3 heron/juniper/umber/wick; b4 xyla/yarrow/zinnia.
- QA strips: `face_qa/ASTRA_b{1..4}_SHEET.png` (rest / Joy / JoyLid100 / Grumpy / ClipBlinkGazeUp / Front_AA). Audits: `face_audit_b{1..4}.json`.
- Script: `scripts/_astra_face_batch.ps1 -Slugs @(...) -Tag bN` does the publish, tex_check, face sheets, audit and strip.

Inner mouth vs shell (rest / jaw_speech / jaw_max): 0 everywhere except:
- Sorrel: 67 / 67 / 67. These are his authored sculpted buck teeth, which sit through the lip by design.
- Kip: 0 / 38 / 0.
- Odo: 0 / 42 / 0.
- Yarrow: 0 / 46 / 0.
- Zinnia: 0 / 0 / 35 (stress pose only).

Weaker looks for Sol to QA:
- Thistle: his heavy-lid toad eyes read as brown lumps when closed.
- Xyla and Vesper: closed lids read as domes over their huge eyes.
- Ivy: the upper bill ripples at BeakCorner -1.

## Round 4 (2026-12-10): Sol QA geometry round. All 22 republished, tex_check 0 issues after each batch.
All 22 are republished because both the lid code and the bake change touch every character.

**One seam line**
- The lower lid tucks under the upper lid (radius x0.975), so only the upper lid's edge shows on Blink and HappyClose.
- The lid thickness fades to 15% at both edges, so the lip reads as a soft rounded line with no wedge (fixes Lottie).

**Flatter closed lids**
- Upper depth 0.54, lower 0.50; HappyClose 0.50 / 0.46 with a 40 deg arc.
- The eye tucks 85% on Blink and HappyClose.
- The back of the shell sinks to 93% of the eye radius, so it can't poke through surrounding skin.
- Shallow disc eyes (Odo) get closed lids at x0.74 depth.

**Lid colour**
- Eyelids no longer get the extra SSS in `mosshollow_town_bake.py`, so they shade like the face (Rook's lighter lids).

**Odo**
- CheekLift no longer moves eye patches or masks, and is capped at the eye's lower edge. This caused the "cream patches grow into lid tufts" bug.

**Thistle**
- His heavy lids now follow HappyClose (down 1 cm), so they don't stack on the shell.

**Mouths** (per-slug `MOUTH_TARGET` / `MOUTH_FWD` in enhance.py)

| Slug | Gain | Extra change |
|---|---|---|
| mossback | 3.33 | pushed 6 mm forward |
| wick | 3.58 | pushed 10 mm forward, out from under the chin patch |
| ottilie_hush | 4.0 | |

**Not changed**
- Quill's crown quills: the change is not cheap; the drive works.
- Umber's ears: kept, as asked.
- Vesper's whitish smear: not reproduced in Workbench, so it is probably a bake/UV spot on the lid. Re-check after this round's flatter lids and SSS change.

**Runtime note for Sol**
- Fade GazeX/Y towards 0 while Blink or HappyClose > 0.6. The flatter closed lids leave less room for a rotated eye.

**Inner mouth vs shell**
- Unchanged: Sorrel 67 (his sculpted buck teeth), Kip 38, Odo 42 and Yarrow 46 at jaw_speech, Zinnia 35 at jaw_max.
- 0 on everything else.
- QA strips: `face_qa/ASTRA_r4{a,b,c,d}_SHEET.png`.

## Round 5 (2026-12-10): Vesper smear fixed. Only vesper republished; tex_check 0 issues.
- Cause: the eye glint, not a bake/UV island. The albedo atlas is clean.
  - The glint floats just in front of the eye. With the flatter closed and HappyClose lids, its tucked position still poked through the lids as a pale smear.
  - On LidWide it was scaled up with the eye, which could lift it onto the head skin.
- Fix (`enhance.py`, all slugs on their next publish):
  - Glint_ Blink / Blink_side / HappyClose now collapse the glint to 25% around the eye centre, fully inside the eyeball.
  - Glint LidWide is now only a small lift, no scale.
- Proof: `face_qa/ASTRA_vesper_glint_before_after.png`. Top row is before, bottom row after; joy on the left, startle on the right.
- The other 21 still carry the old glint keys. The smear only showed on Vesper's huge eyes, but the same change applies to any slug when it is next republished.

## Round 6 (2026-12-10): Round 3 QA. Republished kip, ottilie_hush, mossback, odo; tex_check 0 issues.
- **Cause:** eye poking through closing lids. A linear morph moves the lid edge along a straight chord, which dips inside the eye mid-blink. That gave Kip's notched bands and Ottilie's/Mossback's edge flecks and slivers, worse with gaze.
- **Fix:** `DEEP_TUCK` slugs (kip, ottilie_hush, mossback, odo). On Blink, Blink_side and HappyClose the eye now tucks fully back and shrinks (x0.92, z0.88). The eye is hidden behind the lid, so the read is unchanged.
- **Odo:** closed-lid depth x0.60 (`LID_FLAT`). Only a small gain: his eye stands well proud of the cream patch, so any lid covering it stands proud too (minor, left there).
- **Vesper + Wick pale forehead patch:** not changed.
  - Not a canon marking. Vesper's authored gland spots are yellow and sit behind the eyes; Wick has no head markings.
  - Not a bake/UV artifact either: the head albedo is uniform.
  - It is a hard-edged specular highlight from the glossy `amphibian_skin` material (roughness 0.38, `mosshollow_town_bake.py`). Lottie shows it too.
  - Fix options: raise amphibian_skin roughness (re-bakes all 5 amphibians), or soften/clamp the specular in the shot shader.
- **Proof:** `face_qa/ASTRA_r6_lid_closeups.png`. Rows: kip Blink .3/.5/.7/1; ottilie and mossback closed + gaze; odo closed / half / HappyClose. Also `face_qa/ASTRA_r6_SHEET.png`.

## Round 7 (2026-12-10): amphibian skin goes matte. Republished lottie, mossback, thistle, vesper, wick; tex_check 0 issues.
- `mosshollow_town_bake.py`: `amphibian_skin` roughness raised from 0.38 to 0.60 to match the matte-clay style lock. Mammal fur stays at 0.85, so the amphibians still read slightly wetter.
- The hard forehead hotspot on Vesper and Wick (and Lottie) is now a soft broad sheen.
- Proof: `face_qa/ASTRA_r7_amphibian_sheen_before_after.png` (EEVEE, one sun key, published GLBs). Face strips: `face_qa/ASTRA_r7_SHEET.png`.

## Cleanup round (2026-12-10): user's FACE_QA_ALL22 notes, geometry/bake side
Republished: xyla, vesper, wick, sorrel, posy, thistle, heron, nettle, odo, ottilie_hush, barnaby, rook, zinnia, ivy, quill. tex_check 0 issues.

### 1a/1b/1c Blink clipping and in-betweens
- **Root cause:** a linear lid morph cuts a straight chord through the eyeball. At rest the lid also sits *inside* the eye depth, so the lid came out of the eye mid-blink as jagged patches.
- **Fix:** ARC lids (`ARC_LIDS` in enhance.py) on xyla, vesper, wick, sorrel, posy, thistle, heron, nettle, odo, ottilie_hush.
  - The rest lid rides on the eye surface at the very top.
  - New keys `Blink_Half`, `Blink_Half_L/R` and `HappyClose_Half_L/R` hold the true halfway arc pose; eye shrinks to 0.8 and the glint to 0.5 there.
  - The eye shrinks and tucks fully on Blink (`DEEP_TUCK`).
  - Runtime two-segment mapping is in FACE_SYSTEM_BRIEF.
  - Verified at b = 0.15 / 0.25 / 0.5 / 0.75 / 0.9 / 1, Blink 0.5 x gaze L/R/up/down, and HappyClose 0.25 / 0.5 / 0.75 / 1.
- **Slab lids (bake):** eyelid shells no longer get baked AO or pointiness wear (`flat_mask` in `mosshollow_town_bake.py`), so they shade like the face.
- **Odo:** closed lids x0.40 depth.
- **Vesper:** closed lids x0.78 depth (f329 puffiness).

### 2a Barnaby
The mouth opens DOWN from the upper lip (`ANCHOR_TOP`) and sits 9 mm behind the buck teeth, so the teeth stay in front.

### 2b Ottilie, Rook, Heron
- **Ottilie and Rook:** the one-piece beak is cut along its seam plane into two zero-gap shells. The lower shell hinges open about the beak base (`BEAK_HINGE`; Ottilie x1.7).
- **Heron:** his "Lower mandible" is now a real lower jaw (it was ignored), with shear x0.30 for the long bill.
- **All three:** a dark "Beak gape" strip sits between the bills. The old floating aperture and tongue are hidden inside the beak.

### 2d Zinnia
- Dark beak-gape strip between the upper and lower beak. Lower-beak shear x0.75.

### 2f Vesper / 2g Thistle
- **Vesper:** the mouth opens downward with no forward bulge.
- **Thistle:** the mouth opens downward under the frown line, widened x2.4 and bent down like the frown.

### 3a Ivy
- **Paper boat:** lowered 3 cm; tilt changed from -0.12 to +0.05 (no longer leaning back into her chin).
- **Pale blotches:** these were her "Cream muzzle" (0.168 wide), which poked out beside the bill. It is now 0.112 wide and tucked behind the bill.

### 3b Quill
- His "Upright coat" (his body fur) was baked as fabric with a knit/row normal, which caused the neck banding. It now bakes as fur.

### Not done (motion-side or not in this list)
- 2c Heron head-pitch clamp: motion.
- 2e Odo OU viseme: motion/viseme table.

### Strips (`face_qa/`)
- Blender in-between grids:
  - Before (linear Blink): `AST_CLEANUP_lids_BEFORE_linear.png`
  - After (arc lids driven with the two-segment rule): `AST_CLEANUP_lids_AFTER_arc_*.png`
  - Mouths and beaks: `AST_CLEANUP_beaks_AFTER.png`, `AST_CLEANUP_*mouth*_AFTER.png`
- QA-comp before/after at the brief's frames: `AST_CLEANUP_<slug>_f<frame>.png`
  - Blink frames in the comp only show the fix once Sol drives the Half keys.

### Cleanup round 2 (Sol's Q7 notes), 2026-12-10
Republished: barnaby, thistle, zinnia, heron, rook, vesper, ottilie_hush, odo. tex_check 0 issues. Strips are `face_qa/AST_Q8_<slug>_f<frame>.png` and `AST_Q8_ALL.png` (Q7 mp4 frame vs new comp still).

**Fixed (checked in comp stills)**
- **barnaby:** the open cavity now starts at the buck-teeth tips (`MOUTH_TOP_Z`). The teeth sit in front of and above it, and the tongue is hidden.
- **thistle:** speech now parts the frown line itself (`LINE_PARTS`; lower half of the line drops along a smooth fitted centreline). The aperture oval and tongue are hidden.
- **zinnia, heron, rook:**
  - Gape strip width is set per slug (`GAPE_HW`).
  - Strip vertices that sat outside the bill are pushed 4 mm inside it.
  - The strip now runs to the bill corners.
  - Result: no wedges at rest, no stripes across Heron's bill.
- **odo:** closed lids use the Raccoon mask material (`LID_MAT_OBJ`) and are flatter (`LID_FLAT` 0.28). No white blocks.

**Still partial**
- **vesper, ottilie_hush:** half-lids now close to almond corners (`HALF_ALMOND`). In the comp, Vesper still shows rectangular eye windows at f29, f181 and f255, and Ottilie small dark corner ticks at f30, f300 and f306. These frames likely mix Squint or UpperLidAngle with the Half keys; needs a frame-by-frame morph-weight dump next.
- **thistle half-lid (f28):** the arc lid now tucks under a heavier-dropping heavy lid (`HALF_UP` / `HALF_LOW` / `HEAVY_LID`). Less stacked, but not clean.

### Cleanup round 3 (Sol's Re-QA of 8), 2026-12-11
Republished zinnia and rook; tex_check 0 issues. Strips are `face_qa/AST_Q9_<slug>_f<frame>.png` (Q8 mp4 frame vs new comp still), plus `AST_Q9_ALL.png` and `AST_Q9_zinnia_ALL.png`.
- **rook (f147-151):** the gape strip layers now sink into the upper and lower shells (`GAPE_FILL` 9 mm), so no pale gap shows inside the open bill. Fixed.
- **zinnia (f271-289):** the notches were the comp's ink outline (the inverted-hull back-face shell on the lower bill) showing through the thin gap at the bill sides.
  - Fix: the lower bill and gape bottom now open mostly in the middle; the sides stay sealed (`LOWER_SIDE_HOLD` 0.9).
  - The strip tapers toward the base (`GAPE_TAPER`), and its outer columns are bill-coloured (`GAPE_EDGE`).
  - Notches are reduced to a few-pixel specks at f273, f287 and f289. The full-open cavity at f269 tapers at the corners.
