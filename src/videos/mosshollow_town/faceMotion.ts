// Mosshollow Town face MOTION layer (Sol, 2026-12-09). Brief: out/mosshollow_town/FACE_SYSTEM_BRIEF.md, audit: FACE_AUDIT_MOTION.md.
//
// Remotion renders frames independently, so nothing here is stateful. Every channel is a pure function of (beats, seed, frame):
//  - transitions: each numeric face param = start value + sum over beats of delta * closed-form spring step response, with a
//    per-feature-group delay (eyes 0 f, brows ~1, mouth ~2, head ~3), stiffness/damping from the character's energy, and a small
//    anticipation dip before the move  -> stagger + overshoot + damped settle, never a linear A->B.
//  - blinks / saccades / idle twitches: deterministic event lists generated from the seed (irregular gaps, double blinks, blinks
//    bridging big head turns, eye darts, look-away-and-back, ear flicks, brow micro-lifts, breathing sway).
//  - eyes lead the head: gaze gets +k * (head target - head actual) so the eyes arrive 2-4 frames before the (delayed, springy) head.
//  - contract morphs/bones (LowerLidUp_*, UpperLidAngle_*, LidWide_*, BrowPinch, BrowSquash_*, CheekLift_*, NoseScrunch,
//    BeakCorner_*, ThroatPuff, ChinTuck, sec_ear_*, sec_whisker_*, sec_crest_0, sec_antenna_*, sec_glasses) are only driven when the GLB
//    has them (CastRig.has / hasBone), with fallbacks onto today's keys, so the same code runs on current and upgraded GLBs.
import LIB from "./faces/expressions.json";
import { NEUTRAL, faceOf, visemeAt, type FaceParams, type Word } from "./faceLib";
import type { CastRig, Viseme } from "./rig";

type NumKey = keyof typeof LIB.neutral;
type V3 = [number, number, number];
const NUM_KEYS = Object.keys(LIB.neutral) as NumKey[];
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

// ---------------------------------------------------------------- deterministic randomness
const mulberry32 = (a: number) => () => {
  a |= 0; a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const hashStr = (s: string) => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; };
/** smooth band-limited wobble in about -1..1 (three incommensurate sines) */
const wobble = (t: number, seed: number, f = 0.37) =>
  (Math.sin(t * f * 6.283 + seed * 1.7) * 0.5 + Math.sin(t * f * 2.31 * 6.283 + seed * 3.1) * 0.3 + Math.sin(t * f * 0.53 * 6.283 + seed * 5.3) * 0.2);

// ---------------------------------------------------------------- springs
/** unit step response of a damped spring (seconds). Under-damped for z<1 (overshoot + ring), critically damped at z>=1. */
const step = (t: number, w: number, z: number) => {
  if (t <= 0) return 0;
  if (z >= 0.999) return 1 - Math.exp(-w * t) * (1 + w * t);
  const wd = w * Math.sqrt(1 - z * z), e = Math.exp(-z * w * t);
  return 1 - e * (Math.cos(wd * t) + (z * w / wd) * Math.sin(wd * t));
};
/** bump with peak 1 at t = tau (impulse-like twitch, no overshoot) */
const bump = (t: number, tau: number) => (t <= 0 ? 0 : (t / tau) * Math.exp(1 - t / tau));

type Group = "eyes" | "brows" | "mouth" | "head" | "gaze";
const GROUPS: Record<Group, { keys: NumKey[]; w: number; z: number; lag: number; antic: number }> = {
  eyes: { keys: ["openL", "openR", "lowL", "lowR", "pupil", "highlight", "tiltL", "tiltR"], w: 36, z: 0.62, lag: 0, antic: 0.05 },
  brows: { keys: ["browHL", "browHR", "browInL", "browInR", "browOutL", "browOutR", "browSqueeze"], w: 28, z: 0.5, lag: 1, antic: 0.14 },
  mouth: { keys: ["smileL", "smileR", "sneerL", "sneerR", "open", "width", "pucker", "teethU", "teethL", "tongue", "jaw", "squash"], w: 23, z: 0.6, lag: 2, antic: 0.1 },
  head: { keys: ["headNod", "headTurn", "headTilt"], w: 15, z: 0.42, lag: 3, antic: 0.25 },
  gaze: { keys: ["gazeX", "gazeY"], w: 44, z: 0.8, lag: 0, antic: 0 },
};

// ---------------------------------------------------------------- personalities
export type Species = "mammal" | "bird" | "amphib" | "insect";
export type Personality = {
  species: Species;
  /** spring snap: 0.6 heavy/slow elder .. 1 normal .. 1.5 snappy kid (more ring, faster) */
  energy: number;
  /** mean seconds between blinks, and how irregular (0..1) */
  blinkMean: number; blinkVar: number; doubleBlinkP: number;
  /** blink duration multiplier (elders 1.5 = slow blinks) */
  blinkSlow: number;
  /** saccade rate/amplitude multiplier (kids darty 1.4, calm 0.7) */
  darty: number;
  /** extra lid droop at rest (heavy half-lids for grumps/sleepy), 0..0.3 */
  heavyLid: number;
  /** resting brow bias: tilt <0 = inner up (soft/worried), raise adds lift; resting smile added to Corner */
  restTilt: number; restRaise: number; restSmile: number;
  /** ear idle: flick rate (per minute) and perk gain */
  earFlick: number; earGain: number;
  /** head sway amplitude multiplier */
  sway: number;
  /** safety cap on LowerLidUp (0..1). Default 0.35 until the crescent-lid fix lands; lift per character afterwards (e.g. 0.7) */
  lowerLidMax?: number;
  /** per-character head-yaw cap (rad), overrides the species cap (long beaks/muzzles that cover the far eye) */
  yawCap?: number;
  /** long bill: head pitch never goes below this chin tuck, so the bill never swings up across an eye */
  chinFloor?: number;
  /** share of the round visemes (OH/OU) played as AA, for muzzles where the round shape pinches into a slit */
  roundAsAA?: number;
  /** the half-closed lid still shows eyeball "windows" on this slug: blink from a slight droop straight to closed, no in-between */
  snapBlink?: boolean;
  /** caps on the smile / jaw opening fed to the rig (a huge smile can rise into the eye line); HappyClose still follows the uncapped smile */
  smileMax?: number; openMax?: number;
  /** extra gain on jaw + viseme morphs while the character is speaking (small muzzles whose visemes do not read) */
  speechGain?: number;
  /** wears glasses (drives sec_glasses if the bone exists) */
  glasses?: boolean;
};
export const DEFAULT_LOWER_LID_MAX = 0.35;
const P = (species: Species, o: Partial<Personality>): Personality => ({
  species, energy: 1, blinkMean: 3.4, blinkVar: 0.55, doubleBlinkP: 0.16, blinkSlow: 1, darty: 1, heavyLid: 0,
  restTilt: 0, restRaise: 0, restSmile: 0, earFlick: 5, earGain: 1, sway: 1, ...o,
});
/** Provisional casting by species/archetype (art-director to tune). Keys are GLB slugs; unknown slugs get a neutral mammal. */
export const PERSONALITY: Record<string, Personality> = {
  ottilie_hush: P("bird", { snapBlink: true, energy: 0.75, blinkMean: 4.6, blinkSlow: 1.6, darty: 0.6, restRaise: 0.05, sway: 0.7, glasses: true }),
  Tansy: P("mammal", { energy: 1.35, blinkMean: 2.6, doubleBlinkP: 0.25, darty: 1.4, restTilt: -0.35, restSmile: 0.1, earFlick: 9, earGain: 1.3 }),
  Willow: P("mammal", { energy: 1.15, blinkMean: 3, darty: 1.1, restTilt: -0.3, restSmile: 0.1 }),
  Elder_Bramble: P("mammal", { energy: 0.65, blinkMean: 4.8, blinkSlow: 1.6, darty: 0.55, heavyLid: 0.08, sway: 0.6 }),
  Pip: P("insect", { energy: 1.5, blinkMean: 2.4, darty: 1.5 }),
  nana_clover: P("mammal", { energy: 0.8, blinkMean: 4.2, blinkSlow: 1.4, darty: 0.7, restSmile: 0.15, restTilt: -0.15, sway: 0.7 }),
  barnaby: P("mammal", { energy: 0.9, blinkMean: 3.8, darty: 0.8, restSmile: 0.05, earFlick: 3 }),
  rook: P("bird", { yawCap: 0.3, energy: 1.25, blinkMean: 3.2, doubleBlinkP: 0.22, darty: 1.3, restRaise: 0.1 }),
  lottie: P("amphib", { energy: 1.3, blinkMean: 2.9, darty: 1.2, restSmile: 0.15, restRaise: 0.1 }),
  mossback: P("amphib", { energy: 0.55, blinkMean: 5.4, blinkSlow: 1.9, darty: 0.45, heavyLid: 0.12, sway: 0.5 }),
  thistle: P("amphib", { snapBlink: true, energy: 0.8, blinkMean: 4.4, blinkSlow: 1.3, darty: 0.7, heavyLid: 0.2, restTilt: 0.25 }),
  vesper: P("amphib", { snapBlink: true, smileMax: 0.55, openMax: 0.3, speechGain: 0.65, energy: 1.1, blinkMean: 3.2, darty: 1.0, restRaise: 0.08, restSmile: 0.1 }),
  ivy: P("bird", { yawCap: 0.15, energy: 1.5, blinkMean: 2.3, doubleBlinkP: 0.3, darty: 1.5, restSmile: 0.2, restTilt: -0.3 }),
  sorrel: P("mammal", { energy: 1.45, blinkMean: 2.4, doubleBlinkP: 0.28, darty: 1.5, earFlick: 10, earGain: 1.3, restSmile: 0.25 }),
  posy: P("mammal", { energy: 1.2, blinkMean: 2.8, darty: 1.1, restTilt: -0.45, earFlick: 8, earGain: 1.3, sway: 1.2 }),
  kip: P("bird", { yawCap: 0.08, energy: 1.45, blinkMean: 2.5, darty: 1.5, restRaise: 0.1 }),
  nettle: P("mammal", { energy: 1.25, blinkMean: 3, darty: 1.3, restTilt: 0.1, earFlick: 8, glasses: true })   /* goggles on the forehead ride the brows */,
  odo: P("mammal", { speechGain: 2.6, roundAsAA: 0.8, energy: 1.2, blinkMean: 3.2, darty: 1.2, restTilt: 0.1, earFlick: 6, restSmile: 0.08 }),
  quill: P("mammal", { energy: 0.9, blinkMean: 3.6, darty: 0.8, restTilt: 0.1, heavyLid: 0.05, sway: 0.6 })   /* stiff postmaster */,
  heron: P("bird", { yawCap: 0, chinFloor: 0.07, energy: 0.7, blinkMean: 4.6, blinkSlow: 1.5, darty: 0.6, heavyLid: 0.06, sway: 0.6, glasses: true }),
  juniper: P("mammal", { energy: 0.85, blinkMean: 4, blinkSlow: 1.3, darty: 0.7, heavyLid: 0.1, restTilt: -0.15 }),
  umber: P("mammal", { energy: 1.1, blinkMean: 3.4, darty: 1, earFlick: 9, earGain: 1.4, glasses: false }),
  wick: P("amphib", { energy: 1.3, blinkMean: 2.5, doubleBlinkP: 0.25, darty: 1.5, restRaise: 0.05, restTilt: -0.3 })   /* nervous apprentice: darty, worried brows */,
  xyla: P("insect", { energy: 1.3, blinkMean: 9, blinkVar: 0.3, doubleBlinkP: 0, darty: 1.3 }),
  yarrow: P("mammal", { energy: 0.8, blinkMean: 4.2, blinkSlow: 1.4, darty: 0.7, earFlick: 7, restTilt: -0.15 }),
  zinnia: P("bird", { yawCap: 0.25, energy: 0.95, blinkMean: 3.6, darty: 0.85, restRaise: 0.1, restSmile: 0.08, sway: 0.8 })   /* mayor: composed, chin up */,
};
export const personalityFor = (slug: string) => PERSONALITY[slug] ?? PERSONALITY[slug.toLowerCase()] ?? P("mammal", {});

// ---------------------------------------------------------------- beats
export type Beat = {
  /** frame the new expression starts (30 fps frames) */
  f: number;
  /** library expression name, or a full FaceParams */
  e: string | FaceParams;
  /** override head targets (rad-ish units of the library: nod, turn, tilt) */
  head?: Partial<Pick<FaceParams, "headNod" | "headTurn" | "headTilt">>;
  /** 0..1: how locked the gaze is (curious/startle stare = 1, idle = 0): damps saccades */
  focus?: number;
  /** transition pace multiplier (>1 snappier, <1 softer) */
  pace?: number;
  /** extra gaze target (-1..1) held while this beat is active */
  gaze?: [number, number];
};
type Resolved = { t: number; p: FaceParams; focus: number; pace: number };

export type FaceFrame = {
  params: FaceParams;
  viseme?: Viseme; speech: number;
  /** lid closure 0..1 per eye already folded into params.openL/R */
  blinkL: number; blinkR: number;
  /** pose.ts headRot delta (x nod down, y turn, z tilt) */
  headRot: V3;
  /** -1..1 chest breathing for the body solver (spineRot) */
  breath: number;
};

/** max head yaw (rad) before a long muzzle/beak covers the far eye (checked on nana/rook/lottie, 2026-12-09: badger 0.4, crow beak 0.35, frog >=0.5) */
const YAW_CAP: Record<string, number> = { mammal: 0.4, bird: 0.35, amphib: 0.5, insect: 0.45, reptile: 0.4 };
/** ear bone drive axes (CALIBRATED on nettle/ottilie_hush 2026-12-09: x+ = ear stands up on both sides, x- = flops outward; z splay mirrored, outward = L:-z / R:+z; crest x+ = up; glasses x+ = lifts, x- = slides down; rig.rotate(name, x, y, z) is a delta from rest) */
export const EAR_AXIS = { perk: [0.55, 0, 0] as V3, splay: [0, 0, 0.5] as V3, sideSign: { L: -1, R: 1 } };
/** eye-leads-head sign: +1 when positive headTurn needs positive GazeX (checked visually in the QA comp) */
export const GAZE_LEAD_SIGN = 1;

export class FaceMotion {
  readonly pers: Personality;
  private beats: Resolved[];
  private rnd: () => number;
  private seed: number;
  private blinks: { t: number; close: number; hold: number; open: number; amp: number; skew: number }[] = [];
  private sacc: { t: number; x: number; y: number }[] = [];
  private twitch: { t: number; kind: "earL" | "earR" | "browL" | "browR" | "whisk"; amp: number }[] = [];
  private words: Word[];

  constructor(readonly slug: string, beats: Beat[], opts: { seed?: number; words?: Word[]; personality?: Personality; fps?: number; length?: number } = {}) {
    this.pers = opts.personality ?? personalityFor(slug);
    this.seed = (opts.seed ?? 1) + (hashStr(slug) % 997);
    this.rnd = mulberry32(this.seed * 7919);
    this.words = opts.words ?? [];
    const fps = opts.fps ?? 30, len = opts.length ?? 120;
    this.beats = beats.map(b => {
      const base = typeof b.e === "string" ? faceOf(b.e) : { ...b.e };
      const p: FaceParams = { ...NEUTRAL, ...base, ov: { ...(base.ov ?? {}) } };
      if (b.head) Object.assign(p, b.head);
      if (b.gaze) { p.gazeX = b.gaze[0]; p.gazeY = b.gaze[1]; }
      return { t: b.f / fps, p, focus: b.focus ?? 0, pace: b.pace ?? 1 };
    }).sort((a, b) => a.t - b.t);
    this.buildBlinks(len); this.buildSaccades(len); this.buildTwitches(len);
  }

  // ---- event generation (all deterministic from the seed)
  private buildBlinks(len: number) {
    const { blinkMean, blinkVar, doubleBlinkP, blinkSlow } = this.pers, r = this.rnd;
    // bridging blinks at big head turns (and eye-widening startles are left un-blinked)
    const bridge: number[] = [];
    for (let i = 1; i < this.beats.length; i++) {
      const d = Math.abs(this.beats[i].p.headTurn - this.beats[i - 1].p.headTurn);
      if (d >= 0.3 && this.beats[i].p.openL <= 1.12) bridge.push(this.beats[i].t + 2 / 30);   // no blink into a startle/wide-eye beat
    }
    let t = 0.4 + r() * 1.2;
    while (t < len) {
      const near = bridge.some(b => Math.abs(b - t) < 0.3);
      const startled = this.beats.some(b => b.p.openL > 1.12 && t > b.t - 0.05 && t < b.t + 0.5);
      if (!near && !startled) {
        const amp = 0.9 + r() * 0.1, c = (2 + (r() < 0.3 ? 1 : 0)) / 30 * blinkSlow;
        this.blinks.push({ t, close: c, hold: (r() < 0.4 ? 1 : 0) / 30 * blinkSlow, open: (3.5 + r() * 2) / 30 * blinkSlow, amp, skew: (r() - 0.5) / 30 });
        if (r() < doubleBlinkP) this.blinks.push({ t: t + (7 + r() * 3) / 30, close: 2 / 30, hold: 0, open: 3 / 30, amp: 0.8, skew: (r() - 0.5) / 30 });
      }
      t += blinkMean * (1 - blinkVar + 2 * blinkVar * r() ** 1.3) * (r() < 0.08 ? 1.8 : 1);
    }
    for (const b of bridge) this.blinks.push({ t: b, close: 2.5 / 30 * blinkSlow, hold: 1 / 30, open: 4 / 30 * blinkSlow, amp: 1, skew: 0 });
    this.blinks.sort((a, b) => a.t - b.t);
  }
  private buildSaccades(len: number) {
    const r = this.rnd, { darty } = this.pers;
    let t = 0.3, x = 0, y = 0;
    this.sacc.push({ t: 0, x: 0, y: 0 });
    while (t < len) {
      t += (0.45 + r() * 1.25) / darty;
      if (r() < 0.14) { // look away and come back
        this.sacc.push({ t, x: (r() < 0.5 ? -1 : 1) * (0.38 + r() * 0.18), y: -0.05 + r() * 0.2 });
        t += 0.5 + r() * 0.5; this.sacc.push({ t, x: 0, y: 0 }); continue;
      }
      x = (r() - 0.5) * 0.44 * Math.min(1.4, darty); y = (r() - 0.5) * 0.24;
      this.sacc.push({ t, x, y });
    }
  }
  private buildTwitches(len: number) {
    const r = this.rnd, { earFlick } = this.pers;
    let t = 1 + r() * 2;
    while (t < len) {
      t += (60 / Math.max(1, earFlick)) * (0.4 + 1.2 * r());
      const k = r();
      this.twitch.push({ t, kind: k < 0.4 ? "earL" : k < 0.8 ? "earR" : "whisk", amp: 0.5 + r() * 0.6 });
    }
    t = 1.5 + r() * 2;
    while (t < len) { t += 2 + r() * 3.5; this.twitch.push({ t, kind: r() < 0.5 ? "browL" : "browR", amp: 0.05 + r() * 0.07 }); }
    this.twitch.sort((a, b) => a.t - b.t);
  }

  // ---- channels
  private active(t: number) { let i = 0; while (i < this.beats.length - 1 && t >= this.beats[i + 1].t) i++; return i; }
  private blinkAt(t: number, side: 0 | 1) {
    let m = 0;
    for (const b of this.blinks) {
      const u = t - b.t - (side ? b.skew : 0);
      if (u < -0.01) break;
      const total = b.close + b.hold + b.open;
      if (u > total) continue;
      // u can be a hair below 0 here: a negative base to a fractional power is NaN, which wipes whole face meshes
      const v = u < b.close ? Math.sin((Math.max(0, u) / b.close) * Math.PI / 2) ** 1.4 : u < b.close + b.hold ? 1 : Math.cos(((u - b.close - b.hold) / b.open) * Math.PI / 2) ** 2;
      m = Math.max(m, v * b.amp);
    }
    return m;
  }
  private saccadeAt(t: number) {
    let i = 0; const s = this.sacc;
    while (i < s.length - 1 && t >= s[i + 1].t) i++;
    const a = s[Math.max(0, i - (t < s[i].t ? 1 : 0))], b = s[i];
    const u = clamp((t - b.t) / 0.07);   // 2-frame dart with a little overshoot
    const e = u >= 1 ? 1 : 1 - (1 - u) ** 3 + Math.sin(u * Math.PI) * 0.06;
    return [lerp(a.x, b.x, e), lerp(a.y, b.y, e)] as const;
  }

  /** the springy value of one param at time t (seconds) */
  private param(k: NumKey, g: Group, t: number, cfg = GROUPS[g]) {
    const bs = this.beats, e = this.pers.energy;
    let v = bs[0].p[k] as number;
    for (let i = 1; i < bs.length; i++) {
      const b = bs[i];
      if (t < b.t) break;
      const d = (b.p[k] as number) - (bs[i - 1].p[k] as number);
      if (d === 0) continue;
      const pace = b.pace * (0.8 + 0.3 * e);
      const z = clamp(cfg.z * (1.3 - 0.4 * e), 0.22, 1), w = cfg.w * pace;
      // asymmetry: right-hand features lag half a frame, so L/R never move in lockstep
      const lag = (cfg.lag + (/R$/.test(k) ? 0.5 : 0)) / 30;
      v += d * step(t - b.t - lag, w, z);
      if (cfg.antic) { const u = t - b.t; if (u > 0 && u < 0.14) v -= d * cfg.antic * (0.7 + 0.3 * e) * Math.sin((u / 0.14) * Math.PI) * 0.6; }
    }
    return v;
  }

  sample(frame: number, fps = 30): FaceFrame {
    const t = frame / fps, ai = this.active(t), cur = this.beats[ai], r0 = this.pers;
    const p: FaceParams = { ...cur.p, ov: { ...cur.p.ov } };
    for (const g of Object.keys(GROUPS) as Group[]) for (const k of GROUPS[g].keys) (p as unknown as Record<string, number>)[k] = this.param(k, g, t);

    // resting-face personality + idle layer ------------------------------------------------
    const sw = r0.sway, ph = this.seed;
    p.browInL += -r0.restTilt * 0.6; p.browInR += -r0.restTilt * 0.6; p.browHL += r0.restRaise; p.browHR += r0.restRaise;
    p.smileL += r0.restSmile; p.smileR += r0.restSmile;
    p.openL = Math.min(p.openL, 1 - r0.heavyLid * 0.8 + (p.openL > 1 ? p.openL - 1 : 0)); p.openR = Math.min(p.openR, 1 - r0.heavyLid * 0.8 + (p.openR > 1 ? p.openR - 1 : 0));
    const breath = Math.sin(t * 6.283 * 0.27 + ph);
    p.headNod += breath * 0.012 * sw + wobble(t, ph, 0.21) * 0.014 * sw;
    p.headTilt += wobble(t, ph + 2, 0.17) * 0.02 * sw;
    p.headTurn += wobble(t, ph + 4, 0.13) * 0.018 * sw;
    p.smileL += wobble(t, ph + 6, 0.11) * 0.03; p.smileR += wobble(t, ph + 7, 0.12) * 0.03;
    for (const w of this.twitch) { // micro brow lifts
      if (w.kind === "browL") p.browHL += w.amp * bump(t - w.t, 0.12);
      else if (w.kind === "browR") p.browHR += w.amp * bump(t - w.t, 0.12);
    }

    // speech: lead the audio by 2 frames, add word-stress head/brow emphasis ----------------
    const vis = this.words.length ? visemeAt(this.words, t + 2 / fps) : { speech: 0 as number, viseme: undefined as Viseme | undefined };
    let stressNod = 0, stressBrow = 0, wi = 0;
    for (const w of this.words) {
      const u = t - w.t0;
      if (u > -0.02 && u < 0.5 && w.w.replace(/[^a-z]/gi, "").length >= 4) { stressNod += 0.07 * bump(u, 0.09) * (wi % 2 ? 1 : 0.7); stressBrow += 0.14 * bump(u - 0.02, 0.1) * (wi % 2 ? 0.6 : 1); }
      wi++;
    }
    p.headNod += stressNod; p.browHL += stressBrow; p.browHR += stressBrow * 0.7;
    if (vis.viseme) p.open = Math.max(p.open, 0) + 0.04 * Math.sin(t * 38 + ph);   // tiny jaw chatter under the viseme

    // gaze: expression gaze + saccades (damped by focus) + eyes lead the head ------------------
    const hTarget = cur.p.headTurn, hActual = p.headTurn - (wobble(t, ph + 4, 0.13) * 0.018 * sw);
    const nTarget = cur.p.headNod, nActual = p.headNod - (breath * 0.012 * sw + wobble(t, ph + 0, 0.21) * 0.014 * sw + stressNod);
    const [sx, sy] = this.saccadeAt(t), calm = 1 - 0.75 * cur.focus * 1;
    const lead = clamp((hTarget - hActual) * 3.2, -1.2, 1.2) * GAZE_LEAD_SIGN, leadY = clamp((nTarget - nActual) * -2.2, -0.6, 0.6);
    p.gazeX = clamp(p.gazeX + sx * calm + lead, -1, 1);
    p.gazeY = clamp(p.gazeY + sy * calm + leadY, -1, 1);

    // blinks fold into the lids (so rig.faceParams' own blink arg stays 0); eyes roll down a touch as they close
    const bL = this.blinkAt(t, 0), bR = this.blinkAt(t, 1);
    p.openL = Math.min(p.openL, 1 - bL); p.openR = Math.min(p.openR, 1 - bR);
    p.gazeY = clamp(p.gazeY - 0.12 * Math.max(bL, bR), -1, 1);

    return { params: p, viseme: vis.viseme, speech: vis.speech, blinkL: bL, blinkR: bR, headRot: [this.pers.chinFloor !== undefined ? Math.max(this.pers.chinFloor, p.headNod * 0.2) : this.pers.yawCap !== undefined && p.headNod < 0 ? p.headNod * 0.04 : p.headNod * 0.2, clamp(p.headTurn * 0.3, -(this.pers.yawCap ?? YAW_CAP[this.pers.species]), this.pers.yawCap ?? YAW_CAP[this.pers.species]), p.headTilt * 0.22], breath };
  }

  /** Drive a rig for this frame: faceParams (head left to the body solver), then the contract morphs / secondary bones.
   *  Returns the pose.ts headRot delta + breath. Call once per frame per character, before TownBody.update. */
  /** secondary-bone rotations of the last apply(); TownBody.update() resets every bone to rest, so write them AFTER it with post(rig) */
  private pending: [string, number, number, number][] = [];
  post(rig: CastRig) { for (const [n, x, y, z] of this.pending) if (rig.hasBone(n)) rig.rotate(n, x, y, z); }
  apply(rig: CastRig, frame: number, fps = 30) {
    this.pending = []; const pend = (n: string, x = 0, y = 0, z = 0) => { this.pending.push([n, x, y, z]); };
    const f = this.sample(frame, fps), p = f.params, t = frame / fps, has = (n: string) => rig.has(n), set = (n: string, v: number) => rig.morph(n, v);
    const rawSmile = { L: clamp(p.smileL, 0, 1), R: clamp(p.smileR, 0, 1) };
    const { smileMax, openMax, speechGain } = this.pers;
    if (smileMax !== undefined) { p.smileL = Math.min(p.smileL, smileMax); p.smileR = Math.min(p.smileR, smileMax); }
    if (openMax !== undefined) p.open = Math.min(p.open, openMax);
    rig.faceParams(p, p.mouthShape, { viseme: f.viseme, speech: f.speech, head: false });
    if (speechGain !== undefined && this.words.length && t >= this.words[0].t0 - 0.1 && t <= this.words[this.words.length - 1].t1 + 0.1)
      for (const k of ["JawOpen", "AA", "EE", "IH", "OH", "OU", "CH", "L", "TH", "Tongue"]) if (has(k)) set(k, Math.min(k === "JawOpen" ? 1.4 : 1, rig.weight(k) * speechGain));   // viseme shapes past 1.0 pinch into slits
    const round = this.pers.roundAsAA;
    if (round !== undefined && has("AA")) for (const k of ["OH", "OU"]) if (has(k) && rig.weight(k) > 0) { const v = rig.weight(k); set(k, v * (1 - round)); set("AA", Math.min(1, rig.weight("AA") + v * round)); }
    const sp = this.pers.species, w = (n: string) => rig.weight(n);
    const smileL = clamp(w("Corner_L"), 0, 1), smileR = clamp(w("Corner_R"), 0, 1);
    const sneer = clamp((p.sneerL + p.sneerR) / 2 * 1.3 + p.browSqueeze * 0.45, 0, 1);
    const worry = clamp(-(w("BrowTilt_L") + w("BrowTilt_R")) / 2, 0, 1), stern = clamp((w("BrowTilt_L") + w("BrowTilt_R")) / 2, 0, 1);
    const wide = clamp(((p.openL + p.openR) / 2 - 1) * 2.6 + (p.pupil - 1) * 0.5, 0, 1);
    // eyes -----------------------------------------------------------------------------------
    for (const s of ["L", "R"] as const) {
      const sm = s === "L" ? smileL : smileR, low = clamp(p[`low${s}`], 0, 1);
      let closed = 0;   // HappyClose amount: every other lid morph fades out under it (at full joy only HappyClose is on)
      const hc = has("HappyClose_" + s);   // closed ^ joy eye: replaces Blink + LowerLidUp stacking (corrective h = min(Blink, LowerLidUp))
      let lowerUp = clamp((sm * 0.55 + low * 0.5 + stern * 0.3) * (1 - 0.6 * Math.max(f.blinkL, f.blinkR)), 0, this.pers.lowerLidMax ?? (hc ? 0.7 : DEFAULT_LOWER_LID_MAX));
      if (hc) {
        const bl = w("Blink_" + s), joy = clamp(((smileMax !== undefined ? (rawSmile.L + rawSmile.R) / 2 : (smileL + smileR) / 2) - 0.65) / 0.25, 0, 1);   // shared, or one eye opens a frame early (a wink)
        let h = Math.max(Math.min(bl, lowerUp) * joy, joy * (1 - 0.5 * wide));   // a normal blink (no big smile) stays a pure Blink: two lid shells at once clip
        if (!has("HappyClose_Half_" + s)) h = clamp((h - 0.4) / 0.25, 0, 1);   // no Half key: half-blended joy lids show jagged edges, cross that range fast
        set("HappyClose_" + s, h); set("Blink_" + s, Math.max(0, bl - h)); lowerUp = Math.max(0, lowerUp - h);
        closed = h;
      }   // per-character cap: a full push turns the closed lid into a slab on joy
      // lid-stack damping: Squint / LowerLidUp / UpperLid* fade out as the lid closes (Blink or HappyClose), or they poke through it
      closed = clamp(Math.max(w("Blink_" + s), closed) * 1.5, 0, 1); lowerUp *= 1 - closed;
      if (has("Squint_" + s)) set("Squint_" + s, w("Squint_" + s) * (1 - closed));
      if (has("LowerLidUp_" + s)) set("LowerLidUp_" + s, lowerUp); else if (has("Squint_" + s)) set("Squint_" + s, Math.max(w("Squint_" + s), lowerUp * 0.6));
      if (has("UpperLidAngle_" + s)) {   // Astra: UpperLidAngle = max(0,v) (inner corner down), UpperLidSad = max(0,-v) (outer corner down)
        const a = clamp(w("BrowTilt_" + s) * 0.85, -1, 1);
        set("UpperLidAngle_" + s, Math.max(0, a) * (1 - closed)); if (has("UpperLidSad_" + s)) set("UpperLidSad_" + s, Math.max(0, -a) * (1 - closed));
      }
      if (has("LidWide_" + s)) set("LidWide_" + s, wide * (1 - closed));
      if (has("BrowSquash_" + s)) set("BrowSquash_" + s, clamp(w("BrowRaise_" + s) * 0.75 + (s === "L" ? 0.06 : -0.06) * wide, -1, 1));
      if (sp !== "amphib" && sp !== "insect" && has("CheekLift_" + s)) set("CheekLift_" + s, clamp(sm * 0.9 + low * 0.4, 0, 1));
      if (sp === "bird" && has("BeakCorner_" + s)) set("BeakCorner_" + s, clamp(w("Corner_" + s), -1, 1));
    }
    // a closed eye must not look sideways: the eyeball would slide out past the lid edge (dark sliver beside the HappyClose arc)
    const blinkNear = (d: number) => Math.max(this.blinkAt(t + d / 30, 0), this.blinkAt(t + d / 30, 1)) > 0.45;
    const gapEnd = (dir: number) => [1, 2, 3, 4, 5].find((d) => blinkNear(dir * d)) ?? 99, bridge = gapEnd(-1) + gapEnd(1) <= 6;   // same answer for every frame of a short gap
    // slugs without Half keys: a half-closed lid cuts through the eyeball, so a blink goes from a slight droop (<= 0.2) straight to closed
    const lids = ["Blink_L", "Blink_R"].filter((k) => has(k) && !has(k.replace("Blink_", "Blink_Half_"))), closing = bridge || lids.some((k) => rig.weight(k) > 0.45);   // both eyes together, or a blink onset reads as a wink
    for (const k of lids) set(k, closing ? 1 : Math.min(rig.weight(k), 0.2));
    if (this.pers.snapBlink) {
      const bs = ["Blink_L", "Blink_R"].filter(has), shutNow = bridge || bs.some((k) => rig.weight(k) > 0.45);
      for (const k of bs) set(k, shutNow ? 1 : Math.min(rig.weight(k), 0.15));
      for (const k of ["HappyClose_L", "HappyClose_R"]) if (has(k)) set(k, rig.weight(k) > 0.5 ? 1 : 0);
    }
    // nothing else may stack on a lid that is on its Half / closed keys (cheek, upper lid, lid-wide, eye scale all move the lid line)
    for (const s of ["L", "R"]) {
      const keep = 1 - clamp(Math.max(has("Blink_" + s) ? rig.weight("Blink_" + s) : 0, has("HappyClose_" + s) ? rig.weight("HappyClose_" + s) : 0) * 4, 0, 1);
      if (keep < 1) for (const k of ["Squint_", "LowerLidUp_", "UpperLidAngle_", "UpperLidSad_", "LidWide_", "CheekLift_"]) if (has(k + s)) set(k + s, rig.weight(k + s) * keep);
    }
    const lidMax = Math.max(0, ...["Blink_L", "Blink_R", "HappyClose_L", "HappyClose_R"].filter(has).map((k) => rig.weight(k)));
    if (has("EyeSize") && lidMax > 0) set("EyeSize", rig.weight("EyeSize") * (1 - clamp(lidMax * 4, 0, 1)));
    const shut = Math.max(0, ...["HappyClose_L", "HappyClose_R", "Blink_L", "Blink_R"].filter(has).map((k) => rig.weight(k)));
    const gazeKeep = clamp(1 - (shut - 0.2) * 1.6, 0, 1);   // light heavy-lids keep their gaze; a blink brings the eye to centre before the lid covers it
    if (gazeKeep < 1) for (const k of ["GazeX", "GazeY"]) if (has(k)) set(k, rig.weight(k) * gazeKeep);
    // Half keys hold the true halfway lid pose: drive each amount b in two segments (FACE_SYSTEM_BRIEF.md)
    for (const k of ["Blink", "HappyClose"]) for (const s of ["L", "R"]) {
      const full = k + "_" + s, half = k + "_Half_" + s;
      if (!has(full) || !has(half)) continue;
      const b = clamp(rig.weight(full), 0, 1);
      set(half, b <= 0.5 ? 2 * b : 2 - 2 * b); set(full, b <= 0.5 ? 0 : 2 * b - 1);
    }
    if (has("BrowPinch")) set("BrowPinch", clamp(p.browSqueeze * 0.9 + worry * 0.25, 0, 1));
    if (has("NoseScrunch") && sp === "mammal") set("NoseScrunch", clamp(sneer * 0.9 + stern * 0.2, 0, 1));
    if (has("ChinTuck")) set("ChinTuck", clamp(Math.max(0, p.headNod) * 2.2 + worry * 0.3, 0, 1));
    else if (has("CheekPuff") && sp === "mammal") set("CheekPuff", clamp(w("CheekPuff") + sneer * 0.08, 0, 1));
    if (sp === "amphib") {   // throat pulse: idle breathing + speech/joy
      const pulse = 0.18 + 0.12 * Math.sin(t * 6.283 * 1.1 + this.seed) + f.speech * 0.35 + (smileL + smileR) * 0.25;
      if (has("ThroatPuff")) set("ThroatPuff", clamp(pulse, 0, 1)); else if (has("CheekPuff")) set("CheekPuff", clamp(Math.max(w("CheekPuff"), pulse * 0.45), 0, 1));
    }
    // secondary bones (guarded) -----------------------------------------------------------------
    const perk = clamp((p.browHL + p.browHR) / 2 * 0.9 + wide * 0.6 + (smileL + smileR) * 0.25 + (this.beats[this.active(t)].focus) * 0.25, 0, 1);
    const pin = clamp(stern * 0.8 + sneer * 0.6, 0, 1), droop = clamp(worry * 0.9 + clamp(-(p.smileL + p.smileR) / 2 + 0.1, 0, 1) * 0.3, 0, 1);
    const earPose = perk * 0.55 - pin * 0.6 - droop * 0.8, [ax, ay, az] = EAR_AXIS.perk, [sx2, sy2, sz2] = EAR_AXIS.splay;
    for (const s of ["L", "R"] as const) {
      let flick = 0;
      for (const w2 of this.twitch) { if (w2.kind === "ear" + s) flick += w2.amp * bump(t - w2.t, 0.07) * Math.sin((t - w2.t) * 48); }
      for (let seg = 0; seg < 2; seg++) {
        const name = `sec_ear_${s}_${seg}`;
        if (!rig.hasBone(name)) continue;
        const k = (seg ? 1.2 : 1) * this.pers.earGain, e = (earPose + flick * 0.5) * k;
        pend(name, ax * e, ay * e, az * e + EAR_AXIS.sideSign[s] * pin * 0.5 * (sz2 + sx2 + sy2));
      }
      const wh = `sec_whisker_${s}`;
      if (rig.hasBone(wh)) { let tw = 0; for (const w2 of this.twitch) if (w2.kind === "whisk") tw += w2.amp * bump(t - w2.t, 0.1) * Math.sin((t - w2.t) * 60); pend(wh, 0.12 * tw + 0.16 * (smileL + smileR) / 2 - 0.16 * droop + 0.03 * Math.sin(t * 1.7 + this.seed), 0, 0);   /* calibrated on posy: x+ sweeps the whisker UP (both sides), x- down; y/z barely move it */ }
      for (const an of [`sec_antenna_${s}`, `sec_antenna_${s}_0`]) if (rig.hasBone(an)) pend(an, 0.18 * perk - 0.2 * droop + 0.05 * Math.sin(t * 5 + this.seed), 0, 0.05 * Math.sin(t * 3.1 + this.seed));
    }
    if (rig.hasBone("sec_crest_0")) pend("sec_crest_0", 0.5 * perk - 0.45 * pin - 0.4 * droop, 0, 0);
    if (this.pers.glasses && rig.hasBone("sec_glasses")) pend("sec_glasses", 0.07 * clamp((p.browHL + p.browHR) / 2, 0, 1.2) - 0.03 * stern - 0.05 * Math.max(0, p.headNod), 0, 0);
    return { headRot: f.headRot, breath: f.breath, frame: f };
  }
}

// ---------------------------------------------------------------- production helpers (Movement reel / QualityQA)
/** hero characters that keep their existing face handling (not driven by FaceMotion in the reels) */
export const FACE_MOTION_HEROES = new Set(["Tansy", "Willow", "Elder_Bramble", "Pip"]);
export const hasFaceMotion = (slug: string) => !FACE_MOTION_HEROES.has(slug) && !!(PERSONALITY[slug] ?? PERSONALITY[slug.toLowerCase()]);
/** short alive-idle -> one emotion matching the movement's energy -> settle beat list for a slot of `frames` frames (30 fps) */
export const slotBeats = (moveType: string, travelSpeed: number, frames: number): Beat[] => {
  const m = moveType.toLowerCase();
  let e = travelSpeed >= 1.3 ? "joy_3" : travelSpeed <= 0.6 ? "joy_1" : "joy_2";
  if (/grumpy|stiff|bureaucrat/.test(m)) e = "anger_1";
  else if (/nervous|careful/.test(m)) e = "fear_1";
  else if (/sneaky/.test(m)) e = "smugness_2";
  else if (/hyper|joyful|theatrical|bound/.test(m)) e = "joy_4";
  const pace = clamp(0.8 + travelSpeed * 0.35, 0.8, 1.5);
  const f1 = Math.round(frames * 0.22), f2 = Math.round(frames * 0.7);
  return [{ f: 0, e: "neutral" }, { f: f1, e, pace, focus: 0.3 }, { f: f2, e: "neutral", pace: 0.85 }];
};
/** FaceMotion for a reel slot, or null when the slug is not covered (caller keeps faceLib/CastRig) */
export const slotFaceMotion = (slug: string, moveType: string, travelSpeed: number, frames: number, seed = 5) =>
  hasFaceMotion(slug) ? new FaceMotion(slug, slotBeats(moveType, travelSpeed, frames), { seed, length: frames / 30 + 2 }) : null;
