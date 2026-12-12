// Face library for the Mosshollow cast, ported from src/videos/pebble/faceLib.ts + the face-track helpers in pebble/act.ts.
// Same expression set (faces/expressions.json is a byte copy of Pebble's), same blending with overshoot, auto-blinks and
// text lip sync; output goes to CastRig.faceParams (27 shape keys) instead of Pebble's painted face.
import LIB from "./faces/expressions.json";
import type { CastRig, Viseme } from "./rig";
type V3 = [number, number, number];

export type FaceParams = typeof LIB.neutral & { browShape: string; pupilShape: string; mouthShape: string; ov: Record<string, number> };
export type Expr = (typeof LIB.expressions)[number];
export const NEUTRAL: FaceParams = { ...LIB.neutral, browShape: "arch", pupilShape: "round", mouthShape: "none", ov: {} };
export const EXPRS: Expr[] = LIB.expressions;
const BY = new Map<string, Expr>(EXPRS.map((e) => [e.name, e]));
export const expr = (k: string | number): Expr => {
  const e = typeof k === "number" ? EXPRS.find((x) => x.id === k) : BY.get(k);
  if (!e) throw new Error("no expression " + k);
  return e;
};
export const faceOf = (k: string | number): FaceParams => {
  const e = expr(k);
  return { ...NEUTRAL, ...e.params, browShape: e.browShape, pupilShape: e.pupilShape, mouthShape: e.mouthShape, ov: { ...(e.overlays as Record<string, number>) } };
};
const NUMK = Object.keys(LIB.neutral) as (keyof typeof LIB.neutral)[];
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const easeOut = (t: number) => 1 - (1 - clamp(t)) ** 2;

/** blend a -> b by t (numeric lerp; shapes switch at the midpoint; overlays cross-fade). t may overshoot (>1) */
export const blendFace = (a: FaceParams, b: FaceParams, t: number): FaceParams => {
  const o = { ...a, ov: {} as Record<string, number> };
  for (const k of NUMK) o[k] = a[k] + (b[k] - a[k]) * t;
  if (t >= 0.5) { o.browShape = b.browShape; o.pupilShape = b.pupilShape; o.mouthShape = b.mouthShape; }
  for (const n of new Set([...Object.keys(a.ov), ...Object.keys(b.ov)])) {
    const v = (a.ov[n] ?? 0) + ((b.ov[n] ?? 0) - (a.ov[n] ?? 0)) * clamp(t);
    if (v > 0.01) o.ov[n] = v;
  }
  return o;
};

export type FK = { t: number; e: string | FaceParams; b?: number };
/** keyed expressions with eased (overshooting) blends + automatic blinks (pebble/act.ts faceTrack) */
export const faceTrack = (ks: FK[], seed = 1) => (t: number): FaceParams => {
  let i = 0; while (i < ks.length - 1 && t >= ks[i + 1].t) i++;
  const cur = ks[i], prev = ks[Math.max(0, i - 1)];
  const fa = typeof prev.e === "string" ? faceOf(prev.e) : prev.e, fb = typeof cur.e === "string" ? faceOf(cur.e) : cur.e;
  const bl = (cur.b ?? 5) / 30;
  const u = i === 0 ? 1 : clamp((t - cur.t) / bl);
  const k = u >= 1 ? 1 : 1 + Math.sin(u * Math.PI) * 0.12 - (1 - easeOut(u));
  const f = blendFace(fa, fb, clamp(k, 0, 1.15));
  const period = 2.4 + 2.2 * ((Math.sin(seed * 12.9) + 1) / 2);
  const ph = (t + seed * 0.77) % period;
  if (f.openL > 0.5 && f.openR > 0.5 && ph < 5 / 30) { const b = 1 - Math.sin((ph / (5 / 30)) * Math.PI); f.openL *= b; f.openR *= b; }
  if (i > 0 && t - cur.t < 4 / 30 && f.openL > 0.5) { const b = 0.3 + 0.7 * Math.abs(Math.cos(((t - cur.t) / (4 / 30)) * Math.PI)); f.openL *= b; f.openR *= b; }
  return f;
};

export type Word = { w: string; t0: number; t1: number };
/** Text lip sync (pebble/act.ts lipSync) mapped onto the cast's 10 viseme keys. Returns the viseme and its weight. */
export const visemeAt = (words: Word[], t: number): { viseme?: Viseme; speech: number } => {
  const w = words.find((x) => t >= x.t0 - 0.03 && t < x.t1 + 0.02);
  if (!w) return { speech: 0 };
  const letters = w.w.toLowerCase().replace(/[^a-z]/g, "") || "a";
  const u = clamp((t - w.t0) / Math.max(0.05, w.t1 - w.t0));
  const i = Math.min(letters.length - 1, Math.floor(u * letters.length));
  const ch = letters[i], next = letters[i + 1] ?? "";
  const env = Math.sin(Math.PI * clamp(u * 1.05)) ** 0.6 * (0.85 + 0.15 * Math.sin(t * 40));
  let viseme: Viseme = "IH";
  if ("mbp".includes(ch)) viseme = "MBP";
  else if (ch === "o") viseme = "OH";
  else if ("uw".includes(ch)) viseme = "OU";
  else if (ch === "e") viseme = "EE";
  else if ("iy".includes(ch)) viseme = "IH";
  else if (ch === "a") viseme = "AA";
  else if ("fv".includes(ch)) viseme = "FV";
  else if (ch === "l") viseme = "L";
  else if (ch === "t" && next === "h") viseme = "TH";
  else if ("cjs".includes(ch) && (next === "h" || ch === "j")) viseme = "CH";
  else if ("dnt".includes(ch)) viseme = "L";
  return { viseme, speech: clamp(env) };
};

/** Head motion carried by an expression (headNod/Turn/Tilt), as a pose.ts headRot delta (x nod down, y turn, z tilt). */
export const faceHead = (f: FaceParams): V3 => [f.headNod * 0.2, f.headTurn * 0.3, f.headTilt * 0.22];

/** Apply a face to a cast rig; the head bone is left to the body solver (add faceHead() to the pose's headRot). */
export const applyFace = (rig: CastRig, f: FaceParams, o: { viseme?: Viseme; speech?: number; blink?: number } = {}) =>
  rig.faceParams(f, f.mouthShape, { ...o, head: false });

/** Cast face tuning (STEP 5.3 review): the sculpted rest brows read stern, so every face gets a gentle bias (inner brows
 *  up via negative BrowTilt, a little raise, corners up). Bramble's open mouth shapes are capped to stay in his muzzle. */
export const CAST_FACE: Record<string, { bias: Record<string, number>; mouthGain: number }> = {
  Willow: { bias: { BrowTilt_L: -0.45, BrowTilt_R: -0.45, BrowRaise_L: 0.2, BrowRaise_R: 0.2, Corner_L: 0.3, Corner_R: 0.3 }, mouthGain: 1 },
  Elder_Bramble: { bias: { BrowTilt_L: -0.3, BrowTilt_R: -0.3, BrowRaise_L: 0.15, BrowRaise_R: 0.15, Corner_L: 0.25, Corner_R: 0.25 }, mouthGain: 0.5 },
  Tansy: { bias: { BrowTilt_L: -0.5, BrowTilt_R: -0.5, BrowRaise_L: 0.2, BrowRaise_R: 0.2, Corner_L: 0.3, Corner_R: 0.3 }, mouthGain: 1 },
};
export const setupCastFace = (rig: CastRig, slug: string) => {
  const c = CAST_FACE[slug];
  if (!c) return;
  rig.bias = { ...c.bias };
  rig.mouthGain = c.mouthGain;
};
