// Narration-timing hook for "The Last Lantern of Mosshollow" (SCRIPT v2, locked 2026-12-04).
// Single source of truth for shot frame ranges at 30 fps. Audio, VO and captions (Sonnet) align to these numbers;
// the picture (shots/*.ts) reads them too. Frames are [f0, f1): f1 is the next shot's f0.
//
// RE-SYNC: everything below is derived from VO_LINES (line windows + cue words, from
// out/mosshollow/audio/vo_v2_durations.json). When the voice-B takes shift, edit only VO_LINES:
// the cuts, EVENTS and the total length follow.

export const FPS = 30;

/** Narration lines (SCRIPT v2): start/end frames + the frames of the cue words the picture is cut to. */
export const VO_LINES = [
  { n: 1, f0: 30, f1: 176, cues: { out: 164 }, text: "At dusk, the last lantern in Mosshollow flickered, and went out." },
  { n: 2, f0: 251, f1: 373, cues: { coughed: 351 }, text: "Willow tried her little oil can. It only coughed." },
  { n: 3, f0: 391, f1: 545, cues: { shrugged: 427 }, text: "Elder Bramble shrugged. Oil won't help. Some lights are just tired." },
  { n: 4, f0: 569, f1: 679, cues: { shivering: 619 }, text: "But something small was shivering inside the glass." },
  { n: 5, f0: 727, f1: 945, cues: { glow: 814, left: 926 }, text: "Pip, the lantern moth. His glow had lit Mosshollow, night after night, until there was none left." },
  { n: 6, f0: 969, f1: 1078, cues: { scarf: 1023 }, text: "Willow tucked him into her scarf, and kept him warm." },
  { n: 7, f0: 1096, f1: 1264, cues: { light: 1241 }, text: "But warmth wasn't enough. A lantern moth needs light to make light." },
  { n: 8, f0: 1288, f1: 1439, cues: { knocking: 1325 }, text: "So Willow went knocking. Did anyone have a little light to spare?" },
  { n: 9, f0: 1503, f1: 1641, cues: { candle: 1513, jar: 1542, mushroom: 1596 }, text: "A candle. A jar of fireflies. A mushroom that glowed." },
  { n: 10, f0: 1665, f1: 1737, cues: { sip: 1689, each: 1711 }, text: "One small sip from each." },
  { n: 11, f0: 1755, f1: 1918, cues: { brightened: 1770, shine: 1901 }, text: "Pip brightened, and rose, and the whole village remembered how to shine." },
  { n: 12, f0: 1978, f1: 2074, cues: { light: 2050 }, text: "Supper tastes better by lantern light." },
];

const L = (n: number) => VO_LINES[n - 1];
const C = (n: number, w: string) => (L(n).cues as Record<string, number>)[w];

/** Story events the picture is cut to (absolute frames). SFX land on these. */
const lampDies = C(1, "out") + 1;
const lampIgnites = C(11, "shine") - 1;
const knock1 = C(8, "knocking");
const giftCandle = C(9, "candle") + 6;
export const EVENTS = {
  lampStutter: lampDies - 80,
  lampDies,
  shutterClack: lampDies + 60,
  windowsOff: [0, 8, 16, 24, 32].map((d) => L(2).f0 - 1 + d) as number[],
  canPumps: [0, 10, 20].map((d) => L(2).f0 + 46 + d) as number[],
  canCough: C(2, "coughed"),
  shrug: C(3, "shrugged"),
  pipShiver: C(4, "shivering") - 30, // the shiver pulse peaks 30 f after this, on "shivering"
  memFade: C(5, "glow"), // flashback: the remembered lamp starts fading in steps
  memSpark: C(5, "left") + 6, // ... down to a faint spark
  pipFalls: C(5, "left") + 31,
  catch: C(5, "left") + 69,
  scarfWrap: C(6, "scarf") + 15,
  idea: C(7, "light"), // Willow's head lifts: she has an idea
  knock1,
  knock2: knock1 + 90, // v6: two homes (Bramble, Tansy), ~3 s each; the round window appears only in its gift shot (S14)
  giftCandle,
  giftJar: C(9, "jar") + 6,
  giftMushroom: C(9, "mushroom") + 6,
  sip1: C(10, "sip") - 4,
  sip2: C(10, "each") - 3,
  sip3: C(10, "each") + 20,
  pipRises: L(11).f0, // Pip lifts off from Willow's paws
  lampIgnites,
  bloomPeak: lampIgnites + 5,
  windowsOn: [10, 22, 34, 46, 58].map((d) => lampIgnites + 30 + d) as number[],
} as const;

export type ShotId =
  | "S01" | "S02" | "S03" | "S04" | "S05" | "S06" | "S07" | "S08" | "S09" | "S09b" | "S10"
  | "S11" | "S11b" | "S11c" | "S11d" | "S11e" | "S12" | "S13" | "S14" | "S15" | "S16" | "S17" | "S18" | "S19" | "S20";

export type ShotTiming = { id: ShotId; f0: number; f1: number; beat: 1 | 2 | 3 | 4 | 5; title: string };

// cut points (shot starts), each tied to a VO line or cue word
const CUTS: [ShotId, number, 1 | 2 | 3 | 4 | 5, string][] = [
  ["S01", 0, 1, "Wide: the lit village at dusk"],
  ["S02", lampDies - 70, 1, "Close: the lamp flickers and dies"],
  ["S03", lampDies + 20, 1, "Bramble sighs and closes his shutter"],
  ["S04", L(2).f0 - 6, 1, "Wide: windows go dark one by one"],
  ["S05", L(2).f0 + 34, 2, "Willow strides up and pumps the oil can"],
  ["S06", C(2, "coughed") - 26, 2, "Close: the can coughs a grey puff"],
  ["S07", L(3).f0, 2, "Bramble shrugs sadly (two-shot)"],
  ["S08", C(3, "shrugged") + 63, 2, "Close: Willow looks up, tightens her scarf"],
  ["S09", L(4).f0, 3, "Macro: Pip shivering inside the lamp"],
  ["S09b", L(4).f1 + 21, 3, "Flashback: Pip lit the lamp night after night, until a faint spark"],
  ["S10", C(5, "left") + 24, 3, "Pip falls; Willow dashes and catches him"],
  ["S11", C(6, "scarf") + 2, 3, "Willow cups Pip in her scarf"],
  ["S11b", L(7).f0 + 4, 3, "Pip stays dim; Willow looks over the dark village and has an idea"],
  ["S11c", knock1 - 15, 4, "Knock 1: Bramble's round door opens; he offers a small light"],
  ["S11d", knock1 + 75, 4, "Knock 2: Tansy's boat; she rises with a small light"],
  ["S12", giftCandle - 26, 4, "Gift 1: Bramble's candle"],
  ["S13", C(9, "jar") - 14, 4, "Gift 2: Tansy's jar of fireflies"],
  ["S14", C(9, "mushroom") - 24, 4, "Gift 3: a paw slides a glowing mushroom onto the sill"],
  ["S15", L(10).f0, 4, "One sip from each gift: Pip brightens in three steps, lifts off"],
  ["S16", C(11, "brightened") + 30, 5, "Pip spirals up toward the lamp"],
  ["S17", lampIgnites - 30, 5, "Ignition: the lamp flares"],
  ["S18", lampIgnites + 30, 5, "Wide: windows light one by one"],
  ["S19", C(12, "light") - 60, 5, "Supper by lantern light"],
  ["S20", L(12).f1 + 16, 5, "Wide: night, warm light on the water"],
];
export const MOSSHOLLOW_SHORT_FRAMES = L(12).f1 + 86; // closing hold after the last line (~2.9 s; v4 had 146)

export const SHOT_TIMING: ShotTiming[] = CUTS.map(([id, f0, beat, title], i) => ({ id, f0, f1: i + 1 < CUTS.length ? CUTS[i + 1][1] : MOSSHOLLOW_SHORT_FRAMES, beat, title }));

export const shotTimingAt = (frame: number): ShotTiming => {
  for (const s of SHOT_TIMING) if (frame < s.f1) return s;
  return SHOT_TIMING[SHOT_TIMING.length - 1];
};
