// D. Reactions (clips 53-67). Every key pose is authored as offsets from stance(); hand targets that must touch the body or
// head (face, mouth, hips, elbows) are given as ABSOLUTE chest-space points built from CharInfo (headPt / torso helpers),
// then converted to offsets, so the clips fit any rigged character. Timing / 1/P.speed, depth * P.weight, rotations * P.exag.
// The helpers at the top (spec keys, headPt, footstep planner) are shared with emotion.ts.
import { Clip, CharInfo, Ctx, Delta, KeyPose, Layer, Persona, add3, backOut, clamp, easeIn, easeIO, easeOut, key, lerp, noise, smooth, stance } from "./core";
import type { V3 } from "../pose";

// ---------------------------------------------------------------- shared helpers
/** a key-pose delta that may also carry ABSOLUTE chest-space hand/elbow targets and character-space feet */
export type Spec = Delta & { hl?: V3; hr?: V3; el?: V3; er?: V3; fl?: V3; fr?: V3 };
export type SKey = { u: number; d: Spec; ease?: (t: number) => number };
const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
/** mirror a left-side point to the right side */
export const mx = (p: V3): V3 => [-p[0], p[1], p[2]];
export const absToDelta = (s: Layer, d: Spec): Delta => {
  const o: any = { ...d };
  const pairs: [keyof Spec, keyof Layer][] = [["hl", "handL"], ["hr", "handR"], ["el", "elbowL"], ["er", "elbowR"], ["fl", "footL"], ["fr", "footR"]];
  for (const [a, b] of pairs) {
    delete o[a];
    const v = d[a] as V3 | undefined;
    if (v) o[b] = add3(sub(v, s[b] as V3), (d as any)[b] ?? [0, 0, 0]);
  }
  return o;
};
export const keyS = (s: Layer, keys: SKey[], u: number): Layer => {
  // squash is interpolated here as an offset from 1 (core key() turns a squash delta into 1 + d and then adds it to the
  // default 1 again), every other channel goes through key()
  const l = key(s, keys.map((k): KeyPose => { const d: any = absToDelta(s, k.d); delete d.squash; return { u: k.u, d, ease: k.ease }; }), u, 1);
  let i = 0;
  while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  const t = a === b ? 0 : (u - a.u) / Math.max(1e-6, b.u - a.u);
  const sq = lerp(a.d.squash ?? 0, b.d.squash ?? 0, (b.ease ?? easeIO)(clamp(t)));
  return { ...l, squash: (s.squash ?? 1) + sq };
};

/** head radii (x, y, z) and the neck pivot height, from the measurements */
export const headR = (ci: CharInfo) => { const ry = Math.max(0.08, ci.H - ci.headY); return { rx: ry * 0.92, ry, rz: ry * 0.86, nY: ci.shY + (ci.headY - ci.shY) * 0.2 }; };
/** a point on (or margin m outside) the head surface along direction dir (head-local, +z = face), in chest rest space,
 *  for a head rotated by pitch (x, + = nod down) and yaw (y, + = to own left) */
export const headPt = (ci: CharInfo, pitch: number, yaw: number, dir: V3, m = 0.04): V3 => {
  const { rx, ry, rz, nY } = headR(ci);
  const n = Math.hypot(...dir) || 1, d: V3 = [dir[0] / n, dir[1] / n, dir[2] / n];
  let x = d[0] * (rx + m), y = d[1] * (ry + m) + (ci.headY - nY), z = d[2] * (rz + m);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  [y, z] = [y * cp - z * sp, y * sp + z * cp];
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  [x, z] = [x * cy + z * sy, -x * sy + z * cy];
  return [x, nY + y, z];
};
/** torso front clearance (chest-space z of a hand resting just in front of the chest) */
export const front = (ci: CharInfo) => ci.sx * 1.25 + 0.05;
/** hip half-width for hands that rest on the hips / belly sides (pear bodies are wider than the shoulders) */
export const hipW = (ci: CharInfo) => Math.max(ci.hx * 2.6, ci.sx * 1.15);
/** small continuous drift so held poses never go dead */
export const drift = (c: Ctx, l: Layer, a = 1): Layer => {
  const t = c.t, s = (c.args?.seed ?? 0) + 0.37;
  return { ...l,
    spineRot: add3(l.spineRot ?? [0, 0, 0], [noise(t * 0.9, s) * 0.012 * a, noise(t * 0.7, s + 2) * 0.02 * a, noise(t * 0.6, s + 4) * 0.01 * a]),
    headRot: add3(l.headRot ?? [0, 0, 0], [noise(t * 1.1, s + 5) * 0.02 * a, noise(t * 0.8, s + 6) * 0.03 * a, noise(t * 0.9, s + 7) * 0.015 * a]),
    handL: add3(l.handL ?? [0, 0, 0], [0, noise(t * 1.3, s + 8) * 0.006 * a, noise(t * 1.2, s + 9) * 0.006 * a]),
    handR: add3(l.handR ?? [0, 0, 0], [0, noise(t * 1.25, s + 10) * 0.006 * a, noise(t * 1.15, s + 11) * 0.006 * a]),
  };
};
/** fast tremble (shock, fear, sobbing) */
export const tremble = (t: number, amp: number, seed = 0) => Math.sin(t * 2 * Math.PI * 11 + seed) * 0.6 * amp + noise(t * 18, seed) * 0.4 * amp;
export const legK = (ci: CharInfo) => ci.leg / 0.6;
/** loop phase 0..1 from the clip-local frame */
export const phaseOf = (c: Ctx, cycle: number) => { const n = Math.max(1, Math.round(cycle / c.P.speed)); return ((c.f / n) % 1 + 1) % 1; };

export const FIST: [number, number, number, number] = [0.9, 0.95, 0.95, 1];
export const OPEN: [number, number, number, number] = [0, 0, 0.02, 0.05];
export const RELAX: [number, number, number, number] = [0.2, 0.25, 0.3, 0.35];

type Builder = (c: Ctx, s: Layer, X: number, W: number) => SKey[];
/** one-shot clip from key poses (X = P.exag, W = P.weight); post() adds procedural layers (tremble, root arcs) */
export const oneShot = (o: { id: number; name: string; cat: string; n: number; keys: string[]; params: (keyof Persona)[]; blendIn?: number; blendOut?: number; travel?: boolean },
  build: Builder, post?: (c: Ctx, l: Layer, s: Layer) => Layer, driftAmt = 1): Clip => ({
  id: o.id, name: o.name, cat: o.cat, frames: (P) => Math.round(o.n / P.speed), loop: false, blendIn: o.blendIn ?? 6, blendOut: o.blendOut ?? 8,
  keys: o.keys, params: o.params, travel: o.travel,
  eval: (c) => { const s = stance(c.ci, c.P); let l = keyS(s, build(c, s, c.P.exag, c.P.weight), c.u); l = drift(c, l, driftAmt); return post ? post(c, l, s) : l; },
});
/** looping clip: keys over phase 0..1 (first and last key must match) */
export const loopClip = (o: { id: number; name: string; cat: string; n: number; keys: string[]; params: (keyof Persona)[]; blendIn?: number; blendOut?: number; travel?: boolean },
  build: Builder, post?: (c: Ctx, l: Layer, s: Layer, ph: number) => Layer, driftAmt = 1): Clip => ({
  id: o.id, name: o.name, cat: o.cat, frames: (P) => Math.round(o.n / P.speed), loop: true, blendIn: o.blendIn ?? 8, blendOut: o.blendOut ?? 8,
  keys: o.keys, params: o.params, travel: o.travel,
  eval: (c) => { const s = stance(c.ci, c.P), ph = phaseOf(c, o.n); let l = keyS(s, build(c, s, c.P.exag, c.P.weight), ph); l = drift(c, l, driftAmt); return post ? post(c, l, s, ph) : l; },
});

// ---------------------------------------------------------------- footstep planner (planted feet through turns)
export type FP = { x: number; z: number; yaw: number };
export type Step = { foot: 0 | 1; b0: number; b1: number; to: FP };
const rotY = (x: number, z: number, a: number): [number, number] => [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];
/** footprint for a foot at lateral offset lat / forward offset fwd in a frame at (ox, oz) facing yaw */
export const fp = (ox: number, oz: number, yaw: number, lat: number, fwd: number): FP => { const [x, z] = rotY(lat, fwd, yaw); return { x: ox + x, z: oz + z, yaw }; };
/** world foot state at beat b: planted on its last footprint, or swinging (eased, lifted) between two */
export const footAt = (start: FP, steps: Step[], foot: 0 | 1, b: number) => {
  let cur = start;
  for (const st of steps) {
    if (st.foot !== foot) continue;
    if (b >= st.b1) { cur = st.to; continue; }
    if (b > st.b0) {
      const w = (b - st.b0) / (st.b1 - st.b0), e = lerp(w, easeIO(w), 0.6);
      return { x: lerp(cur.x, st.to.x, e), z: lerp(cur.z, st.to.z, e), yaw: lerp(cur.yaw, st.to.yaw, e), lift: Math.sin(Math.PI * w), w };
    }
    break;
  }
  return { ...cur, lift: 0, w: -1 };
};
/** character-space feet + root from planned footsteps. Root = midpoint of the feet, yaw = mean foot yaw. */
export const plannedFeet = (ci: CharInfo, starts: [FP, FP], steps: Step[], b: number, lift: number) => {
  const L = footAt(starts[0], steps, 0, b), R = footAt(starts[1], steps, 1, b);
  const rx = (L.x + R.x) / 2, rz = (L.z + R.z) / 2, ry = (L.yaw + R.yaw) / 2;
  const loc = (f: typeof L, sgn: number): { p: V3; yaw: number } => {
    const [x, z] = rotY(f.x - rx, f.z - rz, -ry);
    return { p: [x + sgn * 0, ci.ankle + f.lift * lift, z], yaw: f.yaw - ry };
  };
  return { L, R, fl: loc(L, 1), fr: loc(R, -1), root: [rx, 0, rz, ry] as [number, number, number, number] };
};

const CAT = "D. Reactions";
const P_ALL: (keyof Persona)[] = ["speed", "weight", "exag", "posture"];

// ---------------------------------------------------------------- clips
export const REACTIONS: Clip[] = [
  // 53 double take: glance, look away, anticipate, SNAP back (overshoot), head jerks forward toward the thing, settle staring
  oneShot({ id: 53, name: "double take", cat: CAT, n: 54, keys: ["glance", "look away (casual)", "anticipate (dip)", "snap back (overshoot)", "head jerk forward", "settle staring"], params: P_ALL },
    (c, s, X, W) => { const ci = c.ci;
      return [
        { u: 0, d: {} },
        { u: 0.14, d: { headRot: [0, 0.45 * X, 0], spineRot: [0, 0.08 * X, 0] } },
        { u: 0.32, d: { headRot: [0.04, -0.08 * X, 0.04], spineRot: [0, -0.03, 0] } },
        { u: 0.42, d: { headRot: [0.2 * X, -0.18 * X, 0], spineRot: [0.06, -0.06, 0], hipOff: [0, -0.025 * W, 0], squash: -0.03 }, ease: easeIn },
        { u: 0.5, d: { headRot: [-0.28 * X, 0.85 * X, -0.1], spineRot: [-0.16 * X, 0.32 * X, 0], hipOff: [0, 0.02, -0.02], squash: 0.05,
          hl: [ci.sx + 0.14, ci.shY - 0.42, 0.12], hr: [-ci.sx - 0.18, ci.shY - 0.4, 0.14], curlL: OPEN, curlR: OPEN, spreadL: 0.8, spreadR: 0.8 }, ease: easeOut },
        { u: 0.6, d: { headRot: [0.12 * X, 0.62 * X, 0], spineRot: [0.14 * X, 0.26 * X, 0], hipOff: [0, -0.01, 0.03],
          hl: [ci.sx + 0.1, ci.shY - 0.48, 0.1], hr: [-ci.sx - 0.12, ci.shY - 0.46, 0.12], curlL: OPEN, curlR: OPEN }, ease: easeOut },
        { u: 0.74, d: { headRot: [-0.06 * X, 0.7 * X, 0], spineRot: [0.02, 0.28 * X, 0], hl: [ci.sx + 0.08, ci.shY - 0.52, 0.07], hr: [-ci.sx - 0.1, ci.shY - 0.5, 0.08] }, ease: backOut },
        { u: 1, d: { headRot: [0.0, 0.66 * X, 0.03], spineRot: [0.03, 0.27 * X, 0], hl: [ci.sx + 0.08, ci.shY - 0.55, 0.06], hr: [-ci.sx - 0.09, ci.shY - 0.54, 0.06] } },
      ]; }),

  // 54 flinch: reflex, no anticipation: shoulders up, head ducks and turns away, hands snap up, then recover with overshoot
  oneShot({ id: 54, name: "flinch", cat: CAT, n: 28, keys: ["hit (no anticipation)", "flinch (duck, turn away, hands up)", "hold (trembling)", "recover"], params: P_ALL, blendIn: 2 },
    (c, s, X, W) => { const ci = c.ci, fz = front(ci);
      const guard: Spec = { headRot: [0.3 * X, -0.45 * X, 0.12], spineRot: [0.12 * X, -0.25 * X, 0.08], hipOff: [0, -0.04 * W, -0.03], squash: -0.05,
        hl: [ci.sx * 0.7, ci.shY - 0.08, fz + 0.06], hr: [-ci.sx * 0.2, ci.shY - 0.02, fz + 0.12], el: [ci.sx + 0.3, ci.shY - 0.5, 0.2], er: [-ci.sx - 0.3, ci.shY - 0.5, 0.2],
        curlL: [0.3, 0.5, 0.55, 0.6], curlR: [0.2, 0.3, 0.35, 0.4], footR: [0, 0, -0.04] };
      return [
        { u: 0, d: {} },
        { u: 0.16, d: guard, ease: easeOut },
        { u: 0.45, d: { ...guard, headRot: [0.26 * X, -0.4 * X, 0.1], hipOff: [0, -0.035 * W, -0.03] } },
        { u: 0.75, d: { headRot: [-0.04, -0.08, 0], spineRot: [-0.03, -0.05, 0], footR: [0, 0, -0.04] }, ease: easeOut },
        { u: 1, d: { footR: [0, 0, -0.04] }, ease: backOut },
      ]; },
    (c, l) => { const tr = tremble(c.t, 0.012 * (c.u > 0.15 && c.u < 0.6 ? 1 : 0)); return { ...l, headRot: add3(l.headRot!, [tr, tr * 0.6, 0]) }; }),

  // 55 recoil: jerk back from something in front: torso whips back, hands up palms out, a catch step back, settle
  oneShot({ id: 55, name: "recoil", cat: CAT, n: 38, keys: ["tiny lean in", "jerk back (hands up, palms out)", "catch step back", "overshoot forward", "settle wary"], params: P_ALL, travel: true },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci);
      const palms: Spec = { hl: [ci.sx + 0.04, ci.shY - 0.1, front(ci) + 0.08], hr: [-ci.sx - 0.04, ci.shY - 0.08, front(ci) + 0.1], el: [ci.sx + 0.4, ci.shY - 0.45, 0], er: [-ci.sx - 0.4, ci.shY - 0.45, 0],
        curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1, handDirL: [0.1, 1, -0.15], handDirR: [-0.1, 1, -0.15] };
      return [
        { u: 0, d: {} },
        { u: 0.1, d: { spineRot: [0.06, 0, 0], headRot: [0.05, 0, 0] } },
        { u: 0.26, d: { ...palms, spineRot: [-0.4 * X, 0.05, 0], headRot: [-0.22 * X, 0, 0.05], hipOff: [0, -0.02, -0.03], footR: [0, 0.07 * k, -0.08 * k], squash: 0.03 }, ease: easeOut },
        { u: 0.42, d: { ...palms, spineRot: [-0.3 * X, 0.04, 0], headRot: [-0.14 * X, 0, 0.04], hipOff: [0, -0.05 * W, -0.05], footR: [0, 0, -0.2 * k], squash: -0.04 }, ease: easeIn },
        { u: 0.62, d: { ...palms, spineRot: [0.06 * X, 0.02, 0], headRot: [0.05, 0, 0], hipOff: [0, -0.03 * W, -0.06], footR: [0, 0, -0.2 * k] }, ease: easeOut },
        { u: 1, d: { spineRot: [-0.08, 0, 0], headRot: [-0.05, 0, 0], hipOff: [0, -0.015, -0.06], footR: [0, 0, -0.2 * k], footL: [0, 0, 0.0],
          hl: [ci.sx + 0.08, ci.shY - ci.arm * 0.62, front(ci) * 0.6], hr: [-ci.sx - 0.08, ci.shY - ci.arm * 0.6, front(ci) * 0.65], el: [ci.sx + 0.4, ci.shY - 0.4, -0.3], er: [-ci.sx - 0.4, ci.shY - 0.4, -0.3],
          curlL: [0.2, 0.2, 0.25, 0.3], curlR: [0.2, 0.2, 0.25, 0.3] }, ease: backOut },
      ]; }),

  // 56 jump scare: contract, LEAP straight up (stretched, legs tucked, arms flailing), land in a squash, overshoot, settle crouched
  oneShot({ id: 56, name: "jump scare", cat: CAT, n: 42, keys: ["contract (squash)", "leap (stretch, arms up)", "flail at apex", "land (squash)", "overshoot", "settle (wide-eyed crouch)"], params: ["speed", "weight", "bounce", "exag"], blendIn: 2 },
    (c, s, X, W) => { const ci = c.ci;
      // hands flung up and OUT, kept clear of a big head / hat (x from the head radius, height within arm reach)
      const xo = Math.max(ci.sx + 0.32, headR(ci).rx + 0.26), dx = xo - ci.sx, hy = (r: number) => Math.sqrt(Math.max(0.01, (ci.arm * r) ** 2 - dx * dx - 0.01));
      const up = (a: number): Spec => ({ hl: [xo, ci.shY + hy(0.9) * 0.85 + a, 0.08], hr: [-xo - 0.02, ci.shY + hy(0.9) * 0.75 - a, 0.12], el: [ci.sx + 0.6, ci.shY, -0.2], er: [-ci.sx - 0.6, ci.shY, -0.2], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 });
      return [
        { u: 0, d: {} },
        { u: 0.08, d: { squash: -0.1, hipOff: [0, -0.05 * W, 0], spineRot: [0.15, 0, 0], headRot: [0.15, 0, 0], hl: [ci.sx + 0.05, ci.shY - 0.4, 0.12], hr: [-ci.sx - 0.05, ci.shY - 0.4, 0.12] }, ease: easeOut },
        { u: 0.22, d: { ...up(0.05), squash: 0.14, spineRot: [-0.25 * X, 0, 0], headRot: [-0.3 * X, 0, 0], footL: [0.02, 0.1, -0.05], footR: [-0.02, 0.14, -0.08], footPitchL: 0.6, footPitchR: 0.6 }, ease: easeOut },
        { u: 0.4, d: { ...up(-0.08), squash: 0.06, spineRot: [-0.15 * X, 0.1, 0.06], headRot: [-0.2 * X, 0.15, 0], footL: [0.03, 0.12, 0.02], footR: [-0.03, 0.08, -0.04], footPitchL: 0.3, footPitchR: 0.4 } },
        { u: 0.56, d: { squash: -0.16, hipOff: [0, -0.12 * W, 0.0], spineRot: [0.3 * X, 0, 0], headRot: [-0.1, 0, 0], hl: [ci.sx + 0.3, ci.shY - 0.2, 0.1], hr: [-ci.sx - 0.3, ci.shY - 0.2, 0.1], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1, footL: [0.03, 0, 0], footR: [-0.03, 0, 0] }, ease: easeIn },
        { u: 0.7, d: { squash: 0.03, hipOff: [0, -0.03 * W, 0], spineRot: [-0.05, 0, 0], headRot: [-0.12, 0, 0], hl: [ci.sx + 0.18, ci.shY - 0.38, 0.12], hr: [-ci.sx - 0.18, ci.shY - 0.38, 0.12], footL: [0.03, 0, 0], footR: [-0.03, 0, 0] }, ease: easeOut },
        { u: 1, d: { squash: -0.02, hipOff: [0, -0.06 * W, 0], spineRot: [0.12, 0, 0], headRot: [-0.04, 0, 0], hl: [ci.sx + 0.12, ci.shY - 0.42, 0.14], hr: [-ci.sx - 0.12, ci.shY - 0.42, 0.14],
          curlL: [0.15, 0.2, 0.25, 0.3], curlR: [0.15, 0.2, 0.25, 0.3], footL: [0.03, 0, 0], footR: [-0.03, 0, 0] }, ease: backOut },
      ]; },
    (c, l) => { // ballistic root arc between take-off (0.12) and landing (0.56), arms flail while airborne
      const u = c.u, a = clamp((u - 0.12) / 0.44), h = 0.32 * legK(c.ci) * c.P.bounce * 4 * a * (1 - a);
      const fl = a > 0 && a < 1 ? Math.sin(c.t * 26) * 0.08 * Math.sin(Math.PI * a) : 0;
      return { ...l, root: [0, h, 0, 0], handL: add3(l.handL!, [0, fl, fl * 0.5]), handR: add3(l.handR!, [0, -fl, -fl * 0.5]) }; }),

  // 57 freeze in shock: stiffen tall, fingers splay, then hold with a fine tremble and a slow creeping rise (never dead)
  oneShot({ id: 57, name: "freeze in shock", cat: CAT, n: 50, keys: ["sharp inhale", "stiffen (tall, fingers splayed)", "tremble hold", "creeping rise"], params: ["speed", "exag"], blendIn: 3 },
    (c, s, X) => { const ci = c.ci;
      const stiff: Spec = { squash: 0.04, hipOff: [0, 0.012, -0.01], spineRot: [-0.12 * X, 0, 0], headRot: [-0.1 * X, 0, 0], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1,
        hl: [ci.sx + 0.16, ci.shY - ci.arm * 0.86, 0.02], hr: [-ci.sx - 0.16, ci.shY - ci.arm * 0.86, 0.02], footPitchL: 0.04, footPitchR: 0.04 };
      return [
        { u: 0, d: {} },
        { u: 0.08, d: { squash: -0.02, headRot: [0.06, 0, 0], spineRot: [0.04, 0, 0] } },
        { u: 0.2, d: stiff, ease: easeOut },
        { u: 0.6, d: { ...stiff, spineRot: [-0.14 * X, 0, 0], headRot: [-0.12 * X, 0.02, 0], hl: [ci.sx + 0.18, ci.shY - ci.arm * 0.84, 0.03], hr: [-ci.sx - 0.18, ci.shY - ci.arm * 0.84, 0.03] } },
        { u: 1, d: { ...stiff, squash: 0.05, spineRot: [-0.16 * X, 0, 0.02], headRot: [-0.15 * X, 0.03, 0], hipOff: [0, 0.016, -0.012], hl: [ci.sx + 0.2, ci.shY - ci.arm * 0.82, 0.04], hr: [-ci.sx - 0.2, ci.shY - ci.arm * 0.82, 0.04] } },
      ]; },
    (c, l) => { const on = smooth((c.u - 0.15) / 0.1), a = 0.01 * on * c.P.exag;
      const tr = tremble(c.t, a), tr2 = tremble(c.t + 0.13, a, 3);
      return { ...l, headRot: add3(l.headRot!, [tr * 0.8, tr2, 0]), spineRot: add3(l.spineRot!, [tr2 * 0.3, 0, tr * 0.3]),
        handL: add3(l.handL!, [tr * 0.6, tr2 * 0.6, 0]), handR: add3(l.handR!, [tr2 * 0.6, tr * 0.6, 0]) }; }, 0.3),

  // 58 slump: little hopeful lift, then the body gives up: spine rolls forward, head drops, arms hang heavy, knees soften
  oneShot({ id: 58, name: "slump", cat: CAT, n: 44, keys: ["small lift (hope)", "give up (fall)", "overshoot down", "settle slumped"], params: ["speed", "weight", "exag", "posture"] },
    (c, s, X, W) => { const ci = c.ci;
      const slump = (k: number): Spec => ({ spineRot: [0.42 * X * k, 0, 0.04], headRot: [0.35 * X * k, 0, 0.08 * k], hipOff: [0, -0.05 * W * k, -0.02], squash: -0.03 * k,
        hl: [ci.sx + 0.03, ci.shY - ci.arm * 0.97, 0.12 * k], hr: [-ci.sx - 0.03, ci.shY - ci.arm * 0.97, 0.12 * k], curlL: [0.05, 0.1, 0.1, 0.15], curlR: [0.05, 0.1, 0.1, 0.15],
        el: [ci.sx + 0.4, ci.shY - 0.3, 0.2], er: [-ci.sx - 0.4, ci.shY - 0.3, 0.2] });
      return [
        { u: 0, d: {} },
        { u: 0.18, d: { spineRot: [-0.06, 0, 0], headRot: [-0.08, 0, 0], squash: 0.02, hipOff: [0, 0.006, 0] } },
        { u: 0.5, d: slump(1.12), ease: easeIn },
        { u: 0.68, d: slump(0.92), ease: easeOut },
        { u: 1, d: slump(1), ease: easeIO },
      ]; }),

  // 59 facepalm: hand arcs up and out, SLAPS onto the face as the head drops to meet it, rubs down, hand lowers
  oneShot({ id: 59, name: "facepalm", cat: CAT, n: 60, keys: ["see it (head back)", "arm arcs up", "slap (head drops into hand)", "hold (slow head shake)", "drag down", "lower"], params: P_ALL },
    (c, s, X, W) => { const ci = c.ci; const hp = 0.38 * X;
      const onFace = (pitch: number, yaw: number, dy: number): V3 => add3(headPt(ci, pitch, yaw, [-0.05, 0.15 + dy, 1], 0.05), [-0.02, 0, 0]);
      const handF: Spec = { er: [-ci.sx - 0.35, ci.shY - 0.6, 0.15], curlR: [0.1, 0.15, 0.2, 0.25], handDirR: [0.25, 1, 0.1] };
      return [
        { u: 0, d: {} },
        { u: 0.12, d: { headRot: [-0.12, 0, 0], spineRot: [-0.04, 0, 0] } },
        { u: 0.3, d: { headRot: [-0.05, 0, 0.04], hr: [-ci.sx - 0.28, ci.shY - 0.05, 0.25], er: [-ci.sx - 0.4, ci.shY - 0.45, -0.1], curlR: OPEN }, ease: easeIO },
        { u: 0.4, d: { ...handF, headRot: [hp, 0, 0.05], spineRot: [0.14 * X, 0, 0], hipOff: [0, -0.025 * W, 0], hr: onFace(hp, 0, 0), squash: -0.03 }, ease: easeIn },
        { u: 0.48, d: { ...handF, headRot: [hp + 0.08, 0, 0.06], spineRot: [0.18 * X, 0, 0], hipOff: [0, -0.03 * W, 0], hr: onFace(hp + 0.08, 0, 0) }, ease: easeOut },
        { u: 0.6, d: { ...handF, headRot: [hp, 0.16, 0.05], spineRot: [0.15 * X, 0.04, 0], hr: onFace(hp, 0.16, 0) } },
        { u: 0.7, d: { ...handF, headRot: [hp, -0.16, 0.05], spineRot: [0.15 * X, -0.04, 0], hr: onFace(hp, -0.16, 0) } },
        { u: 0.82, d: { ...handF, headRot: [hp * 0.7, 0, 0.03], spineRot: [0.1 * X, 0, 0], hr: onFace(hp * 0.7, 0, -0.55), handDirR: [0.3, 1, 0.3] } },
        { u: 1, d: { headRot: [0.12, 0, 0.04], spineRot: [0.06, 0, 0], hr: [-ci.sx - 0.08, ci.shY - ci.arm * 0.88, 0.1] }, ease: easeIO },
      ]; }),

  // 60 head shake: small dip, three "no" swings that decay, spine counter-twists
  oneShot({ id: 60, name: "head shake", cat: CAT, n: 34, keys: ["dip", "no (left)", "no (right)", "no (small)", "settle"], params: ["speed", "exag"] },
    (c) => [{ u: 0, d: {} }, { u: 0.12, d: { headRot: [0.12, 0, 0], spineRot: [0.03, 0, 0] } }, { u: 1, d: { headRot: [0.08, 0, 0], spineRot: [0.02, 0, 0] } }],
    (c, l) => { const u = c.u, env = smooth(u / 0.12) * (1 - smooth((u - 0.6) / 0.4)), y = Math.sin((u - 0.08) * Math.PI * 2 * 3) * 0.42 * c.P.exag * env * (1 - 0.4 * u);
      return { ...l, headRot: add3(l.headRot!, [Math.abs(y) * 0.08, y, -y * 0.1]), spineRot: add3(l.spineRot!, [0, -y * 0.12, 0]) }; }),

  // 61 nod: up (anticipation), deep nod down, small rebound, second nod, settle
  oneShot({ id: 61, name: "nod", cat: CAT, n: 26, keys: ["chin up (anticipation)", "nod down", "rebound", "second nod", "settle"], params: ["speed", "exag"] },
    (c, s, X) => [
      { u: 0, d: {} },
      { u: 0.14, d: { headRot: [-0.12 * X, 0, 0], spineRot: [-0.02, 0, 0] } },
      { u: 0.36, d: { headRot: [0.36 * X, 0, 0.03], spineRot: [0.05, 0, 0] }, ease: easeOut },
      { u: 0.56, d: { headRot: [-0.05 * X, 0, 0.02] } },
      { u: 0.74, d: { headRot: [0.24 * X, 0, 0.02], spineRot: [0.03, 0, 0] } },
      { u: 1, d: { headRot: [0.03, 0, 0] }, ease: backOut },
    ]),

  // 62 shrug: dip, shoulders/hands come up and out palms up, head tilts, brief hold, drop with a bounce
  oneShot({ id: 62, name: "shrug", cat: CAT, n: 40, keys: ["dip", "shrug (palms up, head tilt)", "hold", "drop", "settle"], params: P_ALL },
    (c, s, X, W) => { const ci = c.ci;
      const sh: Spec = { hl: [ci.sx + 0.24 * X, ci.shY - 0.42, 0.24], hr: [-ci.sx - 0.24 * X, ci.shY - 0.42, 0.24], el: [ci.sx + 0.25, ci.shY - 0.6, -0.15], er: [-ci.sx - 0.25, ci.shY - 0.6, -0.15],
        handDirL: [0.45, 0.1, 1], handDirR: [-0.45, 0.1, 1], thumbL: [1, 0.2, 0], thumbR: [-1, 0.2, 0], curlL: [0.05, 0.1, 0.15, 0.2], curlR: [0.05, 0.1, 0.15, 0.2], spreadL: 0.4, spreadR: 0.4,
        headRot: [-0.04, 0.05, 0.22 * X], spineRot: [-0.05, 0, -0.03], squash: 0.04, hipOff: [0, 0.008, 0] };
      return [
        { u: 0, d: {} },
        { u: 0.14, d: { squash: -0.03, hipOff: [0, -0.02 * W, 0], headRot: [0.06, 0, 0] } },
        { u: 0.34, d: sh, ease: easeOut },
        { u: 0.6, d: { ...sh, headRot: [-0.02, 0.08, 0.25 * X], hl: add3(sh.hl!, [0.02, 0.02, 0]), hr: add3(sh.hr!, [-0.02, 0.02, 0]) } },
        { u: 0.78, d: { squash: -0.02, hipOff: [0, -0.015 * W, 0], headRot: [0.04, 0.03, 0.04] }, ease: easeIn },
        { u: 1, d: {}, ease: backOut },
      ]; }),

  // 63 cross arms: weight shift, arms arc up and fold (left forearm over right), chin up, settle with a small jiggle
  oneShot({ id: 63, name: "cross arms", cat: CAT, n: 38, keys: ["weight shift", "arms rise", "fold (overshoot)", "settle (chin up)"], params: ["speed", "exag", "posture"] },
    (c, s, X) => { const fold = crossPose(c.ci);
      return [
        { u: 0, d: {} },
        { u: 0.2, d: { hipOff: [0.025, -0.01, 0], spineRot: [0.03, 0, 0.03], hl: [c.ci.sx + 0.18, c.ci.shY - 0.5, 0.18], hr: [-c.ci.sx - 0.18, c.ci.shY - 0.5, 0.18] } },
        { u: 0.55, d: { ...fold, hipOff: [0.03, -0.012, 0], spineRot: [-0.1 * X, 0, 0.02], headRot: [-0.14 * X, 0.05, -0.08], squash: 0.02 }, ease: easeOut },
        { u: 1, d: { ...fold, hipOff: [0.03, -0.01, 0], spineRot: [-0.06 * X, 0, 0.02], headRot: [-0.1 * X, 0.08, -0.06] }, ease: backOut },
      ]; }),

  // 64 hands on hips: step a little wider, hands arc out and land on the hips (elbows out), chest up
  oneShot({ id: 64, name: "hands on hips", cat: CAT, n: 36, keys: ["widen stance (step)", "arms arc out", "plant on hips", "settle (chest up)"], params: ["speed", "exag", "posture", "weight"] },
    (c, s, X, W) => { const ci = c.ci, hip = hipsPose(ci);
      return [
        { u: 0, d: {} },
        { u: 0.18, d: { hipOff: [-0.02, -0.01, 0], footL: [0.04, 0.05, 0.01] } },
        { u: 0.34, d: { hipOff: [0, -0.02 * W, 0], footL: [0.06, 0, 0.01], hl: [ci.sx + 0.32, ci.shY - 0.35, 0.05], hr: [-ci.sx - 0.32, ci.shY - 0.35, 0.05], curlL: OPEN, curlR: OPEN } },
        { u: 0.58, d: { ...hip, footL: [0.06, 0, 0.01], hipOff: [0, -0.012, 0.01], spineRot: [-0.13 * X, 0, 0], headRot: [-0.12 * X, 0, 0], squash: 0.025 }, ease: easeOut },
        { u: 1, d: { ...hip, footL: [0.06, 0, 0.01], hipOff: [0, -0.01, 0.01], spineRot: [-0.09 * X, 0, 0], headRot: [-0.08 * X, 0, 0.03] }, ease: backOut },
      ]; }),

  // 65 gasp: sharp inhale (chest up, head back), one hand flies to the mouth, the other to the chest, hold, ease off
  oneShot({ id: 65, name: "gasp with hand to mouth", cat: CAT, n: 44, keys: ["inhale (chest up, head back)", "hand to mouth (overshoot)", "other hand to chest", "hold", "ease"], params: P_ALL, blendIn: 3 },
    (c, s, X, W) => { const ci = c.ci; const hp = -0.12 * X;
      const mouth = (p: number): V3 => add3(headPt(ci, p, 0, [0.1, -0.5, 1], 0.06), [0.0, 0, 0]);
      const g: Spec = { el: [ci.sx + 0.3, ci.shY - 0.6, 0.2], er: [-ci.sx - 0.35, ci.shY - 0.5, 0.05], curlL: [0.2, 0.15, 0.2, 0.3], curlR: [0.3, 0.3, 0.35, 0.4], handDirL: [-0.25, 1, 0.15], spreadL: 0.3 };
      return [
        { u: 0, d: {} },
        { u: 0.14, d: { spineRot: [-0.16 * X, 0, 0], headRot: [-0.2 * X, 0, 0], squash: 0.04, hipOff: [0, 0.01, -0.015], hl: [ci.sx + 0.12, ci.shY - 0.45, 0.16], hr: [-ci.sx - 0.1, ci.shY - 0.5, 0.1], curlL: OPEN, curlR: OPEN }, ease: easeOut },
        { u: 0.3, d: { ...g, spineRot: [-0.12 * X, 0, 0], headRot: [hp, 0, 0], squash: 0.03, hipOff: [0, 0.006, -0.02], hl: mouth(hp), hr: [-ci.sx - 0.12, ci.shY - 0.45, 0.16] }, ease: easeOut },
        { u: 0.42, d: { ...g, spineRot: [-0.06 * X, 0, 0], headRot: [hp * 0.6, 0, 0.03], squash: 0.02, hipOff: [0, 0, -0.02], hl: mouth(hp * 0.6), hr: [-ci.sx * 0.35, ci.shY - 0.2, front(ci) + 0.02] }, ease: backOut },
        { u: 0.8, d: { ...g, spineRot: [-0.04 * X, 0, 0], headRot: [hp * 0.4, 0.05, 0.05], squash: 0.01, hipOff: [0, -0.005, -0.02], hl: mouth(hp * 0.4), hr: [-ci.sx * 0.35, ci.shY - 0.22, front(ci) + 0.02] } },
        { u: 1, d: { ...g, spineRot: [0.02, 0, 0], headRot: [0.02, 0.05, 0.04], hipOff: [0, -0.01, -0.01], hl: add3(mouth(0.02), [0.02, -0.12, 0.04]), hr: [-ci.sx * 0.45, ci.shY - 0.26, front(ci) + 0.02] }, ease: easeIO },
      ]; }),

  // 66 cower: flinch, then curl down into a crouch with both hands over the head, knees bent, trembling
  oneShot({ id: 66, name: "cower", cat: CAT, n: 46, keys: ["flinch", "drop (crouch)", "hands over head", "tremble hold"], params: ["speed", "weight", "exag"], blendIn: 3 },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci); const hp = 0.45;
      const crouch = (d: number, dy = 0): Spec => ({ hipOff: [0, -0.2 * k * d * W - dy, -0.08 * d], spineRot: [0.55 * X * d, 0, 0], headRot: [hp, 0, 0], squash: -0.04 * d,
        hl: headPt(ci, hp, 0, [0.55, 0.75, 0.55], 0.06), hr: headPt(ci, hp, 0, [-0.55, 0.72, 0.6], 0.06), el: [ci.sx + 0.3, ci.shY - 0.1, 0.6], er: [-ci.sx - 0.3, ci.shY - 0.1, 0.6],
        curlL: [0.3, 0.35, 0.4, 0.45], curlR: [0.3, 0.35, 0.4, 0.45], kneeL: [0.1, 0, 0], kneeR: [-0.1, 0, 0], footL: [0.02, 0, 0], footR: [-0.02, 0, 0] });
      return [
        { u: 0, d: {} },
        { u: 0.12, d: { spineRot: [0.15, 0, 0], headRot: [0.25, -0.2, 0], squash: -0.04, hipOff: [0, -0.03, 0], hl: [ci.sx + 0.1, ci.shY - 0.2, 0.2], hr: [-ci.sx - 0.05, ci.shY - 0.15, 0.24] }, ease: easeOut },
        { u: 0.36, d: crouch(1.08), ease: easeIn },
        { u: 0.5, d: crouch(0.98), ease: easeOut },
        { u: 1, d: crouch(1.02, 0.005) },
      ]; },
    (c, l) => { const a = 0.012 * smooth((c.u - 0.35) / 0.15) * c.P.exag, tr = tremble(c.t, a), tr2 = tremble(c.t + 0.07, a, 2);
      return { ...l, spineRot: add3(l.spineRot!, [tr, 0, tr2 * 0.5]), handL: add3(l.handL!, [0, tr2 * 0.4, 0]), handR: add3(l.handR!, [0, tr * 0.4, 0]), hipOff: add3(l.hipOff!, [tr2 * 0.15, 0, 0]) }; }),

  // 67 deflate: big proud inhale (stretch), then all the air leaks out: long squash, shoulders roll, head sinks, arms hang
  oneShot({ id: 67, name: "deflate", cat: CAT, n: 54, keys: ["big inhale (stretch)", "hold full", "leak out (squash)", "overshoot", "settle deflated"], params: ["speed", "weight", "exag", "bounce"] },
    (c, s, X, W) => { const ci = c.ci;
      const full: Spec = { squash: 0.07, spineRot: [-0.2 * X, 0, 0], headRot: [-0.16 * X, 0, 0], hipOff: [0, 0.012, 0], breathe: 1,
        hl: [ci.sx + 0.14, ci.shY - ci.arm * 0.82, 0.0], hr: [-ci.sx - 0.14, ci.shY - ci.arm * 0.82, 0.0], curlL: [0.4, 0.5, 0.55, 0.6], curlR: [0.4, 0.5, 0.55, 0.6] };
      const flat = (k: number): Spec => ({ squash: -0.1 * k, spineRot: [0.4 * X * k, 0, 0], headRot: [0.3 * X * k, 0, 0.06], hipOff: [0, -0.04 * W * k, -0.01], breathe: -0.5,
        hl: [ci.sx + 0.0, ci.shY - ci.arm * 0.98, 0.1 * k], hr: [-ci.sx - 0.0, ci.shY - ci.arm * 0.98, 0.1 * k], curlL: [0, 0.05, 0.05, 0.1], curlR: [0, 0.05, 0.05, 0.1], el: [ci.sx + 0.4, ci.shY - 0.3, 0.2], er: [-ci.sx - 0.4, ci.shY - 0.3, 0.2] });
      return [
        { u: 0, d: {} },
        { u: 0.2, d: full, ease: easeOut },
        { u: 0.32, d: { ...full, squash: 0.075, spineRot: [-0.22 * X, 0, 0] } },
        { u: 0.72, d: flat(1.1), ease: (t) => easeIn(t) * 0.4 + smooth(t) * 0.6 },
        { u: 0.84, d: flat(0.94), ease: easeOut },
        { u: 1, d: flat(1) },
      ]; },
    (c, l) => { // the leak wobbles (sputtering balloon)
      const a = c.u > 0.32 && c.u < 0.74 ? Math.sin((c.u - 0.32) / 0.42 * Math.PI) * 0.015 * c.P.exag : 0;
      return { ...l, squash: (l.squash ?? 1) + Math.sin(c.t * 40) * a, spineRot: add3(l.spineRot!, [0, Math.sin(c.t * 23) * a * 3, Math.sin(c.t * 31) * a * 2]) }; }),
];

/** arms folded across the chest: left forearm on top (closer to camera), hands tucked at the opposite elbows */
export function crossPose(ci: CharInfo): Spec {
  const fz = front(ci);
  // forearms stacked flat against the chest (left on top, a little higher and in front), hands tucked at the far elbow
  return { hl: [-ci.sx * 0.85, ci.shY - 0.27, fz - 0.015], hr: [ci.sx * 0.8, ci.shY - 0.33, fz - 0.045],
    el: [ci.sx + 0.3, ci.shY - 0.55, 0.25], er: [-ci.sx - 0.3, ci.shY - 0.6, 0.2], handDirL: [-0.9, 0.05, -0.35], handDirR: [0.9, -0.05, -0.3],
    curlL: [0.4, 0.5, 0.55, 0.6], curlR: [0.4, 0.5, 0.55, 0.6] };
}
/** fists on the hips, elbows out to the sides and slightly back */
export function hipsPose(ci: CharInfo): Spec {
  const w = hipW(ci) + 0.05;
  return { hl: [w, ci.hipY + 0.11, 0.0], hr: [-w, ci.hipY + 0.11, 0.0], el: [ci.sx + 0.6, ci.shY - 0.2, -0.3], er: [-ci.sx - 0.6, ci.shY - 0.2, -0.3],
    curlL: [0.8, 0.85, 0.9, 0.95], curlR: [0.8, 0.85, 0.9, 0.95], handDirL: [-0.5, -1, 0.1], handDirR: [0.5, -1, 0.1] };
}

export const _r = { clamp, lerp, easeIO, smooth };
