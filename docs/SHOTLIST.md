# The Last Lantern of Mosshollow - shot list v6 (SCRIPT v2)

30 fps, 1080x1920, **2,160 frames (72.0 s)**, 24 shots, contiguous. v1 (20 shots, 1,650 f) is in `backup/mosshollow_SHOTLIST_v1.md`.
Source of truth for frames is `src/videos/mosshollow/shots/timing.ts`. Every cut and event there is derived from `VO_LINES`
(Sonnet's VO v2 windows + cue words, `out/mosshollow/audio/vo_v2_durations.json`), so a re-sync to the voice-B takes means
editing only `VO_LINES`; the table below is then out of date until it is regenerated.

**Continuity rule:** after the lamp dies the village stays dark (S05-S16 have `dark: true`: no lit windows, market bulbs,
boat lantern or other small lanterns). The only lights before ignition are the two small knock glows (S11c-d), the gifts
(S12-S15) and Pip. S09b is a memory, so it shows the past, lit village. The moon night-fill lighting from v3 stays. Unlit lantern paper, bulbs and the dead
tower lamp are dimmed in colour too (no cream "leaks"). Bramble's door lamp is out from S03 on. Pip stays dull (tinted 0.6, glow 0.07)
from the flashback drain until the sips.

| # | Frames (s) | VO | Picture | Sync events |
|---|---|---|---|---|
| S01 | 0-95 (0-3.2) | L1 | Wide: the lit village at dusk, slow push-in; the log house windows sit far below the tower lantern (0.08) | lampStutter 85 |
| S02 | 95-185 (3.2-6.2) | L1 "out" f164 | Close: the lamp, clearly lit, flickers and goes dark grey on "out"; tiny shake, smoke curl | lampDies 165 |
| S03 | 185-245 (6.2-8.2) | - | Bramble sighs; his door lantern is already dark | shutterClack 225 |
| S04 | 245-285 (8.2-9.5) | L2 starts | Wide: windows go dark one by one; market bulbs and boat lantern fade with them | windowsOff 250-282 |
| S05 | 285-325 (9.5-10.8) | L2 | Willow strides up, pumps the oil can | canPumps 297/307/317 |
| S06 | 325-391 (10.8-13.0) | L2 "coughed" f351 | Close: the can coughs a grey puff, she droops | canCough 351 |
| S07 | 391-490 (13.0-16.3) | L3 "shrugged" f427 | Bramble shrugs (two-shot) | shrug 427 |
| S08 | 490-569 (16.3-19.0) | L3 | Willow looks up, tightens her scarf; slow push | - |
| S09 | 569-700 (19.0-23.3) | L4 "shivering" f619 | Macro: Pip shivering inside the glass, push over the whole shot | shiver pulse 619 |
| S09b | 700-950 (23.3-31.7) | L5 | Flashback (memory grade). Three remembered nights, each a hard cut with a quick dip to dark between them, a different sky and a different angle: night 1 wide at twilight (glow 1), night 2 low from the other side against the deep night sky (0.6), night 3 closer from a third side (0.32), then the drain to grey. Last 1.5 s: the grey close-up inside the glass | memFade 814, memSpark 932 |
| S10 | 950-1025 (31.7-34.2) | - / L6 | Pip (dull) slips out and falls; Willow catches him | pipFalls 957, catch 995 |
| S11 | 1025-1100 (34.2-36.7) | L6 "scarf" f1023 | Willow cups Pip at her scarf; only a faint spark | scarfWrap 1038 |
| S11b | 1100-1310 (36.7-43.7) | L7 | Close on dull Pip; high over-the-shoulder push over the dark village; front 3/4 on her face as she gets the idea | idea 1241 |
| S11c | 1310-1400 (43.7-46.7) | L8 "knocking" f1325 | Knock 1, over Willow's shoulder (she is ~1/3 of the frame, off-centre), Bramble's round log-house door centred with wall around it: she raps, the real door swings in on its hinge, Bramble steps into the doorway holding a small light | knock1 1325 |
| S11d | 1400-1493 (46.7-49.8) | L8 | Knock 2, over Willow's shoulder at the bank: she raps on the moored post-boat's bow post, Tansy rises in the boat and holds out a small light (bow lantern dark) | knock2 1415 |
| S12 | 1493-1528 (49.8-50.9) | L9 "candle" f1513 | Gift 1, close-up from Bramble's front: the candle centred in his paws, his face above; he lowers it to the ground | giftCandle 1519 |
| S13 | 1528-1572 (50.9-52.4) | L9 "jar" f1542 | Gift 2: the camera holds the jar centred as Tansy's boat glides in and she offers it | giftJar 1548 |
| S14 | 1572-1665 (52.4-55.5) | L9 "mushroom" f1596 | Gift 3: a paw slides the glowing mushroom onto the sill; Willow lifts it | giftMushroom 1602 |
| S15 | 1665-1800 (55.5-60.0) | L10 | A thick thread of light flows from each gift into Pip (candle, jar, mushroom); each gift dips; Pip brightens in three held steps and his colour returns. Then he lifts off | sip1 1685, sip2 1708, sip3 1731; pipRises 1755 |
| S16 | 1800-1870 (60.0-62.3) | L11 "brightened" f1770 | Pip spirals up toward the lamp | - |
| S17 | 1870-1930 (62.3-64.3) | L11 "shine" f1901 | Ignition: the lamp flares | lampIgnites 1900, bloomPeak 1905 |
| S18 | 1930-1990 (64.3-66.3) | - | Wide: windows light one by one | windowsOn 1940-1988 |
| S19 | 1990-2090 (66.3-69.7) | L12 "light" f2050 | Supper by lantern light | - |
| S20 | 2090-2160 (69.7-72.0) | closing hold | Wide night, warm light on the water (trimmed from ~4 s to ~2.3 s) | - |

## Notes
- L5-L8 (setup) have no static hold longer than 2 s: S09b and S11b are split into moving camera set-ups, and every knock shot has a push.
- v6: two knock homes (~3 s each) instead of three; the round window appears only in its gift shot (S14). knock3 is gone from EVENTS.
- Tests of shots not yet in `SHOT_TIMING` can use a forced remap entry, e.g. `"S09b:40"` (MossHollowShort).
