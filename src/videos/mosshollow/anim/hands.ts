// C. Hands and props (clips 38-52). Built on the kinematics kit of transitions.ts.
// Hands are authored in CHARACTER space (so contacts with a prop / the floor / a wall stay put while the body moves) and
// converted to chest space at the end. One-handed clips are authored for the RIGHT hand and mirrored for args.hand = "L".
// Props are not attached here: every clip also exposes prop(c) -> { p, held, hand }, the character-space point an object
// would ride (wrist + palm offset while held; ballistic / resting path when not), so a scene can parent a mesh to it.
// args.target: character-space point of the object / contact (defaults per clip, all built from ci).
import { Clip, CharInfo, Ctx, Layer, Persona, add3, clamp, easeIn, easeIO, easeOut, lerp, noise, smooth } from "./core";
import type { V3 } from "../pose";
import { FIST, GRIP, K, OPEN, RELAX, S, Spec, TK, dirToChest, finish, joint2, len3, nkey, nrm3, pose, sc3, stepAt, sub3, FootSt } from "./transitions";

const CAT = "C. Hands and props";
const CH = { L: "char", R: "char" } as const;
const POINT: [number, number, number, number] = [0.75, 0, 0.95, 1];
type Side = "L" | "R";
export type PropState = { p: V3; held: number; hand: Side | "both" };
export type HandClip = Clip & { prop: (c: Ctx) => PropState };
type Body = { l: Layer; prop: PropState; palm?: { R?: { d: V3; w: number }; L?: { d: V3; w: number } } };

// ---------------------------------------------------------------- helpers
const mx = (v: V3): V3 => [-v[0], v[1], v[2]];
const mr = (v: V3): V3 => [v[0], -v[1], -v[2]];
/** mirror a character-space layer left <-> right */
const mirror = (l: Layer): Layer => {
  const o: any = { ...l };
  const sw = (a: keyof Layer, b: keyof Layer, f: (x: any) => any) => { const A = (l as any)[a], B = (l as any)[b]; o[a] = B === undefined ? undefined : f(B); o[b] = A === undefined ? undefined : f(A); };
  const id = (x: any) => x;
  for (const [a, b] of [["handL", "handR"], ["elbowL", "elbowR"], ["footL", "footR"], ["kneeL", "kneeR"], ["handDirL", "handDirR"], ["thumbL", "thumbR"]] as [keyof Layer, keyof Layer][]) sw(a, b, mx);
  for (const [a, b] of [["curlL", "curlR"], ["spreadL", "spreadR"], ["footPitchL", "footPitchR"], ["toeL", "toeR"], ["handsRootL", "handsRootR"]] as [keyof Layer, keyof Layer][]) sw(a, b, id);
  sw("footYawL", "footYawR", (x: number) => -x);
  if (l.hipOff) o.hipOff = mx(l.hipOff);
  for (const k of ["hipRot", "spineRot", "headRot", "tumble"] as (keyof Layer)[]) if ((l as any)[k]) o[k] = mr((l as any)[k]);
  if (l.root) o.root = [-l.root[0], l.root[1], l.root[2], -l.root[3]];
  for (const k of Object.keys(o)) if (o[k] === undefined) delete o[k];
  return o;
};
const sideOf = (c: Ctx, auto?: V3): Side => (c.args?.hand === "L" || c.args?.hand === "R") ? c.args.hand : auto && auto[0] > 0.25 * S(c.ci) ? "L" : "R";
/** target in R-authoring space (mirrored when the left hand does the work) */
const tgt = (c: Ctx, def: V3, side: Side): V3 => { const t: V3 = c.args?.target ?? def; return side === "L" && c.args?.target ? mx(t) : t; };
const mid = (a: V3, b: V3): V3 => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
/** a prop point slightly in front of / below the wrist (the palm) */
const palmPt = (ci: CharInfo, h: V3, sgn: number): V3 => add3(h, [-sgn * 0.02 * S(ci), -0.035 * S(ci), 0.035 * S(ci)]);
const trem = (t: number, amp: number, seed: number): V3 => [noise(t * 13, seed) * amp, noise(t * 15, seed + 1) * amp, noise(t * 11, seed + 2) * amp * 0.5];
const win = (u: number, a: number, b: number, e = 0.05) => smooth((u - a) / e) * (1 - smooth((u - b) / e));
const setFeet = (l: Layer, FL: FootSt | null, FR: FootSt | null): Layer => {
  const o = { ...l };
  if (FL) { o.footL = FL.p; o.footPitchL = (o.footPitchL ?? 0) + FL.pitch; o.toeL = (o.toeL ?? 0) + FL.toe; }
  if (FR) { o.footR = FR.p; o.footPitchR = (o.footPitchR ?? 0) + FR.pitch; o.toeR = (o.toeR ?? 0) + FR.toe; }
  return o;
};
/** foot that steps out and back: [u0,u1] to `to`, [u2,u3] back home */
const stepOutBack = (u: number, home: V3, to: V3, u0: number, u1: number, u2: number, u3: number, lift: number): FootSt =>
  u < u2 ? (u < u0 ? { p: home, pitch: 0, toe: 0, w: -1 } : stepAt(u, u0, u1, home, to, lift)) : stepAt(u, u2, u3, to, home, lift);
/** ballistic continuation from p0 with velocity v0 for dt seconds; bounces once on the floor at radius r */
const fly = (p0: V3, v0: V3, dt: number, floor: number): V3 => {
  const g = 9.81, a = -g / 2, b = v0[1], cc = p0[1] - floor;
  const tl = (-b - Math.sqrt(Math.max(0, b * b - 4 * a * cc))) / (2 * a);
  if (dt <= tl) return [p0[0] + v0[0] * dt, p0[1] + v0[1] * dt + a * dt * dt, p0[2] + v0[2] * dt];
  const vb = (-(b + 2 * a * tl)) * 0.3, d2 = dt - tl, tb = 2 * vb / g, fr = Math.min(d2, tb + 0.6);
  const slide = Math.min(fr, tb) * 0.35 + Math.max(0, fr - tb) * 0.08 * (1 - Math.min(1, (fr - tb) / 0.6));
  const hv = Math.hypot(v0[0], v0[2]) || 1;
  return [p0[0] + v0[0] * tl + v0[0] / hv * slide * 0.5, floor + Math.max(0, vb * Math.min(d2, tb) - g / 2 * Math.min(d2, tb) ** 2), p0[2] + v0[2] * tl + v0[2] / hv * slide * 0.5];
};

/** bend the wrist so the fingers point along dirChar (weight w; w = 0 keeps the forearm line, so it never pops) */
const palm = (c: Ctx, l: Layer, side: Side, dirChar: V3, w: number): Layer => {
  if (w <= 1e-3) return l;
  const ci = c.ci, sg = side === "L" ? 1 : -1;
  const h = (side === "L" ? l.handL : l.handR)!, pole = (side === "L" ? l.elbowL : l.elbowR) ?? [sg * (ci.sx + 0.5), ci.shY - 0.25, -0.4];
  const A: V3 = [sg * ci.sx, ci.shY, 0];
  const E = joint2(A, h, pole, ci.ua, ci.fa), fd = nrm3(sub3(h, E)), td = nrm3(dirToChest(ci, l, dirChar));
  const d = nrm3([lerp(fd[0], td[0], w), lerp(fd[1], td[1], w), lerp(fd[2], td[2], w)]);
  return side === "L" ? { ...l, handDirL: d } : { ...l, handDirR: d };
};

const mk = (id: number, name: string, n: number | ((P: Persona, a: any) => number), keys: string[], params: (keyof Persona)[], body: (c: Ctx, side: Side) => Body,
  o: { blendIn?: number; blendOut?: number; drift?: number; fix?: boolean; auto?: (c: Ctx) => V3 } = {}): HandClip => {
  const run = (c: Ctx) => {
    const side = sideOf(c, o.auto?.(c));
    const b = body(c, "R");
    // author space is right-handed; mirror for the left
    if (side === "L") {
      b.l = mirror(b.l);
      b.prop = { ...b.prop, p: mx(b.prop.p), hand: b.prop.hand === "both" ? "both" : b.prop.hand === "L" ? "R" : "L" };
      if (b.palm) b.palm = { L: b.palm.R ? { d: mx(b.palm.R.d), w: b.palm.R.w } : undefined, R: b.palm.L ? { d: mx(b.palm.L.d), w: b.palm.L.w } : undefined };
    }
    return b;
  };
  return {
    id, name, cat: CAT, loop: false, blendIn: o.blendIn ?? 6, blendOut: o.blendOut ?? 8, keys, params,
    frames: (P, a) => Math.round((typeof n === "number" ? n : n(P, a ?? {})) / P.speed),
    eval: (c) => {
      const b = run(c);
      let l = finish(c, b.l, CH, { fix: o.fix ?? true, drift: o.drift ?? 0.6 });
      if (b.palm?.L) l = palm(c, l, "L", b.palm.L.d, b.palm.L.w);
      if (b.palm?.R) l = palm(c, l, "R", b.palm.R.d, b.palm.R.w);
      return l;
    },
    prop: (c) => run(c).prop,
  };
};

// shared measures (R-authoring space: the right hand is at -x)
const M = (c: Ctx) => {
  const ci = c.ci, s = S(ci), k = K(ci);
  return { ci, s, k, X: c.P.exag, W: c.P.weight, u: c.u, hx: ci.hx + 0.012,
    waist: ci.hipY + 0.12 * s,
    HOLD: [-0.1 * s, ci.hipY + 0.2 * s, 0.32 * s] as V3,          // one hand holding a small object in front of the belly
    FLOOR: [-0.08 * s, 0.06 * s, 0.38 * s] as V3,                 // default pick-up / put-down spot
  };
};
const PH = ["speed", "weight", "exag"] as (keyof Persona)[];

// ================================================================ clips
export const HANDS: HandClip[] = [
  // 38 pick up (args.target on the floor by default): look down, squat with a straight-ish back, off hand braces on the knee,
  //    the hand arcs down from above, grabs (dip), rises with the object close to the body, overshoot, settle looking at it.
  mk(38, "pick up", 44, ["spot it (look down)", "descend (hand arcs over)", "reach (hand on knee)", "grab (dip)", "rise (object close)", "overshoot", "hold (look at it)"], PH, (c) => {
    const { ci, s, k, X, W, u, HOLD, FLOOR } = M(c), T = tgt(c, FLOOR, "R");
    const low = clamp((ci.hipY - 0.2 - T[1]) / ci.hipY);                 // how far down the object is (0 = waist high)
    const brace: V3 = v3m2([ci.sx + 0.08, ci.shY - ci.arm * 0.88, 0.06], [ci.hx + 0.1 * s, ci.hipY * 0.62, 0.24 * s], low);
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.12, d: { headRot: [0.38, -0.05, 0], spineRot: [0.08, -0.04, 0], hipOff: [0, -0.012, 0], handR: [-0.01, 0.02, 0.04] } },
      { u: 0.3, d: { hipOff: [0, -0.15 * k * W * low, -0.04 * low], hipRot: [0.15 * low, 0, 0], spineRot: [0.32 * X, -0.1, 0.04], headRot: [0.25, -0.05, 0], hr: add3(T, [0.0, 0.24 * s, -0.04 * s]), handL: [0.02, 0.05, 0.12], curlR: OPEN, spreadR: 0.4 } },
      { u: 0.46, d: { hipOff: [0.01, -0.27 * k * low, -0.08 * low], hipRot: [0.32 * low, 0, 0], spineRot: [0.62 * low + 0.15, -0.14, 0.08], headRot: [0.05, -0.08, 0], hr: add3(T, [0, 0.03 * s, 0]), hl: brace, curlR: OPEN, spreadR: 0.6 }, ease: easeOut },
      { u: 0.54, d: { hipOff: [0.01, -0.29 * k * low * W, -0.08 * low], hipRot: [0.33 * low, 0, 0], spineRot: [0.64 * low + 0.15, -0.14, 0.08], headRot: [0.08, -0.08, 0], hr: T, hl: brace, curlR: GRIP, squash: -0.02 } },
      { u: 0.72, d: { hipOff: [0, -0.1 * k * low, -0.03], hipRot: [0.1 * low, 0, 0], spineRot: [0.24, -0.04, 0], headRot: [0.32, 0, 0], hr: [-0.12 * s, ci.hipY + 0.06 * s, 0.36 * s], handL: [0.02, 0.04, 0.08], curlR: GRIP }, ease: easeIn },
      { u: 0.86, d: { hipOff: [0, 0.012, 0], spineRot: [-0.08 * X, 0.06, 0], headRot: [0.26, 0.1, 0.04], squash: 0.02, hr: add3(HOLD, [0, 0.04 * s, 0.02]), handL: [0, 0.03, 0.04], curlR: GRIP }, ease: easeOut },
      { u: 1, d: { spineRot: [0.03, 0.05, 0], headRot: [0.24, 0.08, 0.03], hr: HOLD, handL: [0, 0.01, 0.02], curlR: GRIP } },
    ];
    const l = pose(c, keys, CH);
    const held = smooth((u - 0.5) / 0.04);
    return { l, prop: { p: held > 0.5 ? palmPt(ci, l.handR!, -1) : T, held, hand: "R" } };
  }),

  // 39 put down (onto args.target, floor by default): from the hold of 38, look at the spot, bend and lower the object on an
  //    arc, set it down (dip), let go (fingers open), the hand lifts away, rise with a small overshoot.
  mk(39, "put down", 44, ["holding", "look at the spot", "lower (arc)", "set down (dip)", "let go (fingers open)", "hand lifts off", "rise + settle"], PH, (c) => {
    const { ci, s, k, X, W, u, HOLD, FLOOR } = M(c), T = tgt(c, FLOOR, "R");
    const low = clamp((ci.hipY - 0.2 - T[1]) / ci.hipY);
    const brace: V3 = v3m2([ci.sx + 0.08, ci.shY - ci.arm * 0.88, 0.06], [ci.hx + 0.1 * s, ci.hipY * 0.62, 0.24 * s], low);
    const keys: TK[] = [
      { u: 0, d: { spineRot: [0.03, 0.05, 0], headRot: [0.24, 0.08, 0.03], hr: HOLD, handL: [0, 0.01, 0.02], curlR: GRIP } },
      { u: 0.14, d: { spineRot: [0.1, -0.04, 0], headRot: [0.42, -0.04, 0], hipOff: [0, 0.006, 0], hr: add3(HOLD, [0, 0.025, 0.01]), curlR: GRIP } },
      { u: 0.36, d: { hipOff: [0, -0.17 * k * low * W, -0.05 * low], hipRot: [0.18 * low, 0, 0], spineRot: [0.4 * X, -0.1, 0.04], headRot: [0.18, -0.06, 0], hr: add3(T, [0, 0.14 * s, 0.06 * s]), handL: [0.03, 0.05, 0.12], curlR: GRIP } },
      { u: 0.52, d: { hipOff: [0.01, -0.29 * k * low * W, -0.08 * low], hipRot: [0.33 * low, 0, 0], spineRot: [0.64 * low + 0.15, -0.14, 0.08], headRot: [0.08, -0.08, 0], hr: T, hl: brace, curlR: GRIP, squash: -0.02 }, ease: easeOut },
      { u: 0.6, d: { hipOff: [0.01, -0.28 * k * low * W, -0.08 * low], hipRot: [0.33 * low, 0, 0], spineRot: [0.62 * low + 0.15, -0.14, 0.08], headRot: [0.06, -0.08, 0], hr: add3(T, [0, 0.01, -0.01]), hl: brace, curlR: OPEN, spreadR: 0.5 } },
      { u: 0.7, d: { hipOff: [0, -0.22 * k * low, -0.06 * low], hipRot: [0.25 * low, 0, 0], spineRot: [0.5 * low + 0.1, -0.08, 0.04], headRot: [0.2, 0, 0], hr: add3(T, [0, 0.12 * s, -0.08 * s]), hl: brace, curlR: RELAX } },
      { u: 0.86, d: { hipOff: [0, 0.01, 0], spineRot: [-0.07 * X, 0, 0], headRot: [0.12, 0, 0], squash: 0.015, handR: [-0.01, 0.03, 0.03], handL: [0.01, 0.02, 0.02] }, ease: easeOut },
      { u: 1, d: {} },
    ];
    const l = pose(c, keys, CH);
    const held = 1 - smooth((u - 0.56) / 0.04);
    return { l, prop: { p: held > 0.5 ? palmPt(ci, l.handR!, -1) : T, held, hand: "R" } };
  }),

  // 40 throw (overhand, right hand, toward args.target direction = forward): gather, step L forward and wind up (hips and
  //    chest turn away, hand back and high, off hand aims), whip through (hips lead, chest, then the arm), release, follow
  //    through across the body onto the front foot (back heel peels), recover and step back.
  mk(40, "throw", 40, ["hold", "gather", "wind-up (step, turn away, hand back)", "whip (hips lead)", "release", "follow-through", "recover"], ["speed", "weight", "exag", "swing"], (c) => {
    const { ci, s, k, X, W, u, HOLD, hx } = M(c);
    const sx = ci.sx;
    const keys: TK[] = [
      { u: 0, d: { hr: HOLD, curlR: GRIP } },
      { u: 0.12, d: { hipOff: [0, -0.02 * W, 0], spineRot: [0.1, 0.1, 0], headRot: [0.05, -0.08, 0], hr: [-0.05 * s, ci.hipY + 0.24 * s, 0.33 * s], hl: [0.06 * s, ci.hipY + 0.22 * s, 0.33 * s], curlR: GRIP } },
      { u: 0.36, d: { hipOff: [-0.035, -0.045 * W, -0.04], hipRot: [0, -0.32 * X, 0], spineRot: [-0.12, -0.55 * X, 0.12], headRot: [0, 0.6 * X, 0.04],
        hr: [-sx - 0.16 * s, ci.shY + 0.2 * s, -0.3 * s], elbowR: [0, 0.35, 0.1], hl: [sx + 0.1 * s, ci.shY - 0.04, 0.4 * s], curlR: GRIP, curlL: OPEN }, ease: easeOut },
      { u: 0.44, d: { hipOff: [-0.03, -0.05 * W, -0.035], hipRot: [0, -0.36 * X, 0], spineRot: [-0.14, -0.6 * X, 0.14], headRot: [0, 0.65 * X, 0.04],
        hr: [-sx - 0.18 * s, ci.shY + 0.24 * s, -0.32 * s], elbowR: [0, 0.35, 0.1], hl: [sx + 0.1 * s, ci.shY - 0.03, 0.41 * s], curlR: GRIP, curlL: OPEN } },
      { u: 0.5, d: { hipOff: [0.01, -0.04, 0.02], hipRot: [0, 0.1, 0], spineRot: [0.05, -0.2 * X, 0.08], headRot: [-0.04, 0.25, 0], hr: [-sx - 0.06 * s, ci.shY + 0.32 * s, 0.02 * s], elbowR: [0, 0.4, 0.2], hl: [sx + 0.08, ci.shY - 0.22 * s, 0.16 * s], curlR: GRIP }, ease: easeIn },
      { u: 0.55, d: { hipOff: [0.04, -0.035, 0.07 * k], hipRot: [0, 0.32 * X, 0], spineRot: [0.36 * X, 0.42 * X, -0.08], headRot: [-0.2, -0.32, 0], hr: [-0.06 * s, ci.shY + 0.06 * s, 0.62 * s], hl: [sx + 0.1, ci.hipY + 0.1 * s, -0.04 * s], curlR: OPEN, spreadR: 0.7 }, ease: easeIn },
      { u: 0.7, d: { hipOff: [0.05, -0.065 * W, 0.08 * k], hipRot: [0, 0.38 * X, 0], spineRot: [0.5 * X, 0.55 * X, -0.1], headRot: [-0.32, -0.42, 0], hr: [sx * 0.6, ci.hipY + 0.1 * s, 0.3 * s], hl: [sx + 0.14, ci.hipY + 0.14 * s, -0.08 * s],
        footPitchR: 0.55, toeR: -0.45, curlR: RELAX }, ease: easeOut },
      { u: 0.84, d: { hipOff: [0.01, -0.01, 0.03], spineRot: [0.06, 0.12, 0], headRot: [0, -0.1, 0], footPitchR: 0.1, handR: [0.02, 0.03, 0.04] } },
      { u: 1, d: {} },
    ];
    let l = pose(c, keys, CH);
    const home: V3 = [hx, ci.ankle, 0], fwd: V3 = [hx + 0.02, ci.ankle, 0.22 * k];
    l = setFeet(l, stepOutBack(u, home, fwd, 0.14, 0.38, 0.78, 0.96, 0.06 * k), null);
    const uR = 0.55, held = 1 - smooth((u - uR + 0.01) / 0.02);
    let p: V3;
    if (u <= uR) p = palmPt(ci, l.handR!, -1);
    else {
      const a = pose(c, keys, CH, uR - 0.03).handR!, b = pose(c, keys, CH, uR).handR!, dt = 0.03 * c.dur;
      const v = sc3(sub3(b, a), 1.6 / dt);
      p = fly(palmPt(ci, b, -1), v, (u - uR) * c.dur, 0.05 * s);
    }
    return { l, prop: { p, held, hand: "R" } };
  }, { blendOut: 8 }),

  // 41 catch (both hands; the object arrives at args.target, chest height in front, at u = 0.44): see it coming, hands up
  //    open, reach out to meet it, clap shut, absorb (hands give back toward the chest, body recoils, squash), overshoot,
  //    relief (look down at it), hold against the chest.
  mk(41, "catch", 36, ["see it (ready)", "reach out (open)", "contact (clap shut)", "absorb (give back)", "overshoot", "relief", "hold"], PH, (c) => {
    const { ci, s, k, X, W, u } = M(c);
    const T = tgt(c, [0, ci.shY - 0.12 * s, 0.44 * s], "R"), w2 = 0.065 * s, uc = 0.44;
    const hug = (dy: number, z: number): Spec => ({ hl: [w2, ci.shY - 0.28 * s + dy, z], hr: [-w2, ci.shY - 0.28 * s + dy, z], curlL: GRIP, curlR: GRIP });
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.14, d: { hipOff: [0, -0.04 * W, 0], spineRot: [0.08, 0, 0], headRot: [-0.14, 0, 0], hl: [0.12 * s, ci.shY - 0.24 * s, 0.3 * s], hr: [-0.12 * s, ci.shY - 0.22 * s, 0.3 * s], curlL: OPEN, curlR: OPEN, spreadL: 0.7, spreadR: 0.7 } },
      { u: 0.34, d: { hipOff: [0, -0.03, 0.03], spineRot: [0.16 * X, 0, 0], headRot: [-0.06, 0, 0], hl: add3(T, [w2 + 0.06 * s, 0.02, 0.05 * s]), hr: add3(T, [-w2 - 0.06 * s, 0.02, 0.05 * s]), curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 } },
      { u: uc, d: { hipOff: [0, -0.03, 0.025], spineRot: [0.14 * X, 0, 0], headRot: [0.05, 0, 0], hl: add3(T, [w2, 0, 0]), hr: add3(T, [-w2, 0, 0]), curlL: GRIP, curlR: GRIP }, ease: easeOut },
      { u: 0.56, d: { ...hug(-0.02, 0.27 * s), hipOff: [0, -0.07 * W, -0.05 * k], spineRot: [-0.12 * X, 0, 0], headRot: [0.18, 0, 0], squash: -0.035 * W }, ease: easeOut },
      { u: 0.7, d: { ...hug(0.01, 0.3 * s), hipOff: [0, -0.012, 0.012], spineRot: [0.1, 0, 0], headRot: [0.22, 0, 0], squash: 0.012 } },
      { u: 0.86, d: { ...hug(0, 0.28 * s), spineRot: [0.04, 0.04, 0], headRot: [0.32, 0.1, 0.06] } },
      { u: 1, d: { ...hug(0, 0.285 * s), spineRot: [0.03, 0.03, 0], headRot: [0.24, 0.06, 0.03] } },
    ];
    const l = pose(c, keys, CH);
    let p: V3;
    if (u < uc) {
      const w = u / uc, S0: V3 = add3(T, [0.15 * s, 0.1 * s, 2.4 * s]);
      p = [lerp(S0[0], T[0], w), lerp(S0[1], T[1], w) + 4 * 0.55 * s * w * (1 - w), lerp(S0[2], T[2], w)];
    } else p = add3(mid(l.handL!, l.handR!), [0, -0.01, 0.03 * s]);
    return { l, prop: { p, held: smooth((u - uc + 0.02) / 0.03), hand: "both" } };
  }),

  // 42 push (both palms on an object at args.target, chest height; args.dist how far it moves): raise hands, plant palms,
  //    brace (right foot back, squash), strain (shake) until it gives, drive through it (lunge), release, step back in.
  mk(42, "push", 52, ["hands up", "palms on", "brace (foot back, squash)", "strain (shake)", "it gives: drive through", "release", "step in, settle"], PH, (c) => {
    const { ci, s, k, X, W, u, hx } = M(c);
    const T = tgt(c, [0, ci.shY - 0.24 * s, 0.4 * s], "R"), D = c.args?.dist ?? 0.28 * s, w2 = 0.12 * s;
    const pz = T[2] + D * smooth((u - 0.5) / 0.24);                       // object face z
    const on = (dz: number, dy = 0): Spec => ({ hl: [T[0] + w2, T[1] + dy, dz], hr: [T[0] - w2, T[1] + dy, dz], curlL: OPEN, curlR: OPEN, spreadL: 0.4, spreadR: 0.4 });
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.14, d: { spineRot: [-0.06, 0, 0], headRot: [0.02, 0, 0], hl: [0.13 * s, ci.shY - 0.32 * s, 0.28 * s], hr: [-0.13 * s, ci.shY - 0.32 * s, 0.28 * s], curlL: OPEN, curlR: OPEN } },
      { u: 0.26, d: { ...on(T[2] + 0.01), spineRot: [0.12, 0, 0], hipOff: [0, -0.02, 0.0] }, ease: easeOut },
      { u: 0.36, d: { ...on(T[2]), hipOff: [0, -0.07 * W, 0.04 * k], spineRot: [0.34 * X, 0, 0], headRot: [-0.24, 0, 0], squash: -0.03 } },
      { u: 0.5, d: { ...on(T[2]), hipOff: [0, -0.08 * W, 0.06 * k], spineRot: [0.4 * X, 0, 0], headRot: [-0.3, 0, 0], squash: -0.04 } },
      { u: 0.74, d: { ...on(T[2] + D), hipOff: [0, -0.06 * W, 0.06 * k + D], spineRot: [0.42 * X, 0, 0], headRot: [-0.26, 0, 0], squash: -0.01 }, ease: easeIO },
      { u: 0.82, d: { hl: [T[0] + w2, T[1] - 0.02, T[2] + D - 0.08 * s], hr: [T[0] - w2, T[1] - 0.02, T[2] + D - 0.08 * s], hipOff: [0, -0.03, 0.04 + D * 0.5], spineRot: [0.12, 0, 0], headRot: [-0.04, 0, 0], curlL: RELAX, curlR: RELAX } },
      { u: 0.92, d: { spineRot: [-0.05 * X, 0, 0], hipOff: [0, 0.005, 0], squash: 0.01 } },
      { u: 1, d: {} },
    ];
    let l = pose(c, keys, CH);
    const sh = win(u, 0.36, 0.52) * 0.006 * s * X;
    l = { ...l, hipOff: add3(l.hipOff!, trem(c.t, sh, 3)), handL: add3(l.handL!, trem(c.t, sh, 5)), handR: add3(l.handR!, trem(c.t, sh, 7)) };
    const fwd = D * smooth((u - 0.5) / 0.24);
    const FR = stepOutBack(u, [-hx, ci.ankle, 0], [-hx - 0.01, ci.ankle, -0.24 * k], 0.22, 0.38, 0.8, 0.97, 0.06 * k);
    const FL = u < 0.52 || u > 0.97 ? null : stepAt(u, 0.6, 0.76, [hx, ci.ankle, 0], [hx, ci.ankle, Math.min(fwd, 0.12 * k)], 0.05 * k);
    l = setFeet(l, FL && u < 0.8 ? FL : u >= 0.8 ? stepAt(u, 0.82, 0.96, [hx, ci.ankle, Math.min(D, 0.12 * k)], [hx, ci.ankle, 0], 0.04 * k) : null, FR);
    const fw = win(u, 0.2, 0.84, 0.06);
    const held = win(u, 0.26, 0.8, 0.03);
    return { l, prop: { p: [T[0], T[1], pz + 0.02 * s], held, hand: "both" }, palm: { L: { d: [0, 0.85, 0.5], w: fw }, R: { d: [0, 0.85, 0.5], w: fw } } };
  }),

  // 43 pull (both hands grip something at args.target, waist-chest height; args.dist how far it comes): reach, grip (fists),
  //    lean in (anticipation), heave back (right foot back, hips sink, lean back), strain, second tug, let go (stagger), settle.
  mk(43, "pull", 54, ["reach", "grip", "lean in (anticipation)", "heave back (foot back)", "strain", "second tug", "let go (stagger)", "settle"], PH, (c) => {
    const { ci, s, k, X, W, u, hx } = M(c);
    const T = tgt(c, [0, ci.hipY + 0.28 * s, 0.44 * s], "R"), D = c.args?.dist ?? 0.3 * s, w2 = 0.06 * s;
    const at = (dz: number, dy = 0, cu = FIST): Spec => ({ hl: [T[0] + w2, T[1] + dy, T[2] - dz], hr: [T[0] - w2, T[1] + dy - 0.03 * s, T[2] - dz], curlL: cu, curlR: cu });
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.16, d: { ...at(-0.01, 0.03, OPEN), spineRot: [0.24, 0, 0], hipOff: [0, -0.03, 0.03], headRot: [-0.1, 0, 0] }, ease: easeIO },
      { u: 0.24, d: { ...at(0), spineRot: [0.24, 0, 0], hipOff: [0, -0.035, 0.03], headRot: [-0.12, 0, 0] } },
      { u: 0.34, d: { ...at(-0.015), spineRot: [0.3, 0, 0], hipOff: [0, -0.06 * W, 0.05], headRot: [-0.16, 0, 0], squash: -0.02 } },
      { u: 0.5, d: { ...at(D * 0.55, -0.02), spineRot: [-0.3 * X, 0, 0], hipOff: [0, -0.1 * W, -0.11 * k], headRot: [-0.02, 0, 0], squash: -0.02 }, ease: easeOut },
      { u: 0.62, d: { ...at(D * 0.5, -0.02), spineRot: [-0.26 * X, 0, 0], hipOff: [0, -0.09 * W, -0.1 * k], headRot: [-0.1, 0, 0] } },
      { u: 0.74, d: { ...at(D, -0.04), spineRot: [-0.38 * X, 0, 0], hipOff: [0, -0.11 * W, -0.14 * k], headRot: [0.02, 0, 0], squash: -0.03 }, ease: easeOut },
      { u: 0.84, d: { hl: [T[0] + w2 + 0.04, T[1] + 0.02, T[2] - D - 0.06], hr: [T[0] - w2 - 0.04, T[1] - 0.01, T[2] - D - 0.06], curlL: OPEN, curlR: OPEN, spineRot: [0.1, 0, 0], hipOff: [0, -0.03, -0.04], headRot: [0.1, 0, 0] }, ease: easeOut },
      { u: 0.93, d: { spineRot: [-0.04, 0, 0], hipOff: [0, 0.004, 0], squash: 0.01 } },
      { u: 1, d: {} },
    ];
    let l = pose(c, keys, CH);
    const sh = win(u, 0.5, 0.74) * 0.007 * s * X;
    l = { ...l, hipOff: add3(l.hipOff!, trem(c.t, sh, 11)), handL: add3(l.handL!, trem(c.t, sh, 13)), handR: add3(l.handR!, trem(c.t, sh, 15)) };
    l = setFeet(l, null, stepOutBack(u, [-hx, ci.ankle, 0], [-hx - 0.01, ci.ankle, -0.26 * k], 0.36, 0.5, 0.82, 0.97, 0.06 * k));
    const held = win(u, 0.22, 0.82, 0.03);
    const pz = u < 0.24 ? T[2] : Math.min(T[2], mid(l.handL!, l.handR!)[2] + 0.04 * s);
    return { l, prop: { p: [T[0], T[1], u > 0.82 ? T[2] - D : pz], held, hand: "both" } };
  }),

  // 44 lift heavy object (two hands, from the floor; args.target = grip centre, args.width = object width): feet step wide,
  //    look down, squat (straight back), grip the sides, first try (strain, nothing moves), lift with the legs, the weight
  //    pulls down (overshoot), stagger, settle holding it low, still straining.
  mk(44, "lift heavy object", 74, ["size it up", "feet wide", "squat (straight back)", "grip sides", "strain (nothing moves)", "lift with the legs", "weight sags (overshoot)", "stagger", "hold (strain)"], ["speed", "weight", "exag"], (c) => {
    const { ci, s, k, X, W, u, hx } = M(c);
    const T = tgt(c, [0, 0.16 * s, 0.38 * s], "R"), w2 = (c.args?.width ?? 0.42 * s) / 2;
    const sides = (y: number, z: number, cu = GRIP, dx = 0): Spec => ({ hl: [T[0] + w2 + dx, y, z], hr: [T[0] - w2 - dx, y, z], curlL: cu, curlR: cu });
    const carryY = ci.hipY + 0.06 * s, carryZ = 0.34 * s;
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.1, d: { headRot: [0.42, 0, 0], spineRot: [0.1, 0, 0], hipOff: [0, -0.015, 0] } },
      { u: 0.22, d: { headRot: [0.3, 0, 0], spineRot: [0.12, 0, 0], hipOff: [0, -0.04, -0.01], handL: [0.04, 0.02, 0.04], handR: [-0.04, 0.02, 0.04] } },
      { u: 0.34, d: { ...sides(T[1] + 0.06 * s, T[2], OPEN, 0.03), hipOff: [0, -0.3 * k, -0.12], hipRot: [0.38, 0, 0], spineRot: [0.26, 0, 0], headRot: [-0.15, 0, 0], spreadL: 0.5, spreadR: 0.5 } },
      { u: 0.4, d: { ...sides(T[1], T[2]), hipOff: [0, -0.31 * k, -0.12], hipRot: [0.38, 0, 0], spineRot: [0.26, 0, 0], headRot: [-0.2, 0, 0], squash: -0.01 } },
      { u: 0.5, d: { ...sides(T[1], T[2]), hipOff: [0, -0.28 * k, -0.12], hipRot: [0.36, 0, 0], spineRot: [0.2, 0, 0], headRot: [-0.4, 0, 0], squash: -0.035 } },
      { u: 0.56, d: { ...sides(T[1], T[2]), hipOff: [0, -0.31 * k, -0.12], hipRot: [0.38, 0, 0], spineRot: [0.24, 0, 0], headRot: [-0.3, 0, 0], squash: -0.02 } },
      { u: 0.74, d: { ...sides(carryY + 0.03 * s, carryZ), hipOff: [0, -0.07 * k * W, -0.04], hipRot: [0.08, 0, 0], spineRot: [-0.06, 0, 0], headRot: [-0.05, 0, 0], squash: 0.005 }, ease: (t) => easeIO(t) ** 1.3 },
      { u: 0.81, d: { ...sides(carryY - 0.04 * s, carryZ), hipOff: [0, -0.13 * k * W, -0.03], hipRot: [0.12, 0, 0], spineRot: [-0.14 * X, 0, 0], headRot: [0.05, 0, 0], squash: -0.045 * W }, ease: easeOut },
      { u: 0.9, d: { ...sides(carryY, carryZ), hipOff: [0.035, -0.08 * W, -0.035], hipRot: [0.06, 0.04, 0.03], spineRot: [-0.1, -0.06, 0.07 * X], headRot: [0.05, 0.05, -0.05] } },
      { u: 1, d: { ...sides(carryY, carryZ), hipOff: [0, -0.07 * W, -0.035], hipRot: [0.06, 0, 0], spineRot: [-0.1, 0, 0], headRot: [0.04, 0, 0] } },
    ];
    let l = pose(c, keys, CH);
    const sh = (win(u, 0.42, 0.72) * 0.008 + win(u, 0.8, 1.1) * 0.003) * s * X;
    const tr = trem(c.t, sh, 21);
    l = { ...l, hipOff: add3(l.hipOff!, trem(c.t, sh, 23)), handL: add3(l.handL!, tr), handR: add3(l.handR!, tr) };
    const wide = 0.07 * s;
    l = setFeet(l, u < 0.08 ? null : stepAt(u, 0.08, 0.17, [hx, ci.ankle, 0], [hx + wide, ci.ankle, 0.01], 0.04 * k),
      u < 0.15 ? null : stepAt(u, 0.15, 0.24, [-hx, ci.ankle, 0], [-hx - wide, ci.ankle, 0.01], 0.04 * k));
    l = { ...l, kneeL: [ci.hx + 0.6, ci.hipY * 0.6, 0.9], kneeR: [-ci.hx - 0.6, ci.hipY * 0.6, 0.9] };
    return { l, prop: { p: u < 0.56 ? T : add3(mid(l.handL!, l.handR!), [0, 0, 0]), held: smooth((u - 0.38) / 0.03), hand: "both" } };
  }, { drift: 0.4 }),

  // 45 drop object (from the hold of 38): it slips (fingers spring open), hands fly up and apart, the body jolts, eyes follow
  //    it down, wince at the impact (hunch, hands to the face), "oh no" sag. Prop falls, bounces once and rolls a little.
  mk(45, "drop object", 42, ["holding", "slip (fingers spring open)", "jolt (hands fly up)", "watch it fall", "impact wince", "oh no (sag)"], ["speed", "exag", "weight"], (c) => {
    const { ci, s, X, W, u, HOLD } = M(c), uS = 0.12;
    const keys: TK[] = [
      { u: 0, d: { spineRot: [0.03, 0.05, 0], headRot: [0.24, 0.08, 0.03], hr: HOLD, handL: [0, 0.01, 0.02], curlR: GRIP } },
      { u: uS, d: { spineRot: [0.02, 0.05, 0], headRot: [0.26, 0.08, 0.03], hr: add3(HOLD, [0, 0.03 * s, 0.02 * s]), handL: [0, 0.02, 0.03], curlR: OPEN, spreadR: 0.8 }, ease: easeOut },
      { u: 0.24, d: { hipOff: [0, 0.015, 0], squash: 0.035, spineRot: [-0.12 * X, 0, 0], headRot: [0.42, 0, 0], hr: [-ci.sx - 0.1 * s, ci.shY - 0.08 * s, 0.26 * s], hl: [ci.sx + 0.1 * s, ci.shY - 0.08 * s, 0.26 * s],
        curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 }, ease: easeOut },
      { u: 0.36, d: { hipOff: [0, -0.01, 0], spineRot: [0.08, 0, 0], headRot: [0.6, 0, 0], hr: [-ci.sx - 0.06 * s, ci.shY - 0.14 * s, 0.28 * s], hl: [ci.sx + 0.06 * s, ci.shY - 0.14 * s, 0.28 * s], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 } },
      { u: 0.46, d: { hipOff: [0, -0.04 * W, -0.02], squash: -0.035, spineRot: [0.2 * X, 0, 0], headRot: [0.5, 0, 0.12], hr: [-0.13 * s, ci.shY + 0.02 * s, 0.27 * s], hl: [0.13 * s, ci.shY + 0.02 * s, 0.27 * s],
        curlL: [0.4, 0.5, 0.55, 0.6], curlR: [0.4, 0.5, 0.55, 0.6] }, ease: easeOut },
      { u: 0.62, d: { hipOff: [0, -0.03, -0.015], spineRot: [0.14, 0, 0], headRot: [0.45, 0.1, 0.16], hr: [-0.14 * s, ci.shY + 0.04 * s, 0.26 * s], hl: [0.14 * s, ci.shY + 0.04 * s, 0.26 * s], curlL: [0.3, 0.4, 0.45, 0.5], curlR: [0.3, 0.4, 0.45, 0.5] } },
      { u: 0.82, d: { hipOff: [0, -0.03 * W, 0], spineRot: [0.2, 0, 0], headRot: [0.5, -0.05, -0.06], handL: [0.0, 0.0, 0.06], handR: [0.0, 0.0, 0.06], curlL: [0.1, 0.15, 0.2, 0.25], curlR: [0.1, 0.15, 0.2, 0.25] }, ease: easeIO },
      { u: 1, d: { hipOff: [0, -0.02 * W, 0], spineRot: [0.16, 0, 0], headRot: [0.44, -0.04, -0.05], handL: [0.0, 0.005, 0.05], handR: [0.0, 0.005, 0.05], curlL: [0.1, 0.15, 0.2, 0.25], curlR: [0.1, 0.15, 0.2, 0.25] } },
    ];
    const l = pose(c, keys, CH);
    const p0 = palmPt(ci, pose(c, keys, CH, uS).handR!, -1);
    const p = u <= uS ? palmPt(ci, l.handR!, -1) : fly(p0, [0.05, 0.6, 0.5], (u - uS) * c.dur, 0.05 * s);
    return { l, prop: { p, held: 1 - smooth((u - uS + 0.02) / 0.03), hand: "R" } };
  }),

  // 46 point (at args.target, a character-space point; default ahead-right at eye height; the hand is chosen by the side
  //    of the target unless args.hand): cock the hand back, thrust out on an arc (overshoot), settle, an emphasis jab, hold
  //    (drift), lower. Chest and head turn toward the target.
  mk(46, "point", 42, ["notice", "cock back (anticipation)", "thrust (overshoot)", "settle", "jab (emphasis)", "hold", "lower"], ["speed", "exag", "posture"], (c) => {
    const { ci, s, X, u } = M(c);
    const raw: V3 = c.args?.target ?? [-0.6 * s, ci.headY, 3 * s];
    const T: V3 = sideOf(c, raw) === "L" ? mx(raw) : raw;
    const Sh: V3 = [-ci.sx, ci.shY, 0.0], d = nrm3(sub3(T, Sh));
    const yaw = Math.atan2(T[0], T[2]), pit = -Math.atan2(T[1] - ci.headY, Math.hypot(T[0], T[2]));
    const P = (r: number, up = 0): V3 => add3(add3(Sh, sc3(d, ci.arm * r)), [0, up, 0]);
    const turn = (a: number): Spec => ({ spineRot: [0.04, clamp(yaw * 0.35, -0.5, 0.5) * a, 0], hipRot: [0, clamp(yaw * 0.12, -0.2, 0.2) * a, 0], headRot: [clamp(pit, -0.5, 0.5) * a, clamp(yaw * 0.45, -0.8, 0.8) * a, 0] });
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.1, d: { ...turn(0.4), headRot: [clamp(pit, -0.5, 0.5) * 0.6, clamp(yaw * 0.6, -0.9, 0.9), 0] } },
      { u: 0.24, d: { ...turn(0.3), spineRot: [-0.04, clamp(yaw * 0.1, -0.3, 0.3) - 0.08 * X, 0], hipOff: [0, -0.015, -0.01], hr: [-ci.sx * 0.6, ci.shY - 0.2 * s, 0.22 * s], curlR: FIST }, ease: easeIO },
      { u: 0.34, d: { ...turn(1.1), hipOff: [0, -0.005, 0.015], hr: add3(P(0.7), [0, 0.06 * s, 0]), curlR: POINT }, ease: easeIn },
      { u: 0.4, d: { ...turn(1.15), hr: P(0.98), curlR: POINT }, ease: easeOut },
      { u: 0.48, d: { ...turn(1), hr: P(0.9), curlR: POINT } },
      { u: 0.56, d: { ...turn(1), hr: P(0.8, 0.02), curlR: POINT } },
      { u: 0.62, d: { ...turn(1.05), hr: P(0.95), curlR: POINT, squash: 0.01 }, ease: easeOut },
      { u: 0.8, d: { ...turn(1), hr: P(0.9, -0.01), curlR: POINT } },
      { u: 1, d: {} },
    ];
    const l = pose(c, keys, CH);
    return { l, prop: { p: l.handR!, held: 0, hand: "R" } };
  }, { auto: (c) => c.args?.target ?? [-0.6, c.ci.headY, 3] }),

  // 47 wave (right hand; args.hand): small dip, the hand swings up beside the head (palm out), three waves from the elbow
  //    with the wrist trailing, body sways along, the hand drops back with an overshoot.
  mk(47, "wave", 56, ["dip (anticipation)", "hand up (palm out)", "wave x3 (wrist trails)", "lower", "settle"], ["speed", "exag", "swing", "posture"], (c) => {
    const { ci, s, X, u } = M(c);
    const U: V3 = [-ci.sx - 0.16 * s, ci.shY + 0.3 * s, 0.12 * s];
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.1, d: { hipOff: [0, -0.015, 0], spineRot: [0.04, 0, 0], handR: [-0.02, 0.03, 0.06] } },
      { u: 0.24, d: { hipOff: [0.01, 0.005, 0], spineRot: [-0.05, -0.05, 0.05 * X], headRot: [-0.06, -0.05, -0.08], hr: add3(U, [0, 0.03 * s, 0]), elbowR: [0, -0.1, 0.4], curlR: OPEN, spreadR: 0.6 }, ease: easeOut },
      { u: 0.3, d: { hipOff: [0.01, 0, 0], spineRot: [-0.04, -0.05, 0.04 * X], headRot: [-0.05, -0.05, -0.1], hr: U, elbowR: [0, -0.1, 0.4], curlR: OPEN, spreadR: 0.6 } },
      { u: 0.8, d: { hipOff: [0.01, 0, 0], spineRot: [-0.04, -0.05, 0.04 * X], headRot: [-0.05, -0.05, -0.1], hr: U, elbowR: [0, -0.1, 0.4], curlR: OPEN, spreadR: 0.6 } },
      { u: 0.9, d: { hipOff: [0, -0.01, 0], spineRot: [0.03, 0, 0], handR: [0.0, 0.02, 0.05], curlR: RELAX }, ease: easeIn },
      { u: 0.95, d: { spineRot: [-0.01, 0, 0], handR: [0.0, -0.01, 0.01] }, ease: easeOut },
      { u: 1, d: {} },
    ];
    let l = pose(c, keys, CH);
    const env = smooth((u - 0.24) / 0.08) * (1 - smooth((u - 0.76) / 0.08)), ph = 2 * Math.PI * 3 * clamp((u - 0.27) / 0.52);
    const sw = Math.sin(ph) * env * X, lag = Math.sin(ph - 0.9) * env * X;
    l = { ...l, handR: add3(l.handR!, [sw * 0.085 * s, -Math.abs(sw) * 0.022 * s, 0]),
      spineRot: add3(l.spineRot!, [0, 0, -sw * 0.03]), headRot: add3(l.headRot!, [0, sw * 0.04, -sw * 0.05]), hipOff: add3(l.hipOff!, [sw * 0.006, 0, 0]) };
    const up = smooth((u - 0.16) / 0.12) * (1 - smooth((u - 0.82) / 0.08));
    return { l, prop: { p: l.handR!, held: 0, hand: "R" }, palm: { R: { d: nrm3([-lag * 0.55, 1, 0.12]), w: up } } };
  }),

  // 48 hand over / offer (right hand; args.target = where the recipient's hand is, default arm's length in front at chest
  //    height): look at the object, draw it in (anticipation), extend it out palm up on an arc with a lean (overshoot), hold
  //    out (eyebrows-up head tilt, drift), it is taken (fingers open), the hand lingers then returns.
  mk(48, "hand over / offer", 48, ["holding", "draw in (anticipation)", "extend (palm up, lean)", "overshoot", "hold out (wait)", "taken (fingers open)", "return"], PH, (c) => {
    const { ci, s, k, X, u, HOLD } = M(c);
    const T = tgt(c, [-0.05 * s, ci.hipY + 0.34 * s, 0.56 * s], "R"), uT = 0.76;
    const keys: TK[] = [
      { u: 0, d: { hr: HOLD, curlR: GRIP, headRot: [0.2, 0, 0] } },
      { u: 0.16, d: { hr: add3(HOLD, [0.02 * s, -0.02 * s, -0.04 * s]), curlR: GRIP, spineRot: [-0.05, 0.05, 0], headRot: [0.24, 0.03, 0], hipOff: [0, -0.01, -0.01] } },
      { u: 0.32, d: { hr: add3(v3m2(HOLD, T, 0.55), [0, 0.06 * s, 0]), curlR: GRIP, spineRot: [0.08, 0.06, 0], headRot: [0.05, 0, 0] } },
      { u: 0.42, d: { hr: add3(T, [0, 0.02 * s, 0.03 * s]), curlR: [0.3, 0.4, 0.45, 0.5], spineRot: [0.2 * X, 0.1, 0], hipOff: [0, -0.02, 0.04 * k], headRot: [-0.06, 0.02, 0] }, ease: easeOut },
      { u: 0.52, d: { hr: T, curlR: [0.3, 0.4, 0.45, 0.5], spineRot: [0.15 * X, 0.08, 0], hipOff: [0, -0.015, 0.03 * k], headRot: [-0.1, 0.04, -0.1] } },
      { u: 0.72, d: { hr: add3(T, [0, 0.008, 0.005]), curlR: [0.3, 0.4, 0.45, 0.5], spineRot: [0.16 * X, 0.08, 0], hipOff: [0, -0.015, 0.03 * k], headRot: [-0.12, 0.06, 0.12] } },
      { u: 0.8, d: { hr: add3(T, [0, 0.015, -0.01]), curlR: OPEN, spreadR: 0.5, spineRot: [0.12, 0.06, 0], hipOff: [0, -0.01, 0.02], headRot: [-0.02, 0.04, 0.05] } },
      { u: 0.9, d: { handR: [0, 0.03, 0.08], spineRot: [-0.03, 0, 0], headRot: [0.03, 0, 0], curlR: RELAX }, ease: easeIO },
      { u: 1, d: {} },
    ];
    const l = pose(c, keys, CH);
    const w = smooth((u - 0.3) / 0.12) * (1 - smooth((u - 0.82) / 0.1));
    return { l, prop: { p: u < uT ? palmPt(ci, l.handR!, -1) : palmPt(ci, pose(c, keys, CH, uT).handR!, -1), held: 1 - smooth((u - uT) / 0.03), hand: "R" },
      palm: { R: { d: [0.15, -0.1, 1], w: w * 0.8 } } };
  }),

  // 49 grab and yank (right hand, at args.target): narrow in (lean back, hand cocks by the hip), lunge and snatch (fist),
  //    yank it back to the chest with a twist and a hop back, the off arm flies back, recoil overshoot, gloat at the prize.
  mk(49, "grab and yank", 36, ["eye it (cock back)", "lunge (open hand)", "snatch (fist)", "yank (twist, hop back)", "recoil", "gloat"], ["speed", "exag", "weight"], (c) => {
    const { ci, s, k, X, W, u, hx } = M(c);
    const T = tgt(c, [-0.05 * s, ci.hipY + 0.22 * s, 0.52 * s], "R");
    const prize: V3 = [-0.12 * s, ci.shY - 0.26 * s, 0.27 * s];
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.18, d: { spineRot: [-0.08, -0.08, 0], hipOff: [0, -0.03 * W, -0.03], headRot: [0.12, 0.05, 0], hr: [-ci.sx - 0.06 * s, ci.hipY + 0.1 * s, -0.04 * s], curlR: [0.4, 0.5, 0.5, 0.55] } },
      { u: 0.3, d: { spineRot: [0.34 * X, 0.08, 0], hipOff: [0, -0.05, 0.07 * k], headRot: [-0.1, 0, 0], hr: add3(T, [0, 0.01, 0.02 * s]), hl: [ci.sx + 0.1 * s, ci.hipY + 0.05, -0.12 * s], curlR: OPEN, spreadR: 1 }, ease: easeIn },
      { u: 0.36, d: { spineRot: [0.32 * X, 0.06, 0], hipOff: [0, -0.06 * W, 0.07 * k], headRot: [-0.08, 0, 0], hr: T, hl: [ci.sx + 0.1 * s, ci.hipY + 0.05, -0.12 * s], curlR: FIST, squash: -0.02 } },
      { u: 0.52, d: { spineRot: [-0.26 * X, -0.3 * X, 0.05], hipOff: [0, 0.01, -0.06 * k], hipRot: [0, -0.12, 0], headRot: [0.05, 0.2, 0], hr: prize, hl: [ci.sx + 0.2 * s, ci.shY - 0.1 * s, -0.1 * s], curlR: FIST, curlL: OPEN, spreadL: 1, squash: 0.03 }, ease: easeOut },
      { u: 0.66, d: { spineRot: [0.08, -0.1, 0], hipOff: [0, -0.04 * W, -0.05 * k], hipRot: [0, -0.05, 0], headRot: [0.15, 0.1, 0], hr: add3(prize, [0, -0.02, 0.02]), handL: [0.02, 0.02, 0.02], curlR: FIST, squash: -0.03 * W } },
      { u: 0.82, d: { spineRot: [-0.06, -0.12, 0], hipOff: [0, -0.01, -0.05 * k], headRot: [0.3, 0.18, 0.12], hr: add3(prize, [0, 0.01, 0.01]), curlR: FIST } },
      { u: 1, d: { spineRot: [-0.05, -0.1, 0], hipOff: [0, -0.012, -0.05 * k], headRot: [0.26, 0.16, 0.1], hr: prize, curlR: FIST } },
    ];
    let l = pose(c, keys, CH);
    const hop = Math.sin(Math.PI * clamp((u - 0.4) / 0.16)) * 0.05 * k * X;
    // the hop back: both feet slide back with the hips, landing with a dip
    const back = -0.05 * k * smooth((u - 0.4) / 0.18);
    l = { ...l, root: [0, hop, 0, 0], footL: [hx, ci.ankle, back], footR: [-hx, ci.ankle, back], hipOff: add3(l.hipOff!, [0, 0, 0]) };
    return { l, prop: { p: u < 0.35 ? T : add3(palmPt(ci, l.handR!, -1), [0, hop, 0]), held: smooth((u - 0.34) / 0.03), hand: "R" } };
  }),

  // 50 hide behind back (whatever the right hand holds): start of a glance (caught!), the hands whisk round the sides to the
  //    small of the back, chest up, innocent head tilt, rocking heel-toe with a little sway (no dead hold).
  mk(50, "hide behind back", 50, ["holding", "caught! (glance)", "whisk round the sides", "hidden (chest up)", "innocent rock heel-toe"], ["speed", "exag", "posture"], (c) => {
    const { ci, s, X, u, HOLD } = M(c);
    const bz = -0.3 * s, by = ci.hipY + 0.14 * s, side = ci.sx + 0.2 * s;
    const keys: TK[] = [
      { u: 0, d: { hr: HOLD, curlR: GRIP, headRot: [0.2, 0, 0] } },
      { u: 0.14, d: { hr: add3(HOLD, [0, 0.03, 0]), curlR: GRIP, headRot: [-0.05, -0.55 * X, 0], spineRot: [0.06, -0.08, 0], hipOff: [0, 0.01, 0], squash: 0.02 }, ease: easeOut },
      { u: 0.28, d: { hr: [-side, by + 0.03 * s, 0.02 * s], hl: [side, by + 0.03 * s, 0.02 * s], curlR: GRIP, headRot: [0, -0.2, 0], spineRot: [0.02, 0, 0], elbowR: [0, 0.1, 0.1], elbowL: [0, 0.1, 0.1] }, ease: easeIn },
      { u: 0.38, d: { hr: [-0.06 * s, by, bz], hl: [0.06 * s, by + 0.01, bz], curlR: GRIP, curlL: [0.5, 0.6, 0.6, 0.65], headRot: [-0.1, 0.08, 0.16 * X], spineRot: [-0.14, 0, 0], hipOff: [0, 0.012, 0.01], squash: 0.025 }, ease: easeOut },
      { u: 0.46, d: { hr: [-0.06 * s, by, bz], hl: [0.06 * s, by + 0.01, bz], curlR: GRIP, curlL: [0.5, 0.6, 0.6, 0.65], headRot: [-0.08, 0.06, 0.12 * X], spineRot: [-0.1, 0, 0] } },
      { u: 1, d: { hr: [-0.06 * s, by, bz], hl: [0.06 * s, by + 0.01, bz], curlR: GRIP, curlL: [0.5, 0.6, 0.6, 0.65], headRot: [-0.08, 0.06, 0.12 * X], spineRot: [-0.1, 0, 0] } },
    ];
    let l = pose(c, keys, CH);
    const on = smooth((u - 0.44) / 0.1), ph = 2 * Math.PI * c.t * 0.9 * c.P.speed;
    const rock = Math.sin(ph) * on, rk = Math.max(0, rock), hl = Math.max(0, -rock);
    l = { ...l, footPitchL: (l.footPitchL ?? 0) + 0.42 * rk - 0.25 * hl, footPitchR: (l.footPitchR ?? 0) + 0.42 * rk - 0.25 * hl, toeL: (l.toeL ?? 0) - 0.35 * rk, toeR: (l.toeR ?? 0) - 0.35 * rk,
      footL: add3(l.footL!, [0, 0.03 * rk, 0]), footR: add3(l.footR!, [0, 0.03 * rk, 0]), hipOff: add3(l.hipOff!, [0, 0.03 * rk * s, 0.01 * rock]),
      headRot: add3(l.headRot!, [0, 0, Math.sin(ph * 0.5) * 0.12 * on * X]), spineRot: add3(l.spineRot!, [-0.02 * rock, 0, Math.sin(ph * 0.5) * 0.03 * on]) };
    return { l, prop: { p: palmPt(ci, l.handR!, -1), held: 1, hand: "R" } };
  }, { fix: false }),

  // 51 fumble and juggle (starts holding it in the right hand): it pops up, the left hand bats it, it flies high, the right
  //    hand lunges, it squirts out low, a dive-scoop with both hands, finally clutched to the chest (relief). The prop path is
  //    a chain of ballistic arcs between catch events; each hand chases its next catch, head and body track the object.
  mk(51, "fumble and juggle", 66, ["hold", "pop (slip)", "L bat", "high toss", "R lunge (fumble)", "low squirt", "two-hand scoop", "clutch to chest (relief)"], ["speed", "exag", "weight"], (c) => {
    const { ci, s, k, X, W, u, HOLD } = M(c);
    const w = ci.hipY + 0.2 * s;
    // events: [u, hand (R/L/B), position, apex height of the arc that LEAVES this event]
    const E: [number, "R" | "L" | "B", V3, number][] = [
      [0.1, "R", HOLD, 0.16 * s],
      [0.26, "L", [0.14 * s, w + 0.04 * s, 0.38 * s], 0.42 * s],
      [0.5, "R", [-0.14 * s, w + 0.06 * s, 0.44 * s], 0.14 * s],
      [0.68, "B", [0.03 * s, w - 0.16 * s, 0.46 * s], 0.08 * s],
      [0.8, "B", [0, ci.shY - 0.26 * s, 0.3 * s], 0],
    ];
    // prop path
    let p: V3 = HOLD;
    if (u < E[0][0]) p = HOLD;
    else {
      let i = 0; while (i < E.length - 1 && u > E[i + 1][0]) i++;
      if (i >= E.length - 1) p = E[E.length - 1][2];
      else { const [u0, , a, h] = E[i], [u1, , b] = E[i + 1], q = (u - u0) / (u1 - u0); p = [lerp(a[0], b[0], q), lerp(a[1], b[1], q) + 4 * h * q * (1 - q), lerp(a[2], b[2], q)]; }
    }
    if (u >= 0.8) p = vkey2([[0.8, E[4][2]], [0.9, add3(E[4][2], [0, -0.02 * s, -0.02 * s])], [1, E[4][2]]], u);
    // hand tracks: catch positions keyed, plus "ready" poses (palms up, chasing) in between
    const off = (q: V3, sg: number): V3 => add3(q, [sg * 0.055 * s, -0.04 * s, -0.02 * s]);
    const rest = (sg: number): V3 => [sg * (ci.sx + 0.02 * s), w - 0.04 * s, 0.3 * s];
    const HR = vkey2([[0, HOLD], [0.1, add3(HOLD, [0, 0.02 * s, 0])], [0.16, add3(HOLD, [0, -0.03 * s, 0])], [0.3, rest(-1)], [0.44, add3(E[2][2], [0, -0.06 * s, 0.02])], [0.5, off(E[2][2], -0.4)],
      [0.55, add3(E[2][2], [-0.03, -0.06 * s, 0.03])], [0.68, off(E[3][2], -1)], [0.8, off(E[4][2], -1)], [1, off(E[4][2], -1)]], u);
    const HL = vkey2([[0, [ci.sx + 0.06, ci.shY - ci.arm * 0.92, 0.03]], [0.14, rest(1)], [0.26, off(E[1][2], 0.4)], [0.3, add3(E[1][2], [0.02, 0.05 * s, 0])], [0.44, rest(1)], [0.56, add3(rest(1), [-0.04, -0.06 * s, 0.06 * s])],
      [0.68, off(E[3][2], 1)], [0.8, off(E[4][2], 1)], [1, off(E[4][2], 1)]], u);
    // body: lean toward the object (side + height), crouch for the low one
    const dx = p[0], dy = p[1] - w;
    const crouch = -nkey([{ u: 0, v: 0 }, { u: 0.2, v: 0.03 }, { u: 0.5, v: 0.05 }, { u: 0.68, v: 0.16 * k * W }, { u: 0.8, v: 0.03 }, { u: 0.9, v: 0.05 }, { u: 1, v: 0.02 }], u);
    const keys: TK[] = [{ u: 0, d: {} }, { u: 1, d: {} }];
    let l = pose(c, keys, CH);
    const lean = nkey([{ u: 0, v: 0.03 }, { u: 0.5, v: 0.16 }, { u: 0.68, v: 0.42 * X }, { u: 0.8, v: 0.0 }, { u: 0.9, v: 0.1 }, { u: 1, v: 0.06 }], u);
    const hd: V3 = [clamp(-Math.atan2(p[1] - ci.headY, Math.max(0.15, p[2])), -0.3, 0.9), clamp(Math.atan2(p[0], Math.max(0.2, p[2])) * 0.8, -0.6, 0.6), 0];
    l = { ...l, handR: HR, handL: HL, hipOff: [dx * 0.12, crouch + 0.01 * dy, 0.02 * Math.sign(lean)], spineRot: [lean, clamp(dx * 0.8, -0.3, 0.3), clamp(-dx * 0.6, -0.15, 0.15)], headRot: u > 0.86 ? v3(hd, [0.32, 0.1, 0.08], smooth((u - 0.86) / 0.08)) : hd,
      curlR: u < 0.1 || u > 0.66 ? GRIP : OPEN, curlL: u > 0.66 ? GRIP : OPEN, spreadL: u > 0.1 && u < 0.66 ? 0.9 : 0, spreadR: u > 0.1 && u < 0.66 ? 0.9 : 0,
      squash: 1 - 0.03 * Math.exp(-(((u - 0.82) / 0.03) ** 2)) };
    return { l, prop: { p, held: u < 0.12 || u > 0.79 ? 1 : 0, hand: u < 0.12 ? "R" : "both" } };
  }),

  // 52 press button / type. Button (default; args.target on a wall panel, chest height): raise the hand (index out), aim
  //    (lean in, head forward), press with a little push of the body (overshoot), release, satisfied nod, lower.
  //    args.type = true: both hands come to a desk keyboard at args.target (waist height) and type in bursts (alternating
  //    finger taps, a pause and a "read the screen" head lift between bursts), then lower.
  mk(52, "press button / type", (P, a) => (a?.type ? 84 : 42), ["raise (index out)", "aim (lean in)", "press (push)", "release", "nod", "lower"], ["speed", "exag"], (c) => {
    const { ci, s, X, u } = M(c);
    if (!c.args?.type) {
      const T = tgt(c, [-0.12 * s, ci.shY - 0.1 * s, 0.5 * s], "R"), d = nrm3(sub3(T, [-ci.sx, ci.shY, 0])), back = (r: number): V3 => add3(T, sc3(d, -r));
      const keys: TK[] = [
        { u: 0, d: {} },
        { u: 0.18, d: { hr: [-ci.sx - 0.02, ci.shY - 0.22 * s, 0.24 * s], curlR: POINT, headRot: [0.02, -0.05, 0], spineRot: [0.03, -0.05, 0] } },
        { u: 0.36, d: { hr: back(0.09 * s), curlR: POINT, headRot: [0.04, -0.12, 0], spineRot: [0.1, -0.08, 0], hipOff: [0, -0.01, 0.015] } },
        { u: 0.46, d: { hr: add3(T, sc3(d, 0.012)), curlR: POINT, headRot: [0.06, -0.12, 0], spineRot: [0.14 * X, -0.08, 0], hipOff: [0, -0.02, 0.025], squash: -0.015 }, ease: easeIn },
        { u: 0.54, d: { hr: T, curlR: POINT, headRot: [0.06, -0.12, 0], spineRot: [0.12 * X, -0.08, 0], hipOff: [0, -0.02, 0.02] } },
        { u: 0.64, d: { hr: back(0.08 * s), curlR: POINT, headRot: [0.0, -0.1, 0], spineRot: [0.04, -0.06, 0] }, ease: easeOut },
        { u: 0.76, d: { handR: [-0.02, 0.1, 0.12], curlR: RELAX, headRot: [0.18, -0.04, 0], spineRot: [0.0, -0.02, 0] } },
        { u: 0.88, d: { handR: [0, -0.01, 0.01], headRot: [-0.03, 0, 0], spineRot: [-0.02, 0, 0] }, ease: easeOut },
        { u: 1, d: {} },
      ];
      const l = pose(c, keys, CH);
      return { l, prop: { p: add3(l.handR!, sc3(d, 0.12 * s)), held: 0, hand: "R" } };
    }
    // typing
    const T = tgt(c, [0, ci.hipY + 0.24 * s, 0.4 * s], "R"), w2 = 0.1 * s;
    const on = smooth(u / 0.14) * (1 - smooth((u - 0.88) / 0.1));
    const keys: TK[] = [
      { u: 0, d: {} },
      { u: 0.14, d: { hl: [T[0] + w2, T[1] + 0.03, T[2]], hr: [T[0] - w2, T[1] + 0.03, T[2]], spineRot: [0.16, 0, 0], headRot: [0.25, 0, 0], curlL: [0.3, 0.45, 0.5, 0.55], curlR: [0.3, 0.45, 0.5, 0.55] }, ease: easeOut },
      { u: 0.86, d: { hl: [T[0] + w2, T[1] + 0.03, T[2]], hr: [T[0] - w2, T[1] + 0.03, T[2]], spineRot: [0.16, 0, 0], headRot: [0.25, 0, 0], curlL: [0.3, 0.45, 0.5, 0.55], curlR: [0.3, 0.45, 0.5, 0.55] } },
      { u: 1, d: {} },
    ];
    let l = pose(c, keys, CH);
    const t = c.t * c.P.speed, burst = Math.sin(2 * Math.PI * t / 2.6) > -0.35 ? 1 : 0;                // bursts with a pause between
    const bm = smooth((Math.sin(2 * Math.PI * t / 2.6) + 0.35) / 0.3) * on;
    const tapL = Math.max(0, Math.sin(t * 2 * Math.PI * 5.2 + noise(t * 3, 1) * 2)) ** 3 * bm, tapR = Math.max(0, Math.sin(t * 2 * Math.PI * 4.6 + 1.7 + noise(t * 3, 2) * 2)) ** 3 * bm;
    const look = (1 - bm) * on;
    const fl = (x: number): [number, number, number, number] => [0.3, 0.45 - 0.3 * x, 0.5, 0.55 + 0.2 * x];
    l = { ...l, handL: add3(l.handL!, [noise(t * 2, 4) * 0.025 * s * bm, 0.02 * s * (1 - tapL) * bm + 0.03 * look, noise(t * 1.5, 5) * 0.015 * s]),
      handR: add3(l.handR!, [noise(t * 2, 6) * 0.025 * s * bm, 0.02 * s * (1 - tapR) * bm + 0.03 * look, noise(t * 1.5, 7) * 0.015 * s]),
      curlL: tapL > 0.3 ? fl(tapL) : l.curlL, curlR: tapR > 0.3 ? fl(tapR) : l.curlR,
      headRot: add3(l.headRot!, [-0.3 * look + 0.02 * (tapL - tapR), noise(t, 8) * 0.06 * on, 0]), spineRot: add3(l.spineRot!, [-0.06 * look, 0, 0]) };
    void burst;
    return { l, prop: { p: T, held: 0, hand: "both" } };
  }),
];

// small local vector helpers
function v3m2(a: V3, b: V3, t: number): V3 { return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)]; }
function vkey2(keys: [number, V3][], u: number): V3 {
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1][0]) i++;
  const [ua, a] = keys[i], [ub, b] = keys[Math.min(i + 1, keys.length - 1)];
  if (ua === ub) return a;
  return v3m2(a, b, easeIO(clamp((u - ua) / (ub - ua))));
}
function v3(a: V3, b: V3, t: number): V3 { return v3m2(a, b, t); }
/** the character-space prop point of a hand clip at normalised time u (helper for scenes) */
export const propOf = (clipId: number, c: Ctx): PropState | null => HANDS.find((h) => h.id === clipId)?.prop(c) ?? null;
export const _unusedH = { len3, easeIn, FIST };
