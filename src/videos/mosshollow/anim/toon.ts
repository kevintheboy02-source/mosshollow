// H. Cartoon physics (clips 98-105) + the film's sleep/float set (106-108, outside the 105 count).
// Key poses are OFFSETS from stance() plus ABSOLUTE targets built from CharInfo: hl/hr/el/er in chest rest space,
// fl/fr/kl/kr in character space, sq = absolute squash. seq() interpolates whole layers and allows overshoot easings.
// (Squash is never sent through core key(): its delta path adds the base 1 twice.)
// Personality: timing / P.speed, crouch depth * P.weight, rotations * P.exag, hops * P.bounce, flails * P.swing.
// Distances come from ci (legK = leg / 0.6, ci.H, ci.arm); only offsets < 0.4 m are literal.
// Squash pivots at the feet (group origin); tumble pivots at tumbleY (feet for the exits/reach, hips for the floaters).
import { Clip, CharInfo, Ctx, Delta, Layer, LocoCfg, Persona, add3, applyDelta, backOut, clamp, easeIn, easeIO, easeOut, lerp, loco, noise, smooth, stance } from "./core";
import type { V3 } from "../pose";

const CAT = "H. Cartoon physics";
type C4 = [number, number, number, number];
const FIST: C4 = [0.9, 0.95, 0.95, 1], OPEN: C4 = [0, 0.02, 0.04, 0.06], LIMP: C4 = [0.15, 0.32, 0.4, 0.48], RELAX: C4 = [0.2, 0.25, 0.3, 0.35];
const TAU = Math.PI * 2, HALF = Math.PI / 2;
const legK = (ci: CharInfo) => ci.leg / 0.6;
const lin = (t: number) => clamp(t);
/** chest-space z of a hand held just in front of the chest / clear of the face */
const front = (ci: CharInfo) => ci.sx * 1.25 + 0.05;
const faceClear = (ci: CharInfo) => 0.86 * Math.max(0.08, ci.H - ci.headY) + 0.13;
const mx = (p: V3): V3 => [-p[0], p[1], p[2]];
const rotY = (x: number, z: number, a: number): [number, number] => [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];

// ---------------------------------------------------------------- local pose helpers
type Spec = Delta & { hl?: V3; hr?: V3; el?: V3; er?: V3; fl?: V3; fr?: V3; kl?: V3; kr?: V3; sq?: number; tY?: number };
type K = { u: number; d: Spec; e?: (t: number) => number };
const ABS: [keyof Spec, keyof Layer][] = [["hl", "handL"], ["hr", "handR"], ["el", "elbowL"], ["er", "elbowR"], ["fl", "footL"], ["fr", "footR"], ["kl", "kneeL"], ["kr", "kneeR"]];

/** stance with every field this file animates present (so layers interpolate key-by-key) */
const full = (ci: CharInfo, P: Persona, tumbleY = ci.hipY): Layer => ({ ...stance(ci, P), squash: 1, tumble: [0, 0, 0], tumbleY,
  footPitchL: 0, footPitchR: 0, toeL: 0, toeR: 0, footYawL: 0, footYawR: 0, spreadL: 0, spreadR: 0 });
/** apply a Spec to a base layer: offsets via applyDelta, absolute targets override (+ any offset given for the same field) */
const mk = (b: Layer, d: Spec): Layer => {
  const rest: any = { ...d };
  for (const [a] of ABS) delete rest[a];
  delete rest.sq; delete rest.tY;
  const o: any = applyDelta(b, rest as Delta);
  for (const [a, f] of ABS) { const v = (d as any)[a] as V3 | undefined; if (v) o[f] = add3(v, (rest as any)[f] ?? [0, 0, 0]); }
  if (d.sq !== undefined) o.squash = d.sq;
  if (d.tY !== undefined) o.tumbleY = d.tY;
  return o;
};
/** lerp two layers (extrapolates for overshoot easings) */
const lerpL = (a: Layer, b: Layer, e: number): Layer => {
  const A = a as any, B = b as any, o: any = {};
  for (const key of new Set([...Object.keys(A), ...Object.keys(B)])) {
    const x = A[key] ?? B[key], y = B[key] ?? A[key];
    o[key] = Array.isArray(x) ? x.map((v: number, i: number) => lerp(v, y[i], e)) : lerp(x, y, e);
  }
  return o;
};
/** key-pose sequence over u (0..1); each key's ease shapes the segment arriving at it */
const seq = (b: Layer, ks: K[], u: number): Layer => {
  let i = 0;
  while (i < ks.length - 1 && u > ks[i + 1].u) i++;
  const A = ks[i], B = ks[Math.min(i + 1, ks.length - 1)];
  if (A === B) return mk(b, A.d);
  const t = clamp((u - A.u) / Math.max(1e-6, B.u - A.u));
  return lerpL(mk(b, A.d), mk(b, B.d), (B.e ?? easeIO)(t));
};
/** scalar track: [u, value, ease?] */
type TK = [number, number, ((t: number) => number)?];
const tr = (u: number, ks: TK[]) => {
  let i = 0;
  while (i < ks.length - 1 && u > ks[i + 1][0]) i++;
  const a = ks[i], b = ks[Math.min(i + 1, ks.length - 1)];
  if (a === b) return a[1];
  return lerp(a[1], b[1], (b[2] ?? easeIO)(clamp((u - a[0]) / Math.max(1e-6, b[0] - a[0]))));
};
/** damped spring released from `from` toward `to`, tau s after release (w rad/s, z damping ratio) */
const spring = (tau: number, from: number, to: number, w: number, z: number) => { const t = Math.max(0, tau); return to + (from - to) * Math.exp(-z * w * t) * Math.cos(w * t); };
/** fast tremble */
const shake = (t: number, amp: number, seed = 0) => (Math.sin(t * TAU * 11 + seed * 1.7) * 0.6 + noise(t * 18, seed) * 0.4) * amp;
/** slow noise drift so holds never go dead */
const drift = (c: Ctx, l: Layer, a = 1): Layer => {
  const t = c.t, s = 0.53 + (c.args?.seed ?? 0);
  return { ...l,
    spineRot: add3(l.spineRot ?? [0, 0, 0], [noise(t * 0.9, s) * 0.012 * a, noise(t * 0.7, s + 2) * 0.02 * a, noise(t * 0.6, s + 4) * 0.01 * a]),
    headRot: add3(l.headRot ?? [0, 0, 0], [noise(t * 1.1, s + 5) * 0.02 * a, noise(t * 0.8, s + 6) * 0.03 * a, noise(t * 0.9, s + 7) * 0.015 * a]),
    handL: add3(l.handL ?? [0, 0, 0], [0, noise(t * 1.3, s + 8) * 0.006 * a, noise(t * 1.2, s + 9) * 0.006 * a]),
    handR: add3(l.handR ?? [0, 0, 0], [0, noise(t * 1.25, s + 10) * 0.006 * a, noise(t * 1.15, s + 11) * 0.006 * a]) };
};
/** clamp curls / spread after overshooting interpolation */
const fin = (l: Layer): Layer => {
  const o: any = { ...l };
  for (const k of ["curlL", "curlR"]) if (o[k]) o[k] = o[k].map((x: number) => clamp(x));
  for (const k of ["spreadL", "spreadR"]) if (o[k] !== undefined) o[k] = clamp(o[k]);
  return o;
};
const SPRINT: LocoCfg = { speed: 5.0, cadence: 3.6, stance: 0.32, lift: 0.22, bob: 0.05, sway: 0.006, lean: 0.38, twist: 0.1, armSwing: 0.3, armBend: 1, kneeUp: 1.1, toe: 1 };
const sprintCfg = (k: number): LocoCfg => ({ ...SPRINT, speed: SPRINT.speed * k });

// ---------------------------------------------------------------- sleep / float helpers (106-108)
/** ceiling height (world y, args.height, default 2.0 m) and the floater's root y with its back against it */
const ceilOf = (c: Ctx) => c.args?.height ?? 2.0;
/** body thickness above the spine line when lying face down (head is the thickest part; + margin for hats) */
const thickOf = (ci: CharInfo) => 0.86 * Math.max(0.08, ci.H - ci.headY) + 0.03;
const floatY = (c: Ctx) => ceilOf(c) - thickOf(c.ci) - c.ci.hipY;
/** limp limbs hanging under gravity for a body tipped forward by th (0 upright .. PI/2 face down), sway phase w */
const dangle = (ci: CharInfo, th: number, w: number, amp = 1): Spec => {
  const q = clamp(th / HALF), g: V3 = [0, -Math.cos(th), Math.sin(th)], h: V3 = [0, Math.sin(th), Math.cos(th)];
  const o: any = {};
  for (const [sg, sd, ph] of [[1, "L", 0], [-1, "R", 1.9]] as const) {
    const lo = sd === "L" ? "l" : "r";
    const S: V3 = [sg * ci.sx, ci.shY, 0];
    const sw = Math.sin(w + ph) * 0.07 * amp * q;
    // arms straight down (world), hands drift a touch toward the head, swaying fore/aft
    o["h" + lo] = add3(add3(add3(S, g, ci.arm * 0.9), h, 0.05 * q + sw), [sg * (0.05 + 0.04 * q), 0, 0]);
    o["e" + lo] = add3(add3(S, h, -0.45), [sg * 0.35, 0, 0]);
    // legs: hips flex toward the floor, knees bend the anatomical way (shin swings back toward the posterior)
    const al = (sd === "L" ? 0.85 : 0.68) * q + Math.sin(w + ph + 0.6) * 0.06 * amp * q, be = 0.06 + (sd === "L" ? 0.22 : 0.36) * q;
    const Hp: V3 = [sg * ci.hx, ci.hipY, 0];
    const d1: V3 = [0, -Math.cos(al), Math.sin(al)], d2: V3 = [0, -Math.cos(al - be), Math.sin(al - be)];
    const knee = add3(add3(Hp, d1, ci.th), [sg * 0.015, 0, 0]);
    o["f" + lo] = add3(add3(knee, d2, ci.sh * 0.98), [sg * 0.02, 0, 0]);
    o["k" + lo] = add3(knee, [sg * 0.08, Math.sin(al), Math.cos(al)], 0.6);
    o["footPitch" + sd] = lerp(0.55, 0.25, q);
  }
  o.curlL = LIMP; o.curlR = LIMP;
  return o;
};
/** the limp floater pose: body tipped th, root at y, sway phase w, breath br (0..1) */
const limp = (c: Ctx, th: number, w: number, y: number, br = 0): Layer => {
  const ci = c.ci, s = full(ci, c.P), q = clamp(th / HALF);
  return mk(s, { ...dangle(ci, th, w), tumble: [th + 0.025 * Math.sin(w) * q, 0, 0.03 * Math.sin(w + 1) * q], root: [0, y - 0.03 * br, 0, 0],
    spineRot: [0.07 * q + 0.03 * br, 0.03 * Math.sin(w + 2) * q, 0], headRot: [lerp(0.55, 0.26, q) + 0.04 * br, 0.14 * q, 0.05 * q], hipOff: [0, 0, 0],
    breathe: 0.8 * br });
};
/** float-asleep loop pose at loop phase ph */
const floatPose = (c: Ctx, ph: number) => limp(c, HALF, TAU * ph, floatY(c), 0.5 - 0.5 * Math.cos(TAU * ph));
/** hip height above the floor when sitting (butt just under the hip joints) */
const seatOf = (ci: CharInfo) => 0.13 * ci.hipY;

// ================================================================ clips
export const TOON: Clip[] = [
  // ---------------------------------------------------------------- 98 smear-frame fast exit
  // ready (rise, knee up) -> coil (deep sprinter crouch, arms swept back, trembling) -> 3 hard smear frames (squash 2.2-2.6
  // along travel: body pitched flat from the feet, root leaps 0.1H -> 0.75H -> 2.6H) -> gone (root ~5.5H away, sprinting)
  { id: 98, name: "smear-frame fast exit", cat: CAT, frames: (P) => Math.round(20 / P.speed) + 12, loop: false, blendIn: 4, blendOut: 6,
    keys: ["ready (rise, knee up)", "coil (deep crouch, arms back, tremble)", "smear 1 (stretch 2.2, feet at start)", "smear 2 (streak 2.6)", "smear 3 (tail leaving)", "gone (root ~5.5 H away)"],
    params: ["speed", "weight", "exag"], travel: true,
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), s = full(ci, P, 0);
      const A = Math.round(20 / P.speed), df = c.f - A;
      if (df < 0) {
        const u = c.f / A;
        const coil = (d: number): Spec => ({ sq: 0.84 - 0.03 * d, hipOff: [0, -(0.16 + 0.02 * d) * k * W, -0.05], hipRot: [0.12, 0, 0], spineRot: [(0.5 + 0.04 * d) * X, 0, 0], headRot: [-0.5 * X, 0, 0],
          hl: [ci.sx + 0.1, ci.shY + 0.04, -0.36], hr: [-ci.sx - 0.1, ci.shY + 0.07, -0.38], el: [ci.sx + 0.3, ci.shY + 0.4, -0.2], er: [-ci.sx - 0.3, ci.shY + 0.4, -0.2], curlL: FIST, curlR: FIST,
          fl: [ci.hx + 0.02, ci.ankle, 0.2 * k], fr: [-ci.hx - 0.02, ci.ankle + 0.02, -0.24 * k], footPitchR: 0.7, toeR: -0.5 });
        const l = seq(s, [
          { u: 0, d: {} },
          { u: 0.35, d: { sq: 1.05, hipOff: [0, 0.015, 0], spineRot: [-0.2 * X, 0, 0], headRot: [-0.12 * X, 0, 0], hl: [ci.sx + 0.16, ci.shY - 0.3, 0.2], hr: [-ci.sx - 0.16, ci.shY - 0.26, 0.24],
            curlL: OPEN, curlR: OPEN, fl: [ci.hx + 0.02, ci.ankle + 0.2 * k, 0.1 * k], kl: [ci.hx + 0.05, ci.hipY, 1], footPitchL: 0.5 }, e: easeOut },
          { u: 0.8, d: coil(0) },
          { u: 1, d: coil(1), e: lin },
        ], u);
        const tq = clamp((u - 0.72) / 0.28);
        l.hipOff = add3(l.hipOff!, [shake(c.t, 0.007 * tq, 1), shake(c.t, 0.004 * tq, 2), 0]);
        l.headRot = add3(l.headRot!, [0, shake(c.t, 0.03 * tq, 3), 0]);
        return fin(drift(c, l));
      }
      const H = ci.H, i = Math.floor(df);
      const SM = [{ z: 0.1, y: 0.15, sq: 2.2, tb: 1.28 }, { z: 0.75, y: 0.18, sq: 2.6, tb: 1.38 }, { z: 2.6, y: 0.2, sq: 2.1, tb: 1.44 }];
      if (i < 3) {
        const q = SM[i];
        return mk(s, { sq: q.sq, tumble: [q.tb, 0, 0], root: [0, q.y * H, q.z * H, 0], hipOff: [0, 0, 0], hipRot: [0, 0, 0], spineRot: [0.04, 0, 0], headRot: [-0.85, 0, 0],
          hl: [ci.sx + 0.03, ci.shY - ci.arm * 0.95, -0.12], hr: [-ci.sx - 0.03, ci.shY - ci.arm * 0.95, -0.12], curlL: OPEN, curlR: OPEN,
          fl: [ci.hx * 0.6, ci.ankle + 0.02, -0.06], fr: [-ci.hx * 0.6, ci.ankle + 0.04, -0.14], footPitchL: 0.9, footPitchR: 1.0 });
      }
      const tg = (df - 3) / 30, run = loco(ci, P, tg, sprintCfg(k), s);
      return { ...run, root: [0, 0, 5.5 * H + run.root![2], 0] };
    } },

  // ---------------------------------------------------------------- 99 wind-up run in place
  // rev (knee up, lean back, fists) -> wheel (feet spin in vertical circles, hovering, leaning back, cadence 2.4 -> 5.5 Hz)
  // -> launch (snap forward, stretch 1.32 along the lean) -> dash (sprint, root accelerates to 5 m/s * legK)
  { id: 99, name: "wind-up run in place", cat: CAT, frames: (P) => Math.round(64 / P.speed), loop: false, blendIn: 6, blendOut: 6,
    keys: ["rev (knee up, lean back)", "wheel (feet spin in place, hover)", "wheel max (blur)", "launch (snap forward, stretch)", "dash"],
    params: ["speed", "weight", "exag", "bounce"], travel: true,
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, k = legK(ci), s = full(ci, P, 0), t = c.t, T = c.dur;
      const t0 = 0.14 * T, tL = 0.72 * T, tD = 0.8 * T, r = 0.13 * k, zc = 0.05 * k;
      const rev: Spec = { sq: 1.05, hipOff: [0, 0.02, -0.02], spineRot: [-0.28 * X, 0, 0], headRot: [0.18 * X, 0, 0],
        fr: [-ci.hx - 0.015, ci.ankle + 0.3 * k, 0.12 * k], kr: [-ci.hx, ci.hipY, 1], footPitchR: 0.5,
        hl: [ci.sx + 0.1, ci.shY - 0.12, 0.22], hr: [-ci.sx - 0.1, ci.shY - 0.3, -0.12], curlL: FIST, curlR: FIST };
      let l = seq(s, [{ u: 0, d: {} }, { u: 0.7, d: rev, e: easeOut }, { u: 1, d: { ...rev, sq: 1.07, hipOff: [0, 0.03, -0.02] }, e: lin }], clamp(t / t0));
      // wheel: phase integrates a rising cadence
      const tw = Math.max(0, t - t0), Tw = tL - t0, f0 = 2.4 * P.speed, f1 = 5.5 * P.speed;
      const phi = f0 * tw + 0.5 * (f1 - f0) * tw * tw / Tw + 0.5;
      const foot = (sg: number, p: number): V3 => [sg * (ci.hx + 0.015), ci.ankle + 0.015 + r * (1 - Math.cos(TAU * p)), zc - r * Math.sin(TAU * p)];
      const pump = (p: number, sg: number): V3 => [sg * (ci.sx + 0.08), ci.shY - 0.28 + 0.1 * Math.sin(TAU * p), 0.12 + 0.16 * Math.cos(TAU * p)];
      const Lw = mk(s, { sq: 1.04, hipOff: [shake(t, 0.006, 4), 0.025 + 0.012 * Math.sin(TAU * 2 * phi), -0.03], hipRot: [-0.1, 0, 0],
        spineRot: [-0.32 * X, 0.08 * Math.sin(TAU * phi), 0], headRot: [0.24 * X, -0.05 * Math.sin(TAU * phi), shake(t, 0.03, 5)],
        root: [0, 0.025 * k * P.bounce, 0, 0], fl: foot(1, phi + 0.5), fr: foot(-1, phi), kl: [ci.hx, ci.hipY, 1], kr: [-ci.hx, ci.hipY, 1],
        footPitchL: 0.3 + 0.45 * Math.sin(TAU * (phi + 0.5)), footPitchR: 0.3 + 0.45 * Math.sin(TAU * phi),
        hl: pump(phi, 1), hr: pump(phi + 0.5, -1), curlL: FIST, curlR: FIST });
      const Ll = mk(s, { sq: 1.32, tumble: [0.42 * X, 0, 0], spineRot: [0.3 * X, 0, 0], headRot: [-0.45 * X, 0, 0], hipOff: [0, -0.02, 0], root: [0, 0.05 * k, 0, 0],
        fl: [ci.hx + 0.015, ci.ankle + 0.22 * k, 0.22 * k], kl: [ci.hx, ci.hipY, 1], fr: [-ci.hx - 0.015, ci.ankle + 0.06, -0.3 * k], footPitchR: 0.9, footPitchL: -0.2,
        hl: [ci.sx + 0.08, ci.shY - 0.15, -0.35], hr: [-ci.sx - 0.08, ci.shY - 0.1, 0.3], curlL: FIST, curlR: FIST });
      const Ld = { ...loco(ci, P, Math.max(0, t - tD), sprintCfg(k), s), squash: 1.08 };
      l = lerpL(l, Lw, smooth((t - t0) / 0.12));
      l = lerpL(l, Ll, smooth((t - tL) / 0.08));
      l = lerpL(l, Ld, smooth((t - tD) / 0.12));
      const v = SPRINT.speed * k * P.speed, ta = 0.18 / P.speed, tauL = Math.max(0, t - tL);
      const z = tauL < ta ? 0.5 * (v / ta) * tauL * tauL : 0.5 * v * ta + v * (tauL - ta);
      l.root = [0, l.root![1], z, 0];
      return fin(l);
    } },

  // ---------------------------------------------------------------- 100 squash flat and pop back
  // look up + cringe (hands shield) -> SPLAT to squash 0.25 in 2 frames (limbs splay) -> flat jiggle -> spring release:
  // overshoot stretch ~1.45 with a hop, squash on landing, decaying wobble -> dizzy head shake -> stance
  { id: 100, name: "squash flat and pop back", cat: CAT, frames: (P) => Math.round(54 / P.speed), loop: false, blendIn: 4, blendOut: 8,
    keys: ["look up / cringe", "impact (squash 0.25)", "flat jiggle", "pop (stretch overshoot, hop)", "land (squash)", "head shake", "settle"],
    params: ["speed", "weight", "bounce", "exag"],
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), s = full(ci, P), u = c.u, T = c.dur;
      const uF = 0.235, uP = 0.5, fc = faceClear(ci);
      const cringe: Spec = { hipOff: [0, -0.04 * W, -0.02], spineRot: [-0.1 * X, 0, 0], headRot: [-0.5 * X, 0.05, 0],
        hl: [ci.sx * 0.7, ci.H - 0.05, fc + 0.06], hr: [-ci.sx * 0.7, ci.H - 0.08, fc + 0.08], el: [ci.sx + 0.5, ci.shY, 0.1], er: [-ci.sx - 0.5, ci.shY, 0.1],
        curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 };
      const flat = (v: number): Spec => ({ hipOff: [0, -0.06 * k, 0], spineRot: [0.05, 0, 0], headRot: [0.1, 0.12 * v * X, 0.08 * v],
        hl: [ci.sx + 0.42, ci.shY - 0.18, 0.1], hr: [-ci.sx - 0.42, ci.shY - 0.18 + 0.02 * v, 0.1], el: [ci.sx + 0.4, ci.shY + 0.3, -0.2], er: [-ci.sx - 0.4, ci.shY + 0.3, -0.2],
        curlL: OPEN, curlR: [0.1 * v, 0.2 * v, 0.1, 0.05], spreadL: 1, spreadR: 1,
        fl: [ci.hx + 0.12 * k, ci.ankle, 0.05], fr: [-ci.hx - 0.12 * k, ci.ankle, 0.05], kl: [ci.hx + 0.6, ci.hipY * 0.6, 0.4], kr: [-ci.hx - 0.6, ci.hipY * 0.6, 0.4], footYawL: 0.5, footYawR: -0.5 });
      const l = seq(s, [
        { u: 0, d: {} },
        { u: 0.13, d: cringe, e: easeOut },
        { u: 0.2, d: { ...cringe, headRot: [-0.56 * X, 0.08, 0] }, e: lin },
        { u: uF, d: flat(0), e: easeIn },
        { u: uP, d: flat(1) },
        { u: 0.6, d: { hipOff: [0, 0.01, 0], spineRot: [-0.1 * X, 0, 0], headRot: [-0.22 * X, 0, 0], hl: [ci.sx + 0.18, ci.shY + ci.arm * 0.85, 0.08], hr: [-ci.sx - 0.18, ci.shY + ci.arm * 0.85, 0.08],
          curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1, fl: [ci.hx, ci.ankle, 0], fr: [-ci.hx, ci.ankle, 0], footPitchL: 0.5, footPitchR: 0.5 }, e: easeOut },
        { u: 0.72, d: { hipOff: [0, -0.07 * k * W, 0], spineRot: [0.15, 0, 0], headRot: [0.15, 0, 0], hl: [ci.sx + 0.25, ci.shY - 0.35, 0.12], hr: [-ci.sx - 0.25, ci.shY - 0.35, 0.12], curlL: RELAX, curlR: RELAX } },
        { u: 0.84, d: { headRot: [0.05, 0, 0], hipOff: [0, -0.02, 0] } },
        { u: 1, d: {} },
      ], u);
      let sq: number;
      if (u < uP) sq = tr(u, [[0, 1], [0.13, 0.95, easeOut], [0.2, 0.97], [uF, 0.25, easeIn]]) + (u > uF ? 0.05 * Math.exp(-(u - uF) * T * 7) * Math.sin((u - uF) * T * 38) : 0);
      else sq = spring((u - uP) * T, 0.25, 1, 22 * P.speed, 0.16 * Math.sqrt(W) / Math.max(0.3, P.bounce));
      l.squash = sq;
      const tau = (u - uP) * T, Th = 0.3 / P.speed;
      const hop = tau > 0 && tau < Th ? 0.14 * k * P.bounce * Math.sin(Math.PI * tau / Th) : 0;
      l.root = [0, hop, 0, 0];
      // cringe tremble, then a dizzy head shake after landing
      const tq = clamp((u - 0.1) / 0.05) * (1 - clamp((u - 0.2) / 0.03));
      l.hipOff = add3(l.hipOff!, [shake(c.t, 0.006 * tq, 7), 0, 0]);
      const hs = clamp((u - 0.74) / 0.04) * (1 - smooth((u - 0.8) / 0.18));
      l.headRot = add3(l.headRot!, [0, 0.32 * X * hs * Math.sin((u - 0.74) * T * TAU * 3.2), 0.08 * hs * Math.sin((u - 0.74) * T * TAU * 1.6)]);
      return fin(drift(c, l));
    } },

  // ---------------------------------------------------------------- 101 hang in the air before falling
  // run off the edge (edge at z = run speed * 16 / speed frames) -> keep running in the air (scrambling, slowing) -> freeze
  // mid-stride -> look down -> look out at the viewer, gulp -> tiny rise -> DROP (root y falls args.drop m, default 3, stretched)
  { id: 101, name: "hang in the air before falling", cat: CAT, loop: false, blendIn: 6, blendOut: 4, travel: true,
    frames: (P, a) => Math.round(70 / P.speed) + Math.ceil(Math.sqrt(2 * (a?.drop ?? 3) / (9.8 * 1.6)) * 30) + 4,
    keys: ["run", "over the edge (air-run, scrambling)", "freeze mid-stride", "look down", "look at viewer + gulp", "tiny rise", "drop (stretched, arms up)"],
    params: ["speed", "exag", "swing"],
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, k = legK(ci), s = full(ci, P), S = P.speed, f = c.f, t = c.t;
      const R = 16 / S, A = R + 14 / S, F = A + 5 / S, L1 = F + 13 / S, L2 = L1 + 17 / S, D0 = L2 + 5 / S;
      const drop = c.args?.drop ?? 3, g = 9.8 * 1.6;
      const runCfg: LocoCfg = { speed: 3.3 * k, cadence: 3.0, stance: 0.36, lift: 0.16, bob: 0.05, sway: 0.01, lean: 0.22, twist: 0.12, armSwing: 0.2, armBend: 0.9, kneeUp: 0.7, toe: 0.8 };
      const v = 3.3 * k * S, tR = R / 30, tA = A / 30, Ta = tA - tR;
      const te = (tt: number) => (tt < tR ? tt : tR + 1.6 * (tt - tR));
      const zAt = (tt: number) => { const a = clamp(tt - tR, 0, Ta); return v * Math.min(tt, tR) + v * a - (v * a * a) / (2 * Ta); };
      const runL = (tt: number) => loco(ci, P, te(tt), runCfg, s);
      let l: Layer;
      if (f < A) {
        l = runL(t);
        const air = smooth((f - R) / 4);
        l.hipOff = [l.hipOff![0], lerp(l.hipOff![1], -0.03, air), 0];
        l.headRot = add3(l.headRot!, [0, 0, shake(t, 0.04 * air, 2)]);
      } else {
        const frozen = runL(tA);
        const uu = (f - A) / (D0 - A), q = (x: number) => (x - A) / (D0 - A);
        const look: Spec = { headRot: [0.62 * X, 0.05, 0], spineRot: [0.12, 0, 0], sq: 0.98, hl: [ci.sx + 0.26, ci.shY - 0.3, 0.12], hr: [-ci.sx - 0.26, ci.shY - 0.28, 0.12], curlL: OPEN, curlR: OPEN, spreadL: 0.6, spreadR: 0.6 };
        const out: Spec = { ...look, headRot: [-0.02, 0.75 * X, 0.08], spineRot: [0.02, 0.12, 0], sq: 0.97, hl: [ci.sx + 0.22, ci.shY - 0.24, 0.16], hr: [-ci.sx - 0.2, ci.shY - 0.26, 0.14] };
        l = seq(frozen, [
          { u: 0, d: { sq: 1 } },
          { u: q(F), d: { sq: 0.95, hipOff: [0, -0.01, 0], hl: [ci.sx + 0.3, ci.shY - 0.22, 0.18], hr: [-ci.sx - 0.3, ci.shY - 0.2, 0.18], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 }, e: easeOut },
          { u: q(F + 4 / S), d: { sq: 1, hl: [ci.sx + 0.3, ci.shY - 0.25, 0.16], hr: [-ci.sx - 0.3, ci.shY - 0.23, 0.16], curlL: OPEN, curlR: OPEN, spreadL: 0.8, spreadR: 0.8 } },
          { u: q(L1), d: look, e: backOut },
          { u: q(L1 + 3 / S), d: look, e: lin },
          { u: q(L1 + 9 / S), d: out, e: backOut },
          { u: q(L2), d: { ...out, headRot: [0.02, 0.72 * X, 0.1] }, e: lin },
          { u: q(L2 + 2 / S), d: { ...out, sq: 0.92, headRot: [0.16, 0.7 * X, 0.1] }, e: easeIn },
          { u: 1, d: { ...out, sq: 1.05, headRot: [-0.05, 0.6 * X, 0.05], hl: [ci.sx + 0.28, ci.shY - 0.08, 0.16], hr: [-ci.sx - 0.28, ci.shY - 0.06, 0.16] }, e: easeOut },
        ], uu);
        l = drift(c, l, 1.4);
        // hang tremble while looking around
        const tq = clamp((f - L1) / 4) * 0.8;
        l.handL = add3(l.handL!, [0, shake(t, 0.008 * tq, 3), 0]); l.handR = add3(l.handR!, [0, shake(t, 0.008 * tq, 4), 0]);
        l.root = [0, 0.04 * k * smooth((f - L2 - 2 / S) / (3 / S)), 0, 0];
        if (f >= D0) {
          const tau = (f - D0) / 30;
          const fall = mk(s, { sq: 1 + 0.35 * smooth(tau / 0.12), headRot: [-0.35 * X, 0.25 * X, 0], spineRot: [-0.06, 0, 0],
            hl: [ci.sx + 0.16, ci.shY + ci.arm * 0.8, 0.05 + 0.05 * Math.sin(tau * 20) * P.swing], hr: [-ci.sx - 0.16, ci.shY + ci.arm * 0.8, 0.05 - 0.05 * Math.sin(tau * 20 + 1) * P.swing],
            curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1, fl: [ci.hx * 0.5, ci.ankle, 0.02], fr: [-ci.hx * 0.5, ci.ankle + 0.03, -0.02], footPitchL: 0.8, footPitchR: 0.7 });
          l = lerpL(l, fall, smooth(tau * 30 / 3));
          l.root = [0, Math.max(-drop, 0.04 * k - 0.5 * g * tau * tau), 0, 0];
        }
      }
      l.root = [0, l.root?.[1] ?? 0, zAt(t), 0];
      return fin(l);
    } },

  // ---------------------------------------------------------------- 102 stretch-reach
  // eye the target, draw the arm back -> REACH: whole body leans on the support foot (tumble about the feet), stretches 1.34-1.4
  // along the lean, root slides forward 0.32 legK, arm locked straight, other arm + leg counterbalance -> strain (rubbery
  // pulses, fingers wiggle) -> grab -> rubber-band snap back (squash 0.86, root back) -> overshoot -> hold the prize at the chest
  { id: 102, name: "stretch-reach", cat: CAT, frames: (P) => Math.round(60 / P.speed), loop: false, blendIn: 6, blendOut: 8,
    keys: ["eye it / arm back", "reach (lean, stretch 1.34, root slide)", "strain (pulses)", "grab", "snap back (squash)", "overshoot", "hold prize"],
    params: ["speed", "weight", "exag"], travel: true,
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), s = full(ci, P, 0), u = c.u, t = c.t;
      const tilt = 0.7 * X, sp = 0.3, phi = tilt + sp, beta = 0.15;
      const SR: V3 = [-ci.sx, ci.shY, 0];
      const reachR = add3(SR, [ci.sx * 0.55, Math.sin(phi + beta) * ci.arm * 1.02, Math.cos(phi + beta) * ci.arm * 1.02]);
      const reach = (more: number): Spec => ({ tumble: [tilt + 0.04 * more, 0, 0], sq: 1.34 + 0.05 * more, root: [0, 0, (0.32 + 0.04 * more) * k * X, 0],
        spineRot: [sp, -0.15, 0], hipRot: [0.05, 0, 0], headRot: [-phi * 0.75, -0.1, 0],
        hr: reachR, er: [-ci.sx - 0.3, ci.shY - 0.4, 0], hl: [ci.sx + 0.14, ci.shY - 0.02, -ci.arm * 0.72], el: [ci.sx + 0.4, ci.shY - 0.2, -0.2],
        curlR: OPEN, spreadR: 1, curlL: RELAX,
        fl: [ci.hx, ci.ankle, 0], footPitchL: -tilt * 0.85, kl: [ci.hx, ci.hipY * 0.6, 1],
        fr: [-ci.hx, ci.ankle + 0.3 * k, -0.42 * k], footPitchR: 0.9, kr: [-ci.hx, ci.hipY * 0.3, 1] });
      const hold: Spec = { hr: [-ci.sx * 0.3, ci.shY - 0.2, front(ci) + 0.04], hl: [ci.sx * 0.35, ci.shY - 0.24, front(ci) + 0.03], curlR: [0.7, 0.75, 0.8, 0.85], curlL: [0.3, 0.4, 0.45, 0.5] };
      const l = seq(s, [
        { u: 0, d: {} },
        { u: 0.16, d: { sq: 0.95, spineRot: [-0.18 * X, 0.15, 0], hipOff: [0, -0.03 * W, -0.04], headRot: [-0.12, 0, 0], hr: [-ci.sx - 0.12, ci.shY - 0.28, -0.22], hl: [ci.sx + 0.15, ci.shY - 0.4, 0.15],
          curlR: RELAX, fl: [ci.hx, ci.ankle, 0.04], fr: [-ci.hx, ci.ankle, -0.04] }, e: easeOut },
        { u: 0.34, d: reach(0), e: backOut },
        { u: 0.62, d: reach(1), e: lin },
        { u: 0.68, d: { ...reach(0.6), curlR: FIST }, e: easeOut },
        { u: 0.8, d: { ...hold, tumble: [-0.12 * X, 0, 0], sq: 0.86, root: [0, 0, 0, 0], spineRot: [-0.1, 0, 0], headRot: [0.2, 0, 0], hipOff: [0, -0.04 * W, 0] }, e: easeIn },
        { u: 0.9, d: { ...hold, tumble: [0.04 * X, 0, 0], sq: 1.04, spineRot: [0.04, 0, 0], headRot: [0.3, 0, 0] }, e: easeOut },
        { u: 1, d: { ...hold, headRot: [0.28, 0.05, 0], spineRot: [0.05, 0, 0] } },
      ], u);
      // strain: rubbery length pulses, wiggling fingers, trembling support foot
      const st = clamp((u - 0.36) / 0.04) * (1 - clamp((u - 0.64) / 0.04));
      l.squash = l.squash! + 0.035 * st * Math.sin(t * TAU * 3.2);
      l.handR = add3(l.handR!, [shake(t, 0.01 * st, 1), shake(t, 0.01 * st, 2), 0]);
      const wig = (i: number) => 0.12 + 0.12 * Math.sin(t * TAU * 4 + i * 1.3);
      if (st > 0.01) l.curlR = l.curlR!.map((x, i) => lerp(x, wig(i), st)) as C4;
      l.footPitchL = l.footPitchL! + shake(t, 0.05 * st, 5);
      return fin(drift(c, l));
    } },

  // ---------------------------------------------------------------- 103 accordion crunch
  // brace (look up, hands up) -> 4 crunch steps (squash 0.8 / 0.64 / 0.51 / 0.41, each a 2-frame snap + rebound, body
  // zig-zags left/right like folds) -> two bellows "wheeze" pulses -> extra squeeze -> spring out (stretch ~1.5, hop) -> settle
  { id: 103, name: "accordion crunch", cat: CAT, frames: (P) => Math.round(66 / P.speed), loop: false, blendIn: 4, blendOut: 8,
    keys: ["brace (look up, hands up)", "crunch 1", "crunch 2", "crunch 3", "crunch 4 (folded)", "wheeze pulses", "squeeze", "spring out (stretch, hop)", "settle"],
    params: ["speed", "weight", "bounce", "exag"],
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), s = full(ci, P), u = c.u, T = c.dur;
      const ST = [0.1, 0.175, 0.25, 0.325], LV = [0.8, 0.64, 0.51, 0.41], uS = 0.68;
      // squash track: snap steps with rebounds, wheeze, squeeze, spring
      let sq = tr(u, [[0, 1], [0.07, 1.05, easeOut], [0.1, 1.04]]), zz = 0;
      for (let i = 0; i < 4; i++) {
        if (u < ST[i]) break;
        const prev = i ? LV[i - 1] : 1.04, a = (u - ST[i]) * T, sn = easeIn(clamp(a / 0.06));
        sq = lerp(prev, LV[i], sn) - (a > 0.06 ? 0.045 * Math.exp(-(a - 0.06) * 13) * Math.cos((a - 0.06) * 30) : 0);
        zz = lerp(i ? (i % 2 ? 1 : -1) * -1 : 0, i % 2 ? -1 : 1, sn);
      }
      if (u >= 0.4 && u < 0.62) { const w = (u - 0.4) / 0.22; sq = 0.41 + 0.075 * (0.5 - 0.5 * Math.cos(TAU * 2 * w)); zz = -1 + 2 * (0.5 - 0.5 * Math.cos(TAU * w)); }
      if (u >= 0.62 && u < uS) { sq = lerp(0.41, 0.34, easeIO((u - 0.62) / (uS - 0.62))); zz = lerp(-1, -0.4, (u - 0.62) / (uS - 0.62)); }
      const tau = (u - uS) * T;
      if (u >= uS) { sq = spring(tau, 0.34, 1, 20 * P.speed, 0.17 * Math.sqrt(W) / Math.max(0.3, P.bounce)); zz = -0.4 * Math.exp(-tau * 6) * Math.cos(tau * 18); }
      const fold = (d: number): Spec => ({ hipOff: [0, -0.035 * d * k * W, 0], spineRot: [0.06 * d, 0, 0], headRot: [-0.3 * X * (1 - d * 0.6), 0, 0],
        hl: [ci.sx + 0.1 - 0.02 * d, ci.shY + lerp(ci.arm * 0.8, -ci.arm * 0.72, d), lerp(0.02, 0.2, d)], hr: [-ci.sx - 0.1 + 0.02 * d, ci.shY + lerp(ci.arm * 0.8, -ci.arm * 0.72, d), lerp(0.02, 0.2, d)],
        el: [ci.sx + 0.6, ci.shY + lerp(0.2, -0.3, d), lerp(-0.2, 0.1, d)], er: [-ci.sx - 0.6, ci.shY + lerp(0.2, -0.3, d), lerp(-0.2, 0.1, d)], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1,
        fl: [ci.hx + 0.05 * d * k, ci.ankle, 0], fr: [-ci.hx - 0.05 * d * k, ci.ankle, 0], kl: [ci.hx + 0.4 * d, ci.hipY * 0.6, 0.9], kr: [-ci.hx - 0.4 * d, ci.hipY * 0.6, 0.9] });
      const l = seq(s, [
        { u: 0, d: {} },
        { u: 0.08, d: fold(0), e: easeOut },
        { u: 0.1, d: fold(0.05) },
        { u: 0.36, d: fold(1), e: lin },
        { u: 0.62, d: { ...fold(1), headRot: [0.1, 0, 0] } },
        { u: uS, d: { ...fold(1.15), headRot: [0.15, 0, 0] }, e: easeIn },
        { u: uS + 0.08, d: { hipOff: [0, 0.01, 0], spineRot: [-0.12 * X, 0, 0], headRot: [-0.25 * X, 0, 0], hl: [ci.sx + 0.22, ci.shY + ci.arm * 0.85, 0.05], hr: [-ci.sx - 0.22, ci.shY + ci.arm * 0.85, 0.05],
          curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1, footPitchL: 0.45, footPitchR: 0.45 }, e: easeOut },
        { u: uS + 0.2, d: { hipOff: [0, -0.05 * k * W, 0], spineRot: [0.1, 0, 0], headRot: [0.08, 0, 0], hl: [ci.sx + 0.2, ci.shY - 0.4, 0.1], hr: [-ci.sx - 0.2, ci.shY - 0.4, 0.1], curlL: RELAX, curlR: RELAX } },
        { u: 1, d: {} },
      ], u);
      // fold zig-zag
      l.spineRot = add3(l.spineRot!, [0, 0, 0.13 * X * zz]); l.hipOff = add3(l.hipOff!, [0.025 * zz, 0, 0]); l.headRot = add3(l.headRot!, [0, 0, -0.16 * X * zz]);
      l.squash = sq;
      const Th = 0.32 / P.speed;
      l.root = [0, tau > 0 && tau < Th ? 0.18 * k * P.bounce * Math.sin(Math.PI * tau / Th) : 0, 0, 0];
      return fin(drift(c, l));
    } },

  // ---------------------------------------------------------------- 104 dizzy spin (loop)
  // head circles twice per cycle, body circles once; root wanders a small figure-8 (back to start each cycle) with
  // unsteady planted steps (wide / crossing), arms out flailing for balance, knees soft
  { id: 104, name: "dizzy spin", cat: CAT, frames: (P) => Math.round(60 / P.speed), loop: true, blendIn: 10, blendOut: 10,
    keys: ["lurch left (L step)", "wobble (R step, crossing)", "lurch right (L step)", "wobble (R step, wide)"],
    params: ["speed", "weight", "exag", "swing"], travel: true,
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), s = full(ci, P);
      const n = Math.max(1, Math.round(60 / P.speed)), ph = ((c.f / n) % 1 + 1) % 1, w = TAU * ph;
      const rootAt = (p: number): [number, number, number] => [0.1 * k * Math.sin(TAU * p), 0.05 * k * Math.sin(2 * TAU * p), 0.25 * X * Math.sin(TAU * p + 0.7)];
      // steps: [foot 0=L 1=R, start, end, lateral extra (legK m), forward (legK m)]
      const STEPS: [0 | 1, number, number, number, number][] = [[0, 0.0, 0.14, 0.07, 0.04], [1, 0.25, 0.39, -0.05, -0.05], [0, 0.5, 0.64, -0.04, -0.03], [1, 0.75, 0.89, 0.08, 0.05]];
      const plant = (st: (typeof STEPS)[number]) => {
        const r = rootAt(st[2] + 0.18), sg = st[0] === 0 ? 1 : -1;
        const [x, z] = rotY(sg * (ci.hx + 0.03 + st[3] * k), st[4] * k, r[2]);
        return { x: r[0] + x, z: r[1] + z, yaw: r[2] };
      };
      const r0 = rootAt(ph), lo: any = {};
      for (const fo of [0, 1] as const) {
        const mine = STEPS.filter((x) => x[0] === fo);
        let best = 0, age = 9;
        mine.forEach((st, i) => { const a = ((ph - st[1]) % 1 + 1) % 1; if (a < age) { age = a; best = i; } });
        const st = mine[best], prev = mine[(best + mine.length - 1) % mine.length], dur = st[2] - st[1];
        const B = plant(st), Ap = plant(prev);
        let p = B, lift = 0;
        if (age < dur) { const e = easeIO(age / dur); p = { x: lerp(Ap.x, B.x, e), z: lerp(Ap.z, B.z, e), yaw: lerp(Ap.yaw, B.yaw, e) }; lift = Math.sin(Math.PI * age / dur); }
        const [lx, lz] = rotY(p.x - r0[0], p.z - r0[1], -r0[2]);
        lo[fo ? "footR" : "footL"] = [lx, ci.ankle + lift * 0.07 * k, lz];
        lo[fo ? "footYawR" : "footYawL"] = p.yaw - r0[2];
        lo[fo ? "footPitchR" : "footPitchL"] = lift * 0.25;
      }
      const fl = (a: number, sg: number): V3 => [sg * (ci.sx + 0.3), ci.shY - 0.26 + 0.1 * Math.sin(2 * w + a) * P.swing, 0.08 + 0.1 * Math.cos(2 * w + a) * P.swing];
      const l = mk(s, { hipOff: [0.03 * Math.cos(2 * TAU * (ph - 0.32)), -0.05 * k * W + 0.012 * Math.sin(4 * w), 0], hipRot: [-0.04 * Math.cos(w), 0.08 * Math.sin(w), -0.05 * Math.sin(w)],
        spineRot: [0.12 * X * Math.cos(w), 0.05 * Math.sin(w + 1), 0.14 * X * Math.sin(w)],
        headRot: [0.12 + 0.2 * X * Math.cos(2 * w + 0.5), 0.1 * Math.sin(w), 0.25 * X * Math.sin(2 * w + 0.5)],
        hl: fl(0, 1), hr: fl(2.1, -1), el: [ci.sx + 0.5, ci.shY, -0.3], er: [-ci.sx - 0.5, ci.shY, -0.3], curlL: [0.1, 0.15, 0.2, 0.25], curlR: [0.1, 0.15, 0.2, 0.25], spreadL: 0.6, spreadR: 0.6,
        kl: [ci.hx + 0.2, ci.hipY * 0.6, 0.9], kr: [-ci.hx - 0.2, ci.hipY * 0.6, 0.9], root: [r0[0], 0, r0[1], r0[2]] });
      return fin({ ...l, ...lo });
    } },

  // ---------------------------------------------------------------- 105 motion-line puff exit
  // wind-up twist (crouch, counter-turn) -> spin up (5 turns, accelerating, arms out, one knee up, rising onto a hover)
  // -> zip: root moves args.dist (default 6) m along the starting facing in 6 frames, stretched 1.7, tipped forward -> gone
  { id: 105, name: "motion-line puff exit", cat: CAT, frames: (P) => Math.round(26 / P.speed) + 14, loop: false, blendIn: 4, blendOut: 4,
    keys: ["wind-up twist (crouch)", "spin up (arms out, knee up)", "spin max (hover)", "zip (6 m in 6 frames, stretch 1.7)", "gone"],
    params: ["speed", "weight", "exag"], travel: true,
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), S = P.speed, f = c.f, s = full(ci, P);
      const A = 8 / S, Sp = A + 18 / S, dist = c.args?.dist ?? 6, N = 5, Z = 6;
      const wind: Spec = { sq: 0.9, hipOff: [0, -0.07 * k * W, 0], hipRot: [0, -0.3 * X, 0], spineRot: [0.15, -0.6 * X, 0], headRot: [0.05, 0.3 * X, 0],
        hl: [-ci.sx * 0.1, ci.shY - 0.2, front(ci)], hr: [-ci.sx - 0.28, ci.shY - 0.32, -0.1], curlL: FIST, curlR: FIST };
      const spinP = (q: number): Spec => ({ sq: 1.08 + 0.14 * q, hipOff: [0, 0.01, 0], spineRot: [-0.1, 0, 0], headRot: [-0.18, 0, 0],
        hl: [ci.sx + ci.arm * 0.9, ci.shY + 0.06, 0.02], hr: [-ci.sx - ci.arm * 0.9, ci.shY + 0.06, 0.02], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1,
        fl: [ci.hx + 0.04, ci.ankle + 0.26 * k, 0.08 * k], kl: [ci.hx + 0.5, ci.hipY, 0.6], footPitchL: 0.6, fr: [-ci.hx * 0.3, ci.ankle + 0.03, 0], footPitchR: 0.7, toeR: -0.5 });
      const Th = TAU * N + 0.35 * X, rate = (2 * Th) / (Sp - A);
      let yaw: number, l: Layer, y = 0, z = 0;
      if (f < A) {
        l = seq(s, [{ u: 0, d: {} }, { u: 1, d: wind, e: easeOut }], f / A);
        yaw = -0.35 * X * smooth(f / A);
        l = drift(c, l);
      } else if (f < Sp) {
        const q = (f - A) / (Sp - A);
        l = lerpL(mk(s, wind), mk(s, spinP(q)), smooth(q / 0.25));
        yaw = -0.35 * X + Th * q * q;
        y = 0.12 * k * smooth(q);
      } else if (f < Sp + Z) {
        const q = (f - Sp) / Z;
        l = mk(s, { ...spinP(1), sq: 1.22 + 0.5 * smooth(q / 0.3), tumble: [0.5 * smooth(q / 0.3), 0, 0], hl: [ci.sx + 0.1, ci.shY - 0.1, -0.3], hr: [-ci.sx - 0.1, ci.shY - 0.1, -0.3] });
        yaw = TAU * N + rate * (f - Sp);
        y = 0.12 * k; z = dist * Math.pow(q, 1.5);
      } else {
        const tg = (f - Sp - Z) / 30, run = loco(ci, P, tg, sprintCfg(k), s);
        l = run; yaw = TAU * Math.ceil((TAU * N + rate * Z) / TAU);
        z = dist + run.root![2];
      }
      l.root = [0, y, z, yaw];
      return fin(l);
    } },

  // ---------------------------------------------------------------- 106 float asleep (loop; film extra, not in the 105)
  // face-down under the ceiling (args.height, default 2.0 m; back of the head/hat touching it), breathing bob, arms hanging
  // straight down, legs drooping with soft knees, everything swaying slowly
  { id: 106, name: "float asleep", cat: "H+. Sleep float (film)", frames: (P) => Math.round(144 / P.speed), loop: true, blendIn: 12, blendOut: 12,
    keys: ["exhale (touching ceiling)", "inhale (sinks 3 cm, chest swells)", "limbs sway back", "limbs sway forward"],
    params: ["speed"], travel: false,
    eval: (c) => {
      const n = Math.max(1, Math.round(144 / c.P.speed)), ph = ((c.f / n) % 1 + 1) % 1;
      return fin(floatPose(c, ph));
    } },

  // ---------------------------------------------------------------- 107 wake and drop (film extra)
  // from float asleep: twitch -> JOLT awake (starfish spread, arch, head up) -> hang a beat (tremble, look down, gulp)
  // -> fall straight down (gravity 1.3 g), rotating upright butt-first, stretching to 1.22, arms flailing up -> land sitting
  // on args.floor (default 0) with squash 0.55 -> bounce -> sit dazed (head circling)
  { id: 107, name: "wake and drop", cat: "H+. Sleep float (film)", loop: false, blendIn: 6, blendOut: 10, travel: false,
    frames: (P, a) => Math.round(22 / P.speed) + Math.ceil(Math.sqrt(2 * Math.max(0.05, (a?.height ?? 2) - 0.82 - (a?.floor ?? 0)) / (9.8 * 1.3)) * 30) + 50,
    keys: ["asleep (106 pose)", "twitch", "jolt (starfish)", "hang (look down, gulp)", "fall (turn upright, stretch)", "land sitting (squash)", "bounce", "sit dazed"],
    params: ["speed", "weight", "bounce", "exag", "swing"],
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), S = P.speed, f = c.f, t = c.t, s = full(ci, P);
      const floor = c.args?.floor ?? 0, y0 = floatY(c), g = 9.8 * 1.3, seat = seatOf(ci);
      const J0 = 4 / S, J1 = J0 + 4 / S, D0 = J1 + 14 / S;
      const ys = y0 + 0.02, Tf = Math.sqrt(2 * Math.max(0.05, ys - floor) / g), FL = D0 + Tf * 30;
      const asleep = floatPose(c, 0);
      const star = (look: number, sq = 1.06): Spec => ({ tumble: [HALF, 0, 0], root: [0, ys, 0, 0], sq, hipOff: [0, 0, 0], spineRot: [-0.22 * X, 0, 0], headRot: [-0.45 * X + look, 0, 0],
        hl: [ci.sx + ci.arm * 0.78, ci.shY + 0.2, 0.3], hr: [-ci.sx - ci.arm * 0.78, ci.shY + 0.2, 0.3], el: [ci.sx + 0.4, ci.shY + 0.2, -0.4], er: [-ci.sx - 0.4, ci.shY + 0.2, -0.4],
        fl: [ci.hx + 0.2 * k, ci.ankle + 0.05, -0.03], fr: [-ci.hx - 0.2 * k, ci.ankle + 0.05, -0.03], kl: [ci.hx + 0.3, ci.hipY * 0.6, 0.8], kr: [-ci.hx - 0.3, ci.hipY * 0.6, 0.8],
        footPitchL: 0.2, footPitchR: 0.2, curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 });
      // sitting pose on the floor (character space with root at the floor)
      const sit = (d: number): Spec => ({ tumble: [0, 0, 0], hipOff: [0, -(ci.hipY - seat), -0.04], hipRot: [-0.05, 0, 0], spineRot: [0.12 + 0.12 * d, 0, 0], headRot: [0.1 + 0.15 * d, 0, 0.08 * d],
        hl: [ci.sx + 0.22, ci.shY - ci.arm * 0.88, 0.04], hr: [-ci.sx - 0.22, ci.shY - ci.arm * 0.88, 0.04], el: [ci.sx + 0.5, ci.shY, -0.3], er: [-ci.sx - 0.5, ci.shY, -0.3],
        fl: [ci.hx + 0.08 * k, ci.ankle + 0.01, ci.leg * 0.86 - 0.04], fr: [-ci.hx - 0.1 * k, ci.ankle + 0.01, ci.leg * 0.84 - 0.04], kl: [ci.hx + 0.1, ci.hipY, 0.4], kr: [-ci.hx - 0.1, ci.hipY, 0.4],
        footPitchL: -1.0, footPitchR: -0.9, footYawL: 0.3, footYawR: -0.3, curlL: LIMP, curlR: LIMP, spreadL: 0, spreadR: 0 });
      let l: Layer;
      if (f < J0) {
        l = lerpL(asleep, mk(asleep, { sq: 0.96, headRot: [0.1, 0, 0], spineRot: [0.05, 0, 0] }), smooth(f / J0));
      } else if (f < D0) {
        const twitch = mk(asleep, { sq: 0.96, headRot: [0.1, 0, 0], spineRot: [0.05, 0, 0] });
        const a = (f - J0) / (D0 - J0), q = (x: number) => (x - J0) / (D0 - J0);
        l = a < q(J1) ? lerpL(twitch, mk(s, star(0, 1.1)), backOut(a / q(J1), 2.2))
          : seq(s, [{ u: q(J1), d: star(0, 1.1) }, { u: q(J1 + 3 / S), d: star(0) }, { u: q(J1 + 8 / S), d: star(0.5 * X), e: backOut },
            { u: q(D0 - 3 / S), d: star(0.5 * X, 0.95), e: easeIn }, { u: 1, d: star(0.4 * X, 1.03) }], a);
        const tq = clamp((f - J1) / 3);
        l.hipOff = add3(l.hipOff!, [shake(t, 0.008 * tq, 1), 0, shake(t, 0.006 * tq, 2)]);
        l.handL = add3(l.handL!, [0, shake(t, 0.015 * tq, 3), 0]); l.handR = add3(l.handR!, [0, shake(t, 0.015 * tq, 4), 0]);
      } else if (f < FL) {
        const tau = (f - D0) / 30, q = tau / Tf;
        const th = HALF * (1 - smooth(q / 0.8));
        const flail = Math.sin(tau * 22) * 0.08 * P.swing;
        const air: Spec = { ...sit(0), hipOff: [0, -(ci.hipY - seat) * 0.6, -0.04], headRot: [-0.3 * X, 0, 0], spineRot: [-0.1, 0, 0],
          hl: [ci.sx + 0.2, ci.shY + ci.arm * 0.72, 0.06 + flail], hr: [-ci.sx - 0.2, ci.shY + ci.arm * 0.72, 0.06 - flail], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1,
          fl: [ci.hx + 0.06, ci.ankle + 0.12 * k, ci.leg * 0.8], fr: [-ci.hx - 0.06, ci.ankle + 0.18 * k, ci.leg * 0.76], footPitchL: -0.8, footPitchR: -0.6 };
        l = lerpL(mk(s, star(0.4 * X, 1.03)), mk(s, air), smooth(q / 0.7));
        l.tumble = [th, 0, 0];
        l.squash = 1.03 + 0.19 * smooth(q / 0.85);
        l.root = [0, ys - 0.5 * g * tau * tau, 0, 0];
      } else {
        const tau = (f - FL) / 30, Th = 0.3 / S;
        const hop = tau > 0.06 && tau < 0.06 + Th ? 0.1 * k * P.bounce * Math.sin(Math.PI * (tau - 0.06) / Th) : 0;
        l = seq(s, [{ u: 0, d: { ...sit(0), headRot: [0.35, 0, 0], spineRot: [0.3, 0, 0], hl: [ci.sx + 0.32, ci.shY - ci.arm * 0.82, 0.08], hr: [-ci.sx - 0.32, ci.shY - ci.arm * 0.82, 0.08], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 } },
          { u: 0.2, d: { ...sit(0), headRot: [-0.15, 0, 0], spineRot: [-0.05, 0, 0] }, e: easeOut }, { u: 0.45, d: sit(0.5) }, { u: 1, d: sit(1) }], clamp(tau / 1.2));
        l.squash = spring(tau, 0.55, 1, 17 * S, 0.22 * Math.sqrt(W) / Math.max(0.3, P.bounce));
        l.root = [0, floor + hop, 0, 0];
        // dazed: head and chest circle, growing in after the bounce
        const dz = smooth((tau - 0.35) / 0.4), wv = TAU * 1.1 * tau;
        l.headRot = add3(l.headRot!, [0.12 * X * dz * Math.cos(wv), 0.06 * dz * Math.sin(wv * 0.5), 0.17 * X * dz * Math.sin(wv)]);
        l.spineRot = add3(l.spineRot!, [0.04 * dz * Math.cos(wv - 0.8), 0, 0.06 * dz * Math.sin(wv - 0.8)]);
        l = drift(c, l, 0.6);
      }
      return fin(l);
    } },

  // ---------------------------------------------------------------- 108 fall asleep standing then float up (film extra)
  // inhale -> big yawn stretch (arms up, arch, on toes, shiver) -> arms flop -> drowsy sway, head droops, catches itself,
  // droops deeper, knees soften -> lifts off (toes last), rising ~0.5 m/s while tipping to face-down and going limp ->
  // soft bump on the ceiling; ends exactly on the 106 pose (phase 0) at args.height
  { id: 108, name: "fall asleep standing then float up", cat: "H+. Sleep float (film)", loop: false, blendIn: 8, blendOut: 12, travel: false,
    frames: (P, a) => Math.round(90 / P.speed) + Math.round(Math.max(0.3, (a?.height ?? 2) - (a?.floor ?? 0) - 0.84) / 0.4125 * 30),
    keys: ["inhale", "yawn stretch (arms up, on toes)", "flop", "drowsy sway, head droops", "catch (head snaps up)", "droop deeper, knees soft", "lift-off (toes last)", "rise + tip face-down, limbs limp", "ceiling bump = 106 pose"],
    params: ["speed", "weight", "exag"],
    eval: (c) => {
      const ci = c.ci, P = c.P, X = P.exag, W = P.weight, k = legK(ci), S = P.speed, f = c.f, t = c.t, s = full(ci, P);
      const floor = c.args?.floor ?? 0, y1 = floatY(c), F0 = 90 / S, n = c.dur * 30;
      const toes: Spec = { footPitchL: 0.45, footPitchR: 0.45, toeL: -0.4, toeR: -0.4, fl: [ci.hx + 0.012, ci.ankle + 0.04, 0], fr: [-ci.hx - 0.012, ci.ankle + 0.04, 0] };
      const peak = (m: number): Spec => ({ ...toes, sq: 1.05 + 0.01 * m, hipOff: [0, 0.03, 0.01], spineRot: [-(0.22 + 0.03 * m) * X, 0, 0.03 * m], headRot: [-(0.42 + 0.05 * m) * X, 0, 0.05 * m],
        hl: [ci.sx + 0.12, ci.shY + ci.arm * 0.82, -0.04], hr: [-ci.sx - 0.12, ci.shY + ci.arm * 0.82, -0.04], el: [ci.sx + 0.6, ci.shY + 0.3, -0.2], er: [-ci.sx - 0.6, ci.shY + 0.3, -0.2],
        curlL: [0.7, 0.8, 0.85, 0.9], curlR: [0.7, 0.8, 0.85, 0.9] });
      const droop = (d: number, hy = 0): Spec => ({ sq: 0.985, hipOff: [0, -0.06 * k * W * d, 0], spineRot: [0.12 + 0.1 * d, 0, 0.04 * d], headRot: [(0.2 + 0.38 * d) * X, 0.04 * hy, 0.1 * d],
        hl: [ci.sx + 0.05, ci.shY - ci.arm * 0.93, 0.06], hr: [-ci.sx - 0.05, ci.shY - ci.arm * 0.93, 0.06], curlL: LIMP, curlR: LIMP,
        kl: [ci.hx + 0.05, ci.hipY * 0.6, 1], kr: [-ci.hx - 0.05, ci.hipY * 0.6, 1] });
      const pre = (ff: number) => {
        const u = clamp(ff / F0), q = (x: number) => x / 90;
        let l = seq(s, [
          { u: 0, d: {} },
          { u: q(6), d: { sq: 0.97, hipOff: [0, -0.02 * W, 0], spineRot: [0.1, 0, 0], headRot: [0.12, 0, 0], hl: [ci.sx + 0.03, ci.shY - ci.arm * 0.9, 0.06], hr: [-ci.sx - 0.03, ci.shY - ci.arm * 0.9, 0.06] } },
          { u: q(20), d: peak(0), e: easeOut },
          { u: q(29), d: peak(1), e: lin },
          { u: q(38), d: droop(0), e: backOut },
          { u: q(62), d: droop(0.75) },
          { u: q(66), d: { ...droop(0.3), headRot: [0.02, 0, -0.04], sq: 1.01 }, e: easeOut },
          { u: 1, d: droop(1, 1), e: easeIO },
        ], u);
        // yawn shiver at the peak; drowsy sway after the flop
        const sh = clamp((ff - 20 / S) / 3) * (1 - clamp((ff - 29 / S) / 3));
        l.spineRot = add3(l.spineRot!, [0, 0, shake(ff / 30, 0.03 * sh, 1)]);
        l.handL = add3(l.handL!, [shake(ff / 30, 0.01 * sh, 2), 0, 0]); l.handR = add3(l.handR!, [shake(ff / 30, 0.01 * sh, 3), 0, 0]);
        const sw = smooth((ff - 36 / S) / (10 / S)), ws = TAU * (ff / 30) / 2.6;
        l.spineRot = add3(l.spineRot!, [0, 0, 0.07 * X * sw * Math.sin(ws)]); l.hipOff = add3(l.hipOff!, [0.016 * sw * Math.sin(ws - 0.6), 0, 0]);
        l.headRot = add3(l.headRot!, [0, 0.05 * sw * Math.sin(ws * 0.5), 0.06 * sw * Math.sin(ws - 0.3)]);
        return drift({ ...c, t: ff / 30 }, l, 0.7);
      };
      if (f < F0) return fin(pre(f));
      // float up: trapezoid rise (cruise ~0.5 m/s) reaching the ceiling at 90%, then a soft bump; tip to face-down; go limp
      const tau = clamp((f - F0) / Math.max(1, n - F0)), D = y1 - floor;
      const a = 0.15, d = 0.2, vm = 1 / (0.9 - a / 2 - d / 2), x = tau / 0.9 * 0.9;
      const p = x < a ? 0.5 * vm * x * x / a : x < 0.9 - d ? 0.5 * vm * a + vm * (x - a) : x < 0.9 ? 1 - 0.5 * vm * (0.9 - x) ** 2 / d : 1;
      const bump = tau > 0.9 ? -0.015 * Math.sin(Math.PI * (tau - 0.9) / 0.1) : 0;
      const y = floor + D * p + bump;
      const th = HALF * smooth(tau / 0.8);
      const w = TAU * (tau - 1) * 0.6;
      const L = limp(c, th, w, y);
      const lift = smooth((y - floor) / 0.12);
      // toes leave last: during lift-off the feet keep reaching for the floor
      const D0 = pre(f);
      let l = lerpL(D0, L, smooth(tau / 0.3));
      l.root = L.root; l.tumble = L.tumble;
      if (lift < 1) {
        const reachDown = (1 - lift) * Math.min(0.1, y - floor);
        l.footL = add3(l.footL!, [0, -reachDown, 0]); l.footR = add3(l.footR!, [0, -reachDown, 0]);
        l.footPitchL = lerp(l.footPitchL!, 0.7, (1 - lift) * smooth((y - floor) / 0.02)); l.footPitchR = lerp(l.footPitchR!, 0.7, (1 - lift) * smooth((y - floor) / 0.02));
      }
      return fin(l);
    } },
];

export const _toonUnused = { clamp };
