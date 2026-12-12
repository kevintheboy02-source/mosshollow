# MossHollow cast and world expansion plan

Status: PLAN ONLY. Start this after the current 55 s short is finished and delivered.
User decisions (2026-12-03):
- Voice **B** is the main narrator.
- The other audition voices become character voices.
- Do not use any audition samples in the current video.

---

## 1. Voice map

### Audition voices already made (A–E)

| Voice | Sound | Character | Why it fits |
|---|---|---|---|
| **B** British grandmother | warm, most expressive | **Narrator** (all films) | the warmest reading with the most lift; fits the timing best |
| **D** gentle grandfather | darkest, gravelly | **Elder Bramble**, hedgehog | already "the elder"; sets down lamps and shrugs |
| **A** grandmother, brighter | slow, bright, smiling | **Nana Clover**, badger baker (NEW) | the bread, butter and milk world needs a baker |
| **C** deep velvety woman | calm, low, breathy | **Ottilie Hush**, great grey owl librarian and star-keeper (NEW) | night, calm, wisdom |
| **E** young, soft | light, low pitch range | **Tansy**, bunny courier | laid-back and unbothered; the flat delivery reads as dry calm |

Pip (moth) stays silent and speaks only in chimes and glow. That is part of its charm.

### New voices F–Z, to design in ElevenLabs

Each entry gives a Voice Design description, then a preview line in quotes.

- **F – Willow** (otter, hero, young)
  - "A bright, curious young woman around 18, warm and slightly breathy, quick when excited and soft when caring. Friendly, hopeful, natural. Not squeaky, not childish. Neutral English accent, intimate studio recording."
  - "It's the last lantern. If it goes out, how will the boats find their way home?"
- **G – Barnaby** (beaver boat-builder)
  - "A hearty, cheerful middle-aged man with a round, chesty voice and a booming laugh. Practical and friendly, a little rough around the edges. Rural northern English accent."
  - "Measure twice, gnaw once, that's what my old dad said!"
- **H – Professor Heron** (heron, weather watcher)
  - "A tall, thin, fussy older man with a slightly nasal, precise voice. Speaks in careful, over-articulated sentences and sighs often. Posh English accent, comedic but kind."
  - "Rain at seven, mist by eight, and nobody ever listens to me."
- **I – Ivy** (duckling, little kid)
  - "A very energetic little girl about 6 years old, giggly, fast and loud. Asks lots of questions. Bright and sweet, not shrill."
  - "Is it magic? Is it? Is it magic?!"
- **J – Juniper** (mole, tunnel digger)
  - "A shy, soft-spoken young man with a low, slightly mumbly, gravelly whisper. Pauses before speaking. Kind and nervous."
  - "I, um... I found a light. Down in the roots. It was very small."
- **K – Kip** (kingfisher courier)
  - "A fast-talking, upbeat teenage boy, quick and chirpy, always in a hurry. Confident and friendly. American accent."
  - "Post for Bramble, post for Clover, gotta fly, gotta fly!"
- **L – Lottie Lilypad** (frog, tea-house singer)
  - "A smoky, sultry but warm woman in her 40s with a jazzy, musical voice and a playful laugh. Smooth and slow."
  - "Darling, a song tastes better with a little moonlight on top."
- **M – Old Mossback** (ancient pond turtle)
  - "A very old, very slow man with a deep, creaky, rumbling voice. Long pauses, gentle humour, wise. Barely above a murmur."
  - "I have seen... nine hundred... sunsets. This one... is my favourite."
- **N – Nettle** (fox tinker and inventor)
  - "A clever, quick-witted young woman with a crisp, lively voice and a slightly mischievous edge. Talks fast when excited about machines. Irish accent."
  - "Give me a spring, a spoon and ten minutes, and I'll fix your moon."
- **O – Odo** (raccoon market trader)
  - "A charming, smooth-talking middle-aged man with a warm, raspy voice. A friendly salesman, playful and theatrical but likeable. Brooklyn-style accent."
  - "Buttons, bells, slightly used stars, everything half price!"
- **P – Posy** (harvest mouse florist)
  - "A tiny, gentle young woman with a soft, airy, sweet voice and a delicate laugh. Polite and dreamy."
  - "These ones only open when you whisper to them."
- **Q – Quill** (porcupine postmaster)
  - "A stiff, formal, pompous older man with a clipped, precise voice. Very proper, easily flustered. Upper-class English accent."
  - "This parcel is three minutes late. Most irregular."
- **R – Rook** (crow, lantern-tower keeper)
  - "A dry, raspy, wise-cracking older woman with a low, scratchy voice and deadpan humour. Secretly soft-hearted."
  - "Seventy steps up, seventy steps down. Lovely job. Love it."
- **S – Sorrel** (red squirrel, hyper kid)
  - "A hyperactive 9-year-old boy, very fast, squeaky-bright and breathless, always mid-adventure."
  - "I climbed the whole tower in four seconds! Well, five. Six!"
- **T – Thistle** (toad, grumpy fisherman)
  - "A grumpy, gravelly older man with a croaky, slow voice. Grumbles under his breath, but is secretly kind. Rural accent."
  - "Fish don't bite when everybody's singing. Hmph."
- **U – Umber** (bat, night watch)
  - "A soft, gentle, slightly eerie young man with a hushed, velvety voice. Speaks quietly and kindly, like he doesn't want to scare anyone."
  - "Don't worry. I watch the dark so you don't have to."
- **V – Vesper** (fire salamander glassblower, makes the lanterns)
  - "A warm, confident woman in her 30s with a rich, glowing voice and a hint of crackle. Passionate about her craft. Spanish accent."
  - "Glass remembers fire. That's why lanterns glow."
- **W – Wick** (newt, candle-maker's apprentice)
  - "A nervous, eager teenage boy with a slightly cracking voice. Apologises a lot. Sweet and earnest."
  - "Sorry! Sorry. I only melted a little bit of it."
- **X – Xyla** (dragonfly racer)
  - "A zippy, energetic young woman with a bright, breezy, sporty voice. Loves speed and laughs a lot. Australian accent."
  - "Three loops round the reeds and back before the frogs finish their song!"
- **Y – Yarrow** (deer herbalist and healer)
  - "A gentle, calm woman in her 50s with a soft, grounded, soothing voice. Speaks slowly and kindly, like a nurse at bedtime."
  - "A little honey, a little rest, and a lot of kindness."
- **Z – Mayor Zinnia** (goose mayor)
  - "A pompous but lovable older woman with a loud, honking, theatrical voice. Loves speeches. Comedic, warm, upper-class."
  - "Citizens of Mosshollow! Tonight, we celebrate... ourselves!"

### Voice rules

- Every character voice must be clearly different from narrator B in pitch, age, accent or texture, so viewers never confuse the two.
- Keep a `voices.json` (character, ElevenLabs voice name, settings, preview line).
- Use Stability 40–55 and Style 0–20. Keep the comedic characters at lower stability so they sound livelier.
- Use voices you design yourself, or voices from the ElevenLabs library. Never clone a real celebrity or another product's character.

---

## 2. Character model plan (after the video)

### Budget tiers (same pipeline: Blender → GLB, toon shader, ink hull, mask map)

- **Hero:** 18–25k tris, full face system (27 shapes, 10 visemes). Existing cast plus Willow-level speaking leads.
- **Supporting:** 10–16k tris, reduced face (blink, 6 expressions, 5 visemes). Most F–Z characters.
- **Background villager:** 3–6k tris, no visemes; blink, idle and walk only. Instanced crowds.
- **Whole shot:** still under 600k tris, so crowds use Background models plus GPU instancing.

### Build order (one batch = 4 models; [ASTRA-HIGH] builds rigs, [SOL-MED] makes turnarounds and runs tex_check)

| Batch | Characters | Why first |
|---|---|---|
| 1 | Nana Clover (badger), Ottilie (owl), Barnaby (beaver), Rook (crow) | voices already exist (A, C); key village jobs: bakery, library, boats, tower |
| 2 | Lottie (frog), Old Mossback (turtle), Thistle (toad), Vesper (salamander) | water and lantern life |
| 3 | Ivy (duckling), Sorrel (squirrel), Posy (mouse), Kip (kingfisher) | kids and small movement that make streets feel alive |
| 4 | Nettle (fox), Odo (raccoon), Quill (porcupine), Professor Heron | market and post comedy |
| 5 | Juniper (mole), Umber (bat), Wick (newt), Xyla (dragonfly), Yarrow (deer), Mayor Zinnia (goose) | night, specialists, events |

### Design rules per character

- **Silhouette test:** each character must be recognisable as a pure black shape at phone size. Vary height (Pip at about 0.1 to Heron at 2.2 village units), mass (round, tall, wide) and one signature accessory each.
- **Shape language:** round = kind (Clover, Mossback), tall and angular = fussy (Heron, Quill), small triangles = mischief (Nettle, Odo).
- **Colour:** each character owns one accent colour not already used by the cast (Willow teal, Tansy saffron, Bramble green-knit). Body colours stay earthy and natural.
- **Prop that tells their job:** rolling pin, star-chart, adze, ladder and wick-pole, teacup microphone, fishing rod, glass pipe and so on.
- **IP safety:** original designs only. No rabbits or cats resembling Tsuki's Odyssey characters, nothing traced from Luma Island or any film, no real brands.

---

## 3. Making the world feel alive

| System | What it adds | Cost |
|---|---|---|
| **Districts by ecosystem** | Log Row (homes), Lily Market on pads, Root Tunnels (Juniper), Reed Docks (Barnaby, Tansy), Star Loft (Ottilie, on the tower), Bakery Stump (Clover) | world.ts layout pass |
| **Daily routines** | every villager has 3–4 scheduled actions by time of day: open shop, deliver, fish, light lamps, sing | small schedule table plus clip library |
| **Background crowd** | 10–30 instanced background villagers with walk and idle loops on spline paths | instancing, low tris |
| **Ambient life** | chimney smoke, laundry lines swaying, fish jumps, frog choruses, falling leaves, firefly swarms, boats bobbing, birds crossing the sky | particles and shader sway |
| **Lived-in detail** | worn paths, patched roofs, stacked firewood, notice boards, flower pots, clutter by doors | props kit (Sonnet) |
| **Sound life** | each district gets its own ambience bed (market chatter, water lapping, bakery oven) | audio stems |
| **Light life** | windows switch on in a rhythm at dusk; the lantern tower is the "heart" every shot points toward | already started in S18 |

---

## 4. Reference study (learn principles, copy nothing)

| Reference | What to learn | What NOT to take |
|---|---|---|
| **Tsuki's Odyssey** (HyperBeard) | slow-life pacing, small daily rituals, soft palette, one-character-one-hobby charm, quiet humour | Tsuki, any character, the carrot motif, UI, specific houses |
| **Luma Island** | vertical cozy towns, saturated stylised 3D, clear job-based NPCs, readable crafting props, chunky shapes | characters, creatures, assets, logo |
| **My Neighbor Totoro / Kiki's Delivery Service** (Ghibli) | lived-in clutter, weather as emotion, long "breathing" shots, kindness as the plot | designs, Totoro-like shapes |
| **The Wild Robot** (DreamWorks) | painterly 3D with brush texture, an animal community with clear species roles, seasonal colour scripts | designs, style frames |
| **Zootopia** | scale logic (homes and doors sized per species), districts built around each habitat | designs |
| **Puss in Boots: The Last Wish / Spider-Verse** | NPR 3D: stepped animation, painted light, ink and hatching accents | specific effects or frames |
| **Wolfwalkers, Over the Garden Wall** (2D) | strong graphic shapes, autumn and night palettes, folklore mood | designs |
| **Wind in the Willows, Redwall, Brambly Hedge** (books) | riverbank animal society, cosy interiors, food as comfort | text, illustrations |
| **Hilda, Bluey** | small-scale stories, everyday conflicts, a warm ensemble | characters |

Write a short `REFERENCE_NOTES.md` with 5–10 principle bullets per reference before any new design. Moodboards stay private references and are never shipped or traced.

---

## 5. Order of work

1. Finish the current 55 s short (shots fix pass, narrator B takes, mix, captions, final render, QA).
2. Design the F–Z voices in ElevenLabs (user), fill in `voices.json`, record 2 preview lines each.
3. Write REFERENCE_NOTES.md, then character sheets for Batch 1 (turnarounds, then approval).
4. Model and rig Batches 1–5 (Astra or Opus for rigs, Sonnet for props, tex_check and turnarounds).
5. World liveliness pass (districts, crowds, ambient systems).
6. Episode 2 script, using the bigger cast and character dialogue.
