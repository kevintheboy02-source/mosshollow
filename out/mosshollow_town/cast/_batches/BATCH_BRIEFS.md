# Mosshollow Town — character look briefs, Batches 2-5 (Antigravity, 2026-12-08)

Rules: `STYLE_mosshollow_cast_for_chatgpt.txt` (R1-R8) and the eight self-checks. Template builders:
`blender/mosshollow_town_barnaby.py` (round-bodied, belt, held tool), `blender/mosshollow_town_nana.py`
(apron, held pin), `blender/mosshollow_town_rook.py` (bird, beak, wing holding a pole),
`blender/mosshollow_town_ottilie.py` (owl face disc, cape, scroll). Original four: `willow()`, `bramble()`,
`pip()`, `tansy()` in `src/videos/mosshollow/blender/mosshollow_chars.py`.

Palette order: 0 main (HSL L 35-60 %, hued, never grey-black) / 1 cream (L 80-90 %) / 2 cloth A (the big
saturated accent) / 3 cloth B (leather, brass, wood or a second cloth) / 4 ink #302431 / optional 5 = one extra
slot only when the species needs it (Nana precedent). Accents never repeat Willow teal #377D77, Tansy saffron
#D6A047 or Bramble sage #64796B, and stay distinct from Batch 1 (Nana rose #BF617C, Barnaby mustard #B38631,
Ottilie indigo #495F9B, Rook brick #B46149).

Shape exceptions (declared in SPEC, shown on the sheet): `headFractionRange`, `hipRange`, `headBodyRange`.

## Batch 2 — water and lantern life

| Slug | Who | Height × Willow | Palette 0/1/2/3 (+5) | Silhouette cues | Wardrobe + prop |
|---|---|---|---|---|---|
| `lottie` | Lottie Lilypad, frog, tea-house singer (voice L) | 0.80 | 7FA05A / EEE6C4 / C2649E orchid / E2B65C gold | wide flat head with eyes on top bumps, very wide smile line (viseme), round belly, long webbed feet | sequin shawl (orchid with gold sequin dots that describe sequins), teacup "microphone" held up near the mouth |
| `mossback` | Old Mossback, pond turtle, elder (M) | 0.85 tall, 1.4 wide | A39663 / E8DDB5 / C9A63A lichen gold / 8A6440 shell brown (+5 7C9A4E moss) | huge domed shell, a little moss garden on top (moss mounds, two tiny flowers, a pebble), beaked smile, stubby legs | lichen-gold knitted scarf, crooked walking stick |
| `thistle` | Thistle, toad, grumpy fisherman (T) | 0.75 | 9C7A4E / EADCB8 / E8CC3A oilskin yellow / 6E7F8C painted-tin blue | squat, wide, a few warts (soft bumps on the back and crown), heavy brow, down-turned mouth line, wide hat brim | oilskin rain hat + short oilskin cape, fishing rod over the shoulder, small bucket in the other hand |
| `vesper` | Vesper, fire salamander, glassblower (V) | 1.05 | 7A5566 mauve-plum / F0DCC0 / D9692E ember / 9C6B48 leather (+5 E9B949 spots) | long low body, long tapering tail, round flat head, big friendly eyes, yellow spots (each spot a real marking) | leather apron with a pocket, long glass-blowing pipe with a little glowing glass bulb on the end, tongs in the belt |

## Batch 3 — kids and small movement

| Slug | Who | Height | Palette | Cues | Wardrobe + prop |
|---|---|---|---|---|---|
| `ivy` | Ivy, duckling, little kid (I) | 0.45 | DDB653 / F5E8C4 / 6FA8D8 sky blue / E08A3C beak orange | tiny fluffy round body, three-tuft fluff crown, stubby wings, flat beak | oversized sky-blue rain boots, paper boat held in both wings |
| `sorrel` | Sorrel, red squirrel, hyper kid (S) | 0.60 | C9773F / F2DEC0 / A8323A leaf red / 8B6A45 leather | bushy S-curl tail bigger than the body, ear tufts, huge grin | leaf-red bandana round the neck, acorn satchel |
| `posy` | Posy, harvest mouse, florist (P) | 0.40 | C08A5E / F3E3CF / 9C86C8 lavender / B89060 wicker (+5 E7A6B8 petal pink) | tiny, huge round ears, long curling tail | lavender petal skirt (overlapping petal shapes), flower basket with three flowers |
| `kip` | Kip, kingfisher, courier (K) | 0.55 | 4A82BE kingfisher blue / F2E3CB / 22A6B3 electric teal / A0694A leather (+5 E0904E chest orange) | compact round bird, long straight dagger beak (still friendly, shorter than 1.3x head depth), orange chest | electric-teal courier cap, leather mail pouch with a letter peeking out |

## Batch 4 — market and post comedy

| Slug | Who | Height | Palette | Cues | Wardrobe + prop |
|---|---|---|---|---|---|
| `nettle` | Nettle, fox, tinker/inventor (N) | 1.00 | C46C3C / F2E2CC / 4D6FA3 denim / B87333 copper | slim, big triangle ears, white-tipped brush tail, pointed muzzle | goggles pushed up on the head, denim work apron, wrench in one paw, little clockwork gadget in the other |
| `odo` | Odo, raccoon, market trader (O) | 0.95 | 8E8496 lavender-grey / EEE3D3 / 7E3F6E plum / 45404F mask charcoal (+5 A0694A leather) | round, mask band around the eyes (eyes on cream patches like Nana), ringed tail | plum long coat with many pockets, a tray/box of trinkets |
| `quill` | Quill, porcupine, postmaster (Q) | 0.90 | 8F7A66 / EEE2CF / B8323C post red / C9A66B paper-brass | stiff upright posture, quills combed flat backward like slicked hair (NOT Bramble's swept spikes), cream quill tips | post-red waistcoat + tiny tie, rubber stamp in one paw, ledger under the other arm |
| `heron` | Professor Heron, heron, weather watcher (H) | 2.20 (shape exception: long legs/neck) | 8496A8 / EEE7DA / 556E8F slate coat / D2A24A beak-ochre | very tall, thin long legs, S-neck, crest plume, long beak | long slate coat, barometer (round dial) in one wing, furled umbrella in the other |

## Batch 5 — night and specialists

| Slug | Who | Height | Palette | Cues | Wardrobe + prop |
|---|---|---|---|---|---|
| `juniper` | Juniper, mole, tunnel digger (J) | 0.70 | 7D6A73 taupe-plum / E8C9B8 pink snout / B5653F clay / C9A15A brass | low, huge digging paws, star-ish pink snout, tiny eyes made big per R4 | clay overalls, miner helmet with unlit lamp, shovel |
| `umber` | Umber, bat, night watch (U) | 0.60 | 7E6270 / EAD9CC / 6A55A0 dusk violet / C8A050 brass | big ears, wing cloak (wings fold like a cloak), fluffy chest | violet watch sash, small hand bell |
| `wick` | Wick, newt, candle-maker apprentice (W) | 0.65 | C97B67 dusty coral / F2E4C8 / E6CF8E butter smock / 9A6C46 wood | slim, nervous posture (shoulders up), long tail, small crest | wax-stained butter smock (cream drips), candle tray with three candles |
| `xyla` | Xyla, dragonfly, racer (X) | 0.50 (flies; shape exception) | 8160B0 violet / EFE4D2 / A6D13A neon lime / CFC7E8 wing lilac | long segmented tail, four wings, huge round eyes | neon-lime racing scarf, race bib with a painted number shape |
| `yarrow` | Yarrow, deer, herbalist/healer (Y) | 1.60 (shape exception: long legs) | B07F55 fawn / F1E1C8 / A3B86C spring-olive / C29A5E wicker (+5 E7A6B8 flowers) | tall graceful, long neck, small antlers with a flower crown, white tail flash | spring-olive shawl, herb basket, small mortar and pestle |
| `zinnia` | Mayor Zinnia, goose, mayor (Z) | 1.50 (shape exception: long neck) | 9A8C7E greylag / F0E8DA / 3F5FA0 sash blue / D4A93C gold (+5 E08A3C beak) | big chest, long neck, orange beak and feet | sash + gold chain of office, gavel and scroll |
