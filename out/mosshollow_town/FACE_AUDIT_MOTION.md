# FACE AUDIT — motion half (kept in its own file so it doesn't clash with Astra's geometry half in FACE_AUDIT.md; merge at close-out)
# MOTION HALF (Sol, 2026-12-09) — runtime vs criteria 1-7

Scope audited: `rig.ts` (`CastRig.faceParams`), `faceLib.ts` (`faceTrack`, `blendFace`, `visemeAt`, `CAST_FACE`), `pose.ts` (head/neck FK), `movements.ts` (ear `follow`), `MossHollowTownQualityQA.tsx`; plus a scan of all 24 GLBs in `public/mosshollow_town/chars/` (morph names + skin joints).

## What the GLBs actually have today (scan)
- Morph union (all 22 cast + Tansy): `Blink, Blink_L/R, Squint_L/R, BrowRaise_L/R, BrowTilt_L/R, Corner_L/R, GazeX/Y, EyeSize, Smile, JawOpen, CheekPuff, Width, Teeth, Tongue, AA EE IH OH OU FV MBP L TH CH` + emotion keys `Anger, Concern, Curiosity, Surprise, Frown`. 33-35 per char; Tansy 27; MeadowMouse 1 (not cast).
- **None of the contract morphs exist yet** (`LowerLidUp_*, UpperLidAngle_*, LidWide_*, BrowPinch, BrowSquash_*, CheekLift_*, NoseScrunch, BeakCorner_*, ThroatPuff, ChinTuck`).
- Skin joints for the face: only `neck` and `head`. Eyes, eyelids, brows, ear linings are separate rigid meshes parented to the head (named `Eye`, `Eyelid_Upper_L`, `Brow`, `Ear lining`…), no jaw/brow/eye bones.
- Secondary bones: `sec_ear_L_0/R_0` only on 8 of 22 (nettle, odo, ottilie_hush, posy, sorrel, umber, yarrow, + Tansy has `_0/_1`). **No ears** on nana_clover (badger), rook, lottie, barnaby, etc. **No** `sec_whisker/crest/antenna/glasses` anywhere (Pip has antennae via `rig.pip`; Xyla none yet). Tails/cloth exist (`sec_tail_*`, `sec_cloth_*`) but are body-driven.

## Findings vs criteria (motion side)
| # | Criterion | Finding | Severity |
|---|---|---|---|
| 1 | Eyes lead | `GazeX/Y` come straight from the expression's `gaze*` param: no saccades, no micro-darts, no eye-leads-head offset (head and eyes move on the same frame). Blink is a single global `faceTrack` timer: period 2.4-4.6 s, always symmetric, 5-frame sin-curve, no double blinks, no blink bridging head turns, same cadence for every character (seed only shifts phase). Lower lid only via `Squint_*` = `low*` param, not tied to smile. Upper-lid angle/LidWide not drivable (no morph). | high |
| 2 | Brows | L/R come from `browH/browIn/browOut` per side (so asymmetry is possible in the library) but `BrowTilt` mixes in `browSqueeze*.4` for both sides; no squash/stretch/pinch channel; glasses don't react (no bone). | med |
| 3 | Species mouths | One mouth model for all species: `Smile/Corner/JawOpen/Width/CheekPuff/Teeth/Tongue`. No nose scrunch, cheek lift, beak corner, throat puff, whisker/antenna motion drivers (morphs/bones missing). Visemes OK (10 keys) but `visemeAt` is letter-based, flat 10/s, no coarticulation lead (mouth shape lands on the audio, not 1-2 f before). `CheekPuff` hard-coded to `pucker*.5`. | high (needs Astra) |
| 4 | Secondary | Ears: only an impulse `follow("ear")` during specific movements (`movements.ts:170-224`), never coupled to emotion; no perk/pin/droop/flick, no independent L/R. Head tilt/nod/turn come from the expression (`headNod*.20…`), no chin tuck/neck squash, no breathing. Glasses/crest/whisker: nothing. | high |
| 5 | Timing | `faceTrack` blends the WHOLE face with one scalar `u` over 5 frames: all features arrive on the same frame (no stagger), "overshoot" is `1+sin(u·π)·.12-(1-easeOut)` clamped at 1.15 = a single soft 12% bump, no anticipation, no damped ring. Expression changes always `blendFace` lerp → reads linear/robotic. No idle layer at all: between expressions the face is a frozen pose (only the sporadic blink moves). | high |
| 6 | Range / personality | `CAST_FACE` only has Willow, Elder_Bramble, Tansy (brow/corner bias, mouthGain). The other 19 cast have no resting-face bias, blink cadence, or energy; rest brows read stern on several sculpts (see CAST_FACE comment). No Worried/Shy or Grumpy presets per character. | med |
| 7 | QA / perf | `faceParams` zeroes every morph then re-sets ~27 keys per call; fine for real time (one pass over ~35 targets). `face()` early-outs when `JawOpen` missing (MeadowMouse) – safe. `bone()` THROWS on a missing bone, so any new bone driver must use `rig.bones.has` (I will not call `bone()` blindly). Existing QA comp only shows 3-4 hard-cut poses (`MossHollowTownQualityQA`), not transitions: nothing exercises overshoot/blinks/gaze. Clipping at extremes can't be judged by motion alone: needs Astra's geometry audit. | info |

## Constraints for the new layer
- Remotion renders frames independently → **no stateful integrators**. Spring/overshoot must be evaluated analytically (superposition of closed-form step responses per feature) and blinks/saccades/idle must be deterministic functions of `(seed, time)`.
- All new drivers are guarded: morph writes go through `CastRig.morph` (no-op when absent); bone writes only when `rig.bones.has(name)`. Where a contract morph is missing, `faceMotion` falls back to the closest existing key (e.g. `LowerLidUp` -> `Squint`, `BrowSquash` -> `BrowRaise` asymmetry, `CheekLift` -> `CheekPuff`, `ChinTuck` -> head nod) so today's GLBs still show the intent and Astra's upgrade just takes over.
- Rotation axes/sign of `sec_ear_*` are not documented: first QA pass checks them on `ottilie_hush`/`nettle`; sign and gain live in one table (`EAR_AXIS`) in `faceMotion.ts`.

---
## Pilot results (nana_clover, rook, lottie) — 2026-12-09, with Astra's republished GLBs (50/49/46 morphs)
Files: `out/mosshollow_town/face_qa/pilot_v3.mp4` (540x960, 30 fps, 1080 f = 3 x 360), `PILOT_SHEET_v3.png` (36 key frames), `pilot_v3_small.mp4`. Comp `MossHollowTownFaceQA` (`src/videos/mosshollow_town/MossHollowTownFaceQA.tsx`), motion layer `faceMotion.ts`, 12-line script: Idle 0 / Curious 48 / Big Joy 96 / Startle 138 / Grumpy 174 / Concern 214 / Speech 254 / Settle 322.

### Criteria (motion side), as seen in the renders
| # | Result |
|---|---|
| 1 Eyes lead | PASS. On the Curious turn the eyes move at f46-48, head follows from ~f52 (3-5 f later) with a bridging blink f52-58; saccades/look-aways visible in idle. Direction sign OK (`GAZE_LEAD_SIGN=+1`). |
| 2 Brows | PASS. Asymmetric timing + micro-lifts; Startle arches, Grumpy angled-down, Concern worried tilt all read at phone size. Glasses/crest bones not testable on the pilots (no glasses; Rook's `sec_crest_0` is driven, subtle). |
| 3 Species mouths | PARTIAL. Lottie: clear (wide laugh, O-startle, flat grumpy, frown, speech shapes); ThroatPuff driven. Nana/Rook: NoseScrunch and CheekLift read on joy; but **the jaw/beak opening is hard to read from the front** (Nana speech f258 = tiny teeth pill at the chin; Rook beak shows only a small crease under it). |
| 4 Secondary | NOT TESTABLE on the pilots: none has ears/whiskers/glasses. Code paths exist (`sec_ear_*`, whisker, antenna, glasses) and are guarded; `EAR_AXIS` sign/gain still uncalibrated -> needs ottilie_hush/nettle in the next pass. Head tilt/nod/neck: recoil on Startle and chin-up/tuck on Grumpy/Concern read well; ChinTuck is driven. |
| 5 Timing | PASS. Eyes -> brows -> mouth -> head stagger (0/1/2/3 f), under-damped overshoot, anticipation dip, no linear A->B; idle breathing + sway + twitches keep the face alive between beats. |
| 6 Personality | PARTIAL. Presets exist for all 22 (provisional, `faceMotion.ts PERSONALITY`); only Nana (slow elder blinks), Rook (snappy) and Lottie (theatrical) are seen here. |
| 7 QA / clipping | See list below. |

### Visual findings to hand to Astra (geometry/morph side)
1. **Closed/blinking eyelids read as flat pale discs ("stickers") with a black slit**, and on joy (LowerLidUp ~0.7 + Blink) as domes that bulge off the face: Nana f100-114, Rook f460-474 (white face, worst), Lottie f820-834. The lid shell edge is thick and straight; wants a thinner curved lid line and a lid colour/shading that follows the face (a closed happy eye should read as a curve, not a disc). Also Lottie f824 shows wedge-like hard straight edges on the lid shells.
2. **Far eye vs long snout at yaw >= ~25-30 deg**: Nana's muzzle (f150) and Rook's beak (f510) cover/overlap the far eye. Probably acceptable for a long snout, so I limit QA head yaw to <= 0.2 rad, but eye-over-snout draws a heavy black blob; worth a look at eye depth/ink ordering.
3. **Mouth opening too small to read from the front on Nana and Rook** (see criterion 3). Needs a bigger aperture or a visible lower jaw/beak hinge, or I lower the camera for speech beats.
4. Rook: dark crease/notch under the beak at rest and on concern/speech frames (Astra already knew of the BeakCorner -1 crease; it is visible at 0 as well, f500, f582, f618).
5. No morph-driven clipping seen with the new keys at the extremes I drive (LowerLidUp<=0.7, LidWide, BrowSquash, BrowPinch, UpperLidAngle/Sad, CheekLift, NoseScrunch, BeakCorner, ThroatPuff, ChinTuck).

### Notes for production
- `faceMotion.ts` is stateless (closed-form springs, seeded events), so any frame range renders identically. Use: `new FaceMotion(slug, beats, {seed, words}).apply(rig, frame)` -> `{headRot, breath}`; feed `headRot` to `TownBody.update({headRot})` and `breath` to `spineRot`.
- `CastRig.has()/hasBone()` added to `rig.ts` (additive). CAST_FACE bias still applied via `setupCastFace` (rest-brow bias stacks with personality `restTilt`; consider dropping the old bias for the 3 original characters).
- Per-character preset table is a guess from species/archetype; needs Opus/art-director review.

---
## Pilot 2 (nana_clover, rook, lottie, ottilie_hush, nettle) — 2026-12-09
Files: `face_qa/PILOT2_SHEET.png` (60 key frames), `face_qa/pilot2.mp4` (540x960, 1800 f), `PILOT2_small.mp4`; calibration sheets `cal1_nettle_ears.png`, `cal1_ott_glasses.png`, `cal1_ott.png`, `cal1_rook.png`, `yaw_sheet.png`.
### Calibration (done)
- **Bug found + fixed:** `TownBody.update()` resets EVERY bone to rest, so sec_* drives written before it were wiped. Drives are now queued in `apply()` and written by `FaceMotion.post(rig)` AFTER `body.update` (QA comp does this; production must too).
- Ears (Nettle, Ottilie tufts): x+ = ear stands up (same sign both sides), x- = flops outward/flat, y = twist (ignore), z splay mirrored: outward = L:-z / R:+z. `EAR_AXIS` = perk [0.55,0,0], splay [0,0,0.5], sideSign L:-1 R:+1. In the GLB "L" ear is image-right at facing 0.22.
- Crest (Rook): x+ = raises (visible at 0.6), x- hides it, gain 0.5/-0.45.
- Glasses (Ottilie, Nettle): x+ = lifts, x- = slides down; z = roll, y = swivel (y 0.15 rad swings a temple out, keep tiny). Drive: +0.07 x brow raise, -0.03 stern, -0.05 chin-down (slip).
- Head yaw cap (`YAW_CAP`, rad): mammal 0.4, bird 0.35, amphib 0.5. Nana muzzle clears the far eye to ~0.4 (nose exits the silhouette at 0.5); Rook beak touches the far eye at 0.35 and overlaps by 0.5; Lottie fine to 0.5+.
### Pass/fail per criterion per character (motion + geometry as seen at 540x960)
| | Nana | Rook | Lottie | Ottilie | Nettle |
|---|---|---|---|---|---|
| 1 eyes lead/blinks/saccades | PASS | PASS | PASS | PASS | PASS |
| 2 independent brows, glasses | PASS | PASS | PASS | PASS (glasses lift/slip read) | PASS (goggles on head are rigid, not driven) |
| 3 species mouth/beak/throat | PASS (mouth readable now; speech teeth small) | PASS (open lower beak visible) | PASS (ThroatPuff + wide mouths) | PARTIAL: tiny beak, jaw barely reads | PASS (muzzle opens, tongue) |
| 4 secondary (ears/crest/glasses/tilt) | n/a (no ears in GLB) | PASS crest | n/a | PASS tufts + glasses | PASS ears (perk on startle, flat on grumpy) |
| 5 timing/overshoot/stagger/idle | PASS | PASS | PASS | PASS | PASS |
| 6 personality | PASS (slow elder) | PASS | PASS | PASS (dry owl) | PASS |
| 7 clipping/ink/real-time light | **FAIL on Big Joy** | **FAIL on Big Joy** | **FAIL on Big Joy** | PARTIAL | **FAIL on Big Joy** |
Criterion 7 detail: at Big Joy (f96-114 per character) LowerLidUp 0.45-0.7 + blink makes the closed lids read as blocky pale/dark slabs (Nana f100, Rook f460/474 lighter grey, Lottie f820 dark wedge with hard straight edges, Nettle f1540 orange slab). Not fixed by Astra's pass: the lid shell is still a straight-edged slab when pushed up. No other morph clips. Motion-side mitigation if Astra can't fix the shell: cap LowerLidUp at 0.35 and use CheekLift for the smile instead (costs some of the "smiling eyes" read).
Not verified: whisker drivers (nobody in this set has whisker geometry; Nettle none per Astra); antenna (no insects).

---
## Batch 1+2 QA (barnaby, mossback, thistle, vesper, ivy | sorrel, posy, kip, odo, quill) — 2026-12-09
Files: `face_qa/BATCH1_SHEET.png`, `BATCH2_SHEET.png` (60 key frames each), `batch1.mp4`, `batch2.mp4` (540x960, 1800 f each). Same 8-beat script as the pilots.
Motion changes: HappyClose_L/R driven (corrective h = max(min(Blink, LowerLidUp), strong-smile ramp); Blink and LowerLidUp reduced by h; with HappyClose present the LowerLidUp cap is lifted to 0.7). Whisker drive calibrated on Posy: x+ sweeps the whisker UP on both sides (x- down; y/z barely move it) -> lifts on smile, droops on worry, idle twitch. Per-character `yawCap` (kip 0.2, rook 0.3, heron 0.25) because Kip's beak covered the far eye on the Startle turn.
| | barnaby | mossback | thistle | vesper | ivy | sorrel | posy | kip | odo | quill |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 eyes lead/blinks | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 2 brows | PASS | PASS | PASS (heavy brow under hat reads) | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 3 mouth/beak/jaw | PASS (incisors) | PARTIAL (tiny beak mouth) | PASS | PASS (wide) | PASS | PASS | PASS | PASS | PASS | PASS |
| 4 secondary | n/a | n/a | n/a | n/a | PASS crest | PASS ears | PASS ears + whiskers | n/a | PASS ears | PARTIAL (crown quills barely read) |
| 5 timing | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 6 personality | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 7 clipping/ink | PARTIAL | PASS | PARTIAL | **FAIL** | PARTIAL | PARTIAL | PARTIAL | PASS (+yaw fix) | PARTIAL | PARTIAL |
Criterion 7 detail (all geometry, Astra): Big Joy HappyClose now reads as soft closed arcs (big improvement over the slabs): Barnaby shows a DOUBLE arc (two stacked crease lines) and Ivy/Sorrel/Quill/Posy show striped lids (3 parallel lines) instead of one clean "^". **Vesper: closed lids are huge lumpy blobs with a whitish smear patch** (f1180). Odo: the cream mask patches become raised white lid tufts bigger than the eye (f1180-1230). Thistle lids blobby under the hat. Kip HappyClose is clean.

---
## Batch 3+4 QA (heron, juniper, umber, wick, xyla, yarrow, zinnia) — 2026-12-10
Files: `face_qa/BATCH34_SHEET.png` (84 key frames), `batch34.mp4` (first 5), `batch4b.mp4` (yarrow, zinnia). Pilot re-check of Big Joy with HappyClose: `face_qa/pilot_bigjoy_hc.png` — all 5 pilots now read as soft closed arcs (Nana, Rook (lighter grey), Lottie (slightly hard wedge), Ottilie (flat), Nettle (double arc)).
| | heron | juniper | umber | wick | xyla | yarrow | zinnia |
|---|---|---|---|---|---|---|---|
| 1 eyes | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 2 brows/glasses | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 3 mouth/beak | PASS | PASS | PASS | PARTIAL (mouth hidden under chin patch) | PASS | PASS | PASS |
| 4 secondary | PASS crest | n/a | PASS ears (large) | PASS crest (tiny) | PASS antennae | PASS ears | n/a |
| 5 timing | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| 6 personality | PASS | PASS | PASS | PASS (nervous) | PASS | PASS | PASS (composed) |
| 7 clipping/ink | PARTIAL: long beak sweeps over the face on the Startle recoil (motion cap added) | PARTIAL (outlined joy lids) | PARTIAL (ears leave the close-up frame at joy/startle) | PARTIAL (striped joy lids) | PARTIAL (striped joy lids) | PARTIAL (joy lids stripes) | PARTIAL: beak/neck swing on Startle (motion cap added) |
Motion fixes made during QA: head-yaw caps per character (rook 0.3, kip 0.14, heron 0.16, zinnia 0.25) and a smaller backward nod for those long-beak birds (beak was pointing straight up on the Startle recoil).

---
## Round 3 (all 22 republished GLBs) — 2026-12-10
Sheet: `face_qa/ROUND3_SHEET.png` (22 x 8: f20 idle, f102/114 Big Joy, f150/160 Startle, f264/280/296 Speech). Criteria 1, 2, 5, 6 PASS on all 22. No FAIL left.
**Correction:** the "double arc / striped lids" PARTIALs in the earlier tables were caused by the runtime, not geometry: `Squint` (0.7) stacked on `HappyClose` (1.0). Fixed (other lid morphs now fade out under HappyClose); all closed joy eyes are clean single arcs.
**Production bug fixed:** a blink starting <=10 ms after a frame produced NaN (negative base, fractional power) and eyes/brows/ears vanished for that frame (seen on Posy f264). All 22 scanned: 0 NaN frames in 0-359.
| Character | Crit | Remaining PARTIAL (geometry unless noted) |
|---|---|---|
| vesper | 3/7 | Big-joy smile rises into the eye line and covers the lower lids (f102-114); pale pink patch on forehead / by left eye, present at rest too (reads as texture marking, not glint) |
| wick | 7 | pale patch above left eye, present at rest too (texture marking?) |
| kip | 7 | half-closed lids (blink in-between, f20) read as notched blue bands across the eyes |
| odo | 3 | speech mouth barely a dash (f264) |
| odo | 7 | minor: closed lids bulge white over the cream mask |
| thistle | 7 | minor: bumpy lids under the hat at joy |
| mossback | 7 | minor: dark sliver beside the left closed lid (f102) |
| ottilie_hush | 7 | minor: dark fleck of eye pokes through left lid (f102) |
| heron | 7 | minor (motion-limited): bill grazes left eye at Startle (f160) |
| quill | 4 | crown quills not readable from the front |
Motion changes this round: long-bill caps (heron/kip 0.08 rad yaw, ivy 0.15, almost no backward nod for capped birds), Umber 1.65x / Sorrel, Yarrow 1.1x QA camera distance. Final 22 mp4 is on hold until the command chat says go.

---
## Close-out (2026-12-10)
Final: `face_qa/FACE_QA_ALL22.mp4` + `face_qa/CONTACT_ALL22.png`. After round 3: kip/ottilie/mossback/odo republished and the five amphibians re-baked matte; all pass. Motion fixes: vesper `smileMax/openMax`, odo `speechGain`, gaze zeroes under HappyClose (the ottilie fleck and mossback sliver were gaze, not geometry). Open (minor): thistle lids under hat, odo lid bulge, quill crown quills not readable, heron bill grazes an eye on startle.

---
## Cleanup round QA (2026-12-10, after Astra's 15-slug republish)
Method: Idle 0-48, Startle 138-174, Grumpy 174-214, Speech 254-322 rendered per character (`face_qa/q7/Q7_<slug>.mp4`); every blink frame stepped as stills (`q7/blink_0..4.png`) plus every 5th frame (`q7/every_0..2.png`). Playback was not watched. The mp4s predate a small shared-HappyClose (anti-wink) fix, checked from morph weights only.

| Brief item | Character | Result | Note |
|---|---|---|---|
| 1a lid clearance | xyla, wick, sorrel, posy | PASS | half-lids clean |
| 1a | vesper | PARTIAL | eye shards at lid sides on half frames (f29, f180-181, f254-255) |
| 1a | thistle | PARTIAL | jagged screen-left half-lid (f28) |
| 1b soft lids | heron, nettle | PASS | |
| 1b | ottilie_hush | PARTIAL | dark eye corners on half frames (f30, f300, f306), tick on left lid f138 |
| 1c | odo | PARTIAL | closed lids still raised white blocks (f179-180) |
| 2a teeth | barnaby | FAIL | teeth sit inside the mouth hole (f138, f269, speech); black blob above teeth f149 |
| 2b beak cavity | ottilie_hush, rook | PASS | rook: thin white sliver at bill corners |
| 2b | heron | PARTIAL | black stripes across the bill during Speech (f269) |
| 2c bill vs eye | heron | PASS | |
| 2d cavity | zinnia | PARTIAL | hard black wedges stick out past the bill sides, also at rest |
| 2e OU | odo | PASS | |
| 2f speech mouth | vesper | PASS | |
| 2g frown | thistle | PARTIAL | black oval hangs under the frown line instead of the frown parting |
| 3a boat | ivy | PASS | |
| 3b neck banding | quill | PASS | |

Not checked: vesper f329 (outside the requested ranges).

---
## Re-QA of 8 (2026-12-10, after Astra's second republish)
Method: every frame of Idle 0-48, Startle 138-174, Grumpy 174-214, Speech 254-322 viewed as stills (`face_qa/q8/all_<slug>.png`) plus a frame-difference scan; playback not watched. Videos: `face_qa/q8/Q8_<slug>.mp4`. After the final re-render, heron was re-viewed frame by frame; the others by diff scan and spot checks.
Motion changes: vesper, ottilie_hush, thistle use `snapBlink` (droop then shut, no half pose); lids/cheek/eye-scale fade under any closed or Half lid; short double-blink gaps are held closed (non-Half and snap slugs); heron head pitch has a floor (`chinFloor`), removing a one-frame dip at f180.

| Character | Result | Note |
|---|---|---|
| barnaby | PASS | teeth anchored above the opening |
| thistle | PASS | snap blink; mouth parts along the frown |
| heron | PASS | cavity sits between the bills, bill clear of eyes |
| vesper | PASS | snap blink |
| ottilie_hush | PASS | snap blink |
| odo | PASS | closed lids flush |
| zinnia | PARTIAL (minor) | small black notches at the bill corners when barely open (f273, f287) |
| rook | PARTIAL (minor) | thin pale sliver inside the open bill (f149) |
