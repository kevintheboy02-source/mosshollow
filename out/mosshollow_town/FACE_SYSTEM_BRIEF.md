# Mosshollow Town — Facial animation & motion system (brief, 2026-12-09)

Two role sessions build this in parallel. The command chat (Claude main) owns this brief and the morph contract.
Read `STATUS.md` + `CLAUDE.md` first. PowerShell, `$env:REMOTION_TMP="E:/remotion-tmp"`, `--concurrency=1`, test a short frame range before any full render.

## Goal (user's art-director spec, condensed)
Make the 22 town cast faces alive and readable on a phone, in the matte-clay / vinyl-toy style (keep canon proportions, eye style, silhouette; bold cartoon shapes, no realistic wrinkles).
1. **Eyes lead:** upper + lower lids (lower lids push up on real smiles, tighten on suspicion; upper lids angle for relaxed/stern/sleepy/startled). Saccades, eyes lead head turns by 2-4 frames, irregular blinks (varied gaps, double blinks, blinks bridging big head turns).
2. **Brows:** independent L/R squash, stretch, tilt, arch, pinch; never mirrored-robotic. Glasses (Ottilie, Heron etc.) lift/bounce slightly with big brow lifts.
3. **Species mouths:** mammals = elastic mouth, cheek puff, nose scrunch, whisker twitch, clean mouth interior; birds = upper+lower beak hinge, corner squash/stretch, cheek lift; amphibians/reptiles = wide stretchy mouth, throat/cheek puff, brow-ridge shift; insects (Xyla) = eye shape/highlight, head tilt, antennae/crest motion.
4. **Secondary drivers:** ears (perk on curiosity/joy, independent idle flicks, pin back on startle/grump, droop on sad/nervous), whiskers, crests, tufts, gills/frills, glasses, head tilt/chin tuck/neck squash coupled to every emotion.
5. **Timing:** no linear A->B. Anticipation -> overshoot -> damped settle; stagger features (eyes/brows first, mouth/ears 1-3 frames later). Continuous idle layer (breathing, micro twitches, eye shifts) under everything.
6. **Range per character:** Neutral (alive), Warm Joy/Laugh, Curious/Thinking, Surprised/Startled, Grumpy/Annoyed, Worried/Shy, Speech/Chatter visemes. Per-character resting face, blink cadence, overshoot energy (elders: slow blinks, chin-up; kids: snappy darts, ear pops; grumps: heavy half-lids).
7. **QA:** zero clipping at extremes (eyeballs vs lids, teeth/tongue vs snout/beak, glasses/hats/collars vs brows/cheeks), no ink-outline popping, light enough for real-time three.js / Remotion.

Workflow: audit (list every limitation vs 1-7) -> upgrade -> QA render of Alive Idle -> Curious -> Big Joy -> Startle -> Grumpy/Concern -> Speech beat -> Settle with blinks + eye darts -> inspect against 1-7 -> iterate.

## Current system (as found)
- GLBs `public/mosshollow_town/chars/<slug>.glb`, built by `blender/mosshollow_town_charkit.py --publish` + `blender/mosshollow_town_enhance.py` (eyelids, gaze, brows, 10 visemes, JawOpen, Teeth, Tongue, lower jaw/beak/bill hinges, `sec_ear_L/R_0` on some cast). Publish: `scripts/town_publish_cast.ps1 -Slugs @(...)` (call with `&`, not `-File`). Audit: `node scripts/town_tex_check.mjs`.
- Runtime: `src/videos/mosshollow_town/rig.ts` (`CastRig.faceParams` drives ~27 morphs: Blink_L/R, Squint_L/R, BrowRaise_L/R, BrowTilt_L/R, Corner_L/R, GazeX/Y, EyeSize, Smile, JawOpen, CheekPuff, Width, Teeth, Tongue, AA EE IH OH OU FV MBP L TH CH), `faceLib.ts` (`faceTrack` blends 200 library expressions, `CAST_FACE` per-slug bias/mouthGain), `faces/expressions.json`, `movements.ts`, `pose.ts`.

## Split (who owns what — never edit the other side's files)
### Astra (`mh-modelfix`, Opus) — geometry, shape keys, bones: `blender/*.py`, GLBs
1. Audit the face geometry/keys/bones of all 22 vs criteria 1-7, 3, 4, 7 -> write `out/mosshollow_town/FACE_AUDIT.md` (geometry half).
2. Add the morphs/bones in the contract below (species-appropriate; skip ones a species doesn't have). Fix clipping at extremes (eyeball/lid, teeth/tongue/snout, glasses/brow).
3. Republish GLBs, tex_check 0 issues, keep SUPPORT budgets. Update the contract file with what each slug actually has.
### Sol (`mh-lookdev`, Sonnet) — motion layer + QA renders: `src/videos/mosshollow_town/*` (+ `src/Root.tsx` registration only)
1. Audit the runtime (timing, blinks, gaze, idle, coupling) -> add the motion half to `FACE_AUDIT.md`.
2. New `faceMotion.ts`: spring/overshoot transitions with per-feature stagger, saccade + eye-leads-head, irregular blink scheduler (doubles, turn-bridging), breathing/twitch idle layer, emotion->secondary coupling (ears, head tilt/chin tuck, neck squash, glasses), per-character personality presets (resting face, blink cadence, energy). Drive every contract morph/bone only if present (`targets.has` / bone lookup), so it works before and after Astra's GLBs land.
3. New comp `MossHollowTownFaceQA` (540x960, 30 fps): face close-up per character running Idle -> Curious -> Big Joy -> Startle -> Grumpy/Concern -> Speech beat -> Settle. Render short ranges first, contact sheets, inspect vs 1-7, iterate. Final full QA after Astra's republish.

## Morph / bone contract (names are fixed; values -1..1 unless noted)
| Name | Kind | Meaning |
|---|---|---|
| `LowerLidUp_L/R` | morph 0..1 | lower lid pushes up (smile cheek squish / suspicion) |
| `UpperLidAngle_L/R` | morph | + = inner corner down (stern), - = outer down (sad/worried) |
| `LidWide_L/R` | morph 0..1 | upper lid pulled up past neutral (startle) |
| `BrowPinch` | morph 0..1 | brows pinch together (worry/concentrate) |
| `BrowSquash_L/R` | morph | + = brow stretch tall arch, - = squash flat |
| `CheekLift_L/R` | morph 0..1 | cheek rises (smile), mammals + birds |
| `NoseScrunch` | morph 0..1 | mammals |
| `BeakCorner_L/R` | morph | birds: + = corner stretch up (smile), - = squash down |
| `ThroatPuff` | morph 0..1 | amphibians/reptiles (Lottie, Thistle, Vesper, Wick, Mossback) |
| `ChinTuck` | morph 0..1 | optional neck squash |
| `sec_ear_L/R_0` | bone | existing; runtime rotates for perk/pin/droop/flick |
| `sec_whisker_L/R` | bone | whisker twitch (mammals with whiskers) |
| `sec_crest_0` / `sec_antenna_L/R` | bone | crests, tufts (Ottilie, Kip, Wick), Xyla antennae |
| `sec_glasses` | bone | glasses rig, child of head (runtime lifts with brows) |
Existing keys above stay unchanged. Astra may add names; announce them in this file first.

**Astra additions (2026-12-09):**
- `UpperLidSad_L/R` (morph 0..1): the outer corner of the upper lid drops (sad/worried). A shape key cannot be extrapolated into the opposite tilt, so the runtime sends a negative `UpperLidAngle` to `UpperLidSad` as `max(0, -v)` and keeps `UpperLidAngle` at `max(0, v)`.
- `HappyClose_L/R` (morph 0..1, added 2026-12-09 round 3): the closed "^" joy eye, a soft upward-arched seam made of the face-coloured lids, with the eye tucked. Linear morphs stacked with Blink + LowerLidUp produce slabs, so the runtime should apply it as a corrective: `h = min(Blink_side, LowerLidUp_side)`, then `HappyClose = h`, `Blink -= h`, `LowerLidUp -= h`. At full joy only HappyClose is on.
- Mouth gain cap raised to 3.4 (Ottilie 3.23, Rook 2.94).
- `BrowSquash_L/R` and `BeakCorner_L/R` are linear and safe to drive -1..1 (the glTF weight goes negative).
- Bones are created only when the matching geometry exists. Glasses (`spectacle|glasses|monocle|goggle`) are skinned 100% to `sec_glasses`. Whiskers, antennae (`feeler`) and crests (`crest|plume|crown feather|crown tuft|crown quills`) are skinned head→bone.
- The source of truth is `contract_morphs(slug)` in `blender/mosshollow_town_enhance.py`. `support.verify` asserts the set for each slug.

- `Blink_Half`, `Blink_Half_L/R`, `HappyClose_Half_L/R` (morph 0..1, added 2026-12-10 cleanup round) on the ARC-lid slugs only:
  xyla, vesper, wick, sorrel, posy, thistle, heron, nettle, odo, ottilie_hush.
  - These keys hold the true halfway lid pose. A single linear Blink morph cuts a straight chord through the eyeball between the open and shut poses.
  - Drive a blink amount `b` in two segments. The same rule applies per side for Blink_side / Blink_Half_side and HappyClose_side / HappyClose_Half_side:
    - `b <= 0.5`: `Half = 2b`, `Blink = 0`
    - `b > 0.5`: `Half = 2 - 2b`, `Blink = 2b - 1`
  - Apply the HappyClose corrective first (h), then split both the remaining blink and h this way.
  - Slugs without the Half keys keep the old single-key blink.
  - Without the split, these slugs' rest lids sit on the eye top, so a plain Blink sweeps a bigger arc and clips more. Use the split.

### Per-slug status (Astra)
Round 4 (2026-12-10): all 22 republished with the single-seam / flatter lids and the lid shading that matches the face. Mouth gain raised on mossback, wick and ottilie_hush. Odo's cheek lift no longer moves his eye patches. Runtime: fade gaze while the lids are closed.

| Slug | Species gate | Contract morphs | Contract bones | Published |
|---|---|---|---|---|
| nana_clover | mammal | LowerLidUp, UpperLidAngle, UpperLidSad, LidWide, BrowSquash (L/R), BrowPinch, ChinTuck, CheekLift_L/R, NoseScrunch | (no whiskers, crest or glasses in the geometry) | PILOT, published 2026-12-09 |
| rook | bird | lid/brow set + ChinTuck, CheekLift_L/R, BeakCorner_L/R | sec_crest_0 (swept crown feather) | PILOT, published 2026-12-09 |
| lottie | amphibian | lid/brow set + ChinTuck, ThroatPuff | none | PILOT, published 2026-12-09 |
| ottilie_hush | bird | lid/brow set + ChinTuck, CheekLift_L/R, BeakCorner_L/R | sec_glasses, sec_ear_L/R_0 (horn tufts) | PILOT 2, published 2026-12-09 |
| nettle | mammal | lid/brow set + ChinTuck, CheekLift_L/R, NoseScrunch | sec_glasses (goggles), sec_ear_L/R_0; no whisker mesh | PILOT 2, published 2026-12-09 |
| barnaby | mammal | full mammal set | none | batch 1, published 2026-12-09 |
| mossback | amphibian | full amphibian set | none | batch 1 |
| thistle | amphibian | full amphibian set | none | batch 1 |
| vesper | amphibian | full amphibian set | none | batch 1 |
| ivy | bird | full bird set | sec_crest_0 (crown tuft) | batch 1 |
| sorrel | mammal | full mammal set | sec_ear_L/R_0 | batch 2, published 2026-12-09 |
| posy | mammal | full mammal set | sec_ear_L/R_0, sec_whisker_L/R | batch 2 |
| kip | bird | full bird set | none (cap, no crest) | batch 2 |
| odo | mammal | full mammal set | sec_ear_L/R_0 | batch 2 |
| quill | mammal | full mammal set | sec_crest_0 (slicked crown quills) | batch 2 |
| heron | bird | full bird set | sec_crest_0 (crest plume) | batch 3, published 2026-12-09 |
| juniper | mammal | full mammal set | none (helmet lamp lens is not glasses) | batch 3 |
| umber | mammal | full mammal set | sec_ear_L/R_0 | batch 3 |
| wick | amphibian | full amphibian set | sec_crest_0 (dorsal crest) | batch 3 |
| xyla | insect | lid/brow set + ChinTuck + HappyClose | sec_antenna_L/R (feelers) | batch 4, published 2026-12-09 |
| yarrow | mammal | full mammal set | sec_ear_L/R_0 | batch 4 |
| zinnia | bird | full bird set | none (the medallion is not a crest) | batch 4 |

## Done when
Every character passes 1-7 in the QA comp, GLBs republished + tex_check 0 issues, `FACE_AUDIT.md` closed out, `STATUS.md` + `out/mosshollow_town/LOG.md` updated, a QA mp4 + contact sheet ready for the user. Report back to the command chat when each phase is done.
